from __future__ import annotations

import os
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from .config import ROOT_DIR, ensure_work_dirs, load_settings, save_settings
from .pipeline import queue_download, scan_once, start_watcher, summarize_paths
from .store import get_job, list_jobs, log_event
from .youtube import resolve_best_candidate


templates = Jinja2Templates(directory=str(ROOT_DIR / "app" / "templates"))
YOUTUBE_HOSTS = {
    "music.youtube.com",
    "m.youtube.com",
    "www.youtube.com",
    "youtube.com",
    "youtu.be",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    ensure_work_dirs(settings)
    start_watcher()
    yield


app = FastAPI(title="Music Love App", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SIGNAL_TO_STEMS_SESSION_SECRET")
    or os.getenv("MUSIC_MAGIC_SESSION_SECRET", "change-me-before-hosting"),
    same_site="lax",
    https_only=False,
)
app.mount("/static", StaticFiles(directory=str(ROOT_DIR / "app" / "static")), name="static")


def _is_youtube_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and parsed.netloc.lower() in YOUTUBE_HOSTS


def _looks_like_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _invite_password() -> str:
    return (
        os.getenv("SIGNAL_TO_STEMS_PASSWORD")
        or os.getenv("MUSIC_MAGIC_PASSWORD", "")
    ).strip()


def _invite_only_enabled() -> bool:
    return bool(_invite_password())


def _is_authenticated(request: Request) -> bool:
    if not _invite_only_enabled():
        return True
    return bool(request.session.get("authenticated"))


def _render(
    request: Request,
    *,
    magic_input: str = "",
    flash: str = "",
) -> HTMLResponse:
    settings = load_settings()
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "request": request,
            "magic_input": magic_input,
            "jobs": list_jobs(),
            "settings": settings,
            "paths": summarize_paths(settings),
            "flash": flash,
            "invite_only": _invite_only_enabled(),
            "is_authenticated": _is_authenticated(request),
        },
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request) -> HTMLResponse:
    return _render(request)


@app.post("/magic")
async def do_magic(request: Request, magic_input: str = Form(...)):
    if not _is_authenticated(request):
        return _render(request, magic_input=magic_input, flash="Enter the invite password first.")

    magic_input = magic_input.strip()
    if not magic_input:
        return _render(request, flash="Type a song and artist first.")

    if _is_youtube_url(magic_input):
        queue_download(magic_input)
        return RedirectResponse(url="/", status_code=303)

    if _looks_like_url(magic_input):
        return _render(
            request,
            magic_input=magic_input,
            flash="That link source is not supported yet. Try an artist and song search, or paste a supported track link.",
        )

    settings = load_settings()
    try:
        best_match = resolve_best_candidate(magic_input, binary=str(settings["ytdlp_binary"]), limit=8)
    except Exception as exc:
        return _render(request, magic_input=magic_input, flash=str(exc))

    queue_download(best_match["url"], requested_query=magic_input, selected_candidate=best_match)
    return RedirectResponse(url="/", status_code=303)


@app.post("/scan")
async def scan(request: Request):
    if not _is_authenticated(request):
        return _render(request, flash="Enter the invite password first.")
    scan_once()
    return RedirectResponse(url="/", status_code=303)


@app.get("/downloads/{job_id}")
async def download_stems(request: Request, job_id: str):
    if not _is_authenticated(request):
        return RedirectResponse(url="/", status_code=303)

    job = get_job(job_id)
    if not job:
        return RedirectResponse(url="/", status_code=303)

    export_path = str(job.get("meta", {}).get("export_zip_path", "")).strip()
    download_name = str(job.get("meta", {}).get("export_download_name", "")).strip() or f"{job.get('title', 'stems')}.zip"
    if not export_path:
        return RedirectResponse(url="/", status_code=303)

    return FileResponse(export_path, media_type="application/zip", filename=download_name)


@app.post("/login")
async def login(request: Request, password: str = Form(...)):
    expected_password = _invite_password()
    if not expected_password:
        return RedirectResponse(url="/", status_code=303)

    if password != expected_password:
        return _render(request, flash="That password didn’t match.")

    request.session["authenticated"] = True
    return RedirectResponse(url="/", status_code=303)


@app.post("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/", status_code=303)


@app.post("/settings")
async def update_settings(
    request: Request,
    yt_rips_dir: str = Form(...),
    stems_dir: str = Form(...),
    cookie_browser: str = Form(""),
    separator_command_template: str = Form(""),
    auto_separate: str | None = Form(None),
    open_ableton_after_separation: str | None = Form(None),
):
    if not _is_authenticated(request):
        return _render(request, flash="Enter the invite password first.")

    save_settings(
        {
            "yt_rips_dir": yt_rips_dir,
            "stems_dir": stems_dir,
            "exports_dir": str(load_settings()["exports_dir"]),
            "cookie_browser": cookie_browser.strip(),
            "separator_command_template": separator_command_template.strip(),
            "auto_separate": auto_separate == "on",
            "open_ableton_after_separation": open_ableton_after_separation == "on",
        }
    )
    log_event("settings", "App settings", "Updated magic page settings")
    return RedirectResponse(url="/", status_code=303)
