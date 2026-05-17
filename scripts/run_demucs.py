from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

import torch


def _replace_tree(source_dir: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for existing in target_dir.iterdir():
        if existing.is_file() or existing.is_symlink():
            existing.unlink()
        else:
            shutil.rmtree(existing)

    for item in source_dir.iterdir():
        destination = target_dir / item.name
        shutil.move(str(item), str(destination))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Demucs and flatten output into a target stem folder.")
    parser.add_argument("--demucs-bin", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--stem-dir", required=True)
    parser.add_argument("--model", default="htdemucs")
    parser.add_argument("--device", default="auto")
    parser.add_argument("--jobs", default="1")
    parser.add_argument("--shifts", default="1")
    parser.add_argument("--overlap", default="0.25")
    parser.add_argument("--float32", action="store_true")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    stem_dir = Path(args.stem_dir).expanduser().resolve()
    temp_root = stem_dir.parent / ".demucs-temp"

    if temp_root.exists():
        shutil.rmtree(temp_root)
    temp_root.mkdir(parents=True, exist_ok=True)

    device = str(args.device).strip().lower()
    if device == "auto":
        if torch.backends.mps.is_available():
            device = "mps"
        elif torch.cuda.is_available():
            device = "cuda"
        else:
            device = "cpu"

    command = [
        str(Path(args.demucs_bin).expanduser().resolve()),
        "--name",
        args.model,
        "--device",
        device,
        "--jobs",
        str(args.jobs),
        "--shifts",
        str(args.shifts),
        "--overlap",
        str(args.overlap),
        "--out",
        str(temp_root),
        "--filename",
        "{track}/{stem}.{ext}",
        str(input_path),
    ]
    if args.float32:
        command.append("--float32")
    result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise SystemExit(result.stderr.strip() or result.stdout.strip() or "Demucs failed")

    generated_dir = temp_root / args.model / input_path.stem
    if not generated_dir.exists():
        candidates = sorted((temp_root / args.model).glob("*"))
        if not candidates:
            shutil.rmtree(temp_root, ignore_errors=True)
            raise SystemExit("Demucs finished, but no stem folder was created.")
        generated_dir = candidates[0]

    _replace_tree(generated_dir, stem_dir)
    shutil.rmtree(temp_root, ignore_errors=True)
    print(f"Demucs stems ready in {stem_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
