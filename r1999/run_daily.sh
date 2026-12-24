#!/bin/bash
# 用法: ~/M9A/run_daily.sh [超时秒数，默认 10800(3h，含游戏更新下载)]
# 获取共享 MuMu 互斥锁 -> 后台无感启动 MuMuPlayer Pro(隐藏+静音) -> 等 ADB 并同步端口 ->
# (如启用 farm_plan 则配置智能均衡刷材料·库存保持，否则按日轮换微尘/利齿子) ->
# 用 M9A 图形界面(MFAAvalonia，注入 noactivate.dylib 永不弹窗)的 --autostart 自动跑日常实例(国际服 EN) ->
# 记录雨滴增量 -> 恢复配置并更新 farm_plan 进度 -> 优雅关闭 M9A 和 MuMu 并释放互斥锁。
source "$(dirname "$0")/common.sh"
TIMEOUT="${1:-10800}"
if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then log "already running (pid $(cat "$PIDFILE"))"; exit 1; fi
echo $$ > "$PIDFILE"
RUN_T0="$(date +%s)"   # 本次运行起点：收取荒原 计时只看本次运行的 mfaa 日志
FARM_MODE="DAILY_DEFAULT"
DONE=0
finish_daily(){
  if [ -n "${GUIDE_WATCH_PID:-}" ]; then kill "$GUIDE_WATCH_PID" >/dev/null 2>&1 || true; fi
  python3 "$M9A_DIR/instance_tasks.py" restore >/dev/null 2>&1 || true
  if [ "${FARM_MODE:-DAILY_DEFAULT}" = "FARM_PLAN" ] && [ -x "$M9A_DIR/farm_plan/farm_manager.py" ]; then
    python3 "$M9A_DIR/farm_plan/farm_manager.py" post-run --rc "${DONE:-0}" >> "$LOG" 2>&1 || true
    FARM_MODE="POST_DONE"
  fi
  cleanup_all
  # Monthly-card status for the morning digest (recording only; never fails the daily)
  python3 "$M9A_DIR/monthly_card_status.py" r1999-scan --dir "$LOGDIR" >/dev/null 2>&1 || true
}
trap 'finish_daily' EXIT
trap 'log "interrupted"; exit 130' INT TERM
ORIG_FRONT="$(front_path)"
log "=== run_daily start (MuMuPlayer Pro, timeout ${TIMEOUT}s, front app: $ORIG_FRONT) ==="

acquire_mumu_lock "r1999-m9a" 7200 || exit 2
start_mumu || exit 2
sleep 5

PKG=""
for p in $GAME_PKGS; do "$ADB" -s "$ADDR" shell pm list packages 2>/dev/null | tr -d '\r' | grep -q "package:$p$" && PKG=$p; done
if [ -z "$PKG" ]; then log "ERROR: game package ($GAME_PKGS) not installed in MuMuPlayer Pro - install the global (EN) app first"; exit 3; fi
log "game installed: $PKG"

ensure_game "$PKG" || { log "ERROR: could not bring game to foreground"; exit 4; }
if [ "${FARM_PLAN_DISABLE:-0}" != "1" ] && [ -x "$M9A_DIR/farm_plan/farm_manager.py" ]; then
  FARM_OUT="$(python3 "$M9A_DIR/farm_plan/farm_manager.py" pre-run 2>> "$LOG" || true)"
  log "farm_plan pre-run: ${FARM_OUT:-failed}"
  echo "$FARM_OUT" | grep -q "MODE=FARM_PLAN" && FARM_MODE="FARM_PLAN"
fi
if [ "$FARM_MODE" != "FARM_PLAN" ]; then
  choose_stage
fi
prepare_game; PR=$?
if [ $PR = 5 ]; then log "STOP: login or risk-check screen, needs manual login"; exit 5; fi
if [ "$PR" != 0 ]; then
  log "prepare: returned $PR; running ensure_main before before-raindrop capture"
  ensure_main || true
fi

