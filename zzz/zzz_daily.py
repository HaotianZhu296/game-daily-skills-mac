#!/usr/bin/env python3
"""
Zenless Zone Zero (Global / America, com.HoYoverse.Nap) macOS MuMuPlayer Pro Auto-Daily.
Runs headlessly via ADB + macOS Vision OCR (~/M9A/ocr) at 1280x720.
Safety: NEVER spends Polychrome or Monochrome on Battery, Levels, or Signal Search.
"""
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

ADB = os.environ.get(
    "ADB",
    "/Applications/MuMuPlayer Pro.app/Contents/MacOS/MuMu Android Device.app/Contents/MacOS/tools/adb",
)
SERIAL = os.environ.get("ADB_SERIAL", "127.0.0.1:26624")
OCR_BIN = os.path.expanduser(os.environ.get("OCR_BIN", "~/M9A/ocr"))
PKG = "com.HoYoverse.Nap"
TMP_DIR = os.path.expanduser("~/BotTemp/zzz_daily")
os.makedirs(TMP_DIR, exist_ok=True)

W, H = 1280, 720


@dataclass
class OcrBox:
    x: float
    y: float
    w: float
    h: float
    text: str

    @property
    def cx(self) -> int:
        return int((self.x + self.w / 2.0) * W)

    @property
    def cy(self) -> int:
        return int((self.y + self.h / 2.0) * H)


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] [zzz_daily] {msg}", flush=True)


def adb(*args: str, timeout: int = 20, capture_bytes: bool = False):
    cmd = [ADB, "-s", SERIAL, *args]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    if capture_bytes:
        return res.stdout
    return res.stdout.decode("utf-8", errors="replace").strip()


def tap(x: int, y: int, wait: float = 1.2) -> None:
    adb("shell", "input", "tap", str(int(x)), str(int(y)))
    if wait > 0:
        time.sleep(wait)


def swipe(x1: int, y1: int, x2: int, y2: int, dur_ms: int = 300, wait: float = 1.2) -> None:
    adb("shell", "input", "swipe", str(int(x1)), str(int(y1)), str(int(x2)), str(int(y2)), str(int(dur_ms)))
    if wait > 0:
        time.sleep(wait)


def screencap_ocr(tag: str = "screen") -> List[OcrBox]:
    path = os.path.join(TMP_DIR, f"{tag}.png")
    data = adb("exec-out", "screencap", "-p", capture_bytes=True)
    if not data or len(data) < 1000:
        raise RuntimeError(f"Empty screencap ({len(data) if data else 0} bytes)")
    with open(path, "wb") as f:
        f.write(data)
    res = subprocess.run([OCR_BIN, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
    out = res.stdout.decode("utf-8", errors="replace")
    boxes: List[OcrBox] = []
    for line in out.splitlines():
        parts = line.strip().split(None, 4)
        if len(parts) == 5:
            try:
                boxes.append(OcrBox(float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3]), parts[4]))
            except ValueError:
                continue
    return boxes


def find_boxes(boxes: List[OcrBox], pattern: str, x_range=(0.0, 1.0), y_range=(0.0, 1.0)) -> List[OcrBox]:
    rx = re.compile(pattern, re.IGNORECASE)
    out = []
    for b in boxes:
        if x_range[0] <= b.x <= x_range[1] and y_range[0] <= b.y <= y_range[1]:
            if rx.search(b.text):
                out.append(b)
    return out


def has_text(boxes: List[OcrBox], pattern: str, x_range=(0.0, 1.0), y_range=(0.0, 1.0)) -> bool:
    return len(find_boxes(boxes, pattern, x_range, y_range)) > 0


def guard_no_polychrome_spend(boxes: List[OcrBox]) -> bool:
    """Returns True if a Polychrome/Monochrome spending confirmation modal was detected and dismissed."""
    joined = " ".join(b.text for b in boxes)
    has_cancel = len(find_boxes(boxes, r"^cancel$", y_range=(0.45, 0.95))) > 0
    has_confirm = len(find_boxes(boxes, r"^(confirm|exchange|purchase|buy)$", y_range=(0.45, 0.95))) > 0
    if has_cancel and has_confirm and re.search(r"(polychrome|monochrome|battery\s+charge|ether\s+battery)", joined, re.I):
        log("SAFETY GUARD: Detected Polychrome/Monochrome spend modal -> cancelling!")
        cancel = find_boxes(boxes, r"^cancel$", y_range=(0.45, 0.95))
        tap(cancel[0].cx, cancel[0].cy, 1.5)
        return True
    return False


