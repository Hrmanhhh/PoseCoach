#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 [-b board-ip] [-y] [branch]"
  echo "  -b IP   board to deploy to (or set BOARD_HOST); without it you pick from a list"
  echo "  -y      don't ask for confirmation"
  echo "  branch  local branch to send (default: the current one)"
}

cd "$(dirname "$0")/.."
HOST=${BOARD_HOST:-}
YES=
while getopts "b:yh" opt; do
  case $opt in
    b) HOST=$OPTARG ;;
    y) YES=1 ;;
    h) usage; exit 0 ;;
    *) usage; exit 1 ;;
  esac
done
shift $((OPTIND - 1))
BRANCH=${1:-$(git rev-parse --abbrev-ref HEAD)}
BOARD_DIR=/home/arduino/ArduinoApps/PoseCoach
KNOWN="$(git rev-parse --git-common-dir)/deploy-boards"

git rev-parse --verify -q "refs/heads/$BRANCH" >/dev/null || { echo "No local branch '$BRANCH'."; exit 1; }
if [ "$BRANCH" = "$(git rev-parse --abbrev-ref HEAD)" ] && [ -n "$(git status --porcelain)" ]; then
  echo "Warning: uncommitted changes here are NOT sent. Commit them first to include them."
fi

if [ -z "$HOST" ]; then
  [ -t 0 ] || { echo "No board given. Run with -b <board-ip> (or BOARD_HOST=<board-ip>)."; exit 1; }
  IPS=() LABELS=()
  add() {
    local i
    for i in "${!IPS[@]}"; do [ "${IPS[$i]}" = "$1" ] && return; done
    IPS+=("$1"); LABELS+=("$2")
  }
  while read -r ip; do
    name=$([ -f "$KNOWN" ] && awk -v ip="$ip" '$1 == ip { print $2 }' "$KNOWN" | tail -1 || true)
    add "$ip" "${name:+$name, }open in App Lab now"
  done < <(lsof -nP -iTCP:22 -sTCP:ESTABLISHED 2>/dev/null | awk '/^Arduino/ { split($9, a, "->"); sub(/:22$/, "", a[2]); print a[2] }' | sort -u)
  if [ -f "$KNOWN" ]; then
    while read -r ip name _; do add "$ip" "$name, deployed before"; done < <(tail -r "$KNOWN" 2>/dev/null || tac "$KNOWN")
  fi

  echo "Which board?"
  for i in "${!IPS[@]}"; do printf '  %d) %s  (%s)\n' $((i + 1)) "${IPS[$i]}" "${LABELS[$i]}"; done
  printf '  %d) another IP\n' $((${#IPS[@]} + 1))
  read -r -p "Choose [1-$((${#IPS[@]} + 1))]: " pick
  if [[ "$pick" =~ ^[0-9]+$ ]] && [ "$pick" -ge 1 ] && [ "$pick" -le ${#IPS[@]} ]; then
    HOST=${IPS[$((pick - 1))]}
  elif [ "$pick" = $((${#IPS[@]} + 1)) ]; then
    read -r -p "Board IP: " HOST
  else
    echo "No such choice."; exit 1
  fi
  [ -n "$HOST" ] || { echo "No board given."; exit 1; }
fi

TARGET=arduino@$HOST
SSH=(ssh -o ConnectTimeout=8 -o ControlMaster=auto -o "ControlPath=$HOME/.ssh/cm-%C" -o ControlPersist=60)
trap '"${SSH[@]}" -O exit "$TARGET" 2>/dev/null || true' EXIT
NAME=$("${SSH[@]}" "$TARGET" hostname) || { echo "Can't reach the board at $HOST over SSH."; exit 1; }

echo "Board: $NAME ($HOST)  branch: $BRANCH ($(git rev-parse --short "$BRANCH"))"
if [ -z "$YES" ]; then
  read -r -p "Deploy to $NAME? [y/N] " ok
  [[ "$ok" =~ ^[Yy] ]] || { echo "Cancelled."; exit 1; }
fi
{ [ -f "$KNOWN" ] && awk -v ip="$HOST" '$1 != ip' "$KNOWN"; echo "$HOST $NAME"; } > "$KNOWN.tmp" && mv "$KNOWN.tmp" "$KNOWN"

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
