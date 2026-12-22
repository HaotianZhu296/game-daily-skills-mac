#!/usr/bin/env python3
"""remaining_tasks.py MFAA_LOG
Prints the tasks that still need to run after an M9A run stopped early (one per line; empty = nothing left).
  selected list = "selectedTasks=N [a, b, c]" line
  if the log contains "任务已全部完成" -> nothing left
  a task with "任务失败：X" is skipped (not retried)
  otherwise: the last "开始任务：X" is retried if it did not fail, plus everything after it
"""
import re, sys
log = open(sys.argv[1], errors="ignore").read()
if "任务已全部完成" in log:
    sys.exit(0)
m = re.search(r"selectedTasks=\d+ \[([^\]]*)\]", log)
selected = [s.strip() for s in m.group(1).split(",")] if m else []
if not selected:
    sys.exit(0)
failed, started = [], []
cur = None
for line in log.splitlines():
    if "子任务运行失败" in line and cur and cur not in failed:   # 12-10: M9A exits after a failed sub-task without printing "任务失败：X" -> count it as failed so it is skipped on resume
        failed.append(cur)
    mm = re.search(r"任务失败：(\S+)", line)
    if mm and mm.group(1) in selected:
        failed.append(mm.group(1))
    ms = re.search(r"开始任务：(\S+)", line)
    if ms and ms.group(1) in selected:
        started.append(ms.group(1))
        cur = ms.group(1)
if not started:
    remaining = selected
else:
    last = started[-1]
    idx = selected.index(last)
    remaining = selected[idx + 1:] if last in failed else selected[idx:]
print("\n".join(t for t in remaining if t not in failed))
