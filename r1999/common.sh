#!/bin/bash
# M9A (MFAAvalonia GUI) + MuMuPlayer Pro 日常脚本公共部分
M9A_DIR="$HOME/M9A"
MUMU_APP="MuMuPlayer Pro"
MUMU="/Applications/${MUMU_APP}.app/Contents/MacOS/mumutool"
ADB="/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb"
ADDR="127.0.0.1:26624"
MFAA_BIN="$M9A_DIR/m9a"
export DOTNET_ROOT="$HOME/.dotnet"
INSTANCE="${M9A_INSTANCE_NAME:-日常}"   # M9A 里日常实例的名称，可用 M9A_INSTANCE_NAME 覆盖
# M9A 实例 JSON：优先用环境变量 M9A_INSTANCE_ID / M9A_INSTANCE_JSON 指定；
# 否则若 config/instances/ 下只有一个实例 JSON 就自动选用，多个时请设置 M9A_INSTANCE_ID=<your-instance-id>。
if [ -n "${M9A_INSTANCE_JSON:-}" ]; then
  INSTANCE_JSON="$M9A_INSTANCE_JSON"
elif [ -n "${M9A_INSTANCE_ID:-}" ]; then
  INSTANCE_JSON="$M9A_DIR/config/instances/${M9A_INSTANCE_ID}.json"
else
  INSTANCE_JSON=""
  _n=0
  for _f in "$M9A_DIR"/config/instances/*.json; do
    [ -f "$_f" ] || continue
    _n=$((_n+1)); INSTANCE_JSON="$_f"
  done
  [ "$_n" -eq 1 ] || INSTANCE_JSON="$M9A_DIR/config/instances/<your-instance-id>.json"
fi
export M9A_INSTANCE_JSON="$INSTANCE_JSON"
GAME_PKGS="com.bluepoch.m.en.reverse1999"   # 国际服(EN)包名；M9A 实例 Resource="国际服（EN）"
LOGDIR="$M9A_DIR/logs"; mkdir -p "$LOGDIR"
LOG="$LOGDIR/daily-$(date +%Y%m%d).log"
PIDFILE="$M9A_DIR/run_daily.pid"
SERIAL_FILE="$LOGDIR/.m9a_mumu_serial"
log(){ echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }
export NOACTIVATE_DEBUG=1
NOACT="$M9A_DIR/noactivate/noactivate.dylib"

# ---- 共享 MuMu 互斥锁（与 ~/StarRailCopilot/run_daily.sh 共用 /tmp/mumu_daily.lock）----
MUMU_LOCK_DIR="/tmp/mumu_daily.lock"
MUMU_LOCK_OWNED=0

acquire_mumu_lock(){
  local owner="${1:-r1999-m9a}" max_wait="${2:-7200}" waited=0
  while true; do
    if mkdir "$MUMU_LOCK_DIR" 2>/dev/null; then
      printf '%s\n%s\n' "$$" "$owner" > "$MUMU_LOCK_DIR/owner"
      MUMU_LOCK_OWNED=1
      log "acquired shared MuMu lock ($MUMU_LOCK_DIR, owner=$owner, pid=$$)"
      return 0
    fi
    local lock_pid="" lock_owner=""
    if [ -f "$MUMU_LOCK_DIR/owner" ]; then
      lock_pid="$(sed -n '1p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
      lock_owner="$(sed -n '2p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
    fi
    if [ -n "$lock_pid" ] && ! kill -0 "$lock_pid" 2>/dev/null; then
      log "stale MuMu lock detected (pid=$lock_pid, owner=$lock_owner); moving to Trash"
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.stale.$(date +%s).$$" 2>/dev/null || true
      continue
    fi
    if [ -z "$lock_pid" ] && [ "$waited" -ge 5 ]; then
      log "empty/stale MuMu lock detected; moving to Trash"
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.empty.$(date +%s).$$" 2>/dev/null || true
      continue
    fi
    if [ "$waited" -ge "$max_wait" ]; then
      log "ERROR: timed out waiting for shared MuMu lock (${max_wait}s, held by owner=${lock_owner:-?} pid=${lock_pid:-?})"
      return 1
    fi
    if [ $((waited % 60)) -eq 0 ]; then
      log "waiting for shared MuMu lock (held by owner=${lock_owner:-?} pid=${lock_pid:-?}, waited=${waited}s)..."
    fi
    sleep 5
    waited=$((waited + 5))
  done
}

release_mumu_lock(){
  if [ "${MUMU_LOCK_OWNED:-0}" -eq 1 ] && [ -d "$MUMU_LOCK_DIR" ]; then
    local lock_pid
    lock_pid="$(sed -n '1p' "$MUMU_LOCK_DIR/owner" 2>/dev/null || true)"
    if [ "$lock_pid" = "$$" ] || [ -z "$lock_pid" ]; then
      mv -f "$MUMU_LOCK_DIR" "$HOME/.Trash/mumu_daily.lock.$(date +%s).$$" 2>/dev/null || true
      log "released shared MuMu lock ($MUMU_LOCK_DIR)"
    fi
    MUMU_LOCK_OWNED=0
  fi
}

front_app(){
  osascript -e 'tell application "System Events" to get name of first process whose frontmost is true' 2>/dev/null || true
}
restore_front(){
  local prev="$1" cur
  [ -z "$prev" ] && return 0
  cur="$(front_app)"
  if [ "$cur" != "$prev" ] && echo "$cur" | grep -qi mumu; then
    osascript -e "tell application \"$prev\" to activate" >/dev/null 2>&1 || true
    log "restored frontmost app: $prev (was $cur)"
  fi
}
front_path(){ lsappinfo info -only bundlepath "$(lsappinfo front)" 2>/dev/null | sed -n 's/.*bundle path="\(.*\)".*/\1/p'; }

