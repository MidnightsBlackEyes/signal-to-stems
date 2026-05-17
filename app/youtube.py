from __future__ import annotations

import json
import subprocess


NEGATIVE_TERMS = (
    "live",
    "karaoke",
    "cover",
    "acoustic",
    "lyrics",
    "reaction",
    "sped up",
    "slowed",
    "instrumental",
    "nightcore",
)

POSITIVE_TERMS = ("official", "vevo", "topic", "music video", "official audio")


def _score_candidate(entry: dict, query: str) -> tuple[int, list[str]]:
    title = (entry.get("title") or "").lower()
    channel = (entry.get("channel") or "").lower()
    uploader = (entry.get("uploader") or "").lower()
    query_text = query.lower()

    score = 0
    reasons: list[str] = []

    if entry.get("channel_is_verified"):
        score += 40
        reasons.append("verified channel")

    if any(term in channel or term in uploader for term in ("vevo", "official", "topic")):
        score += 30
        reasons.append("official-style channel")

    if any(term in title for term in POSITIVE_TERMS):
        score += 15
        reasons.append("official wording in title")

    if all(token in title for token in query_text.split() if len(token) > 2):
        score += 15
        reasons.append("title matches query")

    for term in NEGATIVE_TERMS:
        if term in title:
            score -= 35
            reasons.append(f"looks like {term}")

    score += min(int(entry.get("view_count") or 0) // 500000, 20)
    return score, reasons


def search_candidates(query: str, limit: int, binary: str) -> list[dict]:
    command = [
        binary,
        "--ignore-config",
        f"ytsearch{limit}:{query}",
        "--dump-single-json",
        "--flat-playlist",
        "--no-warnings",
    ]
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Reference search failed")
    payload = json.loads(result.stdout)
    candidates = []

    for entry in payload.get("entries", []):
        score, reasons = _score_candidate(entry, query)
        candidates.append(
            {
                "id": entry.get("id"),
                "url": entry.get("url") or f"https://www.youtube.com/watch?v={entry.get('id')}",
                "title": entry.get("title") or "Untitled",
                "channel": entry.get("channel") or entry.get("uploader") or "Unknown",
                "verified": bool(entry.get("channel_is_verified")),
                "duration": int(entry.get("duration") or 0),
                "view_count": int(entry.get("view_count") or 0),
                "score": score,
                "reasons": reasons,
            }
        )

    return sorted(candidates, key=lambda item: item["score"], reverse=True)


def resolve_best_candidate(query: str, binary: str, limit: int = 8) -> dict:
    candidates = search_candidates(query, limit=limit, binary=binary)
    if not candidates:
        raise RuntimeError("No reference matches came back for that search.")
    return candidates[0]
