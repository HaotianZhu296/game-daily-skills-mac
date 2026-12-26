#!/usr/bin/env bash
# StarRailCopilot daily runner (fixed 2026-12-18):
#  - cold-starts the MuMuPlayer Pro manager in the background without stealing focus
#  - keeps MuMu hidden + Android audio muted (never touches Mac volume)
#  - syncs the dynamic ADB port, runs restart FIRST, records Stellar Jade before/after
#  - runs the daily tasks, restarting + retrying when a task fails (e.g. Game not running)
#  - writes "<date> OK" to daily_done.log ONLY if restart + every required task really succeeded
set -uo pipefail

SRC_DIR="$HOME/StarRailCopilot"
LOG_DIR="$SRC_DIR/log"
mkdir -p "$LOG_DIR"
TODAY="$(date +%Y-%m-%d)"
LOG_FILE="$LOG_DIR/daily_${TODAY}.log"
DONE_FILE="$LOG_DIR/daily_done.log"
JADE_FILE="$LOG_DIR/jades.csv"
PID_FILE="$LOG_DIR/run_daily.pid"
MUMU_APP="MuMuPlayer Pro"
MUMU="/Applications/${MUMU_APP}.app/Contents/MacOS/mumutool"
ADB="/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
PY="$SRC_DIR/.venv/bin/python"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

if [ "${FORCE_RUN:-0}" != "1" ] && [ -f "$DONE_FILE" ] && grep -q "^${TODAY} OK" "$DONE_FILE"; then
  echo "Already completed today ($TODAY)."
  exit 0
fi

if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
  echo "Already running (pid $(cat "$PID_FILE"))."
  exit 0
fi
echo $$ > "$PID_FILE"

front_app() {
  osascript -e 'tell application "System Events" to get name of first process whose frontmost is true' 2>/dev/null
}
restore_front() {
  local prev="$1" cur
  [ -z "$prev" ] && return 0
  cur="$(front_app)"
  if [ "$cur" != "$prev" ] && echo "$cur" | grep -qi mumu; then
    osascript -e "tell application \"$prev\" to activate" >/dev/null 2>&1 || true
    log "Restored frontmost app: $prev (was $cur)"
  fi
}


# Shared MuMu lockfile (coordinated with ~/M9A/run_daily.sh so 7:00 AM PT routines run sequentially)
MUMU_LOCK_DIR="/tmp/mumu_daily.lock"
MUMU_LOCK_OWNED=0
acquire_mumu_lock() {
  local owner="${1:-hsr-src}" max_wait="${2:-7200}" waited=0
  while true; do
    if mkdir "$MUMU_LOCK_DIR" 2>/dev/null; then
      printf '%s
%s
' "$$" "$owner" > "$MUMU_LOCK_DIR/owner"
      MUMU_LOCK_OWNED=1
      log "Acquired shared MuMu lock ($MUMU_LOCK_DIR, owner=$owner, pid=$$)"
      return 0
    fi
    local lock_pid="" lock_owner=""
    if [ -f "$MUMU_LOCK_DIR/owner" ]; then
      lock_pid="$(sed -n '1p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
      lock_owner="$(sed -n '2p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
    fi
    if [ -n "$lock_pid" ] && ! kill -0 "$lock_pid" 2>/dev/null; then
      log "Stale MuMu lock detected (pid=$lock_pid, owner=$lock_owner); moving to Trash..."
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.stale.$(date +%s).$$" 2>/dev/null || true
      continue
    fi
    if [ -z "$lock_pid" ] && [ "$waited" -ge 5 ]; then
      log "Empty/stale MuMu lock detected; moving to Trash..."
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.empty.$(date +%s).$$" 2>/dev/null || true
      continue
    fi
    if [ "$waited" -ge "$max_wait" ]; then
      log "ERROR: Timed out waiting for shared MuMu lock (${max_wait}s, held by owner=${lock_owner:-?} pid=${lock_pid:-?})"
      return 1
    fi
    if [ $((waited % 60)) -eq 0 ]; then
      log "Waiting for shared MuMu lock (held by owner=${lock_owner:-?} pid=${lock_pid:-?}, waited=${waited}s)..."
    fi
    sleep 5
    waited=$((waited + 5))
  done
}
release_mumu_lock() {
  if [ "${MUMU_LOCK_OWNED:-0}" -eq 1 ] && [ -d "$MUMU_LOCK_DIR" ]; then
    local lock_pid
    lock_pid="$(sed -n '1p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
    if [ "$lock_pid" = "$$" ] || [ -z "$lock_pid" ]; then
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.$(date +%s).$$" 2>/dev/null || true
      log "Released shared MuMu lock ($MUMU_LOCK_DIR)"
    fi
    MUMU_LOCK_OWNED=0
  fi
}

