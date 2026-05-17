from __future__ import annotations

import json
from datetime import datetime, UTC
from threading import Lock
from uuid import uuid4

from .config import DATA_DIR, JOBS_PATH


LOCK = Lock()
DEFAULT_STATE = {
    "jobs": [],
    "known_files": {
        "yt_rips": {},
    },
    "bootstrapped": {
        "yt_rips": False,
    },
    "watched_roots": {
        "yt_rips": "",
    },
}


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()


def _load_state() -> dict:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not JOBS_PATH.exists():
        JOBS_PATH.write_text(json.dumps(DEFAULT_STATE, indent=2) + "\n", encoding="utf-8")
    return json.loads(JOBS_PATH.read_text(encoding="utf-8"))


def _save_state(state: dict) -> None:
    JOBS_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def list_jobs(limit: int = 12) -> list[dict]:
    with LOCK:
        state = _load_state()
    jobs = sorted(state["jobs"], key=lambda item: item["created_at"], reverse=True)
    return jobs[:limit]


def get_job(job_id: str) -> dict | None:
    with LOCK:
        state = _load_state()
    for job in state["jobs"]:
        if job["id"] == job_id:
            return job
    return None


def create_job(kind: str, title: str, meta: dict | None = None) -> str:
    job_id = str(uuid4())
    job = {
        "id": job_id,
        "kind": kind,
        "title": title,
        "status": "queued",
        "message": "",
        "meta": meta or {},
        "created_at": _utc_now(),
        "updated_at": _utc_now(),
    }
    with LOCK:
        state = _load_state()
        state["jobs"].append(job)
        _save_state(state)
    return job_id


def update_job(
    job_id: str,
    *,
    title: str | None = None,
    status: str | None = None,
    message: str | None = None,
    meta: dict | None = None,
) -> None:
    with LOCK:
        state = _load_state()
        for job in state["jobs"]:
            if job["id"] != job_id:
                continue
            if title is not None:
                job["title"] = title
            if status is not None:
                job["status"] = status
            if message is not None:
                job["message"] = message
            if meta:
                job["meta"] = {**job.get("meta", {}), **meta}
            job["updated_at"] = _utc_now()
            break
        _save_state(state)


def log_event(kind: str, title: str, message: str, meta: dict | None = None) -> None:
    job_id = create_job(kind, title, meta=meta)
    update_job(job_id, status="done", message=message)


def is_known_file(bucket: str, path: str, mtime: float) -> bool:
    with LOCK:
        state = _load_state()
        return state["known_files"].get(bucket, {}).get(path) == mtime


def remember_file(bucket: str, path: str, mtime: float) -> None:
    with LOCK:
        state = _load_state()
        state["known_files"].setdefault(bucket, {})[path] = mtime
        _save_state(state)


def known_file_count(bucket: str) -> int:
    with LOCK:
        state = _load_state()
        return len(state["known_files"].get(bucket, {}))


def is_bootstrapped(bucket: str) -> bool:
    with LOCK:
        state = _load_state()
        return bool(state.get("bootstrapped", {}).get(bucket, False))


def mark_bootstrapped(bucket: str) -> None:
    with LOCK:
        state = _load_state()
        state.setdefault("bootstrapped", {})[bucket] = True
        _save_state(state)


def get_watched_root(bucket: str) -> str:
    with LOCK:
        state = _load_state()
        return str(state.get("watched_roots", {}).get(bucket, ""))


def set_watched_root(bucket: str, root: str) -> None:
    with LOCK:
        state = _load_state()
        state.setdefault("watched_roots", {})[bucket] = root
        _save_state(state)
