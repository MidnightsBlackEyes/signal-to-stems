from __future__ import annotations

import json
import re
import shutil
import shlex
import subprocess
import threading
import time
from pathlib import Path

from .config import ROOT_DIR, ensure_work_dirs, load_settings
from .store import (
    create_job,
    get_watched_root,
    is_bootstrapped,
    is_known_file,
    log_event,
    mark_bootstrapped,
    remember_file,
    set_watched_root,
    update_job,
)


WATCHER_STARTED = False
WATCHER_LOCK = threading.Lock()
SCAN_LOCK = threading.Lock()
ID_SUFFIX_PATTERN = re.compile(r"\s+\[[A-Za-z0-9_-]{6,}\]$")
TRAILING_TITLE_TAGS = re.compile(
    r"\s*(?:\(|\[)(official(?:\s+(?:hd|4k))?(?:\s+(?:audio|video|music video|lyric video|visualizer))?|music video|audio|video|lyrics?|visualizer)(?:\)|\])\s*$",
    re.IGNORECASE,
)
INVALID_PATH_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
AUDIO_EXTENSIONS = {".aac", ".flac", ".m4a", ".mp3", ".ogg", ".opus", ".wav"}
DEMUX_VENV_DIR = ROOT_DIR / ".demucs-venv"
DEMUX_BIN = DEMUX_VENV_DIR / "bin" / "demucs"
DEMUX_PYTHON = DEMUX_VENV_DIR / "bin" / "python"
APP_PYTHON = ROOT_DIR / ".venv" / "bin" / "python"
DEMUX_WRAPPER = ROOT_DIR / "scripts" / "run_demucs.py"
YTDLP_SEARCH_PATHS = ("/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp")


def _iter_audio_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.iterdir():
        try:
            if path.is_file() and path.suffix.lower() in AUDIO_EXTENSIONS:
                files.append(path)
        except FileNotFoundError:
            continue
    return sorted(files, key=lambda item: item.name.lower())


def _safe_name(value: str) -> str:
    cleaned = INVALID_PATH_CHARS.sub(" - ", value).strip().strip(".")
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned or "Unknown"


def _clean_title(raw_title: str) -> str:
    title = ID_SUFFIX_PATTERN.sub("", raw_title).strip()
    while True:
        cleaned = TRAILING_TITLE_TAGS.sub("", title).strip()
        if cleaned == title:
            break
        title = cleaned
    return title or raw_title.strip()


def _resolve_binary(binary_name: str, fallbacks: tuple[str, ...] = ()) -> str:
    expanded = Path(binary_name).expanduser()
    if expanded.exists():
        return str(expanded)

    discovered = shutil.which(binary_name)
    if discovered:
        return discovered

    for fallback in fallbacks:
        candidate = Path(fallback).expanduser()
        if candidate.exists():
            return str(candidate)

    return binary_name


def _resolve_artist_title(raw_title: str, uploader: str = "", artist: str = "", track: str = "") -> tuple[str, str, str]:
    if artist and track:
        clean_artist = _safe_name(artist)
        clean_title = _safe_name(_clean_title(track))
        return clean_artist, clean_title, f"{clean_artist} - {clean_title}"

    cleaned_title = _clean_title(raw_title)
    if " - " in cleaned_title:
        artist_part, title_part = cleaned_title.split(" - ", 1)
        clean_artist = _safe_name(artist_part)
        clean_title = _safe_name(title_part)
        return clean_artist, clean_title, f"{clean_artist} - {clean_title}"

    clean_artist = _safe_name(uploader or "Unknown Artist")
    clean_title = _safe_name(cleaned_title)
    return clean_artist, clean_title, f"{clean_artist} - {clean_title}"