MANAGER_PRE=0
INSTANCE_PRE=0
HIDE_LOOP_PID=""
cleanup() {
  [ -n "$HIDE_LOOP_PID" ] && kill "$HIDE_LOOP_PID" >/dev/null 2>&1
  # Combined order is Star Rail, then ZZZ, then Reverse:1999.
  # Keep MuMu open while a later game today still needs it. Close only when none remain.
  _today="$(date +%Y-%m-%d)"
  _zzz_done=0
  _r1999_done=0
  grep -q "^${_today} OK" "$HOME/ZZZDaily/log/daily_done.log" 2>/dev/null && _zzz_done=1
  grep -q "run_daily end (rc=0)" "$HOME/M9A/logs/daily-$(date +%Y%m%d).log" 2>/dev/null && _r1999_done=1
  if [ "$_zzz_done" -eq 1 ] && [ "$_r1999_done" -eq 1 ]; then
  log "Closing MuMu instance 0 after this daily..."
  "$MUMU" close 0 >> "$LOG_FILE" 2>&1 || true
  sleep 3
  if ! "$MUMU" info 0 2>/dev/null | grep -q '"state" : "running"'; then
    log "Quitting MuMuPlayer Pro manager after this daily..."
    osascript -e "tell application \"${MUMU_APP}\" to quit" >/dev/null 2>&1 || true
    sleep 2
    if pgrep -xq "MuMuPlayer Pro"; then
      log "MuMuPlayer Pro manager still running; sending TERM"
      pkill -TERM -x "MuMuPlayer Pro" 2>/dev/null || true
    fi
  fi
  else
    log "Leaving MuMu open for a later game today (zzz_done=${_zzz_done} r1999_done=${_r1999_done})"
  fi
  mv -f "$PID_FILE" "$HOME/.Trash/run_daily.pid.$(date +%s)" 2>/dev/null || true
  release_mumu_lock
  # Monthly-card status for the morning digest (recording only; never fails the daily)
  "${PY:-python3}" "$SRC_DIR/monthly_card_status.py" hsr-scan --dir "$LOG_DIR" >/dev/null 2>&1 || true
}
trap cleanup EXIT

log "=== HSR daily start ($TODAY) ==="
acquire_mumu_lock "hsr-src" 7200 || exit 2
PREV_FRONT="$(front_app)"

# 1) Make sure the MuMuPlayer Pro manager is running (mumutool fails with invalidPort otherwise)
if pgrep -xq "MuMuPlayer Pro"; then
  MANAGER_PRE=1
else
  log "MuMuPlayer Pro manager not running; launching it hidden in background..."
  open -g -j -a "$MUMU_APP" >> "$LOG_FILE" 2>&1 || true
  for i in $(seq 1 60); do
    "$MUMU" hide >/dev/null 2>&1 || true
    if pgrep -xq "MuMuPlayer Pro" && "$MUMU" port >/dev/null 2>&1 && "$MUMU" info 0 >/dev/null 2>&1; then
      log "MuMuPlayer Pro manager ready (${i}s)"
      break
    fi
    sleep 1
  done
  "$MUMU" hide >/dev/null 2>&1 || true
  restore_front "$PREV_FRONT"
fi