MANAGER_PRE=0
INSTANCE_PRE=0
HIDE_LOOP_PID=""
SCREEN_W=""
SCREEN_H=""

sync_mumu_serial(){
  local serial="$1"
  python3 - "$INSTANCE_JSON" "$serial" "$ADB" <<'PY'
import json, sys
p, serial, adb_path = sys.argv[1], sys.argv[2], sys.argv[3]
with open(p, encoding="utf-8") as f:
    d = json.load(f)
dev = d.setdefault("AdbDevice", {})
changed = False
if dev.get("AdbSerial") != serial:
    dev["AdbSerial"] = serial
    dev["Name"] = f"{serial}-MuMuPlayerPro"
    changed = True
if dev.get("AdbPath") != adb_path:
    dev["AdbPath"] = adb_path
    changed = True
if changed:
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
PY
}

# 后台无感启动 MuMuPlayer Pro（与 ~/StarRailCopilot/run_daily.sh 保持一致：open -g -j + mumutool hide 循环 + Android 音量静音）
start_mumu(){
  local prev_front i out st info port booted=0
  prev_front="$(front_app)"

  if pgrep -xq "MuMuPlayer Pro"; then
    MANAGER_PRE=1
  else
    log "MuMuPlayer Pro manager not running; launching hidden in background..."
    open -g -j -a "$MUMU_APP" >> "$LOG" 2>&1 || true
    for i in $(seq 1 60); do
      "$MUMU" hide >/dev/null 2>&1 || true
      if pgrep -xq "MuMuPlayer Pro" && "$MUMU" port >/dev/null 2>&1 && "$MUMU" info 0 >/dev/null 2>&1; then
        log "MuMuPlayer Pro manager ready (${i}s)"
        break
      fi
      sleep 1
    done
    "$MUMU" hide >/dev/null 2>&1 || true
    restore_front "$prev_front"
  fi

  if "$MUMU" info 0 2>/dev/null | grep -q '"state" : "running"'; then
    INSTANCE_PRE=1
    log "MuMu instance 0 already running (will leave open after finish)"
  else
    log "starting MuMu instance 0 in background..."
    auth_fails=0
    auth_restarts=0
    for i in $(seq 1 20); do
      out="$("$MUMU" open 0 2>&1 || true)"
      st="$("$MUMU" info 0 2>/dev/null || true)"
      if echo "$st" | grep -qE '"state" : "(starting|running)"'; then
        log "MuMu instance 0 launch accepted (attempt $i)"
        break
      fi
      log "MuMu instance 0 not launched yet (attempt $i): $(echo "$out" | tr -d '\n ' | cut -c1-120)"
      sleep 3
      # 2026-12-23 05:18: cold-started manager answered every 'open' with userUnauthroized / invalidUser
      # and never recovered by retrying; a freshly restarted manager launched the instance at once.
      # 2026-12-23 17:45: right after the previous run quit the manager, a fresh manager answered
      # every 'open' with RemoteWebServerError.invalidParams and never recovered by retrying.
      if echo "$out" | grep -qiE 'unauth|invalidUser|invalidParams'; then
        auth_fails=$((auth_fails+1))
      else
        auth_fails=0
      fi
      if [ "$auth_fails" -ge 3 ] && [ "$auth_restarts" -lt 2 ]; then
        auth_restarts=$((auth_restarts+1))
        auth_fails=0
        log "MuMu keeps refusing to launch (unauthorized/invalidUser/invalidParams); restarting MuMuPlayer Pro manager (restart $auth_restarts/2)"
        osascript -e "tell application \"${MUMU_APP}\" to quit" >/dev/null 2>&1 || true
        for j in $(seq 1 20); do pgrep -xq "MuMuPlayer Pro" || break; sleep 1; done
        if pgrep -xq "MuMuPlayer Pro"; then pkill -x "MuMuPlayer Pro" 2>/dev/null || true; sleep 2; fi
        sleep 2
        open -g -j -a "$MUMU_APP" >> "$LOG" 2>&1 || true
        for j in $(seq 1 60); do
          "$MUMU" hide >/dev/null 2>&1 || true
          if pgrep -xq "MuMuPlayer Pro" && "$MUMU" port >/dev/null 2>&1 && "$MUMU" info 0 >/dev/null 2>&1; then
            log "MuMuPlayer Pro manager ready again (${j}s)"
            break
          fi
          sleep 1
        done
        "$MUMU" hide >/dev/null 2>&1 || true
        restore_front "$prev_front"
        MANAGER_PRE=0
        sleep 3
        continue
      fi
    done
    "$MUMU" hide >/dev/null 2>&1 || true
    restore_front "$prev_front"
  fi

  (
    while true; do
      "$MUMU" hide >/dev/null 2>&1 || true
      if [ -s "$SERIAL_FILE" ]; then
        s="$(cat "$SERIAL_FILE" 2>/dev/null || true)"
        if [ -n "$s" ]; then
          for st_n in 1 2 3 4 5; do
            "$ADB" -s "$s" shell "cmd media_session volume --stream $st_n --set 0" >/dev/null 2>&1 || true
          done
        fi
      fi
      sleep 5
    done
  ) &
  HIDE_LOOP_PID=$!

  port=""
  for i in $(seq 1 90); do
    info="$("$MUMU" info 0 2>/dev/null || true)"
    if echo "$info" | grep -q '"state" : "running"'; then
      port="$(echo "$info" | grep -oE '"adb_port" : [0-9]+' | grep -oE '[0-9]+' || true)"
      if [ -n "$port" ]; then
        log "MuMu running on ADB port $port (${i}s)"
        break
      fi
    fi
    sleep 1
  done
  if [ -z "$port" ]; then
    log "ERROR: MuMu failed to report adb_port"
    return 1
  fi

  ADDR="127.0.0.1:$port"
  echo "$ADDR" > "$SERIAL_FILE"

  for i in $(seq 1 60); do
    "$ADB" connect "$ADDR" >/dev/null 2>&1 || true
    if "$ADB" -s "$ADDR" shell getprop sys.boot_completed 2>/dev/null | grep -q "^1"; then
      booted=1
      log "Android boot completed (${i})"
      break
    fi
    sleep 2
  done
  if [ "$booted" -ne 1 ]; then
    log "ERROR: Android did not finish booting"
    return 1
  fi

  "$MUMU" hide >/dev/null 2>&1 || true
  silence_android
  restore_front "$prev_front"
  sync_mumu_serial "$ADDR"
  detect_screen_size
  log "ADB ready: $("$ADB" devices | grep "$ADDR" | tr '\t' ' ') size: ${SCREEN_W}x${SCREEN_H}"
  return 0
}

