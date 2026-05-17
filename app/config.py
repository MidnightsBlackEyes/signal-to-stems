from __future__ import annotations

import json
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
SETTINGS_PATH = DATA_DIR / "settings.json"
JOBS_PATH = DATA_DIR / "jobs.json"

DEFAULT_SETTINGS = {
    "yt_rips_dir": "~/Music/SignalToStems/Source",
    "stems_dir": "~/Music/SignalToStems/Stems",
    "exports_dir": str(DATA_DIR / "exports"),
    "ytdlp_binary": "yt-dlp",
    "cookie_browser": "",
    "download_audio_format": "m4a",
    "auto_separate": True,
    "separator_command_template": "",
    "open_ableton_after_separation": False,
    "ableton_app_name": "Ableton Live 12 Suite",
    "demucs_model": "htdemucs_ft",
    "demucs_device": "auto",
    "demucs_shifts": 4,
    "demucs_overlap": 0.5,
    "demucs_jobs": 1,
    "demucs_float32": True,
}


def _expand(path_value: str) -> str:
    return str(Path(path_value).expanduser())


def ensure_settings() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not SETTINGS_PATH.exists():
        SETTINGS_PATH.write_text(
            json.dumps(DEFAULT_SETTINGS, indent=2) + "\n",
            encoding="utf-8",
        )


def load_settings() -> dict[str, object]:
    ensure_settings()
    settings = DEFAULT_SETTINGS | json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
    for key in ("yt_rips_dir", "stems_dir", "exports_dir"):
        settings[key] = _expand(str(settings[key]))
    settings["auto_separate"] = bool(settings["auto_separate"])
    settings["open_ableton_after_separation"] = bool(settings["open_ableton_after_separation"])
    settings["demucs_model"] = str(settings["demucs_model"])
    settings["demucs_device"] = str(settings["demucs_device"])
    settings["demucs_shifts"] = max(1, int(settings["demucs_shifts"]))
    settings["demucs_overlap"] = min(max(float(settings["demucs_overlap"]), 0.0), 0.99)
    settings["demucs_jobs"] = max(1, int(settings["demucs_jobs"]))
    settings["demucs_float32"] = bool(settings["demucs_float32"])
    return settings


def save_settings(raw_settings: dict[str, object]) -> dict[str, object]:
    settings = DEFAULT_SETTINGS | raw_settings
    for key in ("yt_rips_dir", "stems_dir", "exports_dir"):
        settings[key] = _expand(str(settings[key]))
    SETTINGS_PATH.write_text(
        json.dumps(settings, indent=2) + "\n",
        encoding="utf-8",
    )
    ensure_work_dirs(settings)
    return settings


def ensure_work_dirs(settings: dict[str, object]) -> None:
    for key in ("yt_rips_dir", "stems_dir", "exports_dir"):
        Path(str(settings[key])).expanduser().mkdir(parents=True, exist_ok=True)
