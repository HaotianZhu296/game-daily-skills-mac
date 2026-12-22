#!/bin/bash
# 用法: ~/M9A/stop.sh —— 随时关闭 M9A 和 MuMuPlayer Pro（先终止正在跑的 run_daily.sh）
source "$(dirname "$0")/common.sh"
if [ -f "$PIDFILE" ]; then P=$(cat "$PIDFILE"); kill -0 "$P" 2>/dev/null && { log "stopping run_daily.sh pid $P"; kill -TERM "$P"; sleep 8; }; fi
if pgrep -f "$MFAA_BIN" >/dev/null || pgrep -x BlueStacks >/dev/null; then cleanup_all; fi
log "stop.sh finished"