# 2) Start instance 0 if needed
if "$MUMU" info 0 2>/dev/null | grep -q '"state" : "running"'; then
  INSTANCE_PRE=1
  log "MuMu instance 0 already running (will leave open after finish)."
else
  log "Starting MuMu instance 0 in background..."
  AUTH_FAILS=0
  AUTH_RESTARTS=0
  # Right after a cold manager start, 'open' can fail (invalidLaunch / invalidPort); retry until the instance is starting/running
  for i in $(seq 1 20); do
    OUT=$("$MUMU" open 0 2>&1 || true)
    echo "$OUT" >> "$LOG_FILE"
    ST=$("$MUMU" info 0 2>/dev/null || true)
    if echo "$ST" | grep -qE '"state" : "(starting|running)"'; then
      log "MuMu instance 0 launch accepted (attempt $i)"
      break
    fi
    log "MuMu instance 0 not launched yet (attempt $i): $(echo "$OUT" | tr -d '\n ' | cut -c1-120)"
    # 2026-12-23 05:18: cold-started manager answered every 'open' with userUnauthroized / invalidUser
    # and never recovered by retrying; a freshly restarted manager launched the instance at once.
    # 2026-12-23 17:45: right after the previous run quit the manager, a fresh manager answered
    # every 'open' with RemoteWebServerError.invalidParams and never recovered by retrying.
    if echo "$OUT" | grep -qiE 'unauth|invalidUser|invalidParams'; then
      AUTH_FAILS=$((AUTH_FAILS+1))
    else
      AUTH_FAILS=0
    fi
    if [ "$AUTH_FAILS" -ge 3 ] && [ "$AUTH_RESTARTS" -lt 2 ]; then
      AUTH_RESTARTS=$((AUTH_RESTARTS+1))
      AUTH_FAILS=0
      log "MuMu keeps refusing to launch (unauthorized/invalidUser/invalidParams); restarting MuMuPlayer Pro manager (restart $AUTH_RESTARTS/2)"
      osascript -e "tell application \"${MUMU_APP}\" to quit" >/dev/null 2>&1 || true
      for j in $(seq 1 20); do pgrep -xq "MuMuPlayer Pro" || break; sleep 1; done
      if pgrep -xq "MuMuPlayer Pro"; then pkill -x "MuMuPlayer Pro" 2>/dev/null || true; sleep 2; fi
      sleep 2
      open -g -j -a "$MUMU_APP" >> "$LOG_FILE" 2>&1 || true
      for j in $(seq 1 60); do
        "$MUMU" hide >/dev/null 2>&1 || true
        if pgrep -xq "MuMuPlayer Pro" && "$MUMU" port >/dev/null 2>&1 && "$MUMU" info 0 >/dev/null 2>&1; then
          log "MuMuPlayer Pro manager ready again (${j}s)"
          break
        fi
        sleep 1
      done
      "$MUMU" hide >/dev/null 2>&1 || true
      restore_front "$PREV_FRONT"
      MANAGER_PRE=0
      sleep 3
      continue
    fi
    sleep 3
  done
  "$MUMU" hide >/dev/null 2>&1 || true
  restore_front "$PREV_FRONT"
fi

# Background keeper: hide MuMu windows + mute Android audio streams for the whole run
(
  SERIAL_FILE="$LOG_DIR/.daily_serial"
  while true; do
    "$MUMU" hide >/dev/null 2>&1 || true
    if [ -s "$SERIAL_FILE" ]; then
      S="$(cat "$SERIAL_FILE")"
      for st in 1 2 3 4 5; do
        "$ADB" -s "$S" shell "cmd media_session volume --stream $st --set 0" >/dev/null 2>&1 || true
      done
    fi
    sleep 5
  done
) &
HIDE_LOOP_PID=$!