CLEANED_UP=0
cleanup_all(){
  [ "$CLEANED_UP" = 1 ] && return 0
  CLEANED_UP=1
  log "cleanup: closing M9A"
  pkill -TERM -f "$MFAA_BIN" 2>/dev/null || true
  for i in $(seq 1 15); do pgrep -f "$MFAA_BIN" >/dev/null || break; sleep 1; done
  pgrep -f "$MFAA_BIN" >/dev/null && { log "M9A did not exit, SIGKILL"; pkill -KILL -f "$MFAA_BIN" 2>/dev/null || true; }
  for p in $GAME_PKGS; do "$ADB" -s "$ADDR" shell am force-stop "$p" >/dev/null 2>&1 || true; done
  [ -n "$HIDE_LOOP_PID" ] && kill "$HIDE_LOOP_PID" >/dev/null 2>&1 || true
  # M9A GUI can exit while its agent process stays behind.
  pkill -TERM -f "$M9A_DIR/agent/main.py" 2>/dev/null || true
  # After this game's daily finishes, close MuMu even if it was already running.
  log "cleanup: closing MuMu instance 0 after this daily"
  "$MUMU" close 0 >> "$LOG" 2>&1 || true
  sleep 3
  if ! "$MUMU" info 0 2>/dev/null | grep -q '"state" : "running"'; then
    log "cleanup: quitting MuMuPlayer Pro manager after this daily"
    osascript -e "tell application \"${MUMU_APP}\" to quit" >/dev/null 2>&1 || true
    sleep 2
    if pgrep -xq "MuMuPlayer Pro"; then
      log "cleanup: MuMuPlayer Pro manager still running; sending TERM"
      pkill -TERM -x "MuMuPlayer Pro" 2>/dev/null || true
    fi
  fi
  "$ADB" disconnect "$ADDR" >/dev/null 2>&1 || true
  [ -f "$SERIAL_FILE" ] && mv -f "$SERIAL_FILE" "$HOME/.Trash/.m9a_mumu_serial.$(date +%s)" 2>/dev/null || true
  [ -f "$PIDFILE" ] && mv -f "$PIDFILE" "$HOME/.Trash/m9a_run_daily.pid.$(date +%s)" 2>/dev/null || true
  release_mumu_lock
  log "cleanup done"
}

