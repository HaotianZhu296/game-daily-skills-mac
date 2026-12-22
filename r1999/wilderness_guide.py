#!/usr/bin/env python3
"""Detect Reverse:1999 wilderness beginner-guide overlays and pick a tap point.

usage: wilderness_guide.py SCREENSHOT.png OCR.txt
  SCREENSHOT : 1280x720 (or same aspect) adb screencap
  OCR.txt    : output of ~/M9A/ocr on that screenshot ("x y w h text", normalized)

prints one line:
  NONE                                   - no wilderness guide overlay
  GUIDE <kind> <textx> <texty>           - guide text seen, highlight box not located
  GUIDE <kind> <textx> <texty> BOX <cx> <cy> <x0> <y0> <x1> <y1>
                                         - guide text + orange highlight rectangle located; tap (cx, cy)

kind = material (点击可进入原料站。) or generic (other 点击可… wilderness guide text).
Only uses the bundled Pillow/numpy (~/M9A/python).
"""
import sys

GUIDE_HINTS = ("点击可", "点击进入", "点击此处", "点击这里")


def read_ocr(path):
    rows = []
    try:
        for line in open(path, encoding="utf-8", errors="ignore"):
            p = line.rstrip("\n").split(" ", 4)
            if len(p) < 5:
                continue
            try:
                x, y, w, h = (float(v) for v in p[:4])
            except ValueError:
                continue
            rows.append((x, y, w, h, p[4].strip()))
    except OSError:
        pass
    return rows


def find_guide(rows):
    texts = [r[4] for r in rows]
    in_wilderness = any(("荒原编辑" in t) or ("布局方案" in t) or ("放置角色" in t) or ("古厅定位" in t) for t in texts)
    for x, y, w, h, t in rows:
        if "原料站" in t and ("点击" in t or "进入" in t):
            return "material", (x + w / 2, y + h / 2)
    if in_wilderness:
        for x, y, w, h, t in rows:
            if any(k in t for k in GUIDE_HINTS) and len(t) <= 24:
                return "generic", (x + w / 2, y + h / 2)
    return None, None


def runs_of(idx, gap=3):
    out = []
    for i in idx:
        if out and i - out[-1][-1] <= gap:
            out[-1].append(i)
        else:
            out.append([i])
    return [(g[0] + g[-1]) / 2.0 for g in out]


def find_box(png, tx, ty):
    try:
        from PIL import Image
        import numpy as np
    except Exception:
        return None
    try:
        im = np.asarray(Image.open(png).convert("RGB")).astype(int)
    except Exception:
        return None
    H, W, _ = im.shape
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    orange = (r > 150) & (r - b > 60) & (g - b > 20) & (r >= g)
    px, py = tx * W, ty * H
    # highlight rectangle is expected near the guide text (usually above it)
    x_lo, x_hi = int(max(0, px - 0.30 * W)), int(min(W, px + 0.30 * W))
    y_lo, y_hi = int(max(0, py - 0.50 * H)), int(min(H, py + 0.15 * H))
    if x_hi - x_lo < 20 or y_hi - y_lo < 20:
        return None
    sub = orange[y_lo:y_hi, x_lo:x_hi]
    colsum = sub.sum(axis=0)
    rowsum = sub.sum(axis=1)
    min_v = 30
    min_h = 40
    # adaptive: vertical edges must stand out within the window
    vcols = runs_of([i + x_lo for i, v in enumerate(colsum) if v >= min_v])
    hrows = runs_of([i + y_lo for i, v in enumerate(rowsum) if v >= min_h])
    best = None
    for i in range(len(vcols)):
        for j in range(i + 1, len(vcols)):
            x0, x1 = vcols[i], vcols[j]
            if not (0.06 * W <= x1 - x0 <= 0.30 * W):
                continue
            for a in range(len(hrows)):
                for c in range(a + 1, len(hrows)):
                    y0, y1 = hrows[a], hrows[c]
                    if not (0.08 * H <= y1 - y0 <= 0.40 * H):
                        continue
                    # score: orange coverage along the four edges
                    xa, xb = int(x0), int(x1)
                    ya, yb = int(y0), int(y1)
                    e = [orange[max(ya - 2, 0):yb + 3, max(xa - 2, 0):xa + 3].any(axis=1).mean(),
                         orange[max(ya - 2, 0):yb + 3, max(xb - 2, 0):xb + 3].any(axis=1).mean(),
                         orange[max(ya - 2, 0):ya + 3, xa:xb + 1].any(axis=0).mean(),
                         orange[max(yb - 2, 0):yb + 3, xa:xb + 1].any(axis=0).mean()]
                    score = sum(e)
                    if min(e) < 0.45:
                        continue
                    if best is None or score > best[0]:
                        best = (score, xa, ya, xb, yb)
    if best is None:
        return None
    _, x0, y0, x1, y1 = best
    return ((x0 + x1) // 2, (y0 + y1) // 2, x0, y0, x1, y1)


def main():
    png, ocr = sys.argv[1], sys.argv[2]
    kind, pos = find_guide(read_ocr(ocr))
    if not kind:
        print("NONE")
        return 0
    box = find_box(png, pos[0], pos[1])
    line = "GUIDE %s %.3f %.3f" % (kind, pos[0], pos[1])
    if box:
        line += " BOX %d %d %d %d %d %d" % box
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
