#!/usr/bin/env python3
"""法拉拉「星穹铁道角色养成推荐」查询：角色名/别名 -> SRC 配置 ID。

用法:
  falala_lookup.py <角色名或别名> [--build N] [--inner-index N] [--json]
  falala_lookup.py --list
  falala_lookup.py --refresh

数据源: https://www.bilibilitoy.com/toy/HDvatbl2RdJhTitq/61767644354560-v124173/guide/archive.json
（法拉拉页面 https://www.bilibili.com/toy/HDvatbl2RdJhTitq/index.html 内嵌 iframe 加载的数据）
缓存: farm_plan/cache/archive.json，联网失败时回退缓存。
"""
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(HERE, "cache")
CACHE = os.path.join(CACHE_DIR, "archive.json")
URL = ("https://www.bilibilitoy.com/toy/HDvatbl2RdJhTitq/"
       "61767644354560-v124173/guide/archive.json")
MAX_AGE = 3 * 24 * 3600

# 遗器套装 -> 副本（来源：March7thAssistant assets/config/instance_drops.json）
CAVERN_DROPS = {
    "密伶之径": ["戏梦点星的伶人", "贪噬禁果的异端"],
    "观火之径": ["星如我见的领航员", "叩问天工的名冶"],
    "魔占之径": ["闪耀功勋的魔法少女", "应天涉远的卜者"],
    "隐救之径": ["再创天地的救世主", "自匿星芒的隐士"],
    "雳涌之径": ["烈阳惊雷的女武神", "恶海逐波的船长"],
    "弦歌之径": ["凯歌祝捷的英豪", "哀歌覆国的诗人"],
    "迷识之径": ["识海迷坠的学者", "重循苦旅的司铎"],
    "勇骑之径": ["荡除蠹灾的铁骑", "风举云飞的勇烈"],
    "梦潜之径": ["死水深潜的先驱", "机心戏梦的钟表匠"],
    "幽冥之径": ["毁烬焚骨的大公", "幽锁深牢的系囚"],
    "药使之径": ["宝命长存的莳者", "骇域漫游的信使"],
    "野焰之径": ["熔岩锻铸的火匠", "盗匪荒漠的废土客"],
    "圣颂之径": ["净庭教宗的圣骑士", "激奏雷电的乐队"],
    "睿治之径": ["戍卫风雪的铁卫", "繁星璀璨的天才"],
    "漂泊之径": ["云无留迹的过客", "野穗伴行的快枪手"],
    "迅拳之径": ["街头出身的拳王", "流星追迹的怪盗"],
    "霜风之径": ["密林卧雪的猎人", "晨昏交界的翔鹰"],
}
ORNAMENT_DROPS = {
    "戏剧中人": ["神的瞬息欢愉", "亚空异容所"],
    "虫虫来袭": ["坠星启航地", "寰宇生研院"],
    "鎏金追忆": ["零号关卡朋克洛德", "千星荟萃之城"],
    "西风丛中": ["永恒之地翁法罗斯", "天国@直播间"],
    "月下朱殷": ["妖精织梦的乐园", "沉欢醉饮的海隅"],
    "纷争不休": ["谧宁拾骨地", "渊思寂虑的巨树"],
    "蠹役饥肠": ["沉陆海域露莎卡", "奇想蕉乐园"],
    "永恒笑剧": ["奔狼的都蓝王朝", "劫火莲灯铸炼宫"],
    "伴你入眠": ["无主荒星茨冈尼亚", "出云显世与高天神国"],
    "天剑如雨": ["苍穹战线格拉默", "梦想之地匹诺康尼"],
    "孽果盘生": ["繁星竞技场", "折断的龙骨"],
    "百年冻土": ["筑城者的贝洛伯格", "停转的萨尔索图"],
    "温柔话语": ["泛银河商业公司", "星体差分机"],
    "浴火钢心": ["盗贼公国塔利亚", "生命的翁瓦克"],
    "坚城不倒": ["太空封印站", "不老者的仙舟"],
}


def _norm(s):
    s = (s or "").strip().lower()
    s = s.replace("•", "·").replace("・", "·")
    s = s.replace("（", "(").replace("）", ")")
    s = re.sub(r"[\s\-_]", "", s)
    return s