detect_screen_size(){
  local sz
  # MuMu 的 wm size 报的是物理竖屏 720x1280，实际横屏显示为 1280x720；优先取当前显示尺寸 cur=
  sz="$("$ADB" -s "$ADDR" shell dumpsys window displays 2>/dev/null | tr -d '\r' | grep -oE 'cur=[0-9]+x[0-9]+' | head -1 | cut -d= -f2 || true)"
  [ -z "$sz" ] && sz="$("$ADB" -s "$ADDR" shell wm size 2>/dev/null | tr -d '\r' | grep -oE '[0-9]+x[0-9]+' | tail -1 || true)"
  if [ -n "$sz" ]; then
    SCREEN_W="${sz%x*}"
    SCREEN_H="${sz#*x}"
  else
    SCREEN_W=1280
    SCREEN_H=720
  fi
}

focused_activity(){ "$ADB" -s "$ADDR" shell "dumpsys window | grep mCurrentFocus" 2>/dev/null | tr -d "\r" | grep -m1 "mCurrentFocus=" | sed -E "s/.*u0 //; s/\}.*//"; }

ensure_game(){
  local pkg="$1" try f
  for try in 1 2 3 4 5 6; do
    "$ADB" -s "$ADDR" shell monkey -p "$pkg" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
    sleep 8
    f="$(focused_activity)"
    if echo "$f" | grep -q "$pkg"; then log "game in foreground ($f), attempt $try"; return 0; fi
    log "game not focused (focus: $f), attempt $try: HOME+BACK then relaunch"
    "$ADB" -s "$ADDR" shell input keyevent KEYCODE_HOME >/dev/null 2>&1; sleep 1
    "$ADB" -s "$ADDR" shell input keyevent KEYCODE_BACK >/dev/null 2>&1; sleep 1
  done
  return 1
}