def _read_source_info(url: str, settings: dict[str, object]) -> dict[str, str]:
    ytdlp_binary = _resolve_binary(str(settings["ytdlp_binary"]), YTDLP_SEARCH_PATHS)
    command = [
        ytdlp_binary,
        "--ignore-config",
        "--dump-single-json",
        "--no-warnings",
        "--no-playlist",
    ]

    cookie_browser = str(settings.get("cookie_browser", "")).strip()
    if cookie_browser:
        command.extend(["--cookies-from-browser", cookie_browser])

    command.append(url)
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Could not read track metadata")

    payload = json.loads(result.stdout)
    raw_title = str(payload.get("title") or "Untitled")
    uploader = str(payload.get("artist") or payload.get("uploader") or payload.get("channel") or "")
    artist, track, release_name = _resolve_artist_title(
        raw_title,
        uploader=uploader,
        artist=str(payload.get("artist") or ""),
        track=_clean_title(str(payload.get("track") or "")),
    )

    return {
        "artist": artist,
        "track": track,
        "display_title": release_name,
        "release_name": release_name,
        "source_title": raw_title,
        "uploader": uploader,
        "webpage_url": str(payload.get("webpage_url") or url),
        "video_id": str(payload.get("id") or ""),
    }


def _sidecar_path(audio_path: Path) -> Path:
    return audio_path.parent / f"{audio_path.name}.source.json"


def _write_source_info(audio_path: Path, source_info: dict[str, str]) -> None:
    _sidecar_path(audio_path).write_text(json.dumps(source_info, indent=2) + "\n", encoding="utf-8")


def _read_file_source_info(audio_path: Path) -> dict[str, str]:
    sidecar_path = _sidecar_path(audio_path)
    if not sidecar_path.exists():
        return {}
    try:
        return json.loads(sidecar_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _default_separator_template(settings: dict[str, object]) -> str:
    command = _default_separator_command(Path("{input}"), Path("{stem_dir}"), settings)
    if not command:
        return ""
    return " ".join(shlex.quote(part) for part in command)


def _default_separator_command(input_path: Path, stem_dir: Path, settings: dict[str, object]) -> list[str] | None:
    if not (DEMUX_BIN.exists() and DEMUX_PYTHON.exists() and DEMUX_WRAPPER.exists()):
        return None

    command = [
        str(DEMUX_PYTHON),
        str(DEMUX_WRAPPER),
        "--demucs-bin",
        str(DEMUX_BIN),
        "--input",
        str(input_path),
        "--stem-dir",
        str(stem_dir),
        "--model",
        str(settings.get("demucs_model", "htdemucs_ft")),
        "--device",
        str(settings.get("demucs_device", "auto")),
        "--jobs",
        str(settings.get("demucs_jobs", 1)),
        "--shifts",
        str(settings.get("demucs_shifts", 4)),
        "--overlap",
        str(settings.get("demucs_overlap", 0.5)),
    ]
    if bool(settings.get("demucs_float32", True)):
        command.append("--float32")
    return command


def _command_format_values(
    input_path: Path,
    stem_dir: Path,
    settings: dict[str, object],
    artist: str,
    track: str,
    release_name: str,
) -> dict[str, str]:
    raw_values = {
        "input": str(input_path),
        "input_dir": str(input_path.parent),
        "input_name": input_path.name,
        "yt_rips_dir": str(settings["yt_rips_dir"]),
        "stems_dir": str(settings["stems_dir"]),
        "stem_dir": str(stem_dir),
        "artist": artist,
        "title": track,
        "release_name": release_name,
        "root_dir": str(ROOT_DIR),
        "app_python": str(APP_PYTHON),
        "demucs_python": str(DEMUX_PYTHON),
        "demucs_bin": str(DEMUX_BIN),
        "demucs_wrapper": str(DEMUX_WRAPPER),
    }
    shell_values = {f"{key}_shell": shlex.quote(value) for key, value in raw_values.items()}
    return raw_values | shell_values


def _cleanup_empty_directory(path: Path) -> None:
    try:
        next(path.iterdir())
    except StopIteration:
        path.rmdir()
    except (FileNotFoundError, OSError):
        return


def _build_stem_export(job_id: str, stem_dir: Path, export_root: Path, release_name: str) -> dict[str, str]:
    export_root.mkdir(parents=True, exist_ok=True)
    archive_base = export_root / job_id
    archive_path = Path(
        shutil.make_archive(
            str(archive_base),
            "zip",
            root_dir=str(stem_dir.parent),
            base_dir=stem_dir.name,
        )
    )
    return {
        "export_zip_path": str(archive_path),
        "export_download_name": f"{release_name} stems.zip",
    }


def download_audio(url: str, settings: dict[str, object]) -> tuple[Path | None, str, dict[str, str]]:
    yt_rips_dir = Path(str(settings["yt_rips_dir"])).expanduser()
    ensure_work_dirs(settings)
    source_info = _read_source_info(url, settings)
    ytdlp_binary = _resolve_binary(str(settings["ytdlp_binary"]), YTDLP_SEARCH_PATHS)

    before = set(_iter_audio_files(yt_rips_dir))
    command = [
        ytdlp_binary,
        "--ignore-config",
        "--extract-audio",
        "--audio-format",
        str(settings["download_audio_format"]),
        "--audio-quality",
        "0",
        "--format",
        "bestaudio/best",
        "--embed-metadata",
        "--no-playlist",
        "-o",
        str(yt_rips_dir / "%(title).200s [%(id)s].%(ext)s"),
    ]

    cookie_browser = str(settings.get("cookie_browser", "")).strip()
    if cookie_browser:
        command.extend(["--cookies-from-browser", cookie_browser])

    command.append(url)
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "yt-dlp failed")

    after = set(_iter_audio_files(yt_rips_dir))
    new_files = sorted(after - before, key=lambda item: item.stat().st_mtime, reverse=True)
    if new_files:
        _write_source_info(new_files[0], source_info)
        return new_files[0], f"Downloaded {new_files[0].name}", source_info

    newest = sorted(after, key=lambda item: item.stat().st_mtime, reverse=True)
    if newest:
        _write_source_info(newest[0], source_info)
        return newest[0], f"Download finished, newest file is {newest[0].name}", source_info

    return None, f"Download finished for {source_info['display_title']}, but no audio file was detected.", source_info


