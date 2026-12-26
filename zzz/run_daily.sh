#!/usr/bin/env bash
set -uo pipefail

ZZZ_DIR="$HOME/ZZZDaily"
LOG_DIR="$ZZZ_DIR/log"
mkdir -p "$LOG_DIR"
TODAY="$(date +%Y-%m-%d)"
LOG_FILE="$LOG_DIR/daily_${TODAY}.log"
DONE_FILE="$LOG_DIR/daily_done.log"
POLY_FILE="$LOG_DIR/polychromes.csv"
PID_FILE="$LOG_DIR/run_daily.pid"

# Reuse shared MuMu / ADB / lock / stealth helpers from ~/M9A/common.sh
source "$HOME/M9A/common.sh"

# Override M9A-specific paths/package for ZZZ
PKG="com.HoYoverse.Nap"
LOG_DIR="$ZZZ_DIR/log"
LOG_FILE="$LOG_DIR/daily_${TODAY}.log"
KEEPER_PID=""

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

if [ ! -f "$POLY_FILE" ]; then
  echo "date,before_polychrome,after_polychrome,delta,before_battery,after_battery,errands_pts,status" > "$POLY_FILE"
fi

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
    log "Another ZZZ run_daily.sh is already running (PID $OLD_PID), exiting."
    exit 0
  fi
fi
echo $$ > "$PID_FILE"

cleanup_zzz() {
  local rc=$?
  log "Cleaning up ZZZDaily (rc=$rc)..."
  if [ -n "$KEEPER_PID" ]; then pkill -P "$KEEPER_PID" 2>/dev/null || true; kill "$KEEPER_PID" 2>/dev/null || true; fi
  if [ -n "${SER:-}" ]; then
    "$ADB" -s "$SER" shell am force-stop "$PKG" >/dev/null 2>&1 || true
  fi
  # Stop the hide/mute loop started by common.sh start_mumu (otherwise it stays as an orphan)
  if [ -n "${HIDE_LOOP_PID:-}" ]; then pkill -P "$HIDE_LOOP_PID" 2>/dev/null || true; kill "$HIDE_LOOP_PID" 2>/dev/null || true; fi
  # Reverse:1999 runs after ZZZ. Keep MuMu open until that later game is done today.
  _r1999_done=0
  grep -q "run_daily end (rc=0)" "$HOME/M9A/logs/daily-$(date +%Y%m%d).log" 2>/dev/null && _r1999_done=1
  if [ "$_r1999_done" -eq 1 ]; then
    log "Closing MuMu instance 0 after this daily..."
    "$MUMU" close 0 >/dev/null 2>&1 || true
    sleep 3
    if ! "$MUMU" info 0 2>/dev/null | grep -q '"state" : "running"'; then
      log "Quitting MuMuPlayer Pro manager after this daily..."
      osascript -e 'tell application "MuMuPlayer Pro" to quit' >/dev/null 2>&1 || true
      sleep 2
      if pgrep -xq "MuMuPlayer Pro"; then
        log "MuMuPlayer Pro manager still running; sending TERM"
        pkill -TERM -x "MuMuPlayer Pro" 2>/dev/null || true
      fi
    fi
  else
    log "Leaving MuMu open for Reverse:1999"
  fi
  release_mumu_lock || true
  : > "$PID_FILE" 2>/dev/null || true
  # Monthly-card status for the morning digest (recording only; never fails the daily)
  python3 "$ZZZ_DIR/monthly_card_status.py" zzz-finalize --dir "$ZZZ_DIR/log" >/dev/null 2>&1 || true
  log "Cleanup complete."
}
trap cleanup_zzz EXIT INT TERM

log "=== ZZZ Daily Run Started ($TODAY) ==="
acquire_mumu_lock

# Start MuMu hidden & muted in background
start_mumu

SER="$("$ADB" devices | awk '/127\.0\.0\.1:/ && $2=="device"{print $1; exit}')"
if [ -z "$SER" ]; then
  log "ERROR: No MuMu ADB device connected."
  exit 1
fi
log "Connected to MuMu ADB serial: $SER"

# Background stealth keeper: keep MuMu hidden & Android audio streams 0-5 muted
(
  trap - EXIT
  trap 'exit 0' INT TERM
  while true; do
    "$MUMU" hide >/dev/null 2>&1 || true
    for s in 0 1 2 3 4 5; do
      "$ADB" -s "$SER" shell cmd media_session volume --stream "$s" --set 0 >/dev/null 2>&1 || true
    done
    sleep 5
  done
) &
KEEPER_PID=$!

SUMMARY_LINE=""
RUN_OK=0
for attempt in 1 2; do
  log "Running zzz_daily.py (attempt $attempt/2)..."
  OUT="$(ADB="$ADB" ADB_SERIAL="$SER" OCR_BIN="$HOME/M9A/ocr" python3 "$ZZZ_DIR/zzz_daily.py" 2>&1 | tee -a "$LOG_FILE")"
  RC=${PIPESTATUS[0]}
  SUMMARY_LINE="$(echo "$OUT" | grep '^ZZZ_SUMMARY_JSON:' | tail -1 | sed 's/^ZZZ_SUMMARY_JSON://')"
  if [ "$RC" -eq 0 ] && [ -n "$SUMMARY_LINE" ]; then
    RUN_OK=1
    break
  fi
  log "Attempt $attempt failed (rc=$RC). Retrying after 5s..."
  sleep 5
done

if [ -n "$SUMMARY_LINE" ]; then
  CSV_ROW="$(python3 -c 'import json, sys; d = json.loads(sys.argv[1]); s = lambda v: "" if v is None else str(v); print(",".join([sys.argv[2], s(d.get("before_polychrome")), s(d.get("after_polychrome")), s(d.get("delta_polychrome")), s(d.get("before_battery")), s(d.get("after_battery")), s(d.get("errands_pts")), s(d.get("status"))]))' "$SUMMARY_LINE" "$TODAY")"
  echo "$CSV_ROW" >> "$POLY_FILE"
  log "Logged to $POLY_FILE: $CSV_ROW"
fi

if [ "$RUN_OK" -eq 1 ]; then
  echo "$TODAY OK $SUMMARY_LINE" >> "$DONE_FILE"
  log "=== ZZZ Daily Run COMPLETED OK ==="
  exit 0
else
  echo "$TODAY FAIL $SUMMARY_LINE" >> "$DONE_FILE"
  log "=== ZZZ Daily Run FAILED ==="
  exit 1
fi