# 3) Wait for ADB port
PORT=""
for i in $(seq 1 90); do
  INFO=$("$MUMU" info 0 2>/dev/null || true)
  if echo "$INFO" | grep -q '"state" : "running"'; then
    PORT=$(echo "$INFO" | grep -oE '"adb_port" : [0-9]+' | grep -oE '[0-9]+' || true)
    if [ -n "$PORT" ]; then
      log "MuMu running on ADB port $PORT (${i}s)"
      break
    fi
  fi
  sleep 1
done
if [ -z "$PORT" ]; then
  log "ERROR: MuMu failed to report adb_port"
  log "=== HSR daily FAILED (emulator) ==="
  exit 2
fi

SERIAL="127.0.0.1:$PORT"
echo "$SERIAL" > "$LOG_DIR/.daily_serial"
BOOTED=0
for i in $(seq 1 60); do
  "$ADB" connect "$SERIAL" >/dev/null 2>&1 || true
  if "$ADB" -s "$SERIAL" shell getprop sys.boot_completed 2>/dev/null | grep -q "^1"; then
    log "Android boot completed (${i})"
    BOOTED=1
    break
  fi
  sleep 2
done
if [ "$BOOTED" -ne 1 ]; then
  log "ERROR: Android did not finish booting"
  log "=== HSR daily FAILED (emulator boot) ==="
  exit 2
fi

"$MUMU" hide >/dev/null 2>&1 || true
for st in 1 2 3 4 5; do
  "$ADB" -s "$SERIAL" shell "cmd media_session volume --stream $st --set 0" >/dev/null 2>&1 || true
done
restore_front "$PREV_FRONT"

