#!/usr/bin/env python3
"""星穹铁道角色养成刷取计划管理（配合 run_daily.sh）。

命令:
  farm_manager.py set-target <角色名/别名> [--inner-index N] [--build N] [--cone SRC_CONE_ID]
  farm_manager.py pre-run            # run_daily.sh 在启动 SRC 前调用；stdout 输出 TASKS=...
  farm_manager.py post-run --rc N     # run_daily.sh 在 SRC 结束后调用
  farm_manager.py status
  farm_manager.py show-plan          # 只计算今天的模式，不写配置

环境变量（测试用）:
  FARM_SRC_DIR   SRC 根目录（默认 farm_plan 的上级目录）
  FARM_CONFIG    配置文件路径（默认 $FARM_SRC_DIR/config/mumu_test.json）
  FARM_STATE     state.json 路径（默认 farm_plan/state.json）
  FARM_TODAY     覆盖日期 YYYY-MM-DD
"""
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SRC_DIR = os.environ.get("FARM_SRC_DIR") or os.path.dirname(HERE)
CONFIG = os.environ.get("FARM_CONFIG") or os.path.join(SRC_DIR, "config", "mumu_test.json")
STATE = os.environ.get("FARM_STATE") or os.path.join(HERE, "state.json")
LOG_DIR = os.path.join(SRC_DIR, "log")
PLAN_LOG = os.path.join(HERE, "farm_plan.log")

BASE_TASKS_HEAD = ["assignment", "freebies"]
BASE_TASKS_TAIL = ["daily_quest", "battle_pass"]


def today():
    return os.environ.get("FARM_TODAY") or dt.date.today().isoformat()


