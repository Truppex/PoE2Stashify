"""Recognize the kind of the open stash tab and read its items. All sizes in 1080p."""
import json

import cv2
import numpy as np

import recognize as R
from paths import RES

MIN_GRID = 6.5                     # real 12x12 grids score 9 to 16, false hits up to 5
SUB = 48.55                        # cell size of the grids on sub-pages (tablets, trials, gems)
AREA = (10, 95, 690, 700)          # area of the stash content: x, y, width, height
ORIGIN = (17, 127)                 # usual top left corner of the grid
FOLDER = 35                        # special tabs in folders sit this much lower
LAYOUTS = json.loads((RES / "layouts.json").read_text(encoding="utf-8"))["layouts"]
BUTTONS = cv2.imread(str(RES / "stash_buttons.png"))


def stash_open(img):
    """Are the folder and gear buttons of the stash at the top right of the left panel? Works in every game language."""
    p = img[0:52, 574:672]
    return p.shape[:2] == (52, 98) and float(cv2.matchTemplate(p, BUTTONS, cv2.TM_CCOEFF_NORMED).max()) > .55


def list_bottom(img):
    """Bottom edge of the expanded tab list right of the stash, otherwise None."""
    s = img[92:900, 806:811].astype(np.float32).std(1).mean(1) < 2.5     # single-colored rows without text
    y = gap = last = 0
    while y < len(s) and gap < 4:
        gap, last = (0, y) if s[y] else (gap + 1, last)
        y += 1
    return 92 + last + 4 if last >= 40 else None


def grid(img):
    """Find the 12x12 grid in the stash area. Returns (x, y) or None."""
    ax, ay, w, h = AREA
    x, y, q = R.find_grid(img[ay:ay + h, :w], full=True)
    return (x, y + ay) if q >= MIN_GRID else None


def sub_grid(img):
    """Smaller grid with 12 columns on sub-pages. Returns (x, y, rows) or None."""
    x, y, q = R.find_grid(img[127:765, 12:656], SUB, True, 4)
    if q < 8:               # real ones score above 12, false hits below 5
        return None
    x, y = x + 12, y + 127
    top = y - SUB * int((y - 185) / SUB)        # topmost possible row below the buttons
    return x, top, int((762 - top) / SUB)


def _blue(img, e):
    """Does the cell have the dark blue background of an occupied slot?"""
    x, y, n = int(round(e["x"])), int(round(e["y"])), int(e["size"])
    p = img[y + 3:y + n - 3, x + 3:x + n - 3].astype(np.int16)
    m = (np.abs(p[:, :, 0] - 28) < 16) & (p[:, :, 1] < 22) & (p[:, :, 2] < 22) & (p[:, :, 0] - p[:, :, 2] > 7)
    return np.concatenate([m[:3].ravel(), m[-3:].ravel(), m[:, :3].ravel(), m[:, -3:].ravel()]).mean() > .3


