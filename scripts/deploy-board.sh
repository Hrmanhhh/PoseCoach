#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
BRANCH=${1:-$(git rev-parse --abbrev-ref HEAD)}
BOARD_DIR=/home/arduino/ArduinoApps/PoseCoach

git rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null || { echo "No local branch '$BRANCH'."; exit 1; }
if [ "$BRANCH" = "$(git rev-parse --abbrev-ref HEAD)" ] && [ -n "$(git status --porcelain)" ]; then
  echo "Warning: uncommitted changes here are NOT sent. Commit them first to include them."
fi

HOST=${BOARD_HOST:-}
if [ -z "$HOST" ]; then
  HOST=$(lsof -nP -iTCP:22 -sTCP:ESTABLISHED 2>/dev/null | awk '/^Arduino/ { split($9, a, "->"); sub(/:22$/, "", a[2]); print a[2]; exit }')
fi
[ -n "$HOST" ] || { echo "Board not found. Open App Lab connected to the board, or run: BOARD_HOST=<board-ip> $0"; exit 1; }
TARGET=arduino@$HOST
echo "Board: $HOST  branch: $BRANCH ($(git rev-parse --short "$BRANCH"))"

SSH=(ssh -o ControlMaster=auto -o "ControlPath=$HOME/.ssh/cm-%C" -o ControlPersist=60)
trap '"${SSH[@]}" -O exit "$TARGET" 2>/dev/null || true' EXIT
"${SSH[@]}" "$TARGET" true

FRESH=$("${SSH[@]}" "$TARGET" "command -v git >/dev/null || { echo 'NO_GIT'; exit 0; }
  if [ -d $BOARD_DIR/.git ]; then echo 'REPO'; else mkdir -p $BOARD_DIR && git init -q $BOARD_DIR && echo 'FRESH'; fi")
case "$FRESH" in
  NO_GIT) echo "git is not installed on the board. Install it there (sudo apt install git), then run this again."; exit 1 ;;
  FRESH)  echo "New board: set up $BOARD_DIR as a git repo." ;;
esac

GIT_SSH_COMMAND="${SSH[*]}" git push -f "ssh://$TARGET$BOARD_DIR" "refs/heads/$BRANCH:refs/deploy/$BRANCH"

FORCE=$([ "$FRESH" = FRESH ] && echo -f || true)
"${SSH[@]}" "$TARGET" "cd $BOARD_DIR && git checkout -q $FORCE -B '$BRANCH' 'refs/deploy/$BRANCH' && echo 'Board now on:' && git log --oneline -1"
if [ "$FRESH" = FRESH ]; then
  echo "Done. Open App Lab: the app is in My Apps as PoseCoach. Run it (the first run installs its Python packages)."
else
  echo "Done. Restart the app in App Lab."
fi
