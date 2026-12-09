#!/usr/bin/env bash
set -euo pipefail

usage() {
  echo "Usage: $0 [-b board] [-y] [branch]"
  echo "  -b BOARD  board to deploy to (or set BOARD_HOST): an IP for SSH, or usb / usb:<serial> for a board"
  echo "            plugged into this Mac; without it you pick from a list"
  echo "  -y        don't ask for confirmation"
  echo "  branch    local branch to send (default: the current one)"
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

# A board on USB is reached with adb (App Lab ships one), with no password; a board on the network with SSH.
ADB=$(command -v adb || ls -d "$HOME"/Library/Arduino15/packages/arduino/tools/adb/*/adb "$HOME"/.arduino15/packages/arduino/tools/adb/*/adb 2>/dev/null | tail -1 || true)
usb_serials() { [ -n "$ADB" ] && "$ADB" devices 2>/dev/null | awk 'NR > 1 && $2 == "device" { print $1 }' || true; }

if [ "$HOST" = usb ]; then
  serials=$(usb_serials)
  [ -n "$serials" ] || { echo "No board found on USB."; exit 1; }
  [ "$(echo "$serials" | wc -l)" -eq 1 ] || { echo "More than one board on USB: use -b usb:<serial> with one of:"; echo "$serials"; exit 1; }
  HOST=usb:$serials
fi

if [ -z "$HOST" ]; then
  [ -t 0 ] || { echo "No board given. Run with -b <board-ip> or -b usb (or BOARD_HOST=...)."; exit 1; }
  IDS=() LABELS=()
  add() {
    local i
    for i in "${!IDS[@]}"; do [ "${IDS[$i]}" = "$1" ] && return; done
    IDS+=("$1"); LABELS+=("$2")
  }
  known_name() { [ -f "$KNOWN" ] && awk -v id="$1" '$1 == id { print $2 }' "$KNOWN" | tail -1 || true; }
  for serial in $(usb_serials); do
    name=$("$ADB" -s "$serial" shell hostname 2>/dev/null | tr -d '\r' || true)
    add "usb:$serial" "${name:+$name, }plugged in over USB"
  done
  while read -r ip; do
    name=$(known_name "$ip")
    add "$ip" "${name:+$name, }open in App Lab now"
  done < <(lsof -nP -iTCP:22 -sTCP:ESTABLISHED 2>/dev/null | awk '/^Arduino/ { split($9, a, "->"); sub(/:22$/, "", a[2]); print a[2] }' | sort -u)
  if [ -f "$KNOWN" ]; then
    while read -r id name _; do add "$id" "$name, deployed before"; done < <(tail -r "$KNOWN" 2>/dev/null || tac "$KNOWN")
  fi

  echo "Which board?"
  for i in "${!IDS[@]}"; do printf '  %d) %s  (%s)\n' $((i + 1)) "${IDS[$i]}" "${LABELS[$i]}"; done
  printf '  %d) another IP\n' $((${#IDS[@]} + 1))
  read -r -p "Choose [1-$((${#IDS[@]} + 1))]: " pick
  if [[ "$pick" =~ ^[0-9]+$ ]] && [ "$pick" -ge 1 ] && [ "$pick" -le ${#IDS[@]} ]; then
    HOST=${IDS[$((pick - 1))]}
  elif [ "$pick" = $((${#IDS[@]} + 1)) ]; then
    read -r -p "Board IP: " HOST
  else
    echo "No such choice."; exit 1
  fi
  [ -n "$HOST" ] || { echo "No board given."; exit 1; }
fi

if [[ "$HOST" == usb:* ]]; then
  SERIAL=${HOST#usb:}
  [ -n "$ADB" ] || { echo "adb not found: install App Lab (it brings one) or Android platform-tools."; exit 1; }
  usb_serials | grep -qx "$SERIAL" || { echo "Board $SERIAL is not plugged in over USB (adb devices doesn't list it)."; exit 1; }
  run() { "$ADB" -s "$SERIAL" shell "$1"; }
  send() {
    # adb can't carry git's protocol, so the branch goes over as a bundle file.
    local dir remote=/tmp/posecoach-deploy.bundle
    dir=$(mktemp -d)
    git bundle create -q "$dir/deploy.bundle" "refs/heads/$BRANCH"
    "$ADB" -s "$SERIAL" push "$dir/deploy.bundle" "$remote" >/dev/null
    rm -rf "$dir"
    run "cd $BOARD_DIR && git fetch -q -f $remote 'refs/heads/$BRANCH:refs/deploy/$BRANCH'; s=\$?; rm -f $remote; exit \$s"
  }
else
  TARGET=arduino@$HOST
  SSH=(ssh -o ConnectTimeout=8 -o ControlMaster=auto -o "ControlPath=$HOME/.ssh/cm-%C" -o ControlPersist=60)
  trap '"${SSH[@]}" -O exit "$TARGET" 2>/dev/null || true' EXIT
  run() { "${SSH[@]}" "$TARGET" "$1"; }
  send() { GIT_SSH_COMMAND="${SSH[*]}" git push -f "ssh://$TARGET$BOARD_DIR" "refs/heads/$BRANCH:refs/deploy/$BRANCH"; }
fi

NAME=$(run hostname | tr -d '\r') || { echo "Can't reach the board at $HOST."; exit 1; }

echo "Board: $NAME ($HOST)  branch: $BRANCH ($(git rev-parse --short "$BRANCH"))"
if [ -z "$YES" ]; then
  read -r -p "Deploy to $NAME? [y/N] " ok
  [[ "$ok" =~ ^[Yy] ]] || { echo "Cancelled."; exit 1; }
fi
{ [ -f "$KNOWN" ] && awk -v id="$HOST" '$1 != id' "$KNOWN"; echo "$HOST $NAME"; } > "$KNOWN.tmp" && mv "$KNOWN.tmp" "$KNOWN"

FRESH=$(run "command -v git >/dev/null || { echo 'NO_GIT'; exit 0; }
  if [ -d $BOARD_DIR/.git ]; then echo 'REPO'; else mkdir -p $BOARD_DIR && git init -q $BOARD_DIR && echo 'FRESH'; fi" | tr -d '\r')
case "$FRESH" in
  NO_GIT) echo "git is not installed on the board. Install it there (sudo apt install git), then run this again."; exit 1 ;;
  FRESH)  echo "New board: set up $BOARD_DIR as a git repo." ;;
esac

send

FORCE=$([ "$FRESH" = FRESH ] && echo -f || true)
run "cd $BOARD_DIR && git checkout -q $FORCE -B '$BRANCH' 'refs/deploy/$BRANCH' && echo 'Board now on:' && git log --oneline -1"
if [ "$FRESH" = FRESH ]; then
  echo "Done. Open App Lab: the app is in My Apps as PoseCoach. Run it (the first run installs its Python packages)."
else
  echo "Done. Restart the app in App Lab."
fi