def is_overworld(boxes: List[OcrBox]) -> bool:
    return (
        has_text(boxes, r"(New Eridu|Morning|Afternoon|Evening|Midnight|Mon\.|Tue\.|Wed\.|Thu\.|Fri\.|Sat\.|Sun\.)", (0.05, 0.25), (0.02, 0.14))
        and not has_text(boxes, r"(Errands|Signal Shop|Level Rewards|Three-Tile|Video Store Management|Mail)", (0.0, 1.0), (0.0, 0.98))
    )


MEMBERSHIP_RX = r"received\s*today|membership\s*\d+\s*days?\s*remaining|membership"
MEMBERSHIP_STATUS_DIR = os.path.expanduser("~/ZZZDaily/log")


def record_membership_status(boxes: List[OcrBox], tag: str) -> None:
    """Record monthly-card (Inter-Knot Membership) status for today. Recording only; never raises."""
    try:
        if not find_boxes(boxes, MEMBERSHIP_RX, (0.2, 0.8), (0.3, 0.75)):
            return
        helper = os.path.join(os.path.dirname(os.path.abspath(__file__)), "monthly_card_status.py")
        subprocess.run(
            [sys.executable or "python3", helper, "zzz-observe", "--dir", MEMBERSHIP_STATUS_DIR,
             "--texts", json.dumps([b.text for b in boxes]),
             "--screenshot", os.path.join(TMP_DIR, f"{tag}.png"), "--tag", tag],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
        )
        log(f"Membership status recorded -> {MEMBERSHIP_STATUS_DIR}/monthly_card.json")
    except Exception as e:
        log(f"Membership status recording skipped: {e}")


def dismiss_membership_popup(boxes: List[OcrBox], tag: str = "check_ow") -> bool:
    """Inter-Knot Membership daily reward popup ('+ Received Today', 'Membership N days remaining').

    OneDragon's enter_game clicks the popup text itself ('今日到账') to dismiss it.
    The reward is granted automatically, so clicking it never spends anything.
    Returns True if the popup was detected and tapped.
    """
    hits = find_boxes(boxes, MEMBERSHIP_RX, (0.2, 0.8), (0.3, 0.75))
    if not hits:
        return False
    record_membership_status(boxes, tag)
    log(f"Membership daily reward popup ('{hits[0].text}') -> tapping it to dismiss")
    tap(hits[0].cx, hits[0].cy, 2.0)
    return True


SURPRISE_SHELF_RX = r"card\s+exchange|claim one .*surprise box"
SURPRISE_OPENED_RX = r"surprise box to check|check today.?s card"


def surprise_box_state(boxes: List[OcrBox]) -> Optional[str]:
    """'shelf' = Mr. Roar surprise box shelf (has a back arrow), 'opened' = a box was
    opened and waits for a tap to reveal today's card, None = neither."""
    if has_text(boxes, SURPRISE_OPENED_RX):
        return "opened"
    if has_text(boxes, SURPRISE_SHELF_RX):
        return "shelf"
    return None


def ensure_overworld(max_steps: int = 8) -> bool:
    for _ in range(max_steps):
        boxes = screencap_ocr("check_ow")
        if is_overworld(boxes):
            return True
        # 2026-12-23: the opened surprise box (2026-12-22 08:40, 2026-12-23 05:40) has no
        # back arrow, so tapping (90, 42) never left it and the Errands claim step that
        # followed could not see the Errands screen (engagement None, rewards unclaimed).
        sb = surprise_box_state(boxes)
        if sb == "opened":
            log("Opened surprise box waiting for reveal -> tapping the box (640, 330)")
            tap(640, 330, 3.0)
            b2 = screencap_ocr("surprise_reveal")
            conf = find_boxes(b2, r"^confirm$", (0.35, 0.75), (0.55, 0.90))
            if conf:
                tap(conf[0].cx, conf[0].cy, 2.0)
            continue
        if sb == "shelf":
            log("Surprise box shelf -> back arrow (90, 42)")
            tap(90, 42, 1.8)
            continue
        if guard_no_polychrome_spend(boxes):
            continue
        if dismiss_membership_popup(boxes):
            continue
        if has_text(boxes, r"(Errands|Primer|Training)", (0.3, 0.85), (0.08, 0.20)):
            tap(1208, 165, 1.5)
            continue
        coffee_no = find_boxes(boxes, r"no,\s*thanks", (0.45, 0.98), (0.50, 0.75))
        if coffee_no and has_text(boxes, r"Tin Master"):
            log("Leaving Tin Master menu -> No, thanks")
            tap(coffee_no[0].cx, coffee_no[0].cy, 1.8)
            continue
        not_now = find_boxes(boxes, r"not\s*now", (0.45, 0.98), (0.42, 0.75))
        if not_now and has_text(boxes, r"(business performance|today.?s stats|video store)"):
            log("Dismissing video store stats prompt -> Not now")
            tap(not_now[0].cx, not_now[0].cy, 1.8)
            continue
        conf = find_boxes(boxes, r"^confirm$", (0.35, 0.75), (0.55, 0.90))
        if conf:
            tap(conf[0].cx, conf[0].cy, 1.5)
            continue
        tap(90, 42, 1.5)
    return is_overworld(screencap_ocr("check_ow_final"))


