#!/usr/bin/env python3
"""Reverse:1999 automated character material-farming manager (for ~/M9A/run_daily.sh).

Mirrors ~/StarRailCopilot/farm_plan/farm_manager.py:
  farm_manager.py set-queue <char1> [char2 ...]
  farm_manager.py status
  farm_manager.py show-plan
  farm_manager.py pre-run
  farm_manager.py post-run --rc N
  farm_manager.py ack-notify [char]

Rules enforced:
  - NEVER spends Raindrops (雨滴/纯雨滴) on stamina.
  - Keeps 24h candy (吃糖 -> 糖果有效期 = 24h) enabled.
  - Never uses rm; moves temporary backups to ~/.Trash.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from kornblume_lookup import KornblumeDB

M9A_DIR = Path(os.environ.get("FARM_M9A_DIR") or HERE.parent)
def _default_instance_json() -> Path:
    """FARM_INSTANCE_JSON / M9A_INSTANCE_JSON > M9A_INSTANCE_ID > the single instance JSON in config/instances/."""
    for key in ("FARM_INSTANCE_JSON", "M9A_INSTANCE_JSON"):
        if os.environ.get(key):
            return Path(os.environ[key])
    inst_dir = M9A_DIR / "config" / "instances"
    if os.environ.get("M9A_INSTANCE_ID"):
        return inst_dir / (os.environ["M9A_INSTANCE_ID"] + ".json")
    found = sorted(inst_dir.glob("*.json")) if inst_dir.is_dir() else []
    if len(found) == 1:
        return found[0]
    return inst_dir / "<your-instance-id>.json"


INSTANCE_JSON = _default_instance_json()
SNAPSHOT_JSON = Path(os.environ.get("FARM_SNAPSHOT_JSON") or (M9A_DIR / "config" / "warehouse_inventory.json"))
STATE_JSON = Path(os.environ.get("FARM_STATE_JSON") or (HERE / "state.json"))
PLAN_LOG = HERE / "farm_plan.log"
PRE_RUN_BACKUP = HERE / "instance.pre_farm.bak"

# M9A BalancedFarming material ID -> GUI option name (from ~/M9A/tasks/BalancedFarming.json)
M9A_ID_TO_BF_OPTION: dict[str, str] = {
    "203": "利齿子儿",
    "205": "微尘",
    "110103": "啮咬盒",
    "110203": "盐封曼德拉",
    "110303": "双头形骨架",
    "110403": "祝圣秘银",
    "110503": "百灵百验鸟",
    "110603": "翼造门匙",
    "110703": "弯曲鹅颈",
    "110803": "金草焚香",
    "110903": "红漆泥板",
    "111002": "金爪灵摆",
    "111012": "砂金甲虫",
    "111103": "真心彩蛋",
    "115011": "岩中典残篇",
    "115012": "岩中典孤卷",
    "115013": "岩中典全章",
    "115021": "星升典残篇",
    "115022": "星升典孤卷",
    "115023": "星升典全章",
    "115031": "木娑典残篇",
    "115032": "木娑典孤卷",
    "115033": "木娑典全章",
    "115041": "兽涎典残篇",
    "115042": "兽涎典孤卷",
    "115043": "兽涎典全章",
}


def now_str() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    line = f"[{now_str()}] {msg}"
    print(line, file=sys.stderr)
    try:
        with PLAN_LOG.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def trash_file(path: Path) -> None:
    if not path.exists():
        return
    trash_dir = Path.home() / ".Trash"
    trash_dir.mkdir(parents=True, exist_ok=True)
    dest = trash_dir / f"{path.name}.{int(dt.datetime.now().timestamp())}.{os.getpid()}"
    shutil.move(str(path), str(dest))


def load_snapshot() -> tuple[dict[str, int], str | None, str | None]:
    """Returns (counts_by_id, updated_at, currency_updated_at)."""
    if not SNAPSHOT_JSON.exists():
        return {}, None, None
    try:
        data = json.loads(SNAPSHOT_JSON.read_text(encoding="utf-8"))
    except Exception:
        return {}, None, None
    snaps = data.get("snapshots") or {}
    if not snaps:
        return {}, None, None
    # Pick the most recently updated account bucket
    best_bucket = None
    best_ts = ""
    for bucket in snaps.values():
        ts = str(bucket.get("updated_at") or "")
        if best_bucket is None or ts >= best_ts:
            best_bucket = bucket
            best_ts = ts
    counts = {str(k): int(v) for k, v in (best_bucket.get("counts") or {}).items()}
    return counts, best_bucket.get("updated_at"), best_bucket.get("currency_updated_at")


def load_state() -> dict[str, Any]:
    if not STATE_JSON.exists():
        return {
            "version": 1,
            "active": None,
            "queue": [],
            "completed": [],
            "ready_to_notify": [],
            "updated_at": now_str(),
        }
    return json.loads(STATE_JSON.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    state["updated_at"] = now_str()
    tmp = STATE_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATE_JSON)


def build_char_entry(db: KornblumeDB, query: str, inventory: dict[str, int]) -> dict[str, Any]:
    arc = db.resolve_character(query)
    req = db.compute_requirements(arc, target_insight=3, target_level=60, target_resonance=10)
    gaps = db.compute_gaps(req["raw_materials"], inventory)
    return {
        "input_query": query,
        "id": req["character"]["id"],
        "en": req["character"]["en"],
        "zh": req["character"]["zh"],
        "rarity": req["character"]["rarity"],
        "afflatus": req["character"]["afflatus"],
        "has_euphoria": req["character"]["has_euphoria"],
        "euphoria_count": req["character"]["euphoria_count"],
        "target": req["target"],
        "current": {"insight": 0, "level": 1, "resonance": 1},
        "raw_materials": req["raw_materials"],
        "euphoria_materials": req["euphoria_materials"],
        "bf_targets": gaps["bf_targets"],
        "bf_deficits": gaps["bf_deficits"],
        "non_bf_deficits": gaps["non_bf_deficits"],
        "all_bf_ready": gaps["all_bf_ready"],
    }


def refresh_active_gaps(db: KornblumeDB, state: dict[str, Any], inventory: dict[str, int]) -> None:
    active = state.get("active")
    if not active:
        return
    arc = db.resolve_character(active["en"])
    cur = active.get("current") or {"insight": 0, "level": 1, "resonance": 1}
    tgt = active.get("target") or {"insight": 3, "level": 60, "resonance": 10, "include_euphoria": False}
    req = db.compute_requirements(
        arc,
        target_insight=int(tgt.get("insight", 3)),
        target_level=int(tgt.get("level", 60)),
        target_resonance=int(tgt.get("resonance", 10)),
        current_insight=int(cur.get("insight", 0)),
        current_resonance=int(cur.get("resonance", 1)),
        include_euphoria=bool(tgt.get("include_euphoria", False)),
    )
    gaps = db.compute_gaps(req["raw_materials"], inventory)
    active["raw_materials"] = req["raw_materials"]
    active["bf_targets"] = gaps["bf_targets"]
    active["bf_deficits"] = gaps["bf_deficits"]
    active["non_bf_deficits"] = gaps["non_bf_deficits"]
    active["all_bf_ready"] = gaps["all_bf_ready"]


def advance_if_ready(
    db: KornblumeDB,
    state: dict[str, Any],
    inventory: dict[str, int],
    currency_verified: bool,
) -> list[str]:
    """Promotes finished characters to completed + ready_to_notify and advances queue."""
    promoted: list[str] = []
    while state.get("active"):
        refresh_active_gaps(db, state, inventory)
        active = state["active"]
        # Only mark ready if all BF deficits are 0 AND snapshot actually has inventory + currency verified
        if active["all_bf_ready"] and inventory and currency_verified:
            zh = active["zh"]
            promoted.append(zh)
            state.setdefault("completed", []).append({
                "zh": zh,
                "en": active["en"],
                "completed_at": now_str(),
                "target": active["target"],
            })
            if zh not in state.setdefault("ready_to_notify", []):
                state["ready_to_notify"].append(zh)
            log(f"READY_TO_NOTIFY: {zh} ({active['en']}) has enough farmable materials for I3 Lv60 R10!")
            queue = state.get("queue") or []
            if queue:
                next_q = queue.pop(0)
                state["active"] = build_char_entry(db, next_q, inventory)
                log(f"Advanced active character -> {state['active']['zh']} ({state['active']['en']})")
            else:
                state["active"] = None
                log("Queue empty; returning to default daily Dust/Sharpodonty rotation")
        else:
            break
    return promoted


def build_bf_option_tree(bf_targets: dict[str, int]) -> list[dict[str, Any]]:
    """Constructs the BalancedFarming option list for the M9A instance JSON (OptionStorageVersion=2)."""
    mat_sub_options: list[dict[str, Any]] = []
    for mid, target_val in sorted(bf_targets.items()):
        opt_name = M9A_ID_TO_BF_OPTION.get(mid)
        if not opt_name:
            continue
        mat_sub_options.append({
            "name": opt_name,
            "index": 1,
            "selected_case": "Yes",
            "sub_options": [
                {
                    "name": f"{opt_name}·设置",
                    "data": {
                        f"target_{mid}": str(int(target_val)),
                        f"candy_{mid}": "",
                    },
                }
            ],
        })
    return [
        {
            "name": "库存保持",
            "index": 1,
            "selected_case": "Yes",
            "sub_options": mat_sub_options,
        },
        {
            "name": "吃糖",
            "index": 0,
            "selected_case": "Yes",
            "sub_options": [
                {"name": "糖果有效期", "index": 0, "selected_case": "24h"},
                {"name": "自定义吃糖次数", "index": 0, "selected_case": "No"},
                {"name": "连续吃糖", "index": 1, "selected_case": "No"},
                {"name": "允许体力溢出", "index": 0, "selected_case": "No"},
                {"name": "关闭吃糖提示"},
            ],
        },
        {"name": "自定义作战次数"},
        {"name": "掉落统计上报"},
    ]


def cmd_set_queue(args: argparse.Namespace) -> int:
    db = KornblumeDB()
    inventory, snap_ts, cur_ts = load_snapshot()
    chars = args.chars
    entries = [build_char_entry(db, c, inventory) for c in chars]
    state = load_state()
    state["active"] = entries[0]
    state["queue"] = [e["zh"] for e in entries[1:]]
    state["snapshot_at"] = snap_ts
    state["currency_snapshot_at"] = cur_ts
    save_state(state)
    log(f"set-queue: active={entries[0]['zh']} ({entries[0]['en']}), queue={state['queue']}")
    print(f"Active: {entries[0]['zh']} ({entries[0]['en']}) | Queue: {' -> '.join(state['queue']) or '(empty)'}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    db = KornblumeDB()
    inventory, snap_ts, cur_ts = load_snapshot()
    state = load_state()
    if state.get("active"):
        refresh_active_gaps(db, state, inventory)
        state["snapshot_at"] = snap_ts
        state["currency_snapshot_at"] = cur_ts
        save_state(state)

    print(f"Snapshot: {snap_ts or 'NONE'} (currency: {cur_ts or 'not yet scanned'}, {len(inventory)} items)")
    active = state.get("active")
    if not active:
        print("Active: NONE (default daily Dust/Sharpodonty rotation)")
    else:
        print(
            f"Active: {active['zh']} ({active['en']}, {active['rarity']}★ {active['afflatus']}) "
            f"Target: I{active['target']['insight']} Lv{active['target']['level']} R{active['target']['resonance']}"
        )
        bf_def = active.get("bf_deficits") or {}
        bf_tgt = active.get("bf_targets") or {}
        if bf_def:
            print(f"  BalancedFarming deficits ({len(bf_def)} items):")
            for mid, miss in sorted(bf_def.items()):
                name = M9A_ID_TO_BF_OPTION.get(mid, mid)
                have = inventory.get(mid, 0)
                print(f"    - {name} ({mid}): have={have}, target={bf_tgt[mid]}, missing={miss}")
        else:
            print("  BalancedFarming deficits: NONE (all farmable materials ready!)")
        non_bf = active.get("non_bf_deficits") or {}
        if non_bf:
            print(f"  Non-BalancedFarming items ({len(non_bf)}):")
            for en, info in non_bf.items():
                print(f"    - {info['zh']} ({en}): missing={info['missing']} [{info['category']}]")
        if active.get("has_euphoria"):
            euph = active.get("euphoria_materials") or {}
            euph_str = ", ".join(f"{db.item_zh(k)}x{v}" for k, v in euph.items())
            print(f"  Euphoria (separate, not included by default): {euph_str}")
    print("Queue:", " -> ".join(state.get("queue") or []) or "(empty)")
    print("Completed:", [c["zh"] for c in (state.get("completed") or [])])
    print("Ready to notify:", state.get("ready_to_notify") or [])
    return 0


def cmd_show_plan(args: argparse.Namespace) -> int:
    db = KornblumeDB()
    inventory, snap_ts, cur_ts = load_snapshot()
    state = load_state()
    active = state.get("active")
    if not active:
        print("MODE=DAILY_DEFAULT (no active character; Combat Dust/Sharpodonty rotation)")
        return 0
    refresh_active_gaps(db, state, inventory)
    bf_targets = active.get("bf_targets") or {}
    if not bf_targets:
        print(f"MODE=READY active={active['zh']} (0 BalancedFarming deficits)")
        return 0
    print(f"MODE=FARM_PLAN active={active['zh']} ({active['en']}) targets={len(bf_targets)} snapshot={snap_ts}")
    for mid, tgt in sorted(bf_targets.items()):
        name = M9A_ID_TO_BF_OPTION.get(mid, mid)
        print(f"  target_{mid} ({name}) = {tgt} (have={inventory.get(mid, 0)}, miss={active['bf_deficits'][mid]})")
    return 0


def cmd_pre_run(args: argparse.Namespace) -> int:
    db = KornblumeDB()
    inventory, snap_ts, cur_ts = load_snapshot()
    state = load_state()
    currency_verified = bool(cur_ts and ("203" in inventory or "205" in inventory))
    advance_if_ready(db, state, inventory, currency_verified)
    save_state(state)

    active = state.get("active")
    if not active or not active.get("bf_targets"):
        log("pre-run: no active farm_plan deficits -> MODE=DAILY_DEFAULT")
        print("MODE=DAILY_DEFAULT")
        return 0

    # Back up current instance JSON before modifying
    if not PRE_RUN_BACKUP.exists():
        shutil.copy2(INSTANCE_JSON, PRE_RUN_BACKUP)

    inst = json.loads(INSTANCE_JSON.read_text(encoding="utf-8"))
    bf_targets = active["bf_targets"]
    bf_opts = build_bf_option_tree(bf_targets)

    found_bf = False
    for t in inst.get("TaskItems") or []:
        entry = t.get("entry")
        if entry == "BalancedFarming":
            t["default_check"] = True
            t["option"] = bf_opts
            found_bf = True
        elif entry == "Combat":
            # Redirect daily stamina to BalancedFarming instead of generic Combat
            t["default_check"] = False

    if not found_bf:
        raise RuntimeError(f"BalancedFarming task not found in {INSTANCE_JSON}")

    tmp = INSTANCE_JSON.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(inst, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, INSTANCE_JSON)

    log(f"pre-run: configured BalancedFarming for {active['zh']} ({len(bf_targets)} target items, 24h candy, 0 raindrops)")
    print(f"MODE=FARM_PLAN ACTIVE={active['zh']} TARGETS={len(bf_targets)}")
    return 0


def cmd_post_run(args: argparse.Namespace) -> int:
    # Always restore instance JSON cleanly
    if PRE_RUN_BACKUP.exists():
        shutil.copy2(PRE_RUN_BACKUP, INSTANCE_JSON)
        trash_file(PRE_RUN_BACKUP)
        log("post-run: restored instance JSON from pre-run backup")

    db = KornblumeDB()
    inventory, snap_ts, cur_ts = load_snapshot()
    state = load_state()
    state["last_run_at"] = now_str()
    state["last_run_rc"] = args.rc
    state["snapshot_at"] = snap_ts
    state["currency_snapshot_at"] = cur_ts

    currency_verified = bool(cur_ts and ("203" in inventory or "205" in inventory))
    promoted = advance_if_ready(db, state, inventory, currency_verified)
    save_state(state)

    active = state.get("active")
    if promoted:
        log(f"post-run (rc={args.rc}): PROMOTED/READY={promoted}; next_active={active['zh'] if active else 'NONE'}")
    elif active:
        log(f"post-run (rc={args.rc}): active={active['zh']} remaining_bf_deficits={len(active.get('bf_deficits') or {})}")
    else:
        log(f"post-run (rc={args.rc}): no active character")
    return 0


def cmd_ack_notify(args: argparse.Namespace) -> int:
    state = load_state()
    if args.char:
        state["ready_to_notify"] = [c for c in state.get("ready_to_notify", []) if c != args.char]
    else:
        state["ready_to_notify"] = []
    save_state(state)
    print("Remaining ready_to_notify:", state["ready_to_notify"])
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="R1999 M9A farm_plan manager")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("set-queue")
    sp.add_argument("chars", nargs="+")
    sp.set_defaults(func=cmd_set_queue)

    sp = sub.add_parser("status")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("show-plan")
    sp.set_defaults(func=cmd_show_plan)

    sp = sub.add_parser("pre-run")
    sp.set_defaults(func=cmd_pre_run)

    sp = sub.add_parser("post-run")
    sp.add_argument("--rc", type=int, default=0)
    sp.set_defaults(func=cmd_post_run)

    sp = sub.add_parser("ack-notify")
    sp.add_argument("char", nargs="?", default=None)
    sp.set_defaults(func=cmd_ack_notify)

    args = p.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