def is_quad(img, x, y):
    """Quad tab: extra lines exactly in the middle of every 12-grid cell."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    n = int(R.CELL * 12)
    d = np.minimum(np.abs(g[y:y + n, 2:] + g[y:y + n, :-2] - 2 * g[y:y + n, 1:-1]), 12).mean(0)
    at = lambda f: np.mean([d[int(round(x - 1 + (c + f) * R.CELL)) + np.arange(-1, 2)].max() for c in range(1, 11)])
    side = (at(.3) + at(.7)) / 2
    return at(.5) - side > .5 * (at(0) - side) and at(.5) - side > 1.5


def _slots(img, boxes, size):
    """Cut out slots and bring them to comparison size. boxes: [(x, y)] = corner."""
    f = size / R.SLOT
    out = np.empty((len(boxes), R.S, R.S, 3), np.float32)
    o = size / 2 - R.S / 2 * f
    for i, (x, y) in enumerate(boxes):
        out[i] = cv2.warpAffine(img, np.float32([[f, 0, x + o], [0, f, y + o]]), (R.S, R.S),
                                flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    return out.reshape(len(boxes), -1)


def match_layout(img, m):
    """Best special layout: (name, offset, quality per slot, brightness per slot) or None."""
    f, best = img.astype(np.float32), None

    def test(name, dx, dy):
        lay = LAYOUTS[name]
        slots = [s for s in lay["slots"] if s[2] in m.index]
        # without the bottom right corner, where orbs show II and III
        P = _slots(f, [(x + dx, y + dy) for x, y, _ in slots], lay["box"])[:, m.sel_gem]
        T = m.tpl[[m.index[s[2]] for s in slots]][:, m.sel_gem]
        P = P - P.mean(1, keepdims=True)
        T = T - T.mean(1, keepdims=True)
        dot, nt = (P * T).sum(1), (T * T).sum(1)
        ncc, gain = dot / (np.sqrt(nt) * np.linalg.norm(P, axis=1) + 1e-6), dot / nt
        return np.clip(ncc - .45, 0, None).sum() / np.sqrt(len(slots)), slots, ncc, gain
    for name in LAYOUTS:
        for fold in (0, FOLDER):
            for dy in (-3, 0, 3):
                for dx in (-3, 0, 3):
                    s = test(name, dx, dy + fold)[0]
                    if best is None or s > best[0]:
                        best = (s, name, dx, dy + fold)
    _, name, bx, by = best
    res = max(((test(name, dx, dy), dx, dy) for dx in range(bx - 2, bx + 3) for dy in range(by - 2, by + 3)),
              key=lambda t: t[0][0])
    (_, slots, ncc, gain), dx, dy = res
    if (ncc > .5).mean() < .3:      # faint icons count too; real layouts score 47 to 100 %
        return None
    return name, dx, dy, slots, ncc, gain


def free_slots(img, size):
    """Filled slots without a known layout: dark blue border around an icon."""
    ax, ay, w, h = AREA
    a = img[ay:ay + h, ax:ax + w].astype(np.int16)
    b, g, r = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    blue = ((np.abs(b - 28) < 16) & (g < 22) & (r < 22) & (b - r > 7)).astype(np.uint8)
    I = cv2.integral(blue).astype(np.float32)
    box = lambda p, n: I[p + n:, p + n:][:h - size, :w - size] - I[p:, p + n:][:h - size, :w - size] \
        - I[p + n:, p:][:h - size, :w - size] + I[p:, p:][:h - size, :w - size]
    o, i = size - 6, size - 12
    ring = (box(3, o) - box(6, i)) / (o * o - i * i)
    out = []
    while True:
        y, x = np.unravel_index(ring.argmax(), ring.shape)
        if ring[y, x] < .42 or len(out) >= 160:
            return out
        out.append((int(x) + ax, int(y) + ay))
        k = int(size * .55)
        ring[max(0, y - k):y + k, max(0, x - k):x + k] = 0


def _entry(x, y, size, item, count, sure, score):
    return {"x": x, "y": y, "size": size, "item": item, "count": count, "sure": sure, "score": score}


def _free(img, f, m, size, found, keep_unknown):
    """Slots no layout knows: new items, gem tab, sub-pages such as tablets."""
    away = lambda p, es, d: all(abs(p[0] - e["x"]) > size * d or abs(p[1] - e["y"]) > size * d for e in es)
    extra = [p for p in free_slots(img, size) if away(p, found, .5)]
    if not extra:
        return []
    shifts = [(dx, dy) for dy in range(-3, 4) for dx in range(-3, 4)]
    P = np.array([_slots(f, [(x + dx, y + dy) for x, y in extra], size) for dx, dy in shifts])
    all_ = np.array([m.compare(p) for p in P])
    out, unknown = [], []
    for n, (x, y) in enumerate(extra):
        for least in (0, .88):
            vals = all_ if least == 0 else np.array([m.compare_wide(P[:, n])]).transpose(1, 0, 2)
            s = vals[:, n if least == 0 else 0].max(0)
            dx, dy = shifts[int(vals[:, n if least == 0 else 0].max(1).argmax())]    # align precisely, otherwise the number does not match
            cell = img[y + dy:y + dy + size, x + dx:x + dx + size]
            item, score, sure = m.pick(s, cell)
            if item and score >= least and (least == 0 or sure):
                out.append(_entry(x + dx, y + dy, size, item, m.count(cell), sure, score))
                break
        else:
            unknown.append(_entry(x, y, size, None, 1, False, score))
    if keep_unknown:
        out += [u for u in unknown if away((u["x"], u["y"]), out, .9)]
    return out


def _with_big(img, m, found, size):
    """Add items spanning several cells and remove the cells below them."""
    big = m.find_big(img, AREA, size)
    inside = lambda e, b: (b["x"] - 4 < e["x"] + e["size"] / 2 < b["x"] + b["size"] + 4
                           and b["y"] - 4 < e["y"] + e["size"] / 2 < b["y"] + b["h"] + 4)
    return [e for e in found if not any(inside(e, b) for b in big)] + big


def read(img, m):
    """Read the open tab. Returns {"title", "found"} or None if no stash is open."""
    pos = grid(img)
    if pos:
        x, y = pos
        cols = 24 if is_quad(img, x, y) else 12
        return {"title": "Tab" if cols == 12 else "Quad tab",
                "found": _with_big(img, m, m.scan(img, x, y, cols), R.CELL * 12 / cols)}
    if not stash_open(img):
        return None
    sub = sub_grid(img)
    if sub:
        cells = m.scan(img, sub[0], sub[1], 12, SUB, sub[2])
        return {"title": "Sub-page", "found": [e for e in cells if e["item"] or _blue(img, e)]}
    found, title = [], "Special tab"
    f = img.astype(np.float32)
    lay = match_layout(img, m)
    if lay:
        name, dx, dy, slots, ncc, gain = lay
        title, size = LAYOUTS[name]["title"], LAYOUTS[name]["box"]
        full = [(x + dx, y + dy, id_, float(s)) for (x, y, id_), s, g in zip(slots, ncc, gain) if g > .55 and s > .7]
        if full:                        # empty slots show the icon only very faintly
            best = np.max([m.compare(_slots(f, [(x + a, y + b) for x, y, _, _ in full], size))
                           for a in (-1, 0, 1) for b in (-1, 0, 1)], 0)
            for (x, y, id_, s), all_ in zip(full, best):
                item, cell = m.by_id[id_], img[y:y + size, x:x + size]
                # if another icon fits clearly better, the slot order has changed
                if all_.max() - all_[m.index[id_]] > .025:
                    item = m.pick(all_, cell)[0] or item
                found.append(_entry(x, y, size, item, m.count(cell), True, s))
        found += _free(img, f, m, size, found, False)
    else:
        size = 53
        found = _free(img, f, m, size, [], True)
    return {"title": title, "found": _with_big(img, m, found, size)}