parse_raindrops_ocr(){
  local ocr_file="$1"
  python3 - "$ocr_file" <<'PYRD'
import re, sys
lines = []
try:
    with open(sys.argv[1], encoding="utf-8", errors="ignore") as f:
        for raw in f:
            parts = raw.strip().split(None, 4)
            if len(parts) < 5:
                continue
            try:
                x, y, w, h = map(float, parts[:4])
            except ValueError:
                continue
            lines.append((x, y, w, h, parts[4]))
except OSError:
    print("NA")
    sys.exit(0)

# 1) Separate token strictly in the Clear Drops (雨滴) slot: y < 0.08, 0.72 < x < 0.85
for x, y, w, h, text in lines:
    if y < 0.08 and 0.72 < x < 0.85:
        t = text.replace(",", "").strip()
        if re.fullmatch(r"\d+", t):
            print(t)
            sys.exit(0)

# 2) Merged top-bar line (e.g. "Q 7414 +• 230" or "7414 + 230 + 0") spanning x~0.60..0.85
for x, y, w, h, text in lines:
    if y < 0.08 and x <= 0.76 and (x + w) >= 0.74:
        # Split around "+" separators; Clear Drops is the slot after the first "+".
        if "+" in text:
            segs = text.replace(",", "").split("+")
            if len(segs) >= 2:
                nums = re.findall(r"\d+", segs[1])
                # 2026-12-23: the raindrop icon was read as a stray "1" glued in front of the
                # real count ("O7414 +1）230" -> 230). A lone leading single digit followed
                # by a longer number is that icon, not the raindrop count.
                if len(nums) >= 2 and len(nums[0]) == 1 and len(nums[1]) >= 2:
                    print(nums[1])
                    sys.exit(0)
                if nums:
                    print(nums[0])
                    sys.exit(0)
        else:
            nums = re.findall(r"\d+", text.replace(",", ""))
            if len(nums) >= 2 and x < 0.70:
                print(nums[1])
                sys.exit(0)

print("NA")
PYRD
}

capture_raindrops(){
  local phase="${1:-after}"
  local png="$LOGDIR/raindrops-$(date +%Y%m%d)-${phase}.png" tmp="$LOGDIR/.rd_ocr.txt" f
  f="$(focused_activity)"
  if ! echo "$f" | grep -q "$GAME_PKGS"; then
    "$ADB" -s "$ADDR" shell monkey -p "$GAME_PKGS" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 8
  fi
  "$ADB" -s "$ADDR" exec-out screencap -p > "$png" 2>/dev/null
  [ -s "$png" ] || { log "raindrops($phase): screencap failed"; return 1; }
  "$M9A_DIR/ocr" "$png" > "$tmp" 2>/dev/null
  local cands; cands="$(awk '$2<0.08 && $1>0.55 {print $1, $NF}' "$tmp" | tr -d ',' | awk '$2 ~ /^[0-9]+$/ {printf "%s@%s ", $2, $1}')"
  local cnt; cnt="$(parse_raindrops_ocr "$tmp")"
  [ -z "$cnt" ] && cnt=NA
  log "raindrops($phase): top-bar numbers left->right [$cands] => 雨滴=$cnt (screenshot $png)"
  [ -f "$LOGDIR/raindrops.csv" ] || echo "date,time,phase,raindrops" > "$LOGDIR/raindrops.csv"
  echo "$(date +%F),$(date +%T),$phase,$cnt" >> "$LOGDIR/raindrops.csv"
  [ "$cnt" != "NA" ] && return 0 || return 1
}

choose_stage(){
  local ord stage_name stage_case idx
  ord="$(python3 -c 'import datetime;print(datetime.date.today().toordinal())')"
  if [ $((ord % 2)) = 1 ]; then stage_name="微尘"; stage_case="尘埃运动 06"; idx=0
  else stage_name="利齿质"; stage_case="铸币美学 06"; idx=1; fi
  python3 - "$INSTANCE_JSON" "$stage_case" "$idx" <<'PY'
import json, sys
p, case, idx = sys.argv[1], sys.argv[2], int(sys.argv[3])
d = json.load(open(p, encoding="utf-8"))
for t in d["TaskItems"]:
    if t.get("entry") == "Combat":
        for o in t.get("option") or []:
            if o.get("name") == "自定义作战关卡":
                for so in o.get("sub_options") or []:
                    if so.get("name") == "关卡类型":
                        for sso in so.get("sub_options") or []:
                            if sso.get("name") == "作战关卡(资源)":
                                sso["selected_case"] = case; sso["index"] = idx
json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
  log "stage rotation: ordinal=$ord -> today=$stage_name ($stage_case)"
  echo "$(date +%F),$stage_name,$stage_case" >> "$LOGDIR/stage_rotation.csv"
}

ocr_screen(){
  "$ADB" -s "$ADDR" exec-out screencap -p > "$LOGDIR/.screen.png" 2>/dev/null
  "$M9A_DIR/ocr" "$LOGDIR/.screen.png" > "$1" 2>/dev/null
}

