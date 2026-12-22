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
FARM_MODE="DAILY_DEFAULT"
DONE=0
finish_daily(){
  python3 "$M9A_DIR/instance_tasks.py" restore >/dev/null 2>&1 || true
  if [ "${FARM_MODE:-DAILY_DEFAULT}" = "FARM_PLAN" ] && [ -x "$M9A_DIR/farm_plan/farm_manager.py" ]; then
    python3 "$M9A_DIR/farm_plan/farm_manager.py" post-run --rc "${DONE:-0}" >> "$LOG" 2>&1 || true
    FARM_MODE="POST_DONE"
  fi
  cleanup_all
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

capture_raindrops before
MLOG="$LOGDIR/mfaa-$(date +%Y%m%d-%H%M).log"
log "starting M9A GUI (MFAA) autostart, instance=$INSTANCE, log=$MLOG"
cd "$M9A_DIR"; DYLD_INSERT_LIBRARIES="$NOACT" "$MFAA_BIN" --autostart -i "$INSTANCE" > "$MLOG" 2>&1 &
MPID=$!
SECS=0; DONE=0; RESUME=0; MAX_RESUME=2
while :; do
  while kill -0 $MPID 2>/dev/null; do
    sleep 5; SECS=$((SECS+5))
    if grep -q "任务已全部完成" "$MLOG" 2>/dev/null; then DONE=1; log "M9A reports: all tasks completed (${SECS}s)"; break; fi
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
pkill -TERM -f "$MFAA_BIN" 2>/dev/null || true; sleep 2; ensure_main || true; capture_raindrops after
sleep 3
log "=== run_daily end ==="
