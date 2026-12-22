#!/bin/bash
# 荒原新手引导看门狗（由 run_daily.sh 在 M9A 运行期间启动）
# 用法: guide_watch.sh <run_daily_pid>
# 每 ~6s 截屏 OCR；若看到荒原引导文字（如「点击可进入原料站。」），点击引导高亮框中心
# （高亮框会闪烁，定位不到时对原料站引导用已知位置 899,268 @1280x720），直到引导消失。
# 结果写入 $LOGDIR/.guide_watch.status: OK | ACTIVE | UNRESOLVED
# 只通过 adb 截屏/点击，不抢 macOS 焦点，不动系统音量。
source "$(dirname "$0")/common.sh"
RUNPID="${1:-0}"
PY="$M9A_DIR/python/bin/python3"; [ -x "$PY" ] || PY=python3
SHOT="$LOGDIR/.guide_watch.png"
OCRF="$LOGDIR/.guide_watch_ocr.txt"
STATUS="$LOGDIR/.guide_watch.status"
MAX_TAPS_PER_EPISODE="${GUIDE_MAX_TAPS:-8}"
echo OK > "$STATUS"
SEEN=0; TAPS=0; EP_TAPS=0; IN_EP=0; CLEARED=0; FAILS=0; MISS=0
wlog(){ log "guide_watch: $*"; }
wlog "started (pid $$, run_daily pid $RUNPID)"
while :; do
  if [ "$RUNPID" != 0 ] && ! kill -0 "$RUNPID" 2>/dev/null; then break; fi
  if [ -s "$SERIAL_FILE" ]; then ADDR="$(cat "$SERIAL_FILE")"; fi
  if ! "$ADB" -s "$ADDR" get-state >/dev/null 2>&1; then sleep 6; continue; fi
  "$ADB" -s "$ADDR" exec-out screencap -p > "$SHOT" 2>/dev/null
  if [ ! -s "$SHOT" ]; then sleep 6; continue; fi
  "$M9A_DIR/ocr" "$SHOT" > "$OCRF" 2>/dev/null
  RES="$("$PY" "$M9A_DIR/wilderness_guide.py" "$SHOT" "$OCRF" 2>/dev/null)"
  case "$RES" in
    GUIDE*)
      MISS=0
      if [ $IN_EP = 0 ]; then
        IN_EP=1; EP_TAPS=0; SEEN=$((SEEN+1))
        KEEP="$LOGDIR/guide-$(date +%Y%m%d-%H%M%S).png"; cp -f "$SHOT" "$KEEP" 2>/dev/null
        wlog "wilderness guide detected: [$RES] (screenshot $KEEP)"
      fi
      echo ACTIVE > "$STATUS"
      KIND="$(echo "$RES" | awk '{print $2}')"
      if echo "$RES" | grep -q " BOX "; then
        X="$(echo "$RES" | awk '{print $6}')"; Y="$(echo "$RES" | awk '{print $7}')"; HOW="highlight box"
      elif [ "$KIND" = material ]; then
        SW="${SCREEN_W:-1280}"; SH_="${SCREEN_H:-720}"
        X=$((899 * SW / 1280)); Y=$((268 * SH_ / 720)); HOW="known 原料站 position"
      else
        wlog "generic guide without locatable highlight; not tapping blindly [$RES]"
        FAILS=$((FAILS+1)); sleep 6; continue
      fi
      if [ $EP_TAPS -ge $MAX_TAPS_PER_EPISODE ]; then
        FAILS=$((FAILS+1))
        if [ $((FAILS % 10)) = 1 ]; then wlog "guide still present after $EP_TAPS taps; still retrying"; fi
        sleep 6; continue
      fi
      EP_TAPS=$((EP_TAPS+1)); TAPS=$((TAPS+1))
      wlog "tap #$EP_TAPS on $HOW at $X,$Y"
      "$ADB" -s "$ADDR" shell input tap "$X" "$Y" >/dev/null 2>&1
      sleep 3
      ;;
    *)
      if [ $IN_EP = 1 ]; then
        MISS=$((MISS+1))
        if [ $MISS -ge 2 ]; then
          IN_EP=0; CLEARED=$((CLEARED+1)); MISS=0
          wlog "guide cleared after $EP_TAPS tap(s)"
          echo OK > "$STATUS"
        fi
      fi
      sleep 6
      ;;
  esac
done
if [ $IN_EP = 1 ]; then echo UNRESOLVED > "$STATUS"; fi
wlog "stopped: episodes=$SEEN cleared=$CLEARED taps=$TAPS unresolved_at_stop=$IN_EP"