RD_BEFORE_RC=0
RD_BEFORE_FALLBACK_DONE=0
capture_raindrops before || RD_BEFORE_RC=1
MLOG="$LOGDIR/mfaa-$(date +%Y%m%d-%H%M).log"
log "starting M9A GUI (MFAA) autostart, instance=$INSTANCE, log=$MLOG"
cd "$M9A_DIR"; DYLD_INSERT_LIBRARIES="$NOACT" "$MFAA_BIN" --autostart -i "$INSTANCE" > "$MLOG" 2>&1 &
MPID=$!
# 荒原新手引导看门狗：识别「点击可进入原料站。」等引导并点击高亮目标（2026-12-22 卡住问题）
GUIDE_WATCH_PID=""
if [ "${GUIDE_WATCH_DISABLE:-0}" != "1" ] && [ -x "$M9A_DIR/guide_watch.sh" ]; then
  mv -f "$LOGDIR/.guide_watch.status" "$HOME/.Trash/.guide_watch.status.$(date +%s)" 2>/dev/null || true
  "$M9A_DIR/guide_watch.sh" $$ >/dev/null 2>&1 < /dev/null &
  GUIDE_WATCH_PID=$!
  log "guide_watch started (pid $GUIDE_WATCH_PID)"
fi
SECS=0; DONE=0; RESUME=0; MAX_RESUME=2
while :; do
  while kill -0 $MPID 2>/dev/null; do
    sleep 5; SECS=$((SECS+5))
    if grep -q "任务已全部完成" "$MLOG" 2>/dev/null; then DONE=1; log "M9A reports: all tasks completed (${SECS}s)"; break; fi
    if [ "${RD_BEFORE_RC:-0}" != 0 ] && [ "${RD_BEFORE_FALLBACK_DONE:-0}" = 0 ]; then
      if grep -qE "开始任务：" "$MLOG" 2>/dev/null && grep -E "开始任务：" "$MLOG" 2>/dev/null | grep -vq "启动游戏"; then
        RD_BEFORE_FALLBACK_DONE=1
        _fb_png="$LOGDIR/raindrops-$(date +%Y%m%d)-before-fallback.png"
        _fb_ocr="$LOGDIR/.rd_fb_ocr.txt"
        "$ADB" -s "$ADDR" exec-out screencap -p > "$_fb_png" 2>/dev/null || true
        if [ -s "$_fb_png" ]; then
          "$M9A_DIR/ocr" "$_fb_png" > "$_fb_ocr" 2>/dev/null || true
          _fb_cnt="$(parse_raindrops_ocr "$_fb_ocr")"; [ "$_fb_cnt" = "NA" ] && _fb_cnt=""
          if [ -n "$_fb_cnt" ]; then
            log "raindrops(before_fallback): read after StartUp completed => 雨滴=$_fb_cnt (screenshot $_fb_png)"
            [ -f "$LOGDIR/raindrops.csv" ] || echo "date,time,phase,raindrops" > "$LOGDIR/raindrops.csv"
            echo "$(date +%F),$(date +%T),before,$_fb_cnt" >> "$LOGDIR/raindrops.csv"
            RD_BEFORE_RC=0
          else
            log "raindrops(before_fallback): no top-bar count yet after StartUp"
          fi
        fi
      fi
    fi
    if grep -q "任务运行失败" "$MLOG" 2>/dev/null; then log "M9A: task run failed (see $MLOG)"; sleep 3; break; fi
    [ $((SECS % 300)) = 0 ] && log "M9A still running (${SECS}s): $(grep -E '开始任务|任务完成|任务失败' "$MLOG" | tail -1 | cut -c1-120)"
    if [ $SECS -ge $TIMEOUT ]; then log "TIMEOUT after ${TIMEOUT}s"; break; fi
  done
  grep -E '开始任务|任务完成|任务失败|任务已全部完成|用时' "$MLOG" | cut -c1-200 >> "$LOG"
  [ $DONE = 1 ] && break
  [ $SECS -ge $TIMEOUT ] && break
  # ---- 失败兜底：回主界面，只重跑剩余任务（失败的那个任务跳过）----
  REM="$(python3 "$M9A_DIR/remaining_tasks.py" "$MLOG" 2>/dev/null)"
  if [ -z "$REM" ]; then log "resume: no remaining tasks"; break; fi
  if [ $RESUME -ge $MAX_RESUME ]; then log "resume: giving up after $RESUME retries; remaining: $(echo $REM | tr '\n' ' ')"; break; fi
  RESUME=$((RESUME+1))
  log "resume #$RESUME: remaining tasks: $(echo $REM | tr '\n' ' ')"
  pkill -TERM -f "$MFAA_BIN" 2>/dev/null; sleep 3
  ensure_main || log "resume: main screen not confirmed, continuing anyway"
  python3 "$M9A_DIR/instance_tasks.py" save
  python3 "$M9A_DIR/instance_tasks.py" only $REM
  MLOG="$LOGDIR/mfaa-$(date +%Y%m%d-%H%M)-resume$RESUME.log"
  log "resume #$RESUME: restarting M9A, log=$MLOG"
  cd "$M9A_DIR"; DYLD_INSERT_LIBRARIES="$NOACT" "$MFAA_BIN" --autostart -i "$INSTANCE" > "$MLOG" 2>&1 &
  MPID=$!