tap_norm(){
  [ -z "$SCREEN_W" ] && detect_screen_size
  local x y
  x="$(python3 -c "print(int($1 * ${SCREEN_W:-1280}))")"
  y="$(python3 -c "print(int($2 * ${SCREEN_H:-720}))")"
  "$ADB" -s "$ADDR" shell input tap "$x" "$y" >/dev/null 2>&1
}

is_lobby_menu(){
  local txt="$1"
  [ -s "$txt" ] || return 1
  grep -qE "图鉴|成就|旅券" "$txt" && grep -qE "好友|签到|设置|DETAIL" "$txt" && ! (grep -q "邮件" "$txt" && grep -q "仓库" "$txt")
}

capture_banner(){
  local out="$LOGDIR/banner-$(date +%Y%m%d).png"
  local tmp_png="$LOGDIR/.banner_cand.png"
  local tmp_ocr="$LOGDIR/.banner_ocr.txt"
  local main_ocr="$LOGDIR/.banner_main_ocr.txt"
  local btn cx cy attempt
  ensure_main || { log "banner: main screen not reached; skipping"; return 1; }
  ocr_screen "$main_ocr"
  btn="$(grep -E "征集" "$main_ocr" | awk '$1>0.60 && $2>0.60 {print; exit}')"
  [ -z "$btn" ] && btn="$(grep -iE "SUMMON" "$main_ocr" | awk '$1>0.60 && $2>0.60 {print; exit}')"
  if [ -z "$btn" ]; then
    log "banner: Summon/征集 button not found on main screen; skipping"
    return 1
  fi
  cx="$(echo "$btn" | awk '{printf "%.4f", $1+$3/2}')"
  cy="$(echo "$btn" | awk '{printf "%.4f", $2+$4/2}')"
  log "banner: tapping Summon/征集 at $cx,$cy"
  tap_norm "$cx" "$cy"
  sleep 4
  for attempt in 1 2 3; do
    "$ADB" -s "$ADDR" exec-out screencap -p > "$tmp_png" 2>/dev/null
    if [ -s "$tmp_png" ]; then
      "$M9A_DIR/ocr" "$tmp_png" > "$tmp_ocr" 2>/dev/null
      if ! (grep -q "邮件" "$tmp_ocr" && grep -q "仓库" "$tmp_ocr") && \
         grep -qiE "征集|SUMMON|独论|湖的|水滴|单次|十次|详情|记录|DETAIL|RECORD|HISTORY|PROBABILITY|概率|RATE|UNTIL|GUARANTEED|BANNER|卡池|轮换|限定" "$tmp_ocr"; then
        cp -f "$tmp_png" "${out}.tmp" && mv -f "${out}.tmp" "$out"
        log "banner: saved $out (attempt $attempt)"
        tap_norm 0.037 0.065; sleep 2
        ensure_main || log "banner: WARN could not confirm main screen after returning"
        return 0
      fi
    fi
    sleep 3
  done
  log "banner: did not confirm summon/banner screen; NOT saving fake screenshot"
  tap_norm 0.037 0.065; sleep 2
  ensure_main || true
  return 1
}