# 4) Sync dynamic ADB port into config/mumu_test.json
cd "$SRC_DIR"
"$PY" - "$SERIAL" <<'PYEOF' >> "$LOG_FILE" 2>&1
import json, sys
p = "config/mumu_test.json"
cfg = json.load(open(p, encoding="utf-8"))
if cfg["Alas"]["Emulator"]["Serial"] != sys.argv[1]:
    cfg["Alas"]["Emulator"]["Serial"] = sys.argv[1]
    json.dump(cfg, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("Synced Serial ->", sys.argv[1])
PYEOF

# 4b) Farm plan (character build pipeline, added 2026-12-20): configure mumu_test.json for today's
#     phase (materials / outer relic / inner relic) and decide the task order. Never aborts the daily.
FARM_TASKS=""
if [ -f "$SRC_DIR/farm_plan/farm_manager.py" ] && [ "${FARM_PLAN_DISABLE:-0}" != "1" ]; then
  FARM_OUT="$(cd "$SRC_DIR" && "$PY" farm_plan/farm_manager.py pre-run 2>>"$LOG_FILE")" || log "WARN: farm_manager pre-run failed; using default task order"
  FARM_TASKS="$(printf '%s\n' "$FARM_OUT" | grep '^TASKS=' | tail -n 1 | cut -d= -f2)"
  log "Farm plan tasks: ${FARM_TASKS:-<default>}"
fi

# 5) Run restart + data_update(before) + daily tasks + data_update(after), checking real results
"$PY" - "$TODAY" "$JADE_FILE" "$FARM_TASKS" <<'PYEOF' >> "$LOG_FILE" 2>&1
import json, sys, datetime, traceback
today, jade_file = sys.argv[1], sys.argv[2]
farm_tasks = sys.argv[3] if len(sys.argv) > 3 else ""
CFG = "config/mumu_test.json"

from src import StarRailCopilot
from module.logger import logger

EVENTS = []
import logging
class _Sink(logging.Handler):
    def emit(self, record):
        try:
            EVENTS.append(record.getMessage())
        except Exception:
            pass
try:
    logger.addHandler(_Sink(level=logging.INFO))
except Exception as e:
    print("warn: cannot attach log sink:", e)

bot = StarRailCopilot("mumu_test")

# Capture today's Warp/banner screenshot from page_gacha during DataUpdate._get_special_pass (no extra clicks/pulls).
def _install_banner_hook(banner_path):
    try:
        import os as _os
        from module.base.utils import save_image as _save_image
        from tasks.base.page import page_gacha as _page_gacha
        from tasks.item.data_update import DataUpdate as _DataUpdate

        if getattr(_DataUpdate, "_banner_hook_installed", False):
            return
        _orig = _DataUpdate._get_special_pass

        def _wrapped(self):
            res = _orig(self)
            try:
                img = getattr(self.device, "image", None)
                if img is not None and (
                    self.match_template_color(_page_gacha.check_button)
                    or self.ui_page_appear(_page_gacha)
                ):
                    tmp = banner_path + ".tmp.png"
                    _save_image(img, tmp)
                    _os.replace(tmp, banner_path)
                    print(f"BANNER_SAVED {banner_path}", flush=True)
                else:
                    print("BANNER_SKIP not_on_page_gacha", flush=True)
            except Exception as _e:
                print(f"BANNER_SKIP error={_e}", flush=True)
            return res

        _DataUpdate._get_special_pass = _wrapped
        _DataUpdate._banner_hook_installed = True
    except Exception as _e:
        print(f"BANNER_HOOK_ERROR {_e}", flush=True)

_banner_path = __import__("os").path.join(
    __import__("os").path.dirname(jade_file),
    f"banner-{today.replace('-', '')}.png",
)
_install_banner_hook(_banner_path)

def cfg():
    return json.load(open(CFG, encoding="utf-8"))

def jade_stored():
    try:
        v = cfg()["DataUpdate"]["ItemStorage"].get("StallerJade") or {}
        return v.get("value"), v.get("time")
    except Exception:
        return None, None

import subprocess, time
MUMU = "/Applications/MuMuPlayer Pro.app/Contents/MacOS/mumutool"
ADB = "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
SERIAL = cfg_serial = json.load(open(CFG, encoding="utf-8"))["Alas"]["Emulator"]["Serial"]

def sh(args, timeout=30):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except Exception as e:
        return f"ERR {e}"

import os as _emu_os, re as _emu_re
_SERIAL_FILE = _emu_os.path.join(_emu_os.path.dirname(jade_file), ".daily_serial")
_EMU_RECOVER_COUNT = 0
_EMU_RECOVER_MAX = 6
_IN_EMU_RECOVER = False

def _sync_serial_from_info(info, dev=None):
    """Refresh dynamic ADB port if MuMu restarted on a different port."""
    global SERIAL
    m = _emu_re.search(r'"adb_port"\s*:\s*(\d+)', info or "")
    if not m:
        return SERIAL
    new_serial = f"127.0.0.1:{m.group(1)}"
    if new_serial != SERIAL:
        print(f"=== MuMu ADB port changed: {SERIAL} -> {new_serial} ===", flush=True)
        SERIAL = new_serial
        try:
            with open(_SERIAL_FILE, "w", encoding="utf-8") as sf:
                sf.write(SERIAL + "\n")
        except Exception as _e:
            print(f"warn: cannot write {_SERIAL_FILE}: {_e}", flush=True)
        try:
            c = json.load(open(CFG, encoding="utf-8"))
            if c["Alas"]["Emulator"]["Serial"] != SERIAL:
                c["Alas"]["Emulator"]["Serial"] = SERIAL
                json.dump(c, open(CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        except Exception as _e:
            print(f"warn: cannot sync Serial to {CFG}: {_e}", flush=True)
    if dev is not None and getattr(dev, "serial", None) != SERIAL:
        try:
            dev.serial = SERIAL
            if hasattr(dev, "config") and getattr(dev.config, "Emulator_Serial", None) != SERIAL:
                dev.config.Emulator_Serial = SERIAL
            for _k in ("port", "adb", "adb_client"):
                dev.__dict__.pop(_k, None)
        except Exception as _e:
            print(f"warn: cannot update device serial: {_e}", flush=True)
    return SERIAL

def emulator_ok(dev=None):
    info = sh([MUMU, "info", "0"])
    if '"state" : "running"' not in info:
        return False
    _sync_serial_from_info(info, dev=dev)
    sh([ADB, "connect", SERIAL])
    return sh([ADB, "-s", SERIAL, "shell", "getprop", "sys.boot_completed"]).strip().startswith("1")

def ensure_emulator(dev=None):
    """If the MuMu instance died / ADB dropped, relaunch it (hidden), refresh port, and wait for boot."""
    global _EMU_RECOVER_COUNT, _IN_EMU_RECOVER
    if emulator_ok(dev=dev):
        return True
    if _IN_EMU_RECOVER:
        return False
    if _EMU_RECOVER_COUNT >= _EMU_RECOVER_MAX:
        print(f"=== emulator recovery cap reached ({_EMU_RECOVER_MAX}); not relaunching ===", flush=True)
        return False
    _IN_EMU_RECOVER = True
    _EMU_RECOVER_COUNT += 1
    try:
        print(f"=== emulator/ADB unavailable; relaunching/waiting for MuMu instance 0 (recovery {_EMU_RECOVER_COUNT}/{_EMU_RECOVER_MAX}) ===", flush=True)
        sh([MUMU, "hide"])
        for i in range(20):
            info = sh([MUMU, "info", "0"])
            if '"state" : "running"' in info or '"state" : "starting"' in info:
                break
            sh([MUMU, "open", "0"])
            sh([MUMU, "hide"])
            time.sleep(3)
        for i in range(90):
            sh([MUMU, "hide"])
            if emulator_ok(dev=dev):
                for st in range(1, 6):
                    sh([ADB, "-s", SERIAL, "shell", "cmd", "media_session", "volume", "--stream", str(st), "--set", "0"])
                print(f"=== MuMu instance 0 back online ({i}, serial={SERIAL}) ===", flush=True)
                time.sleep(5)
                return True
            time.sleep(2)
        print("=== MuMu instance 0 could not be brought back ===", flush=True)
        return False
    finally:
        _IN_EMU_RECOVER = False

def _install_adb_reconnect_hook():
    """Recover MuMu in-place on ADB disconnect so restart does not abort into Request human takeover."""
    try:
        from module.device.connection import Connection as _Conn
        if getattr(_Conn, "_mumu_reconnect_hook_installed", False):
            return
        _orig_reconnect = _Conn.adb_reconnect

        def _wrapped_reconnect(self, *args, **kwargs):
            try:
                if not emulator_ok(dev=self):
                    print("=== ADB reconnect intercepted: emulator/ADB offline -> recovering in-place ===", flush=True)
                    ensure_emulator(dev=self)
            except Exception as _e:
                print(f"warn: in-place emulator recovery error: {_e}", flush=True)
            return _orig_reconnect(self, *args, **kwargs)

        _Conn.adb_reconnect = _wrapped_reconnect
        _Conn._mumu_reconnect_hook_installed = True
    except Exception as _e:
        print(f"ADB_HOOK_ERROR {_e}", flush=True)

_install_adb_reconnect_hook()

TASK_BIND = {
    "restart": "Restart",
    "data_update": "DataUpdate",
    "assignment": "Assignment",
    "freebies": "Freebies",
    "dungeon": "Dungeon",
    "ornament": "Ornament",
    "weekly": "Weekly",
    "daily_quest": "DailyQuest",
    "battle_pass": "BattlePass",
}

def run_once(name):
    EVENTS.clear()
    task_name = TASK_BIND.get(name, name)
    bot.config.bind(task_name)
    print(f"=== Running task: {name} (bound {task_name}) ===", flush=True)
    try:
        ok = bot.run(name)
    except SystemExit as e:
        print(f"=== task {name} aborted (SystemExit {e.code}) ===", flush=True)
        return False
    except Exception as e:
        traceback.print_exc()
        return False
    ok = bool(ok)
    if ok and any("Game not running" in e for e in EVENTS):
        print(f"=== task {name}: 'Game not running' seen in log -> treat as failed ===", flush=True)
        ok = False
    print(f"=== task {name} returned {ok} ===", flush=True)
    return ok

def restart():
    for i in range(3):
        ensure_emulator()
        if run_once("restart"):
            return True
        print("=== restart failed, retrying ===", flush=True)
    return False

def run_task(name, attempts=3):
    for i in range(attempts):
        if run_once(name):
            return True
        if i < attempts - 1:
            print(f"=== {name} failed (attempt {i+1}); restarting game and retrying ===", flush=True)
            ensure_emulator()
            restart()
    return False

def read_jade(label):
    _, t0 = jade_stored()
    if not run_task("data_update", attempts=2):
        print(f"JADE {label}: data_update failed", flush=True)
        return None
    v, t1 = jade_stored()
    if v is None or t1 == t0:
        print(f"JADE {label}: value not refreshed (value={v}, time={t1})", flush=True)
        return None
    print(f"JADE {label}: {v}", flush=True)
    return v

results = {}
failed = []

# restart first: launch the game and reach the main screen
if not restart():
    print("SUMMARY FAILED: restart (game did not launch / login)", flush=True)
    raise SystemExit(1)
results["restart"] = True

before = read_jade("before")

tasks = ["assignment", "freebies", "dungeon"]
c = cfg()
if c.get("Ornament", {}).get("Scheduler", {}).get("Enable"):
    tasks.append("ornament")
tasks += ["daily_quest", "battle_pass"]
_planned = [t for t in farm_tasks.split(",") if t.strip()]
if _planned and all(t in TASK_BIND for t in _planned):
    tasks = _planned
print(f"=== Task order: {tasks} ===", flush=True)

for idx, name in enumerate(tasks):
    ok = run_task(name)
    results[name] = ok
    if not ok:
        failed.append(name)
        # A task that exhausted its retries can leave the game on an unknown page
        # (2026-12-21: after dungeon failed 3 times, the next daily_quest hit
        # "Game page unknown" and wasted an attempt). Restart the game so the
        # following tasks start from the main screen. Design reference: BetterGI.
        if idx < len(tasks) - 1:
            print(f"=== {name} failed after retries; restarting game before next task ===", flush=True)
            ensure_emulator()
            if not restart():
                print("=== restart before next task failed; continuing anyway ===", flush=True)

after = read_jade("after")
results["data_update"] = after is not None

now = datetime.datetime.now().strftime("%H:%M:%S")
b = "NA" if before is None else before
a = "NA" if after is None else after
d = "NA" if (before is None or after is None) else after - before
with open(jade_file, "a", encoding="utf-8") as f:
    f.write(f"{today},{now},{b},{a},{d}\n")
print(f"JADES {today} before={b} after={a} delta={d}", flush=True)

print("RESULTS:", json.dumps(results), flush=True)
if failed:
    print("SUMMARY FAILED:", ", ".join(failed), flush=True)
    raise SystemExit(1)
print("SUMMARY ALL_OK", flush=True)
PYEOF
RC=$?

if [ "$RC" -eq 0 ] && tail -n 40 "$LOG_FILE" | grep -q '^SUMMARY ALL_OK'; then
  echo "${TODAY} OK $(date '+%H:%M:%S')" >> "$DONE_FILE"
  log "=== HSR daily ALL_OK ==="
  grep -E '^JADES ' "$LOG_FILE" | tail -n 1 | while read -r line; do log "$line"; done
else
  [ "$RC" -eq 0 ] && RC=1
  log "=== HSR daily FAILED (rc=$RC) ==="
fi
# 6) Farm plan post-run: phase transition (materials -> relics) and outer/inner alternation.
if [ -f "$SRC_DIR/farm_plan/farm_manager.py" ] && [ "${FARM_PLAN_DISABLE:-0}" != "1" ]; then
  (cd "$SRC_DIR" && "$PY" farm_plan/farm_manager.py post-run --rc "$RC" 2>>"$LOG_FILE") | while read -r line; do log "$line"; done || true
fi
mv -f "$LOG_DIR/.daily_serial" "$HOME/.Trash/.daily_serial.$(date +%s)" 2>/dev/null || true
exit "$RC"
