#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="${0:A:h}"
LOG_PATH="/tmp/music-love-app.log"

while true; do
  /bin/zsh "$SCRIPT_DIR/run_server.sh" >>"$LOG_PATH" 2>&1
  EXIT_CODE=$?

  {
    echo ""
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Music Love App exited with status $EXIT_CODE. Restarting in 2 seconds."
  } >>"$LOG_PATH"

  sleep 2
done
