#!/bin/zsh
set -euo pipefail

SESSION_NAME="music-love-app"
STOPPED=0

if screen -ls 2>/dev/null | grep -q "[.]${SESSION_NAME}[[:space:]]"; then
  screen -S "$SESSION_NAME" -X quit >/dev/null 2>&1 || true
  STOPPED=1
fi

if pkill -f 'uvicorn app.main:app --host 127.0.0.1 --port 8000' >/dev/null 2>&1; then
  STOPPED=1
fi

if (( STOPPED )); then
  echo "Stopped Music Love App."
else
  echo "Music Love App was not running."
fi
