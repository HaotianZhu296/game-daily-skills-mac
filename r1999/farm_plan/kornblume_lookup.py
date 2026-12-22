#!/usr/bin/env python3
"""Kornblume data lookup & inventory-aware material gap calculator for Reverse:1999.

Caches Kornblume JSON files under ~/M9A/farm_plan/cache/ (3-day TTL, offline fallback).
Maps Kornblume English item names directly to M9A material IDs (avoiding CN string mismatches
such as 林娑典 vs 木娑典).
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
M9A_DIR = Path(os.environ.get("FARM_M9A_DIR") or HERE.parent)
CACHE_DIR = Path(os.environ.get("FARM_CACHE_DIR") or (HERE / "cache"))
CACHE_TTL_SEC = 3 * 24 * 3600

KB_BASE = "https://raw.githubusercontent.com/windbow27/kornblume/HEAD"
KB_FILES = {
    "arcanists.json": f"{KB_BASE}/public/data/arcanists.json",
    "formulas.json": f"{KB_BASE}/public/data/formulas.json",
    "items.json": f"{KB_BASE}/public/data/items.json",
    "items_zh.json": f"{KB_BASE}/lang/static/items/zh-CN.json",
    "arcanists_zh.json": f"{KB_BASE}/lang/static/arcanists/zh-CN.json",
}

# Explicit aliases for common CN typos / ASR homophones / nicknames -> Kornblume English Name
CHAR_ALIASES: dict[str, str] = {
    "贝利尔": "Beryl",
    "贝丽尔": "Beryl",
    "beryl": "Beryl",
    "玛蒂尔达": "Matilda",
    "matilda": "Matilda",
    "执行权": "Flutterpage",
    "纸信圈": "Flutterpage",
    "纸信圈儿": "Flutterpage",
    "flutterpage": "Flutterpage",
}

# Level-up Dust & Sharpodonty totals from Kornblume src/constants/resources.ts
# Keys: (rarity_group, insight_stage) -> (Dust, Sharpodonty)
LEVEL_UP_TOTALS: dict[tuple[str, int], tuple[int, int]] = {
    ("56", 0): (27700, 15080),    # I0 Lv1 -> 30
    ("56", 1): (100200, 53100),   # I1 Lv1 -> 40
    ("56", 2): (406700, 137200),  # I2 Lv1 -> 50
    ("56", 3): (810880, 400600),  # I3 Lv1 -> 60
    ("4", 0): (20680, 11200),
    ("4", 1): (75040, 39720),
    ("4", 2): (304900, 102790),
    ("23", 0): (16620, 8900),
    ("23", 1): (60000, 31860),
    ("23", 2): (244020, 82320),
}

# Direct EN name -> M9A material ID mapping (canonical, immune to CN wording drift)
EN_TO_M9A_ID: dict[str, str] = {
    # Currencies
    "Sharpodonty": "203",
    "Dust": "205",
    # Gold (6*)
    "Fruit of Good and Evil": "111004",
    "Mistilteinn": "111005",
    "Golden Fleece": "111006",
    "Serpent Scepter": "111007",
    "Rhine Gold": "111008",
    "Roaming Terror Hut": "111009",
    # Yellow (5*)
    "Bogeyman": "110104",
    "Incorrupt Monkeypaw": "110204",
    "Wyrmling Skeleton": "110304",
    "Silver Bullet": "110404",
    "Murmur of Insanity": "110504",
    "Glimmering Mothwing Lamp": "110604",
    "Watch Core": "110704",
    "Ectoplasm Bottle": "110804",
    "Emerald Slate": "110904",
    "Platinum Ouija": "111003",
    "Red Gold Compass": "111013",
    "Rootbox Hare": "111104",
    # Purple (4*) - BalancedFarming supported
    "Biting Box": "110103",
    "Salted Mandrake": "110203",
    "Bifurcated Skeleton": "110303",
    "Holy Silver": "110403",
    "Prophetic Bird": "110503",
    "Winged Key": "110603",
    "Goose Neck": "110703",
    "Golden Grass Incense": "110803",
    "Red Lacquer Tablet": "110903",
    "Clawed Pendulum": "111002",
    "Golden Beetle": "111012",
    "Sincere Easter Egg": "111103",
    # Blue (3*)
    "Liquefied Terror": "110102",
    "Milled Magnesia": "110202",
    "Esoteric Bones": "110302",
    "Rough Silver Ingot": "110402",
    "Spell of Fortune": "110502",
    "Cicada Wings": "110602",
    "Perpetual Cog": "110702",
    "Fox Tail": "110802",
    "Pyroxene Ore": "110902",
    "Solidus": "111001",
    "Sharp Needle": "111102",
    # Green (2*)
    "Trembling Tooth": "110101",
    "Magnesia Crystal": "110201",
    "Shattered Bones": "110301",
    "Silver Ore": "110401",
    "Spell of Banishing": "110501",
    # Insight Scrolls (all 12 BalancedFarming supported)
    "Page of Mineral Wealth": "115011",
    "Scroll of Mineral Wealth": "115012",
    "Tome of Mineral Wealth": "115013",
    "Page of Starlit Ascent": "115021",
    "Scroll of Starlit Ascent": "115022",
    "Tome of Starlit Ascent": "115023",
    "Page of Plantal Vimen": "115031",
    "Scroll of Plantal Vimen": "115032",
    "Tome of Plantal Vimen": "115033",
    "Page of Beastly Thirst": "115041",
    "Scroll of Beastly Thirst": "115042",
    "Tome of Beastly Thirst": "115043",
}

# Non-stamina / Somnambulism / Euphoria-only items (cannot be farmed in BalancedFarming or regular stages)
NON_STAMINA_ITEMS = {
    "Moment of Dissonance",
    "Brief Cacophony",
    "Sonorous Knell",
    "Sinuous Howl",
    "Interlaced Shudder",
    "Hypocritical Murmur",
    "Hoarse Echo",
    "Key of Reverie",
    "Sprout of Reverie",
    "Seed of Insight",
}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _fetch_cached(filename: str, force: bool = False) -> Any:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / filename
    fresh = path.exists() and (time.time() - path.stat().st_mtime < CACHE_TTL_SEC)
    if not force and fresh:
        return json.loads(path.read_text(encoding="utf-8"))
    url = KB_FILES[filename]
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "m9a-farm-plan/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
        data = json.loads(raw)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(raw, encoding="utf-8")
        os.replace(tmp, path)
        return data
    except Exception:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        raise


class KornblumeDB:
    def __init__(self, force_refresh: bool = False):
        self.arcanists: list[dict[str, Any]] = _fetch_cached("arcanists.json", force_refresh)
        self.formulas: list[dict[str, Any]] = _fetch_cached("formulas.json", force_refresh)
        self.items: list[dict[str, Any]] = _fetch_cached("items.json", force_refresh)
        self.items_zh: dict[str, str] = _fetch_cached("items_zh.json", force_refresh)
        self.arcanists_zh: dict[str, str] = _fetch_cached("arcanists_zh.json", force_refresh)

        self.formula_by_en: dict[str, dict[str, Any]] = {f["Name"]: f for f in self.formulas}
        self.item_by_en: dict[str, dict[str, Any]] = {i["Name"]: i for i in self.items}

        # Load M9A BalancedFarming catalog & items.json
        bf_path = M9A_DIR / "data" / "combat" / "balanced_farming.json"
        self.m9a_bf: dict[str, dict[str, Any]] = json.loads(bf_path.read_text(encoding="utf-8"))
        items_path = M9A_DIR / "data" / "combat" / "items.json"
        raw_m9a_items = json.loads(items_path.read_text(encoding="utf-8"))
        self.m9a_id_to_zh: dict[str, str] = {"203": "利齿子儿", "205": "微尘"}
        for rarity_group in raw_m9a_items.values():
            for mid, info in rarity_group.items():
                self.m9a_id_to_zh[mid] = info["name"]

        # Supplement EN_TO_M9A_ID dynamically via zh name if any new item appears
        self.en_to_m9a_id: dict[str, str] = dict(EN_TO_M9A_ID)
        zh_to_m9a = {v: k for k, v in self.m9a_id_to_zh.items()}
        for item in self.items:
            en = item["Name"]
            if en not in self.en_to_m9a_id:
                zh = self.item_zh(en).replace("林娑典", "木娑典")
                if zh in zh_to_m9a:
                    self.en_to_m9a_id[en] = zh_to_m9a[zh]

    def item_zh(self, en_name: str) -> str:
        if en_name == "Dust":
            return "微尘"
        if en_name == "Sharpodonty":
            return "利齿子儿"
        mid = self.en_to_m9a_id.get(en_name)
        if mid and mid in self.m9a_id_to_zh:
            return self.m9a_id_to_zh[mid]
        return self.items_zh.get(_slug(en_name)) or self.items_zh.get(en_name.lower()) or en_name

    def char_zh(self, en_name: str) -> str:
        return self.arcanists_zh.get(_slug(en_name)) or self.arcanists_zh.get(en_name.lower()) or en_name

    def resolve_character(self, query: str) -> dict[str, Any]:
        q = query.strip()
        ql = q.lower()
        # 1. Explicit alias table
        if q in CHAR_ALIASES:
            en_target = CHAR_ALIASES[q]
            for a in self.arcanists:
                if a["Name"].lower() == en_target.lower():
                    return a
        if ql in CHAR_ALIASES:
            en_target = CHAR_ALIASES[ql]
            for a in self.arcanists:
                if a["Name"].lower() == en_target.lower():
                    return a
        # 2. Exact EN name or slug
        for a in self.arcanists:
            if a["Name"].lower() == ql or _slug(a["Name"]) == _slug(q):
                return a
        # 3. Exact CN name in arcanists_zh.json
        for a in self.arcanists:
            if self.char_zh(a["Name"]) == q:
                return a
        # 4. Partial CN / EN match
        matches = [
            a for a in self.arcanists
            if q in self.char_zh(a["Name"]) or ql in a["Name"].lower()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            names = [f"{self.char_zh(m['Name'])}({m['Name']})" for m in matches[:5]]
            raise ValueError(f"Ambiguous character '{query}': {', '.join(names)}")
        raise ValueError(f"Character not found in Kornblume: '{query}'")

    def compute_requirements(
        self,
        arcanist: dict[str, Any],
        target_insight: int = 3,
        target_level: int = 60,
        target_resonance: int = 10,
        current_insight: int = 0,
        current_resonance: int = 1,
        include_euphoria: bool = False,
    ) -> dict[str, Any]:
        rarity = int(arcanist.get("Rarity", 6))
        rgroup = "56" if rarity >= 5 else ("4" if rarity == 4 else "23")
        raw: dict[str, int] = {}

        # Level-up Dust & Sharpodonty for each insight tier from current_insight..target_insight
        # (Assumes starting at Lv1 of current_insight when current_insight == 0)
        for ins_stage in range(current_insight, target_insight + 1):
            key = (rgroup, ins_stage)
            if key in LEVEL_UP_TOTALS:
                d, s = LEVEL_UP_TOTALS[key]
                raw["Dust"] = raw.get("Dust", 0) + d
                raw["Sharpodonty"] = raw.get("Sharpodonty", 0) + s

        # Insight breakthroughs (current_insight+1 .. target_insight)
        for ins in arcanist.get("Insight") or []:
            ins_id = int(ins.get("Id", 0))
            if current_insight < ins_id <= target_insight:
                for m, q in zip(ins["Material"], ins["Quantity"]):
                    raw[m] = raw.get(m, 0) + int(q)

        # Resonance (current_resonance+1 .. target_resonance)
        for res in arcanist.get("Resonance") or []:
            res_id = int(res.get("Id", 0))
            if current_resonance < res_id <= target_resonance:
                for m, q in zip(res["Material"], res["Quantity"]):
                    raw[m] = raw.get(m, 0) + int(q)

        # Euphoria (always returned separately; only included in raw if include_euphoria=True)
        euphoria_raw: dict[str, int] = {}
        for euph in arcanist.get("Euphoria") or []:
            for m, q in zip(euph["Material"], euph["Quantity"]):
                euphoria_raw[m] = euphoria_raw.get(m, 0) + int(q)
                if include_euphoria:
                    raw[m] = raw.get(m, 0) + int(q)

        return {
            "character": {
                "id": arcanist["Id"],
                "en": arcanist["Name"],
                "zh": self.char_zh(arcanist["Name"]),
                "rarity": rarity,
                "afflatus": arcanist.get("Afflatus"),
                "has_euphoria": bool(arcanist.get("Euphoria")),
                "euphoria_count": len(arcanist.get("Euphoria") or []),
            },
            "target": {
                "insight": target_insight,
                "level": target_level,
                "resonance": target_resonance,
                "include_euphoria": include_euphoria,
            },
            "raw_materials": raw,
            "euphoria_materials": euphoria_raw,
        }

    def compute_gaps(
        self,
        raw_materials: dict[str, int],
        inventory_by_m9a_id: dict[str, int],
    ) -> dict[str, Any]:
        """Inventory-aware top-down gap solver.

        1. Subtracts existing warehouse stock of gold (6*) and yellow (5*) items FIRST.
        2. Decomposes ONLY the remaining deficit of gold/yellow craftables into purple/blue
           sub-materials + crafting Sharpodonty.
        3. Subtracts existing warehouse stock of purple, scroll, blue, green, and currency items.
        4. Splits remaining deficits into:
           - bf_targets: {m9a_id: target_stock} for M9A BalancedFarming (库存保持)
           - bf_deficits: {m9a_id: missing_qty}
           - non_bf_deficits: {en_name: {zh, m9a_id, missing, category}}
        """
        inv = {k: int(v) for k, v in inventory_by_m9a_id.items()}
        # Working copy of needs (EN name -> qty)
        needs: dict[str, int] = dict(raw_materials)

        def item_rarity(en: str) -> int:
            if en in ("Dust", "Sharpodonty"):
                return 0
            info = self.item_by_en.get(en)
            return int(info.get("Rarity", 1)) if info else 1

        # Process highest rarity first (6 -> 5 -> 4 -> 3 -> 2 -> 1 -> 0)
        # so gold/yellow items consume existing gold/yellow inventory before decomposing.
        deficits_en: dict[str, int] = {}
        while needs:
            # Pick highest-rarity remaining item
            en = max(needs.keys(), key=lambda x: (item_rarity(x), x))
            qty = needs.pop(en)
            if qty <= 0:
                continue
            mid = self.en_to_m9a_id.get(en)
            have = inv.get(mid, 0) if mid else 0
            used = min(have, qty)
            if mid and used > 0:
                inv[mid] = have - used
            rem = qty - used
            if rem <= 0:
                continue

            # If it's a craftable gold/yellow item NOT directly in BalancedFarming, decompose rem!
            in_bf = bool(mid and mid in self.m9a_bf)
            formula = self.formula_by_en.get(en)
            if (not in_bf) and formula and formula.get("Material") and item_rarity(en) >= 5:
                for sub_en, sub_q in zip(formula["Material"], formula["Quantity"]):
                    needs[sub_en] = needs.get(sub_en, 0) + int(sub_q) * rem
            else:
                deficits_en[en] = deficits_en.get(en, 0) + rem

        bf_deficits: dict[str, int] = {}
        bf_targets: dict[str, int] = {}
        non_bf_deficits: dict[str, dict[str, Any]] = {}

        for en, missing in sorted(deficits_en.items()):
            mid = self.en_to_m9a_id.get(en)
            if mid and mid in self.m9a_bf:
                cur_have = int(inventory_by_m9a_id.get(mid, 0))
                bf_deficits[mid] = missing
                bf_targets[mid] = cur_have + missing
            else:
                cat = "somnambulism_or_event" if en in NON_STAMINA_ITEMS else "blue_green_sidedrop"
                non_bf_deficits[en] = {
                    "zh": self.item_zh(en),
                    "m9a_id": mid,
                    "missing": missing,
                    "category": cat,
                }

        return {
            "bf_deficits": bf_deficits,
            "bf_targets": bf_targets,
            "non_bf_deficits": non_bf_deficits,
            "all_bf_ready": len(bf_deficits) == 0,
        }


if __name__ == "__main__":
    import sys
    db = KornblumeDB()
    for q in sys.argv[1:] or ["贝利尔", "玛蒂尔达", "执行权"]:
        a = db.resolve_character(q)
        req = db.compute_requirements(a)
        print(json.dumps(req["character"], ensure_ascii=False))

