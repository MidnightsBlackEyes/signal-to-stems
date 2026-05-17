#!/bin/zsh
set -euo pipefail

APP_LABEL="com.chazmabry.music-love-app"
TARGET_PATH="$HOME/Library/LaunchAgents/$APP_LABEL.plist"

if [[ -f "$TARGET_PATH" ]]; then
  launchctl bootout "gui/$UID" "$TARGET_PATH" >/dev/null 2>&1 || true
  rm -f "$TARGET_PATH"
  echo "Removed Music Love App launch agent."
  exit 0
fi

echo "Music Love App launch agent was not installed."