prepare_game(){
  local t0=$(date +%s) i txt="$LOGDIR/.ocr.txt" line cx cy f
  local LOBBY_TAPS=0
  for i in $(seq 1 45); do
    f="$(focused_activity)"
    if ! echo "$f" | grep -q "$GAME_PKGS"; then
      log "prepare: focus is [$f], relaunching game"
      "$ADB" -s "$ADDR" shell input keyevent KEYCODE_HOME >/dev/null 2>&1; sleep 1
      "$ADB" -s "$ADDR" shell monkey -p "$GAME_PKGS" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
      sleep 8; continue
    fi
    ocr_screen "$txt"
    # Monthly-card (Roaring Month) status: only reads the OCR text already taken; no extra taps/navigation.
    python3 "$M9A_DIR/monthly_card_status.py" r1999-ocr --dir "$LOGDIR" --ocr-file "$txt" --screenshot "$LOGDIR/.screen.png" >/dev/null 2>&1 || true
    if grep -qE "密码登录|验证码登录|登录环境存在风险|104090" "$txt"; then
      cp "$LOGDIR/.screen.png" "$LOGDIR/blocked-login-$(date +%Y%m%d-%H%M%S).png"
      log "prepare: LOGIN/RISK screen detected -> stop"; return 5
    fi
    if grep -q "邮件" "$txt" && grep -q "仓库" "$txt"; then
      log "prepare: main screen reached ($(( $(date +%s)-t0 ))s)"; return 0
    fi
    if is_lobby_menu "$txt"; then
      LOBBY_TAPS=$((LOBBY_TAPS+1))
      if [ "$LOBBY_TAPS" -le 3 ]; then
        log "prepare: lobby menu detected -> tap back arrow (0.037,0.065, attempt $LOBBY_TAPS)"
        tap_norm 0.037 0.065; sleep 3; continue
      else
        log "prepare: lobby menu still present -> KEYCODE_BACK (attempt $LOBBY_TAPS)"
        "$ADB" -s "$ADDR" shell input keyevent KEYCODE_BACK >/dev/null 2>&1; sleep 3; continue
      fi
    fi
    # Profile page (个性签名/MOTTO/Collection): prepare used to idle here until timeout
    # (2026-12-23 verify). Back out with the top-left arrow; ensure_main already does this.
    if grep -qE "个性签名|MOTTO" "$txt" && grep -qiE "Collection|成就" "$txt"; then
      log "prepare: profile page detected -> tap back arrow (0.037,0.065)"
      tap_norm 0.037 0.065; sleep 3; continue
    fi
    if grep -q "活动公告" "$txt"; then
      log "prepare: announcement popup -> tap close"
      tap_norm 0.91 0.15; sleep 2; continue
    fi
    if [ "$(wc -l < "$txt")" -le 8 ] && grep -qE "^[0-9. ]+ [0-9. ]+ [0-9. ]+ [0-9. ]+ V[34]\." "$txt" && ! grep -qE "资源|下载|加载|Loading" "$txt"; then
      TITLE_TAPS=$((${TITLE_TAPS:-0}+1))
      if [ $TITLE_TAPS -le 6 ]; then log "prepare: title screen -> tap START"; tap_norm 0.5 0.75; sleep 6; continue; fi
    fi
    line="$(grep -E ' (确定|确认|同意|接受|关闭|点击继续)$' "$txt" | grep -vE '充值|购买|支付' | head -1)"
    if [ -n "$line" ]; then
      cx="$(echo "$line" | awk '{printf "%.4f", $1+$3/2}')"; cy="$(echo "$line" | awk '{printf "%.4f", $2+$4/2}')"
      log "prepare: tapping prompt [$(echo "$line" | awk '{print $NF}')] at $cx,$cy"
      tap_norm "$cx" "$cy"; sleep 3; continue
    fi
    sleep 4
  done
  log "prepare: main screen not reached"; return 6
}

silence_android(){
  local n
  for n in 0 1 2 3 4 5; do "$ADB" -s "$ADDR" shell cmd media_session volume --stream $n --set 0 >/dev/null 2>&1 || true; done
  "$ADB" -s "$ADDR" shell cmd media_session volume --stream 3 --set 0 >/dev/null 2>&1 || true
  log "android volumes set to 0 (music stream now: $("$ADB" -s "$ADDR" shell cmd media_session volume --stream 3 --get 2>&1 | tr -d '\r' | tail -1))"
}

ensure_main(){
  local i txt="$LOGDIR/.ocr_main.txt" line
  for i in $(seq 1 8); do
    ocr_screen "$txt"
    if grep -q "邮件" "$txt" && grep -q "仓库" "$txt"; then log "ensure_main: on main screen"; return 0; fi
    if is_lobby_menu "$txt"; then
      log "ensure_main: lobby menu detected -> tap back arrow (0.037,0.065)"
      tap_norm 0.037 0.065; sleep 3; continue
    fi
    line="$(grep -E ' (取消)$' "$txt" | head -1)"
    if [ -n "$line" ]; then tap_norm "$(echo "$line" | awk '{printf "%.4f",$1+$3/2}')" "$(echo "$line" | awk '{printf "%.4f",$2+$4/2}')"; sleep 2; continue; fi
    tap_norm 0.96 0.07; sleep 2
    "$ADB" -s "$ADDR" shell input keyevent KEYCODE_BACK >/dev/null 2>&1; sleep 3
  done
  log "ensure_main: could not confirm main screen"; return 1
}
