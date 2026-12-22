#!/usr/bin/env python3
"""instance_tasks.py MODE [names...]
MODE=save    : back up instance json to <json>.resume_backup
MODE=only    : set default_check=true only for the listed task names, false for the rest
MODE=restore : restore instance json from the backup"""
import json, os, sys, shutil
# Instance JSON: set M9A_INSTANCE_JSON (full path) or M9A_INSTANCE_ID; otherwise auto-detect the
# single instance JSON under ~/M9A/config/instances/ (falls back to <your-instance-id>.json).
def _instance_json():
    env = os.environ.get("M9A_INSTANCE_JSON")
    if env:
        return env
    base = os.path.expanduser("~/M9A/config/instances")
    iid = os.environ.get("M9A_INSTANCE_ID")
    if iid:
        return os.path.join(base, iid + ".json")
    found = sorted(f for f in os.listdir(base) if f.endswith(".json")) if os.path.isdir(base) else []
    if len(found) == 1:
        return os.path.join(base, found[0])
    return os.path.join(base, "<your-instance-id>.json")
p = _instance_json()
b = p + ".resume_backup"
mode = sys.argv[1]
if mode == "save":
    if not os.path.exists(b):
        shutil.copy(p, b)
    print("saved")
elif mode == "restore":
    if os.path.exists(b):
        shutil.copy(b, p); os.replace(b, os.path.expanduser("~/.Trash/instance.resume_backup.%d" % os.getpid()))
        print("restored")
elif mode == "only":
    want = set(sys.argv[2:])
    d = json.load(open(p))
    for t in d["TaskItems"]:
        t["default_check"] = t["name"] in want
    json.dump(d, open(p, "w"), ensure_ascii=False, indent=2)
    print("enabled:", [t["name"] for t in d["TaskItems"] if t["default_check"]])
