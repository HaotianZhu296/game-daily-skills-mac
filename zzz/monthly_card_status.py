#!/usr/bin/env python3
"""Monthly-card (monthly pass) status recorder for the game dailies.

Recording only: never touches the game, never navigates, never spends anything.

Per game it keeps, in the game's log dir:
  monthly_card.json          today's status (America/Los_Angeles calendar day)
  monthly_card_history.jsonl one line per status write
  monthly_card_account.json  last positive evidence that the account owns a monthly card

Fields of monthly_card.json:
  date, game, has_monthly_card (true/false/"unknown"), claimed (true/false/"unknown"),
  evidence, days_remaining (int or null), screenshot (path or null), updated_at

Merge rules:
  * a status recorded earlier the same day with claimed=true is never downgraded by a later
    retry that no longer shows the popup;
  * claimed=false is only written with positive evidence (never inferred from absence);
  * has_monthly_card=true sticks for the day; otherwise it is true while previously seen
    days_remaining have not run out, else "unknown".
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import sys

try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Los_Angeles")
except Exception:  # pragma: no cover
    TZ = None

UNKNOWN = "unknown"


def now():
    return dt.datetime.now(TZ) if TZ else dt.datetime.now()


def today():
    return now().strftime("%Y-%m-%d")


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _paths(d):
    return (os.path.join(d, "monthly_card.json"),
            os.path.join(d, "monthly_card_history.jsonl"),
            os.path.join(d, "monthly_card_account.json"))


def _tri(v):
    if v is True or v == "true":
        return True
    if v is False or v == "false":
        return False
    return UNKNOWN


def account_active(acct, day):
    """True if earlier positive evidence says the monthly card is still running on the given day."""
    if not acct or acct.get("has_monthly_card") is not True:
        return False
    seen = acct.get("last_seen_date")
    if not seen:
        return False
    try:
        seen_d = dt.date.fromisoformat(seen)
        day_d = dt.date.fromisoformat(day)
    except Exception:
        return False
    days = acct.get("days_remaining")
    if isinstance(days, int):
        # "N days remaining" on the seen date: treat as valid through seen + N.
        return day_d <= seen_d + dt.timedelta(days=days)
    # No day count: assume at most 30 days from the last sighting.
    return day_d <= seen_d + dt.timedelta(days=30)


def record(d, game, has=None, claimed=None, evidence="", days_remaining=None,
           screenshot=None, day=None, observed_at=None):
    os.makedirs(d, exist_ok=True)
    status_p, hist_p, acct_p = _paths(d)
    day = day or today()
    stamp = observed_at or now().strftime("%Y-%m-%d %H:%M:%S")
    prev = _load(status_p)
    if not prev or prev.get("date") != day:
        prev = {"date": day, "game": game, "has_monthly_card": UNKNOWN, "claimed": UNKNOWN,
                "evidence": "", "days_remaining": None, "screenshot": None}
    acct = _load(acct_p) or {}

    has = _tri(has) if has is not None else None
    claimed = _tri(claimed) if claimed is not None else None

    new = dict(prev)
    new["game"] = game
    # claimed
    if prev.get("claimed") is True:
        new["claimed"] = True  # keep an earlier same-day claim
        if claimed is True and evidence:
            new["evidence"] = evidence
    elif claimed is True:
        new["claimed"] = True
        new["evidence"] = evidence or prev.get("evidence", "")
    elif claimed is False:
        new["claimed"] = False
        new["evidence"] = evidence or prev.get("evidence", "")
    else:
        if not new.get("evidence") and evidence:
            new["evidence"] = evidence
    # has
    if has is True or claimed is True or prev.get("has_monthly_card") is True:
        new["has_monthly_card"] = True
    elif has is False:
        new["has_monthly_card"] = False
    elif account_active(acct, day):
        new["has_monthly_card"] = True
        if not new.get("evidence") or new.get("claimed") == UNKNOWN:
            new["evidence"] = (new.get("evidence") or "") + ("; " if new.get("evidence") else "") + \
                "monthly card seen on %s (%s days remaining then)" % (acct.get("last_seen_date"), acct.get("days_remaining"))
    else:
        new["has_monthly_card"] = prev.get("has_monthly_card", UNKNOWN)
    # days remaining
    if isinstance(days_remaining, int):
        new["days_remaining"] = days_remaining
        new.pop("days_remaining_estimated", None)
    elif new.get("days_remaining") is None and account_active(acct, day) and isinstance(acct.get("days_remaining"), int):
        try:
            est = acct["days_remaining"] - (dt.date.fromisoformat(day) - dt.date.fromisoformat(acct["last_seen_date"])).days
            new["days_remaining"] = max(est, 0)
            new["days_remaining_estimated"] = True
        except Exception:
            pass
    if screenshot and (claimed is True or has is True):
        new["screenshot"] = screenshot
    new["updated_at"] = stamp
    _save(status_p, new)
    try:
        with open(hist_p, "a", encoding="utf-8") as f:
            f.write(json.dumps(new, ensure_ascii=False) + "\n")
    except Exception:
        pass
    # account memory
    if new["has_monthly_card"] is True and (has is True or claimed is True):
        prev_days = acct.get("days_remaining") if acct.get("last_seen_date") == day else None
        acct = {"has_monthly_card": True, "last_seen_date": day,
                "days_remaining": days_remaining if isinstance(days_remaining, int) else prev_days,
                "evidence": evidence}
        _save(acct_p, acct)
    return new


# ---------------------------------------------------------------- ZZZ
ZZZ_RX = re.compile(r"received\s*today|membership\s*\d+\s*days?\s*remaining|membership", re.I)
ZZZ_DAYS_RX = re.compile(r"membership\s*(\d+)\s*days?\s*remaining", re.I)
ZZZ_RECEIVED_RX = re.compile(r"received\s*today", re.I)


def zzz_observe(d, texts, screenshot_src=None, tag=""):
    joined = " | ".join(texts)
    hits = [t for t in texts if ZZZ_RX.search(t)]
    if not hits:
        return None
    m = ZZZ_DAYS_RX.search(joined)
    days = int(m.group(1)) if m else None
    received = bool(ZZZ_RECEIVED_RX.search(joined))
    shot = None
    if screenshot_src and os.path.isfile(screenshot_src):
        shot = os.path.join(d, "monthly_card_%s.png" % today())
        try:
            shutil.copy2(screenshot_src, shot)
        except Exception:
            shot = screenshot_src
    ev = "membership popup seen%s: %s" % ((" at " + tag) if tag else "", " / ".join(h.strip() for h in hits)[:200])
    if not received:
        ev += " (no 'Received Today' text)"
    # The popup is the daily membership reward screen, so seeing it means today's reward was granted.
    return record(d, "zzz", has=True, claimed=True, evidence=ev, days_remaining=days, screenshot=shot)


def zzz_finalize(d):
    return record(d, "zzz", evidence="membership popup not seen during today's run(s) so far")


# ---------------------------------------------------------------- HSR
HSR_RX = re.compile(r"@\s*MONTHLY_CARD_(REWARD|GET_ITEM)\b")


def _hsr_log_files(log_dir, day):
    files = [os.path.join(log_dir, "daily_%s.log" % day), os.path.join(log_dir, "%s_-.txt" % day)]
    return [f for f in files if os.path.isfile(f)]


def hsr_scan(log_dir, day=None):
    day = day or today()
    found = []
    for f in _hsr_log_files(log_dir, day):
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if HSR_RX.search(line):
                        found.append(line.strip()[:160])
        except Exception:
            pass
    if found:
        return record(log_dir, "hsr", has=True, claimed=True,
                      evidence="SRC clicked the monthly card (Express Supply Pass) popup: " + found[0], day=day)
    ran = any(os.path.getsize(f) > 0 for f in _hsr_log_files(log_dir, day))
    ev = ("SRC ran today but never clicked a monthly card popup; the popup only appears on the day's first "
          "login for monthly card owners, so this proves neither absence of a monthly card nor that it was unclaimed"
          if ran else "no SRC log for today yet")
    return record(log_dir, "hsr", evidence=ev, day=day)


# ---------------------------------------------------------------- Reverse:1999
R1999_RX = re.compile(r"咆哮的一月|咆哮一月|roaring\s*month", re.I)
R1999_CLAIMED_RX = re.compile(r"已领取|claimed|received", re.I)
R1999_DAYS_RX = re.compile(r"(?:剩余|remaining)\D{0,6}(\d+)\s*(?:天|days?)", re.I)


def r1999_check_text(d, text, screenshot_src=None, source=""):
    if not text or not R1999_RX.search(text):
        return None
    m = R1999_RX.search(text)
    snippet = text[max(0, m.start() - 60): m.end() + 80].replace("\n", " ")
    dm = R1999_DAYS_RX.search(text)
    days = int(dm.group(1)) if dm else None
    claimed = True if R1999_CLAIMED_RX.search(snippet) else UNKNOWN
    shot = None
    if screenshot_src and os.path.isfile(screenshot_src):
        shot = os.path.join(d, "monthly_card_%s.png" % today())
        try:
            shutil.copy2(screenshot_src, shot)
        except Exception:
            shot = screenshot_src
    return record(d, "r1999", has=True, claimed=claimed,
                  evidence="Roaring Month text seen%s: %s" % ((" in " + source) if source else "", snippet),
                  days_remaining=days, screenshot=shot)


def r1999_scan(log_dir, ocr_file=None, screenshot_src=None, day=None):
    day = day or today()
    res = None
    if ocr_file and os.path.isfile(ocr_file):
        try:
            res = r1999_check_text(log_dir, open(ocr_file, encoding="utf-8", errors="replace").read(),
                                   screenshot_src, "login screen OCR")
        except Exception:
            pass
    ymd = day.replace("-", "")
    files = [os.path.join(log_dir, "daily-%s.log" % ymd)] + sorted(glob.glob(os.path.join(log_dir, "mfaa-%s*.log" % ymd)))
    for f in files:
        if not os.path.isfile(f):
            continue
        try:
            r = r1999_check_text(log_dir, open(f, encoding="utf-8", errors="replace").read(), None, os.path.basename(f))
            res = r or res
        except Exception:
            pass
    if res:
        return res
    return record(log_dir, "r1999", day=day,
                  evidence="no Roaring Month (monthly pass) text seen in today's login screens or M9A logs; "
                           "1999 monthly pass status is not observable without opening the Bank, so it stays unknown")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["zzz-observe", "zzz-finalize", "hsr-scan", "r1999-scan", "r1999-ocr", "show"])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--texts", default=None, help="JSON list of OCR texts")
    ap.add_argument("--screenshot", default=None)
    ap.add_argument("--ocr-file", default=None)
    ap.add_argument("--tag", default="")
    ap.add_argument("--day", default=None)
    a = ap.parse_args()
    try:
        out = None
        if a.cmd == "zzz-observe":
            out = zzz_observe(a.dir, json.loads(a.texts or "[]"), a.screenshot, a.tag)
        elif a.cmd == "zzz-finalize":
            out = zzz_finalize(a.dir)
        elif a.cmd == "hsr-scan":
            out = hsr_scan(a.dir, a.day)
        elif a.cmd in ("r1999-scan", "r1999-ocr"):
            out = r1999_scan(a.dir, a.ocr_file, a.screenshot, a.day)
        else:
            out = _load(_paths(a.dir)[0])
        if out is not None and a.cmd == "show":
            print(json.dumps(out, ensure_ascii=False))
    except Exception as e:  # recording must never break the daily
        print("monthly_card_status: ignored error: %s" % e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