def launch_and_enter_game(timeout_s: int = 240) -> bool:
    focus = adb("shell", "dumpsys", "window", "displays")
    if PKG not in focus:
        log(f"Launching {PKG}...")
        adb("shell", "monkey", "-p", PKG, "-c", "android.intent.category.LAUNCHER", "1")
        time.sleep(8)

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        boxes = screencap_ocr("launch")
        if is_overworld(boxes):
            log("In New Eridu overworld.")
            return True
        if guard_no_polychrome_spend(boxes):
            continue

        if has_text(boxes, r"(Compiling|Downloading|Verifying|Checking\s+for\s+updates|Loading|Decompressing)"):
            conf = find_boxes(boxes, r"^(confirm|download|retry)$", (0.3, 0.8), (0.5, 0.9))
            if conf:
                log(f"Tapping update prompt: {conf[0].text}")
                tap(conf[0].cx, conf[0].cy, 3.0)
            else:
                log("Waiting for loading / shader compilation...")
                time.sleep(5)
            continue

        if has_text(boxes, r"(Press to Play|Tap to Enter|Click to Start|Start Game)"):
            log("Title screen detected -> tapping to enter game...")
            tap(640, 400, 6.0)
            continue

        claim = find_boxes(boxes, r"^(claim|claim all|confirm|ok|collect)$", (0.2, 0.85), (0.5, 0.95))
        if claim:
            log(f"Dismissing/claiming login popup: {claim[0].text}")
            tap(claim[0].cx, claim[0].cy, 2.0)
            continue

        if dismiss_membership_popup(boxes, "launch"):
            continue

        if has_text(boxes, r"(Notice|Announcement|Monthly|Check-In|Rewards|Obtained|Tap anywhere|Click anywhere)"):
            tap(640, 660, 2.0)
            continue

        # If already logged in (UID visible) and on any in-game menu, back out to overworld
        if has_text(boxes, r"UID:", (0.75, 1.0), (0.90, 1.0)):
            log("In-game menu detected (UID visible) -> backing out to overworld...")
            tap(90, 42, 1.8)
            continue

        time.sleep(3)

    boxes = screencap_ocr("launch_timeout")
    record_membership_status(boxes, "launch_timeout")
    return is_overworld(boxes)


def save_banner_screenshot(boxes: List[OcrBox]) -> None:
    """Keep today's Signal Search (banner) screenshot as ~/ZZZDaily/log/banner-YYYYMMDD.png.

    Uses the frame already captured for the Polychrome reading; no extra taps.
    Only saves when the frame looks like the Signal Search screen. Never raises.
    """
    try:
        import shutil
        if not has_text(boxes, r"signal\s*search|details|custom\s*search"):
            log("BANNER_SKIP not_on_signal_search")
            return
        dst_dir = os.path.expanduser("~/ZZZDaily/log")
        os.makedirs(dst_dir, exist_ok=True)
        dst = os.path.join(dst_dir, "banner-" + time.strftime("%Y%m%d") + ".png")
        shutil.copyfile(os.path.join(TMP_DIR, "polychrome.png"), dst + ".tmp.png")
        os.replace(dst + ".tmp.png", dst)
        log(f"BANNER_SAVED {dst}")
    except Exception as e:
        log(f"BANNER_SKIP error={e}")


def read_polychrome() -> Optional[int]:
    """Reads Polychrome from Signal Search top bar (00000074 format). NEVER touches pull buttons."""
    if not ensure_overworld():
        return None
    tap(1048, 60, 2.8)
    boxes = screencap_ocr("polychrome")
    save_banner_screenshot(boxes)
    poly: Optional[int] = None
    cands = [b for b in boxes if 0.62 <= b.x <= 0.78 and 0.02 <= b.y <= 0.10]
    for b in cands:
        m = re.search(r"(\d{1,8})", b.text.replace(",", "").replace(" ", ""))
        if m:
            poly = int(m.group(1))
            break
    tap(90, 42, 2.0)
    ensure_overworld(3)
    log(f"OCR Polychrome = {poly}")
    return poly