def _open_ableton_app(settings: dict[str, object], stem_dir: Path) -> None:
    app_name = str(settings.get("ableton_app_name", "")).strip()
    if not app_name:
        return

    result = subprocess.run(["open", "-a", app_name], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode == 0:
        log_event(
            "ableton",
            stem_dir.name,
            f"Opened {app_name}. Stems are ready in {stem_dir}. Track import still needs a live bridge.",
            {"stem_dir": str(stem_dir), "app_name": app_name},
        )
        return

    log_event(
        "ableton",
        stem_dir.name,
        result.stderr.strip() or result.stdout.strip() or f"Could not open {app_name}.",
        {"stem_dir": str(stem_dir), "app_name": app_name},
    )


def _run_separator(input_path: Path, settings: dict[str, object]) -> None:
    stems_root = Path(str(settings["stems_dir"])).expanduser()
    export_root = Path(str(settings["exports_dir"])).expanduser()
    file_info = _read_file_source_info(input_path)
    artist, track, release_name = _resolve_artist_title(
        input_path.stem,
        uploader=file_info.get("uploader", ""),
        artist=file_info.get("artist", ""),
        track=file_info.get("track", ""),
    )
    stem_dir = stems_root / release_name
    stem_dir.mkdir(parents=True, exist_ok=True)

    template = str(settings.get("separator_command_template", "")).strip()
    direct_command = _default_separator_command(input_path, stem_dir, settings) if not template else None
    if not template and not direct_command:
        log_event(
            "watcher",
            release_name,
            f"New source audio detected. No separator backend is configured or installed yet. Expected stem folder: {stem_dir}",
            {"input": str(input_path), "stem_dir": str(stem_dir)},
        )
        return

    command_values = _command_format_values(input_path, stem_dir, settings, artist, track, release_name)
    command = template.format(**command_values) if template else " ".join(shlex.quote(part) for part in direct_command or [])
    job_id = create_job(
        "separate",
        release_name,
        {"input": str(input_path), "command": command, "stem_dir": str(stem_dir)},
    )
    update_job(job_id, status="running", message="Running stem extraction")
    if direct_command:
        result = subprocess.run(
            direct_command,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
    else:
        result = subprocess.run(
            command,
            shell=True,
            executable="/bin/zsh",
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )
    if result.returncode == 0:
        export_meta = _build_stem_export(job_id, stem_dir, export_root, release_name)
        update_job(
            job_id,
            status="done",
            message=f"Stem extraction finished in {stem_dir}",
            meta={**export_meta, "stem_count": str(len(list(stem_dir.glob('*.wav'))))},
        )
        if bool(settings.get("open_ableton_after_separation")):
            _open_ableton_app(settings, stem_dir)
        return

    _cleanup_empty_directory(stem_dir)
    update_job(
        job_id,
        status="error",
        message=result.stderr.strip() or result.stdout.strip() or "Stem extraction failed",
    )


def scan_once(settings: dict[str, object] | None = None) -> None:
    with SCAN_LOCK:
        settings = settings or load_settings()
        ensure_work_dirs(settings)

        yt_rips_dir = Path(str(settings["yt_rips_dir"])).expanduser()
        watched_root = str(yt_rips_dir)

        if not is_bootstrapped("yt_rips") or get_watched_root("yt_rips") != watched_root:
            for audio_path in _iter_audio_files(yt_rips_dir):
                remember_file("yt_rips", str(audio_path), audio_path.stat().st_mtime)
            set_watched_root("yt_rips", watched_root)
            mark_bootstrapped("yt_rips")
            return

        for audio_path in _iter_audio_files(yt_rips_dir):
            mtime = audio_path.stat().st_mtime
            if is_known_file("yt_rips", str(audio_path), mtime):
                continue
            remember_file("yt_rips", str(audio_path), mtime)
            if bool(settings.get("auto_separate")):
                _run_separator(audio_path, settings)
            else:
                log_event(
                    "watcher",
                    audio_path.name,
                    "New source audio detected. Auto-separate is off.",
                    {"path": str(audio_path)},
                )


def start_watcher() -> None:
    global WATCHER_STARTED
    with WATCHER_LOCK:
        if WATCHER_STARTED:
            return
        WATCHER_STARTED = True

    def _loop() -> None:
        while True:
            try:
                scan_once()
            except Exception as exc:  # pragma: no cover
                log_event("watcher", "Background watcher", f"Watcher error: {exc}")
            time.sleep(4)

    threading.Thread(target=_loop, daemon=True, name="music-love-watcher").start()


def queue_download(
    url: str,
    *,
    requested_query: str = "",
    selected_candidate: dict[str, object] | None = None,
) -> str:
    settings = load_settings()
    seed_meta: dict[str, object] = {"url": url}
    if requested_query:
        seed_meta["requested_query"] = requested_query
    if selected_candidate:
        seed_meta["selected_candidate"] = selected_candidate

    job_id = create_job("download", requested_query or "Reference track", seed_meta)

    def _worker() -> None:
        if selected_candidate and requested_query:
            update_job(
                job_id,
                status="running",
                message=f"Matched \"{requested_query}\" to \"{selected_candidate['title']}\". Downloading audio now.",
            )
        else:
            update_job(job_id, status="running", message="Reading track reference")
        try:
            file_path, message, source_info = download_audio(url, settings)
            meta = {"url": url, **source_info}
            if requested_query:
                meta["requested_query"] = requested_query
            if selected_candidate:
                meta["selected_candidate"] = selected_candidate
            if file_path:
                meta["path"] = str(file_path)
            if selected_candidate and requested_query:
                message = (
                    f"Picked \"{selected_candidate['title']}\" from {selected_candidate['channel']}. "
                    f"{message}"
                )
            update_job(
                job_id,
                title=source_info["display_title"],
                status="done",
                message=message,
                meta=meta,
            )
            scan_once(settings)
        except Exception as exc:  # pragma: no cover
            update_job(job_id, status="error", message=str(exc))

    threading.Thread(target=_worker, daemon=True, name=f"download-{job_id}").start()
    return job_id


def summarize_paths(settings: dict[str, object]) -> list[dict[str, str]]:
    return [
        {"label": "Source audio", "path": str(settings["yt_rips_dir"])},
        {"label": "Study stems", "path": str(settings["stems_dir"])},
        {"label": "Stem zip exports", "path": str(settings["exports_dir"])},
    ]