def load_archive(refresh=False):
    """返回 (archive_dict, source)；source 为 network 或 cache。"""
    fresh = os.path.exists(CACHE) and (time.time() - os.path.getmtime(CACHE) < MAX_AGE)
    if fresh and not refresh:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f), "cache"
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode("utf-8")
        data = json.loads(raw)
        if not isinstance(data.get("characters"), list):
            raise ValueError("archive.json missing characters")
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(raw)
        os.replace(tmp, CACHE)
        return data, "network"
    except Exception as e:
        if os.path.exists(CACHE):
            with open(CACHE, encoding="utf-8") as f:
                return json.load(f), f"cache(fallback: {e})"
        raise


def _text(node):
    if isinstance(node, str):
        return node
    if isinstance(node, list):
        return "".join(_text(x) for x in node)
    if isinstance(node, dict):
        if node.get("tag") == "img":
            return ""
        if node.get("tag") == "br":
            return "\n"
        s = "".join(_text(x) for x in node.get("children", []))
        if node.get("tag") in ("p", "h4", "h3", "div", "li"):
            s += "\n"
        return s
    return ""


def _src_maps():
    """读取本机 SRC 关键字表：中文副本名/角色名 -> SRC ID。"""
    src_root = os.path.dirname(HERE)
    if src_root not in sys.path:
        sys.path.insert(0, src_root)
    from tasks.dungeon.keywords import DungeonList
    from tasks.character.keywords import CharacterList
    cavern, ornament, chars = {}, {}, {}
    for d in DungeonList.instances.values():
        if d.name.startswith("Cavern_of_Corrosion"):
            cavern[d.cn] = d.name
        elif d.name.startswith("Divergent_Universe"):
            ornament[d.cn] = d.name
    for c in CharacterList.instances.values():
        chars[c.cn] = c.name
        chars[c.name] = c.name
    cones = {}
    try:
        from tasks.cone.keywords import Cone
        for c in Cone.instances.values():
            cones[c.cn] = c.name
    except Exception:
        pass
    return cavern, ornament, chars, cones


def _stage_for_set(set_name, drops, cn2id):
    for stage_cn, sets in drops.items():
        if set_name in sets:
            return stage_cn, cn2id.get(stage_cn)
    # 容错：包含匹配
    for stage_cn, sets in drops.items():
        for s in sets:
            if set_name and (set_name in s or s in set_name):
                return stage_cn, cn2id.get(stage_cn)
    return None, None


def _split_sets(s):
    s = re.sub(r"^[^：:]*[：:]", "", s)
    parts = re.split(r"\s*(?:>|/|、|或|\+)\s*", s)
    out = []
    for p in parts:
        p = p.strip()
        p = re.sub(r"\d+(?:魂|星魂).*$", "", p).strip()
        if p:
            out.append(p)
    return out


def parse_builds(char):
    builds = []
    for b in char.get("builds", []):
        outer, inner, cones = [], [], []
        section = None
        for line in _text(b.get("content", [])).split("\n"):
            l = line.strip()
            if not l:
                continue
            if re.match(r"^(攻略版本\s*[\d.]+\s*)?外圈", l) and ("：" in l or ":" in l):
                idx = l.find("外圈")
                outer += _split_sets(l[idx:])
                section = None
                continue
            if l.startswith("内圈") and ("：" in l or ":" in l):
                inner += _split_sets(l)
                section = None
                continue
            if l.startswith("光锥"):
                section = "cone"
                if "：" in l or ":" in l:
                    cones += _split_sets(l)
                continue
            if section == "cone" and not cones:
                cones += [x.strip() for x in re.split(r"\s*>\s*", l) if x.strip()]
                section = None
        builds.append({
            "name": b.get("name"),
            "version": b.get("version"),
            "outer_sets": outer,
            "inner_sets": inner,
            "cones": [re.sub(r"\|.*$", "", c).strip() for c in cones],
        })
    return builds


def find_character(archive, query):
    q = _norm(query)
    chars = archive["characters"]
    for c in chars:
        if _norm(c["name"]) == q:
            return c
    for c in chars:
        aliases = re.split(r"[，,、/]", c.get("aliases", "") or "")
        if any(_norm(a) == q for a in aliases if a.strip()):
            return c
    # 开拓者 名称差异：开拓者·毁灭 vs Trailblazer•毁灭
    for c in chars:
        if _norm(c["name"]).replace("开拓者", "trailblazer") == q:
            return c
    cands = [c for c in chars if q and (q in _norm(c["name"]) or _norm(c["name"]) in q)]
    if len(cands) == 1:
        return cands[0]
    if cands:
        raise KeyError(f"'{query}' 匹配到多个角色: {[c['name'] for c in cands]}")
    raise KeyError(f"法拉拉数据中找不到角色 '{query}'")