done
python3 "$M9A_DIR/instance_tasks.py" restore >/dev/null 2>&1 || true
pkill -TERM -f "$MFAA_BIN" 2>/dev/null || true; sleep 2; ensure_main || true; capture_raindrops after || true; capture_banner || log "banner: capture failed (non-fatal)"
sleep 3
# ---- 结果核对：停滞/引导未清除/超时 不能被当作成功 ----
if [ -n "${GUIDE_WATCH_PID:-}" ]; then
  kill "$GUIDE_WATCH_PID" >/dev/null 2>&1 || true; sleep 1
  GUIDE_WATCH_PID=""
fi
RC=0
GUIDE_STATUS="$(cat "$LOGDIR/.guide_watch.status" 2>/dev/null || echo none)"
if [ "$DONE" != 1 ]; then RC=1; log "RESULT: NOT COMPLETED (M9A did not report all tasks completed)"; fi
if [ "$GUIDE_STATUS" = "UNRESOLVED" ] || [ "$GUIDE_STATUS" = "ACTIVE" ]; then RC=1; log "RESULT: wilderness guide still unresolved (status=$GUIDE_STATUS)"; fi
# 收取荒原 若耗时异常（正常约 1 分钟；引导卡住时 12/21 约 19 分钟、12/22 约 48 分钟），记录并判为失败
W_INFO="$(python3 - "$LOGDIR" "${RUN_T0:-0}" <<'PY2'
import glob, os, re, sys, datetime as dt
logdir = sys.argv[1]
t0 = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
day = dt.date.today().strftime("%Y%m%d")
files = sorted(glob.glob(os.path.join(logdir, "mfaa-%s*.log" % day)), key=os.path.getmtime)
files = [f for f in files if os.path.getmtime(f) >= t0]  # 只统计本次运行，避免把当天早先运行的耗时算进来
start = end = None
for f in files:
    cur = None
    for line in open(f, errors="ignore"):
        m = re.search(r"^\[(\S+ \S+)\].*开始任务：(\S+)", line)
        if m:
            if cur == "收取荒原" and start is not None and end is None:
                end = m.group(1)
            cur = m.group(2)
            if cur == "收取荒原" and start is None:
                start = m.group(1)
            continue
        if cur == "收取荒原" and end is None and ("队列任务完成" in line or "任务已全部完成" in line or "任务失败" in line or "子任务运行失败" in line):
            end = line[1:20]
if start and end:
    fmt = "%Y-%m-%d %H:%M:%S"
    secs = int((dt.datetime.strptime(end[:19], fmt) - dt.datetime.strptime(start[:19], fmt)).total_seconds())
    print(secs)
PY2
)"
if [ -n "$W_INFO" ]; then
  log "check: 收取荒原 took ${W_INFO}s (guide_watch status=$GUIDE_STATUS)"
  if [ "$W_INFO" -gt 600 ]; then RC=1; log "RESULT: 收取荒原 stalled (${W_INFO}s > 600s)"; fi
else
  log "check: 收取荒原 timing unavailable (guide_watch status=$GUIDE_STATUS)"
fi
log "=== run_daily end (rc=$RC) ==="
exit $RC