def now_str():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    line = f"[{now_str()}] {msg}"
    print(line, file=sys.stderr)
    try:
        with open(PLAN_LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def read_json(p, default=None):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_json(p, data):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def load_state():
    return read_json(STATE)


def save_state(s):
    s["updated"] = now_str()
    write_json(STATE, s)


# ---------------- planner inspection ----------------

_WEEKLY_ITEMS = None


def weekly_items():
    global _WEEKLY_ITEMS
    if _WEEKLY_ITEMS is None:
        code_root = os.path.dirname(HERE)  # ~/StarRailCopilot (SRC_DIR may point to a test copy)
        if code_root not in sys.path:
            sys.path.insert(0, code_root)
        try:
            from tasks.planner.keywords.classes import ItemBase
            import tasks.planner.keywords.item_weekly  # noqa: F401
            _WEEKLY_ITEMS = {n for n, it in ItemBase.instances.items()
                             if it.__class__.__name__ == "ItemWeekly"}
        except Exception as e:
            log(f"warn: cannot load SRC item keywords ({e}); weekly detection disabled")
            _WEEKLY_ITEMS = set()
    return _WEEKLY_ITEMS


def _eq_green(v):
    if isinstance(v, dict):
        return v.get("green", 0) + v.get("blue", 0) * 3 + v.get("purple", 0) * 9
    return v or 0


def planner_status(cfg):
    """返回 dict: rows(剩余材料列表), daily_remaining, weekly_remaining, overall."""
    planner = cfg.get("Dungeon", {}).get("Planner", {}) or {}
    rows = []
    for key, row in planner.items():
        if key == "PlannerOverall" or not row:
            continue
        item = row.get("item") or key.replace("Item_", "")
        total, value, syn = row.get("total", 0), row.get("value", 0), row.get("synthesize", 0)
        if isinstance(total, dict):
            remain = _eq_green(total) - _eq_green(value) - _eq_green(syn)
            tot = _eq_green(total)
        else:
            remain = max((total or 0) - (value or 0), 0)
            tot = total or 0
        progress = 100.0 if tot <= 0 else round(min(max((tot - max(remain, 0)) / tot, 0), 1) * 100, 1)
        rows.append({"item": item, "progress": progress, "done": remain <= 0,
                     "weekly": item in weekly_items()})
    remaining = [r for r in rows if not r["done"]]
    overall = (planner.get("PlannerOverall") or {})
    return {
        "rows": rows,
        "remaining": remaining,
        "daily_remaining": [r for r in remaining if not r["weekly"]],
        "weekly_remaining": [r for r in remaining if r["weekly"]],
        "overall": overall,
    }


def scan_evidence(day):
    """检查当天日志里 PlannerTarget 扫描是否成功。"""
    path = os.path.join(LOG_DIR, f"daily_{day}.log")
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
    except FileNotFoundError:
        return {"log": False, "enabled": False, "calculated": False, "parsed": False, "failed": False}
    return {
        "log": True,
        "enabled": "PlannerTarget_Enable: True" in text or "[PlannerTarget_Enable] True" in text,
        "calculated": "PLANNER CALCULATE" in text,
        "parsed": "PLANNER RESULT" in text,
        "already": "Already scan today" in text,
        "failed": ("Invalid character name" in text) or ("Empty character and cone" in text),
    }


# ---------------- config writing ----------------

def apply_config(cfg, state, mode):
    """按模式修改 cfg（原地）。mode: materials | outer | inner"""
    d = cfg["Dungeon"]
    o = cfg["Ornament"]
    w = cfg["Weekly"]
    pt = d["PlannerTarget"]
    outer = state["outer"]["src_id"]
    inner = state["inner"]["src_id"]

    if mode == "materials":
        pt["Enable"] = True
        pt["Character"] = state["src_character"]
        pt["Cone"] = state.get("cone") or "_none_"
        pt["LevelTarget"] = "max"
        pt["CharacterLevel"] = 80
        pt["ConeLevel"] = 80
        pt["AttackLevel"] = 6
        pt["SkillLevel"] = 10
        pt["UltimateLevel"] = 10
        pt["TalentLevel"] = 10
        pt["MemoSkillLevel"] = 6
        pt["MemoTalentLevel"] = 6
        # 规划完成后 SRC 回落到 Dungeon.Name：用目标角色外圈，避免刷错本
        d["Dungeon"]["Name"] = outer
        d["Dungeon"]["NameAtDoubleRelic"] = outer
        o["Scheduler"]["Enable"] = False
        o["Ornament"]["Dungeon"] = inner
        o["Ornament"]["UseStamina"] = False
    elif mode == "outer":
        pt["Enable"] = False
        d["Dungeon"]["Name"] = outer
        d["Dungeon"]["NameAtDoubleRelic"] = outer
        o["Scheduler"]["Enable"] = False
        o["Ornament"]["Dungeon"] = inner
        o["Ornament"]["UseStamina"] = False
    elif mode == "inner":
        pt["Enable"] = False
        # 内圈日：Dungeon 仍指向外圈，只负责内圈用完体力后 <40 的零头/异常兜底
        d["Dungeon"]["Name"] = outer
        d["Dungeon"]["NameAtDoubleRelic"] = outer
        o["Scheduler"]["Enable"] = True
        o["Ornament"]["Dungeon"] = inner
        o["Ornament"]["UseStamina"] = True
        o["Ornament"]["UseImmersifier"] = True
    else:
        raise ValueError(mode)

    need_weekly = mode == "materials" and bool(state.get("weekly_needed"))
    w["Scheduler"]["Enable"] = need_weekly
    if state.get("weekly_dungeon"):
        w["Weekly"]["Name"] = state["weekly_dungeon"]
    return need_weekly


def task_list(mode, need_weekly):
    tasks = list(BASE_TASKS_HEAD)
    if need_weekly:
        tasks.append("weekly")
    if mode == "inner":
        tasks += ["ornament", "dungeon"]
    else:
        tasks += ["dungeon"]
    tasks += BASE_TASKS_TAIL
    return tasks


def decide_mode(state):
    if state.get("phase") == "character_relic":
        return "outer"
    if state.get("phase") == "relics":
        ov = state.get("post_queue_relic_override")
        if ov and ov.get("mode") in ("inner", "outer"):
            return ov["mode"]
        return state.get("next_relic_side") or "outer"
    return "materials"


# ---------------- commands ----------------

def cmd_set_target(argv):
    if not argv:
        print("usage: set-target <character> [--inner-index N] [--build N] [--cone ID]")
        return 2
    query = argv[0]
    inner_index, build, cone = 0, None, None
    for i, a in enumerate(argv):
        if a == "--inner-index":
            inner_index = int(argv[i + 1])
        elif a == "--build":
            build = int(argv[i + 1])
        elif a == "--cone":
            cone = argv[i + 1]
    import falala_lookup
    res = falala_lookup.lookup(query, build=build, inner_index=inner_index)
    if not res["src_character"]:
        raise SystemExit(f"无法把 {res['name']} 映射到 SRC 角色 ID")
    if not res["outer"] or not res["outer"]["src_id"]:
        raise SystemExit(f"无法解析 {res['name']} 的外圈副本: {res['outer_options']}")
    if not res["inner"] or not res["inner"]["src_id"]:
        raise SystemExit(f"无法解析 {res['name']} 的内圈副本: {res['inner_options']}")
    old = load_state() or {}
    state = {
        "character": res["name"],
        "query": query,
        "src_character": res["src_character"],
        "cone": cone,
        "build": res["build_used"],
        "outer": res["outer"],
        "inner": res["inner"],
        "inner_options": res["inner_options"],
        "falala_source": res["source"],
        "phase": "materials",
        "next_relic_side": "outer",
        "weekly_needed": False,
        "weekly_dungeon": None,
        "target_set_at": now_str(),
        "materials_done_at": None,
        "last_pre_run": None,
        "last_post_run": None,
        "scan_seen_date": None,
        "history": (old.get("history") or [])[-30:],
    }
    if old.get("character"):
        state["history"].append({"character": old.get("character"), "phase": old.get("phase"),
                                 "until": now_str()})
    save_state(state)
    cfg = read_json(CONFIG)
    apply_config(cfg, state, "materials")
    write_json(CONFIG, cfg)
    msg = (f"[FARM_PLAN] set-target {res['name']} (SRC {res['src_character']}) phase=materials "
           f"outer={res['outer']['set']}->{res['outer']['src_id']} "
           f"inner={res['inner']['set']}->{res['inner']['src_id']} cone={cone or 'none'}")
    log(msg)
    print(msg)
    return 0


def cmd_pre_run(write=True):
    state = load_state()
    if not state:
        print("TASKS=")
        log("[FARM_PLAN] pre-run: no state.json, leaving config untouched")
        return 0
    day = today()
    mode = decide_mode(state)
    cfg = read_json(CONFIG)
    # 材料阶段：根据当前 Planner 判断是否需要周本材料
    if state.get("phase") == "materials":
        ps = planner_status(cfg)
        state["weekly_needed"] = bool(ps["weekly_remaining"])
    need_weekly = apply_config(cfg, state, mode)
    if write:
        write_json(CONFIG, cfg)
    tasks = task_list(mode, need_weekly)
    state["last_pre_run"] = {"date": day, "mode": mode, "tasks": tasks, "at": now_str()}
    if write:
        save_state(state)
    msg = (f"[FARM_PLAN] pre-run {day} target={state['character']} phase={state.get('phase')} "
           f"mode={mode} weekly={'on' if need_weekly else 'off'} tasks={','.join(tasks)}")
    log(msg)
    print(msg, file=sys.stderr)
    print("TASKS=" + ",".join(tasks))
    return 0


def cmd_post_run(argv):
    rc = None
    for i, a in enumerate(argv):
        if a == "--rc":
            rc = int(argv[i + 1])
    state = load_state()
    if not state:
        return 0
    day = today()
    cfg = read_json(CONFIG)
    ps = planner_status(cfg)
    ev = scan_evidence(day)
    pre = state.get("last_pre_run") or {}
    mode = pre.get("mode") if pre.get("date") == day else decide_mode(state)
    run_ok = (rc == 0)
    notes = []
    phase_before = state.get("phase")

    if state.get("phase") == "materials":
        pt = cfg["Dungeon"]["PlannerTarget"]
        last_scan = str(pt.get("LastScan", ""))
        scanned_today = last_scan[:10] == day
        scan_ok = scanned_today and ev["parsed"] and not ev["failed"]
        if scan_ok:
            state["scan_seen_date"] = day
        state["weekly_needed"] = bool(ps["weekly_remaining"])
        if scan_ok and not ps["remaining"]:
            queue = list(state.get("queue") or [])
            if queue:
                next_char = queue.pop(0)
                finished_char = state["character"]
                import falala_lookup
                res = falala_lookup.lookup(next_char)
                if res.get("src_character") and res.get("outer") and res["outer"].get("src_id"):
                    history = list(state.get("history") or [])
                    history.append({"character": finished_char, "materials_done_at": now_str()})
                    state.update({
                        "character": res["name"],
                        "query": next_char,
                        "src_character": res["src_character"],
                        "cone": None,
                        "build": res.get("build"),
                        "outer": res["outer"],
                        "inner": res.get("inner"),
                        "inner_options": res.get("inner_options", []),
                        "falala_source": res.get("source"),
                        "phase": "materials",
                        "next_relic_side": "outer",
                        "weekly_needed": False,
                        "weekly_dungeon": None,
                        "target_set_at": now_str(),
                        "materials_done_at": None,
                        "scan_seen_date": None,
                        "queue": queue,
                        "history": history,
                    })
                    apply_config(cfg, state, "materials")
                    write_json(CONFIG, cfg)
                    notes.append(f"{finished_char} materials complete -> auto-switched to {res['name']} (remaining queue: {queue})")
                else:
                    plan = (state.get("queue_plans") or {}).get(next_char) or (state.get("queue_plans") or {}).get(res.get("name") or "")
                    if plan and (plan.get("outer") or {}).get("src_id"):
                        history = list(state.get("history") or [])
                        history.append({"character": finished_char, "materials_done_at": now_str()})
                        state.update({
                            "character": res.get("name") or next_char,
                            "query": next_char,
                            "src_character": None,
                            "cone": None,
                            "build": res.get("build_used") or res.get("build"),
                            "outer": plan["outer"],
                            "inner": plan.get("inner") or res.get("inner"),
                            "inner_options": res.get("inner_options", []),
                            "falala_source": res.get("source"),
                            "phase": "character_relic",
                            "next_relic_side": "outer",
                            "weekly_needed": False,
                            "weekly_dungeon": None,
                            "target_set_at": now_str(),
                            "materials_done_at": None,
                            "scan_seen_date": None,
                            "queue": queue,
                            "history": history,
                        })
                        apply_config(cfg, state, "outer")
                        write_json(CONFIG, cfg)
                        notes.append(f"{finished_char} materials complete -> auto-switched to {state['character']} relic {plan['outer'].get('set')} (remaining queue: {queue})")
                    else:
                        state["phase"] = "relics"
                        state["materials_done_at"] = now_str()
                        state["next_relic_side"] = "outer"
                        notes.append(f"materials complete but failed to resolve queued {next_char} -> relics")
            else:
                state["phase"] = "relics"
                state["materials_done_at"] = now_str()
                ov = state.get("post_queue_relic_override")
                if ov and ov.get("src_id"):
                    side = ov.get("mode", "inner")
                    state[side] = {
                        "set": ov.get("set"),
                        "stage_cn": ov.get("stage_cn"),
                        "src_id": ov["src_id"],
                    }
                    state["next_relic_side"] = side
                    notes.append(f"materials complete -> locked {side} relic {ov.get('set')} ({ov.get('stage_cn')})")
                else:
                    state["next_relic_side"] = "outer"
                    notes.append("materials complete -> relics (next: outer)")
        elif not scan_ok:
            notes.append(f"planner scan not confirmed (LastScan={last_scan[:19]}, parsed={ev['parsed']})")
        # 记录周本副本（planner 会自行选择；仅记录）
    elif state.get("phase") == "relics":
        if state.get("post_queue_relic_override"):
            notes.append(f"relic override active: {state['post_queue_relic_override'].get('set')}")
        elif run_ok and pre.get("date") == day and state.get("last_flip_date") != day:
            cur = mode if mode in ("outer", "inner") else "outer"
            state["next_relic_side"] = "inner" if cur == "outer" else "outer"
            state["last_flip_date"] = day
            notes.append(f"relics {cur} done -> tomorrow {state['next_relic_side']}")
        elif not run_ok:
            notes.append("run failed, keep same relic side for retry")

    state["last_post_run"] = {"date": day, "rc": rc, "mode": mode, "at": now_str()}
    save_state(state)
    rem = ",".join(f"{r['item']}({r['progress']}%)" for r in ps["remaining"][:8]) or "-"
    msg = (f"[FARM_PLAN] post-run {day} target={state['character']} rc={rc} mode={mode} "
           f"phase={phase_before}->{state.get('phase')} planner_remaining={len(ps['remaining'])} [{rem}] "
           f"weekly_needed={bool(state.get('weekly_needed'))} next_relic_side={state.get('next_relic_side')}"
           + (" | " + "; ".join(notes) if notes else ""))
    log(msg)
    print(msg)
    return 0


def cmd_status():
    state = load_state()
    cfg = read_json(CONFIG)
    ps = planner_status(cfg) if cfg else {}
    out = {"state": state, "planner": {k: v for k, v in ps.items() if k != "rows"},
           "config": None}
    if cfg:
        out["config"] = {
            "Dungeon.Name": cfg["Dungeon"]["Dungeon"]["Name"],
            "NameAtDoubleRelic": cfg["Dungeon"]["Dungeon"]["NameAtDoubleRelic"],
            "PlannerTarget": cfg["Dungeon"]["PlannerTarget"],
            "Ornament.Enable": cfg["Ornament"]["Scheduler"]["Enable"],
            "Ornament": cfg["Ornament"]["Ornament"],
            "Weekly.Enable": cfg["Weekly"]["Scheduler"]["Enable"],
        }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "set-target":
        return cmd_set_target(argv[1:])
    if cmd == "pre-run":
        return cmd_pre_run(write=True)
    if cmd == "show-plan":
        return cmd_pre_run(write=False)
    if cmd == "post-run":
        return cmd_post_run(argv[1:])
    if cmd == "set-queue":
        state = load_state() or {}
        state["queue"] = list(argv[1:])
        save_state(state)
        log(f"[FARM_PLAN] set-queue target={state.get('character')} queue={state['queue']}")
        print(f"OK queue={state['queue']}")
        return 0
    if cmd == "status":
        return cmd_status()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