def _char_key(s):
    s = _norm(s).replace("开拓者", "trailblazer")
    s = s.replace("(", "·").replace(")", "")
    s = s.replace("★", "·")
    s = re.sub(r"[·.]", "", s)
    return s


def _src_char_id(name, chars):
    if name in chars:
        return chars[name]
    n = _char_key(name)
    for cn, cid in chars.items():
        if _char_key(cn) == n:
            return cid
    # 小黑塔 -> 黑塔
    if name.startswith("小") and name[1:] in chars:
        return chars[name[1:]]
    return None


def lookup(query, build=None, inner_index=0, refresh=False):
    archive, source = load_archive(refresh)
    ch = find_character(archive, query)
    cavern, ornament, chars, cones = _src_maps()
    builds = parse_builds(ch)
    usable = [b for b in builds if b["outer_sets"] or b["inner_sets"]]
    if not usable:
        raise ValueError(f"法拉拉没有 {ch['name']} 的遗器推荐")
    b = usable[build or 0]
    outer_opts = []
    for s in b["outer_sets"]:
        st_cn, st_id = _stage_for_set(s, CAVERN_DROPS, cavern)
        outer_opts.append({"set": s, "stage_cn": st_cn, "src_id": st_id})
    inner_opts = []
    # 同一角色不同 build 可能换内圈（如 藿藿 露莎卡/翁瓦克）：把其它 build 的内圈也列为候选
    inner_sets = list(b["inner_sets"])
    for ob in usable:
        if ob is b:
            continue
        if ob["outer_sets"][:1] == b["outer_sets"][:1]:
            for s in ob["inner_sets"]:
                if s not in inner_sets:
                    inner_sets.append(s)
    for s in inner_sets:
        st_cn, st_id = _stage_for_set(s, ORNAMENT_DROPS, ornament)
        inner_opts.append({"set": s, "stage_cn": st_cn, "src_id": st_id})
    if inner_opts and inner_index >= len(inner_opts):
        raise IndexError(f"inner-index {inner_index} 超出范围 (共 {len(inner_opts)} 个内圈候选)")
    cone_opts = [{"name": c, "src_id": cones.get(c)} for c in b["cones"]]
    return {
        "query": query,
        "name": ch["name"],
        "aliases": ch.get("aliases", ""),
        "path": ch.get("path"),
        "element": ch.get("element"),
        "role": ch.get("role"),
        "src_character": _src_char_id(ch["name"], chars),
        "source": source,
        "guide_versions": archive.get("source", {}).get("versions"),
        "builds": builds,
        "build_used": b["name"],
        "outer_options": outer_opts,
        "inner_options": inner_opts,
        "outer": outer_opts[0] if outer_opts else None,
        "inner": inner_opts[inner_index] if inner_opts else None,
        "cones": cone_opts,
    }


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if "--refresh" in argv and not args:
        _, src = load_archive(refresh=True)
        print("archive:", src)
        return 0
    archive, source = load_archive("--refresh" in argv)
    if "--list" in argv:
        for c in archive["characters"]:
            print(c["name"], "|", c.get("aliases", ""))
        return 0
    if not args:
        print(__doc__)
        return 2
    build = None
    inner_index = 0
    for i, a in enumerate(argv):
        if a == "--build":
            build = int(argv[i + 1])
        if a == "--inner-index":
            inner_index = int(argv[i + 1])
    query = args[0]
    if build is not None and "--build" in argv:
        # positional may include numbers; keep first non-number
        pass
    res = lookup(query, build=build, inner_index=inner_index)
    if "--json" in argv:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"{res['name']} (SRC: {res['src_character']}) 方案: {res['build_used']} 数据: {res['source']}")
        print("  外圈:", ", ".join(f"{o['set']} -> {o['stage_cn']} ({o['src_id']})" for o in res["outer_options"]))
        print("  内圈:", ", ".join(f"{o['set']} -> {o['stage_cn']} ({o['src_id']})" for o in res["inner_options"]))
        print("  选用内圈:", res["inner"])
        print("  光锥:", " > ".join(c["name"] for c in res["cones"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
