#!/usr/bin/env bash
set -uo pipefail

ZZZ_DIR="$HOME/ZZZDaily"
PID_FILE="$ZZZ_DIR/log/run_daily.pid"
MUMU="/Applications/MuMuPlayer Pro.app/Contents/MacOS/mumutool"
ADB="/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"

if [ -f "$PID_FILE" ]; then
  PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    echo "Stopping ZZZ run_daily.sh (PID $PID)..."
    kill "$PID" 2>/dev/null || true
    sleep 2
    kill -9 "$PID" 2>/dev/null || true
  fi
  : > "$PID_FILE" 2>/dev/null || true
fi

pkill -f "ZZZDaily/zzz_daily.py" 2>/dev/null || true
SER="$("$ADB" devices 2>/dev/null | awk '/127\.0\.0\.1:/ && $2=="device"{print $1; exit}')"
[ -n "$SER" ] && "$ADB" -s "$SER" shell am force-stop com.HoYoverse.Nap >/dev/null 2>&1 || true
"$MUMU" close 0 >/dev/null 2>&1 || true

LOCK_DIR="/tmp/mumu_daily.lock"
if [ -d "$LOCK_DIR" ]; then
  LPID="$(cat "$LOCK_DIR/pid" 2>/dev/null || true)"
  if [ -z "$LPID" ] || ! kill -0 "$LPID" 2>/dev/null; then
    mv "$LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.$(date +%s)" 2>/dev/null || true
  fi
fi
echo "ZZZDaily stopped."
