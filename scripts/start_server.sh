#!/bin/zsh
set -euo pipefail

SESSION_NAME="music-love-app"
SCRIPT_DIR="${0:A:h}"

if lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Music Love App is already running on http://127.0.0.1:8000"
  exit 0
fi

if screen -ls 2>/dev/null | grep -q "[.]${SESSION_NAME}[[:space:]]"; then
  echo "Music Love App screen session is already running."
  exit 0
fi

screen -dmS "$SESSION_NAME" /bin/zsh "$SCRIPT_DIR/keepalive_server.sh"
sleep 2

if ! lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Music Love App did not come up. Check /tmp/music-love-app.log"
  exit 1
fi

echo "Started Music Love App in screen session '$SESSION_NAME'."
