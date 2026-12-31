"""Find the stash grid and recognize items by comparing icons (pure image recognition)."""
import cv2
import numpy as np

import prices
from paths import RES

COLS = 12
CELL = 632 / 12        # cell size at 1080p; other resolutions are scaled first
ICON_SCALE = 52.4      # edge length at which the game draws a 1x1 icon
SLOT = 53.5            # slot size special tabs are scaled to before comparing
S = 44                 # compared inner area of a cell
MIN_SCORE = 0.84       # below this an item counts as unknown (rares, jewels, ...)
MIN_MARGIN = 0.006     # smaller gap to the runner-up = uncertain
GLYPHS = RES / "glyphs.npz"
TIER = {None: "", 2: "Greater ", 3: "Perfect "}   # orbs show II or III
ROMAN = {"I": 1, "V": 5, "X": 10}


def find_grid(img, cell=CELL, full=False, rows=COLS):
    """Find the 12x12 grid (left half, with full=True in the whole image). Returns (x, y, quality)."""
    g = cv2.cvtColor(img[:, : img.shape[1] // (1 if full else 2)], cv2.COLOR_BGR2GRAY).astype(np.float32)
    span, high = int(round(cell * COLS)), int(round(cell * rows))
    dx = np.minimum(np.abs(g[:, 2:] + g[:, :-2] - 2 * g[:, 1:-1]), 12)
    dy = np.minimum(np.abs(g[2:] + g[:-2] - 2 * g[1:-1]), 12)
    offs = np.round(np.arange(COLS + 1) * cell).astype(int)
    roffs = offs[:rows + 1]
    cx = np.vstack([np.zeros((1, dx.shape[1])), np.cumsum(dx, 0)])
    cy = np.hstack([np.zeros((dy.shape[0], 1)), np.cumsum(dy, 1)])
    best = (0, 0, -1.0)
    n = dx.shape[1] - offs[-1]
    for y in range(0, dy.shape[0] - roffs[-1]):
        col = (cx[y + high] - cx[y]) / high
        sx = sum(col[o:o + n] for o in offs) / len(offs) - col.mean()
        x = int(sx.argmax())
        line = (cy[y:y + high + 1, min(x + span, cy.shape[1] - 1)] - cy[y:y + high + 1, x]) / span
        s = float(sx[x] + line[np.minimum(roffs, len(line) - 1)].mean() - line.mean())
        if s > best[2]:
            best = (x + 1, y + 1, s)
    return best


def _norm(a):
    a = a - a.mean(1, keepdims=True)
    return a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-6)


class Matcher:
    def __init__(self, items):
        groups = {}
        for it in items:
            groups.setdefault(it["image"], []).append(it)
        mask = np.ones((S, S), bool)
        mask[:17, :29] = False                      # hide the stack size
        self.sel = np.flatnonzero(np.repeat(mask[:, :, None], 3, 2).ravel())
        mask[26:, 4:] = False                       # also the gem level
        self.sel_gem = np.flatnonzero(np.repeat(mask[:, :, None], 3, 2).ravel())
        mask[:17] = False                           # also four-digit stack sizes
        self.sel_wide = np.flatnonzero(np.repeat(mask[:, :, None], 3, 2).ravel())
        self.groups, tpl, self.big = [], [], []
        for url, its in groups.items():
            p = prices.icon_path(url)
            im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED) if p.exists() else None
            if im is None or im.ndim != 3 or im.shape[2] != 4:
                continue
            if max(im.shape[:2]) > 150:     # items spanning several cells are searched separately
                self.big.append((its[0], im.astype(np.float32)))
                continue
            im = im.astype(np.float32)
            a = im[:, :, 3:] / 255
            q = im[:, :, :3] * a + np.array([28, 8, 8], np.float32) * (1 - a)
            f = im.shape[0] / ICON_SCALE
            q = cv2.GaussianBlur(q, (0, 0), .45 * f)
            o = im.shape[0] / 2 - S / 2 * f
            t = cv2.warpAffine(q, np.float32([[f, 0, o], [0, f, o]]), (S, S),
                               flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
            tpl.append(t.reshape(-1))
            self.groups.append(its)
        tpl = np.array(tpl, np.float32)
        self.tpl = tpl
        self.index = {i["id"]: n for n, g in enumerate(self.groups) for i in g}
        self.by_id = {i["id"]: i for i in items}
        self.T = _norm(tpl[:, self.sel])
        self.T_wide = _norm(tpl[:, self.sel_wide])
        self.gem_idx = [i for i, g in enumerate(self.groups) if "(Level " in g[0]["name"] or len(g) == 3]
        self.T_gem = _norm(tpl[self.gem_idx][:, self.sel_gem])
        z = np.load(GLYPHS)
        self.glyphs = {k: (z[k][0], z[k][1]) for k in z.files}

    def _read(self, region, chars, thr):
        """Find characters from left to right. Returns [(x, character, quality)]."""
        hits = []
        g = region.min(2).astype(np.float32)
        for ch in chars:
            t, m = self.glyphs[ch]
            if g.shape[0] < t.shape[0] or g.shape[1] < t.shape[1]:
                continue
            r = cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED, mask=m)
            r = np.where(np.isfinite(r), r, -1)
            for x in range(r.shape[1]):
                if r[:, x].max() >= thr:
                    hits.append((float(r[:, x].max()), x, ch, t.shape[1]))
        # the narrow 1 is also part of other digits; when in doubt the wider one wins
        hits.sort(key=lambda h: h[0] - (.09 if h[2] in "1I" else 0), reverse=True)
        used = []
        for v, x, ch, w in hits:
            if all(x + w - 3 < ux or ux + uw - 3 < x for _, ux, _, uw in used):
                used.append((v, x, ch, w))
        return sorted((x, ch, w, v) for v, x, ch, w in used)

    def count(self, cell, thr=.80):
        """Stack size at the top left; 1 without a number."""
        if thr > .7:            # read strictly first, then more tolerantly
            return self._number(cell, thr) or self._number(cell, .7) or 1
        return self._number(cell, thr) or 1

    def _number(self, cell, thr):
        res, end = "", None
        for x, ch, w, v in self._read(cell[3:21, 3:46], "0123456789", min(thr, .68)):
            if end is None and v < thr:         # only the first digit must match strictly
                continue
            if (end is None and x > 5) or (end is not None and not end - 4 <= x <= end + 2):
                break
            res, end = res + ch, x + w
        return int(res) if res else 0

    def level(self, cell):
        """Roman gem level at the bottom right, otherwise None."""
        chars = self._read(cell[32:51, 2:51], "IVX", .80)
        keep, start = [], 48
        for x, ch, w, _ in reversed(chars):
            if not start - 5 <= x + w <= start + 4:
                break
            keep.insert(0, ch)
            start = x
        v = [ROMAN[c] for c in keep]
        n = sum(-a if a < b else a for a, b in zip(v, v[1:] + [0]))
        return n if 1 <= n <= 20 else None

    def compare(self, P):
        """Compare patches (n, S*S*3) with all icons."""
        s = _norm(P[:, self.sel]) @ self.T.T
        s[:, self.gem_idx] = _norm(P[:, self.sel_gem]) @ self.T_gem.T
        return s

    def compare_wide(self, P):
        """Like compare, but without the whole top edge (long numbers cover the icon)."""
        return _norm(P[:, self.sel_wide]) @ self.T_wide.T

    def pick(self, s, cell, min_margin=MIN_MARGIN):
        """Pick the item from the icon scores of a cell. Returns (item or None, quality, certain)."""
        o = np.argsort(-s)
        score, sure = float(s[o[0]]), float(s[o[0]] - s[o[1]]) >= min_margin
        if score < MIN_SCORE:
            return None, score, False
        its = self.groups[o[0]]
        if len(its) == 1:
            return its[0], score, sure
        # identical icons: read gem or orb level, otherwise the cheapest variant
        lv = self.level(cell) if cell is not None else None
        item = next((i for i in its if i["name"].endswith(f"(Level {lv})")), None)
        if not item and cell is not None and lv in TIER:
            names = {i["name"]: i for i in its}
            base = min(names, key=len)
            item = names.get(TIER[lv] + base) if "(Level" not in base else None
        if item:
            return item, score, sure
        return min(its, key=lambda i: i["divine"] or 0), score, False

    def find_big(self, img, area, size):
        """Find items spanning several cells (Breachlord Sac, Triskelion ...). size = edge of one cell."""
        ax, ay, w, h = area
        a, out = img[ay:ay + h, ax:ax + w].astype(np.float32), []
        for item, im in self.big:
            f = size * ICON_SCALE / CELL / 106           # icon files have 104 to 108 px per cell
            t = cv2.resize(im, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
            al = t[:, :, 3:] / 255
            t = t[:, :, :3] * al + np.array([28, 8, 8], np.float32) * (1 - al)
            m = np.ones(t.shape, np.float32)
            m[:int(.36 * size), :int(.62 * size)] = 0
            # search roughly at half size, then measure precisely
            r = cv2.matchTemplate(cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA),
                                  cv2.resize(t, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA),
                                  cv2.TM_CCOEFF_NORMED, mask=m[::2, ::2][:max(1, int(round(t.shape[0] * .5))),
                                                                         :max(1, int(round(t.shape[1] * .5)))].copy())
            r = np.where(np.isfinite(r), r, -1)
            while r.max() > .7:
                y, x = np.unravel_index(r.argmax(), r.shape)
                r[max(0, y - 20):y + 20, max(0, x - 20):x + 20] = -1
                x1, y1 = max(0, 2 * x - 4), max(0, 2 * y - 4)
                p = a[y1:y1 + t.shape[0] + 8, x1:x1 + t.shape[1] + 8]
                if p.shape[0] < t.shape[0] or p.shape[1] < t.shape[1]:
                    continue
                q = cv2.matchTemplate(p, t, cv2.TM_CCOEFF_NORMED, mask=m)
                dy, dx = np.unravel_index(q.argmax(), q.shape)
                c = p[dy:dy + t.shape[0], dx:dx + t.shape[1]]
                k = m > 0
                tc, cc = t[k] - t[k].mean(), c[k] - c[k].mean()
                gain = float((tc * cc).sum() / (tc * tc).sum())      # faint icons = empty slot
                if q[dy, dx] > .8 and gain > .55:
                    X, Y = int(ax + x1 + dx), int(ay + y1 + dy)
                    cell = img[Y:Y + int(size), X:X + int(size)]
                    out.append({"x": X, "y": Y, "size": t.shape[1], "h": t.shape[0], "item": item,
                                "score": float(q[dy, dx]), "sure": True, "count": self.count(cell)})
        return out

    def scan(self, img, x0, y0, cols=COLS, size=None, rows=None):
        """Read a grid: 12x12, 24x24 or the smaller one on sub-pages."""
        sub, size, rows = size is not None, size or CELL * COLS / cols, rows or cols
        z = size / CELL
        n = int(round(size)) if cols == COLS and not sub else int(round(size)) + 1
        f = img.astype(np.float32)
        cells = []
        for r in range(rows):
            for c in range(cols):
                x, y = int(round(x0 + c * size)), int(round(y0 + r * size))
                p = img[y:y + n, x:x + n]
                b = max(2, int(8 * z))
                if p.shape[:2] == (n, n) and p[b:-b, b:-b].max(2).std() > 14:
                    cells.append((x0 + c * size, y0 + r * size, p))
        if not cells:
            return []
        best = None
        shifts = np.arange(-3, 4) * .5 if cols == COLS else np.arange(-2, 3) * .4
        for dy in shifts:
            for dx in shifts:
                if cols == COLS and not sub:
                    P = np.array([cv2.getRectSubPix(f, (S, S), (x + size / 2 + dx, y + size / 2 + dy)).reshape(-1)
                                  for x, y, _ in cells])
                else:
                    o = size / 2 - S / 2 * z
                    P = np.array([cv2.warpAffine(f, np.float32([[z, 0, x + o + dx], [0, z, y + o + dy]]), (S, S),
                                  flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP).reshape(-1) for x, y, _ in cells])
                s = self.compare(P)
                best = s if best is None else np.maximum(best, s)
        out = []
        for (x, y, p), s in zip(cells, best):
            if sub:             # text has the same size there, only the cell is smaller
                p = np.pad(p, ((53 - n, 0), (53 - n, 0), (0, 0)))
            elif cols != COLS:  # quad tab: scale numbers up, gem levels are not readable
                p = cv2.resize(p, (53, 53), interpolation=cv2.INTER_CUBIC)
            item, score, sure = self.pick(s, p if cols == COLS else None)
            out.append({"x": x, "y": y, "size": size, "item": item, "score": score,
                        "count": self.count(p[53 - n:, 53 - n:] if sub else p, .8 if cols == COLS else .65) if item else 1, "sure": sure})
        return out
