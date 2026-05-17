#!/bin/zsh
set -euo pipefail

echo "LaunchAgent install is disabled for this copy of the app."
echo "macOS blocks background agents from reliably reading apps stored under Documents."
echo "Use scripts/start_server.sh instead. It now runs the app in a detached screen session."