def open_compendium_errands() -> Tuple[Optional[str], List[OcrBox]]:
    ensure_overworld(4)
    tap(900, 60, 2.2)
    boxes0 = screencap_ocr("compendium_open")
    battery = None
    for b in boxes0:
        if 0.68 <= b.x <= 0.84 and 0.02 <= b.y <= 0.10:
            m = re.search(r"(\d+\s*/\s*\d+)", b.text)
            if m:
                battery = m.group(1).replace(" ", "")
                break
    err_tab = find_boxes(boxes0, r"^errands$", (0.4, 0.65), (0.08, 0.20))
    if err_tab:
        tap(err_tab[0].cx, err_tab[0].cy, 1.5)
    else:
        tap(658, 108, 1.5)
    boxes = screencap_ocr("errands_tab")
    if battery is None:
        for b in boxes:
            if 0.68 <= b.x <= 0.84 and 0.02 <= b.y <= 0.10:
                m = re.search(r"(\d+\s*/\s*\d+)", b.text)
                if m:
                    battery = m.group(1).replace(" ", "")
                    break
    return battery, boxes


MILESTONE_CENTERS = ((490, 100), (684, 200), (878, 300), (1072, 400))


def milestone_green_ratios(path: str) -> Optional[List[float]]:
    """Fraction of green pixels around each engagement milestone icon (100/200/300/400)."""
    helper = os.path.expanduser("~/M9A/python/bin/python3")
    if not os.path.exists(helper):
        return None
    code = (
        "import sys\n"
        "from PIL import Image\n"
        "im = Image.open(sys.argv[1]).convert('RGB')\n"
        "out = []\n"
        "for cx in (490, 684, 878, 1072):\n"
        "    g = n = 0\n"
        "    for x in range(cx - 22, cx + 23):\n"
        "        for y in range(166, 211):\n"
        "            r, gg, b = im.getpixel((x, y)); n += 1\n"
        "            if gg > 140 and gg > r + 40 and gg > b + 25: g += 1\n"
        "    out.append('%.3f' % (g / n))\n"
        "print(' '.join(out))\n"
    )
    try:
        res = subprocess.run([helper, "-c", code, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        vals = [float(v) for v in res.stdout.decode().split()]
        return vals if len(vals) == 4 else None
    except Exception as e:
        log(f"milestone colour check failed: {e}")
        return None


def read_engagement_state(tag: str) -> Tuple[Optional[int], dict]:
    """Actual engagement judged from the milestone icons on the Errands screen.

    The number next to 'Max Engagement Today' is the daily cap (400), not the
    current engagement, so it must not be used. A milestone icon turns green
    once that threshold is reached/claimed.
    Returns (engagement_lower_bound, {milestone: reached_bool}).
    """
    boxes = screencap_ocr(tag)
    if not has_text(boxes, r"engagement", (0.10, 0.40), (0.18, 0.30)):
        return None, {}
    ratios = milestone_green_ratios(os.path.join(TMP_DIR, f"{tag}.png"))
    if ratios is None:
        return None, {}
    state = {m: ratios[i] > 0.12 for i, (_, m) in enumerate(MILESTONE_CENTERS)}
    reached = [m for m, ok in state.items() if ok]
    pts = max(reached) if reached else 0
    log(f"Engagement milestones {state} -> engagement >= {pts} (green ratios {ratios})")
    return pts, state


def scan_errand_cards() -> dict:
    """Swipe through the Errands cards and record Progress x/y for known dailies."""
    result: dict = {}
    keys = {
        "video_store": r"open the video|video\s*store for",
        "coffee": r"coffee",
        "scratch_or_surprise": r"scratch|surprise|divination",
        "login": r"log in",
        "hollow_zero": r"hollow zero|withered|periodic",
    }
    for attempt in range(4):
        boxes = screencap_ocr(f"errands_verify_{attempt}")
        for name, rx in keys.items():
            if name in result:
                continue
            cards = find_boxes(boxes, rx, (0.15, 0.95), (0.42, 0.66))
            if not cards:
                continue
            cx = cards[0].x
            prog = find_boxes(boxes, r"progress", (max(0.0, cx - 0.06), cx + 0.10), (0.37, 0.43))
            txt = " ".join(b.text for b in prog)
            m = re.search(r"(\d)\s*/\s*(\d)", txt)
            if m:
                result[name] = f"{m.group(1)}/{m.group(2)}"
            elif prog:
                result[name] = txt.strip()
        if len(result) >= len(keys):
            break
        # alternate directions so both ends of the card row get scanned
        if attempt % 2 == 0:
            swipe(1050, 450, 550, 450, 300, 1.5)
        else:
            swipe(550, 450, 1050, 450, 300, 1.5)
    # rewind to the start of the row
    for _ in range(2):
        swipe(550, 450, 1050, 450, 300, 1.0)
    log(f"Errand card progress: {result}")
    return result


def find_errand_card_and_go(keyword_regex: str) -> Tuple[bool, bool]:
    for attempt in range(4):
        boxes = screencap_ocr(f"errands_scan_{attempt}")
        # Exclude left-side Ridu Weekly summary card when it is still visible
        min_x = 0.40 if has_text(boxes, r"(Recommended Tasks|Ridu Weekly|Time Left This Cycle)", (0.15, 0.40), (0.35, 0.88)) else 0.15
        matches = find_boxes(boxes, keyword_regex, (min_x, 0.92), (0.38, 0.56))
        if matches:
            card = matches[0]
            prog = find_boxes(boxes, r"1\s*/\s*1|progress:\s*1\b", (max(0.0, card.x - 0.04), card.x + 0.12), (0.37, 0.44))
            if prog:
                log(f"Errand matching '{keyword_regex}' already Progress 1/1 -> skipping.")
                return True, True
            go_x = min(int((card.x + 0.125) * W), 1180)
            log(f"Errand matching '{keyword_regex}' at x={card.x:.3f} -> tapping '>' at ({go_x}, 595)")
            tap(go_x, 595, 6.0)
            return True, False
        swipe(1050, 450, 550, 450, 300, 1.5)
    return False, False


def do_video_store() -> str:
    log("=== Task: Video Store ===")
    _, _ = open_compendium_errands()
    found, done = find_errand_card_and_go(r"(open the video|video store)")
    if not found:
        ensure_overworld()
        return "not_found"
    if done:
        ensure_overworld()
        return "already_done"

    tap(1015, 540, 2.5)
    opened = False
    tapes_done = False
    for step in range(24):
        boxes = screencap_ocr(f"vs_{step}")
        if guard_no_polychrome_spend(boxes):
            break

        # "Yesterday's Account" revenue popup: close it with its X (top-right of the
        # popup). Closing it leads to the Video Store Management screen where the
        # store can be opened for business. Tapping the middle does nothing.
        if has_text(boxes, r"yesterday.?s (account|traffic|total revenue)"):
            log("Yesterday's Account popup -> closing with X (977, 110)")
            tap(977, 110, 2.2)
            continue

        # Ninne: "Wanna check today's stats?" -> View Business Performance
        perf_choice = find_boxes(boxes, r"view business performance", (0.45, 0.98), (0.42, 0.62))
        if perf_choice and has_text(boxes, r"not\s*now"):
            log("Ninne stats prompt -> tapping View Business Performance")
            tap(perf_choice[0].cx, perf_choice[0].cy, 2.2)
            continue

        # Open pressed while shelves are empty -> dismiss and stock tapes first.
        if has_text(boxes, r"not in stock"):
            log("'Videotape not in stock' -> Confirm, will stock tapes")
            conf = find_boxes(boxes, r"^confirm$", (0.3, 0.8), (0.5, 0.75))
            tap(conf[0].cx if conf else 664, conf[0].cy if conf else 436, 2.0)
            continue

        # Success dialogs seen: "prosperous store opening" and (2026-12-23) "Operating with integrity, every Denny counts!"
        if has_text(boxes, r"prosperous store opening|prosperous|operating with integrity|every denny counts"):
            log("Video store confirmed open!")
            conf = find_boxes(boxes, r"^confirm$", (0.3, 0.8), (0.5, 0.75))
            tap(conf[0].cx if conf else 640, conf[0].cy if conf else 420, 2.5)
            opened = True
            break

        if has_text(boxes, r"ready to open shop"):
            conf = find_boxes(boxes, r"^confirm$", (0.45, 0.8), (0.5, 0.75))
            log("Are you ready to open shop? -> Confirm")
            tap(conf[0].cx if conf else 740, conf[0].cy if conf else 420, 2.5)
            continue

        # Promoter selection screen
        # OCR splits the bottom-left label into separate "Select" / "Promoter" boxes.
        promoter_screen = has_text(boxes, r"select\s*promoter", (0.0, 0.3), (0.85, 0.98)) or (
            has_text(boxes, r"^select$", (0.0, 0.3), (0.88, 0.98)) and has_text(boxes, r"^promoter$", (0.0, 0.3), (0.90, 0.99)))
        if promoter_screen and has_text(boxes, r"promotion style|happy"):
            log("Promoter selection -> picking Norma, Confirm")
            tap(410, 220, 1.2)
            conf = find_boxes(boxes, r"^confirm$", (0.6, 0.98), (0.85, 0.98))
            tap(conf[0].cx if conf else 1085, conf[0].cy if conf else 678, 2.0)
            continue

        # Videotape picker
        rec = find_boxes(boxes, r"recommended\s*tapes|^recommended$", (0.4, 0.95), (0.85, 0.98))
        if not rec and has_text(boxes, r"pick out matching|videotapes", (0.0, 0.3), (0.88, 0.99)):
            rec = find_boxes(boxes, r"^tapes$", (0.4, 0.95), (0.90, 0.99))
        if rec:
            if not tapes_done:
                log("Videotape picker -> Recommended Tapes")
                tap(rec[0].cx, rec[0].cy, 1.8)
                tapes_done = True
                boxes2 = screencap_ocr("vs_after_rec")
                add = find_boxes(boxes2, r"^(add|confirm)$", (0.7, 0.98), (0.85, 0.98))
                tap(add[0].cx if add else 1120, add[0].cy if add else 678, 2.2)
            else:
                add = find_boxes(boxes, r"^(add|confirm)$", (0.7, 0.98), (0.85, 0.98))
                tap(add[0].cx if add else 1120, add[0].cy if add else 678, 2.2)
            continue

        # Video Store Management screen
        if has_text(boxes, r"business", (0.55, 0.75), (0.0, 0.08)) or has_text(boxes, r"select\s*promoter|no inquiries"):
            # OCR splits the label into separate "Select" / "Promoter" boxes, so check both.
            if has_text(boxes, r"select\s*promoter", (0.3, 0.6), (0.45, 0.62)) or (
                    has_text(boxes, r"^select$", (0.36, 0.52), (0.50, 0.56))
                    and has_text(boxes, r"^promoter$", (0.36, 0.52), (0.53, 0.60))):
                log("Management: no promoter -> Select Promoter")
                tap(575, 505, 2.0)
                continue
            # Once a promoter is set, the big EMPTY label is replaced by the promoter's
            # comment panel, so empty tape slots are detected by their "+" buttons
            # (OneDragon clicks the videotape entry area, pc x 1106-1270 -> ~750 @1280).
            empty_slots = find_boxes(boxes, r"^\+$", (0.50, 0.95), (0.60, 0.78))
            if has_text(boxes, r"emp.?y", (0.3, 0.95), (0.30, 0.45)) or empty_slots:
                log(f"Management: empty shelf ({len(empty_slots)} empty slot buttons) -> opening videotape slot")
                plus = empty_slots
                if plus:
                    tap(plus[0].cx, plus[0].cy, 2.0)
                else:
                    tap(750, 505, 2.0)
                continue
            open_btn = find_boxes(boxes, r"^open$", (0.7, 0.98), (0.84, 0.96))
            if open_btn:
                log("Management: tapping Open")
                tap(open_btn[0].cx, open_btn[0].cy, 2.2)
                continue
            log("Management screen without Open button -> store may already be open")
            tap(90, 42, 1.8)
            break

        # Unknown screen: advance dialogue
        tap(640, 620, 1.8)

    ensure_overworld()

    # Verify from the Errands card instead of assuming success.
    _, _ = open_compendium_errands()
    cards = scan_errand_cards()
    ensure_overworld()
    prog = cards.get("video_store")
    if prog and prog.startswith("1/"):
        return "completed" if opened or prog else "completed"
    if prog is None and opened:
        return "completed_unverified"
    log(f"Video store errand still not done (progress={prog}, opened={opened})")
    return "incomplete"


def do_coffee() -> str:
    log("=== Task: Coff Cafe ===")
    _, _ = open_compendium_errands()
    found, done = find_errand_card_and_go(r"coffee")
    if not found:
        ensure_overworld()
        return "not_found"
    if done:
        ensure_overworld()
        return "already_done"

    tap(1015, 540, 2.5)
    for step in range(8):
        boxes = screencap_ocr(f"coffee_{step}")
        if guard_no_polychrome_spend(boxes):
            break
        if has_text(boxes, r"already had a drink|don't overdo it"):
            log("Tin Master says already had a drink today -> exiting dialogue.")
            tap(640, 600, 1.5)
            tap(640, 600, 1.5)
            ensure_overworld()
            return "already_done"
        order = find_boxes(boxes, r"^(order|drink|confirm)$", (0.55, 0.96), (0.72, 0.96))
        if order:
            log(f"Ordering free daily coffee: {order[0].text}")
            tap(order[0].cx, order[0].cy, 3.5)
            tap(640, 600, 2.0)
            tap(640, 600, 1.5)
            break
        drink = find_boxes(boxes, r"fresh-brewed black tea|black tea", (0.45, 0.98), (0.40, 0.70))
        if drink:
            log(f"Ordering daily coffee: {drink[0].text}")
            tap(drink[0].cx, drink[0].cy, 2.5)
            continue
        if has_text(boxes, r"Tin Master"):
            tap(640, 600, 1.8)
            continue
        break

    ensure_overworld()
    return "completed"


def do_scratch_or_surprise() -> str:
    log("=== Task: Scratch Card / Surprise Box ===")
    _, _ = open_compendium_errands()
    found, done = find_errand_card_and_go(r"(scratch|surprise|divination|fortune)")
    if not found:
        ensure_overworld()
        return "not_found"
    if done:
        ensure_overworld()
        return "already_done"

    tap(1015, 540, 2.5)
    for step in range(6):
        boxes = screencap_ocr(f"scratch_{step}")
        if guard_no_polychrome_spend(boxes):
            break
        if has_text(boxes, r"already claimed|come back tomorrow"):
            log("Daily surprise box / scratch card already claimed today.")
            tap(90, 42, 1.5)
            ensure_overworld()
            return "already_done"
        if has_text(boxes, r"card\s+exchange"):
            log("Mr. Roar Surprise Box UI -> tapping box (735, 325)...")
            tap(735, 325, 3.5)
            for _ in range(6):
                b2 = screencap_ocr("surprise_reveal")
                conf = find_boxes(b2, r"^confirm$", (0.35, 0.75), (0.55, 0.90))
                if conf:
                    log("Mr. Roar Surprise Box reveal -> Confirm")
                    tap(conf[0].cx, conf[0].cy, 2.0)
                    continue
                if has_text(b2, SURPRISE_OPENED_RX):
                    # Opened box still asks for a tap to reveal the card.
                    log("Opened surprise box -> tapping it to reveal today's card")
                    tap(640, 330, 3.0)
                    continue
                if has_text(b2, r"card\s+exchange|already claimed|come back tomorrow"):
                    break
                if is_overworld(b2):
                    break
                tap(640, 615, 1.8)
            if surprise_box_state(screencap_ocr("surprise_after")) == "shelf":
                tap(90, 42, 1.5)
            break
        if has_text(boxes, r"scratch"):
            log("Howl's Scratch Card -> swiping to scratch...")
            for y in (340, 380, 420):
                swipe(470, y, 810, y, 350, 0.4)
            time.sleep(2.0)
            tap(640, 620, 2.0)
            tap(90, 42, 1.5)
            break
        choice = find_boxes(boxes, r"(scratch\s+card|surprise\s+box|wake|howl)", (0.55, 0.95), (0.35, 0.85))
        if choice:
            tap(choice[0].cx, choice[0].cy, 2.0)
            continue
        tap(640, 600, 1.8)

    ensure_overworld()
    return "completed"


def claim_errands_and_ridu_weekly() -> Optional[int]:
    log("=== Task: Claim Daily Errands (400 pts) & Ridu Weekly ===")
    boxes = []
    pts = None
    for attempt in range(3):
        _, boxes = open_compendium_errands()
        pts, _ = read_engagement_state("errands_engagement")
        if pts is not None:
            break
        log(f"Errands screen not ready (attempt {attempt + 1}/3), returning to overworld and retrying...")
        ensure_overworld(6)
    log(f"Current Errands Engagement (from milestones) = {pts}")
    # Tap rightmost milestone first (claims all reached milestones at once), then sweep others,
    # dismissing any reward popup after each tap.
    for x in (1070, 880, 685, 490):
        tap(x, 190, 1.2)
        tap(640, 650, 0.8)
    rw = find_boxes(boxes, r"ridu\s+weekly", (0.15, 0.40), (0.75, 0.90))
    if rw:
        tap(rw[0].cx, rw[0].cy, 2.0)
        rw_boxes = screencap_ocr("ridu_weekly")
        claim = find_boxes(rw_boxes, r"^(claim|claim all)$", (0.5, 0.98), (0.7, 0.95))
        if claim:
            log(f"Claiming Ridu Weekly: {claim[0].text}")
            tap(claim[0].cx, claim[0].cy, 1.8)
            tap(640, 650, 1.0)
        tap(90, 42, 1.5)
    pts_after, _ = read_engagement_state("errands_after")
    if pts_after is None:
        pts_after = pts
    tap(1208, 165, 1.5)
    ensure_overworld(3)
    return pts_after


def claim_mail_and_city_fund() -> Tuple[str, str]:
    log("=== Task: Mail & New Eridu City Fund ===")
    ensure_overworld(4)
    tap(105, 62, 2.0)

    # 1. Mail
    tap(300, 645, 2.0)
    m_boxes = screencap_ocr("mail_screen")
    mail_status = "checked"
    claim_mail = find_boxes(m_boxes, r"claim\s+al", (0.02, 0.25), (0.85, 0.98))
    if claim_mail:
        tap(claim_mail[0].cx, claim_mail[0].cy, 1.5)
        tap(640, 650, 1.0)
        mail_status = "claimed_all"
    tap(90, 42, 1.5)

    # 2. New Eridu City Fund (FREE rewards & Expansion Tasks ONLY)
    tap(1070, 645, 2.2)
    cf_status = "checked"
    tap(935, 42, 1.8)
    cf_tasks = screencap_ocr("city_fund_tasks")
    if not guard_no_polychrome_spend(cf_tasks):
        claim_btn = find_boxes(cf_tasks, r"claim\s+all", (0.5, 0.98), (0.80, 0.98))
        if claim_btn:
            log("Claiming City Fund Expansion Tasks...")
            tap(claim_btn[0].cx, claim_btn[0].cy, 1.8)
            tap(640, 650, 1.0)
            cf_status = "tasks_claimed"
    tap(740, 42, 1.8)
    cf_lvl = screencap_ocr("city_fund_levels")
    if not guard_no_polychrome_spend(cf_lvl):
        claim_btn = find_boxes(cf_lvl, r"claim\s+all", (0.5, 0.98), (0.80, 0.98))
        if claim_btn:
            log("Claiming City Fund Free Level Rewards...")
            tap(claim_btn[0].cx, claim_btn[0].cy, 1.8)
            tap(640, 650, 1.0)
            cf_status = "rewards_claimed"
    tap(90, 42, 1.5)
    ensure_overworld(4)
    return mail_status, cf_status


def main() -> int:
    summary = {
        "status": "error",
        "before_polychrome": None,
        "after_polychrome": None,
        "delta_polychrome": None,
        "before_battery": None,
        "after_battery": None,
        "errands_pts": None,
        "tasks": {},
    }
    try:
        if not launch_and_enter_game():
            summary["status"] = "launch_failed"
            print("ZZZ_SUMMARY_JSON:" + json.dumps(summary), flush=True)
            return 1

        summary["before_polychrome"] = read_polychrome()
        before_bat, _ = open_compendium_errands()
        summary["before_battery"] = before_bat
        tap(1208, 165, 1.2)
        ensure_overworld(3)

        summary["tasks"]["video_store"] = do_video_store()
        summary["tasks"]["coffee"] = do_coffee()
        summary["tasks"]["scratch_or_surprise"] = do_scratch_or_surprise()
        summary["errands_pts"] = claim_errands_and_ridu_weekly()
        mail_st, cf_st = claim_mail_and_city_fund()
        summary["tasks"]["mail"] = mail_st
        summary["tasks"]["city_fund"] = cf_st

        summary["after_polychrome"] = read_polychrome()
        after_bat, _ = open_compendium_errands()
        summary["after_battery"] = after_bat
        pts_final, ms_final = read_engagement_state("errands_final")
        summary["errand_cards"] = scan_errand_cards()
        tap(1208, 165, 1.2)
        ensure_overworld(3)
        if pts_final is not None:
            summary["errands_pts"] = pts_final
        summary["milestones"] = {str(k): v for k, v in ms_final.items()}

        if summary["before_polychrome"] is not None and summary["after_polychrome"] is not None:
            summary["delta_polychrome"] = summary["after_polychrome"] - summary["before_polychrome"]

        vs_prog = summary["errand_cards"].get("video_store")
        complete = summary["errands_pts"] is not None and summary["errands_pts"] >= 400 and \
            bool(ms_final.get(400)) and (vs_prog is None or vs_prog.startswith("1/"))
        # 2026-12-23 05:41: video store was "incomplete" and its card was not scanned
        # (vs_prog None), yet the run was logged OK with delta 0; rewards were only
        # claimed by the 06:29 rerun. Treat that as incomplete so the retry runs.
        if summary["tasks"].get("video_store") == "incomplete" and not (vs_prog or "").startswith("1/"):
            complete = False
        if complete:
            summary["status"] = "ok"
            log(f"Finished cleanly: {json.dumps(summary)}")
            print("ZZZ_SUMMARY_JSON:" + json.dumps(summary), flush=True)
            return 0
        summary["status"] = "incomplete"
        log(f"Finished INCOMPLETE (engagement {summary['errands_pts']}, video store {vs_prog}): {json.dumps(summary)}")
        print("ZZZ_SUMMARY_JSON:" + json.dumps(summary), flush=True)
        return 1
    except Exception as e:
        log(f"ERROR: {e}")
        summary["error"] = str(e)
        print("ZZZ_SUMMARY_JSON:" + json.dumps(summary), flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
