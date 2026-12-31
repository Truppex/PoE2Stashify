"""Value window: all valued items of a tab as a sorted table. A separate window that can be moved.

All sizes in 1080p pixels; k scales to the real window size.
Drawn items carry the tag "ui"; the starry sky of the "cosmic" design lies below them (tag "sky").
"""
import datetime
import re
import time
import tkinter.font as tkfont
from types import SimpleNamespace

from PIL import Image, ImageTk

import i18n
import money
import prices
import stash as stashmod
import theme as themes
from i18n import t

CAT_COLORS = ["#d8b45c", "#5aa9e6", "#e07a5f", "#81b29a", "#b388eb", "#f2a65a", "#7fc8f8", "#ef798a", "#9aa5b1"]
# Position in the game window
X, W, TOP, BOTTOM = 674, 584, 65, 1066
DRAG = 44                       # height of the header used to drag the window
TITLE, SUM, STASH, CATS, TIPS, COLHEAD, FOOT = 44, 54, 24, 34, 24, 22, 26
ROW, ROW_MIN = 23, 19
PAD = 12
GAP = 14                        # space between two columns
TIP_VOLUME = 10                 # sell tips only for heavily traded items (div per day on poe.ninja)
CAT = {"LineageSupportGems": "Lineage Gems", "UncutGems": "Uncut Gems", "SoulCores": "Soul Cores", "Ritual": "Omens"}
SHORT = [(r"^Greater Essence of (the )?", "Gr. Ess. "), (r"^Perfect Essence of (the )?", "Perf. Ess. "),
         (r"^Lesser Essence of (the )?", "Less. Ess. "), (r"^Uncut (\w+) Gem \(Level (\d+)\)", r"\1 Gem \2"),
         (r"^Thaumaturgic Flux \(Level (\d+)\)", r"Thaum. Flux \1"), (r"^Greater ", "Gr. "),
         (r"^Perfect ", "Perf. "), (r"^Warding Rune of ", "Warding: "), (r"^Ancient Rune of ", "Ancient: ")]
BUTTONS = (("close", "✕"), ("gear", "⚙"), ("copy", "⧉"))     # from right to left
_icons, _fonts = {}, {}


def short(name):
    for a, b in SHORT:
        new = re.sub(a, b, name)
        if new != name:
            return new
    return name


def font(size, bold=False, family="Segoe UI", strike=False):
    key = (size, bold, family, strike)
    if key not in _fonts:
        _fonts[key] = tkfont.Font(family=family, size=-max(7, size), weight="bold" if bold else "normal",
                                  overstrike=strike)
    return _fonts[key]


def fit(text, f, width):
    if f.measure(text) <= width:
        return text
    while text and f.measure(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def icon(url, size):
    if (url, size) not in _icons:
        try:
            im = Image.open(prices.icon_path(url)).convert("RGBA")
        except OSError:         # icon not downloaded yet
            im = Image.new("RGBA", (size, size))
        im.thumbnail((size, size), Image.LANCZOS)
        _icons[url, size] = ImageTk.PhotoImage(im)
    return _icons[url, size]


def merge(found, skip_thin=False):
    """Merge identical items. Returns dicts, most valuable first.

    thin = low trade; with skip_thin such items do not count towards the total (counted=False)."""
    out = {}
    for e in found:
        if e["total"] is None:
            continue
        i = e["item"]
        m = out.setdefault(i["id"], {"item": i, "count": 0, "total": 0.0, "mark": "", "thin": stashmod.thin(i)})
        m["count"] += e["count"]
        m["total"] += e["total"]
        m["mark"] = "?" if "?" in (m["mark"], e["mark"]) else e["mark"]
    for m in out.values():
        m["counted"] = not (skip_thin and m["thin"])
    return sorted(out.values(), key=lambda m: -m["total"])


def total_of(items):
    return sum(m["total"] for m in items if m["counted"])


def tips(items, rate, rise, min_ex):
    """Sell tips: risen strongly, heavily traded, recognized with certainty and worth selling."""
    out = [m for m in items if m["mark"] == "" and not m["thin"]
           and (m["item"].get("change") or 0) >= rise and (m["item"].get("volume") or 0) >= TIP_VOLUME
           and m["total"] * rate >= min_ex]
    return sorted(out, key=lambda m: -m["item"]["change"])


def trend(items):
    """Value of the tab today compared with 7 days ago, in %, or None. Items without history do not count."""
    known = [(m["total"], m["item"].get("change")) for m in items
             if m.get("counted", True) and m["item"].get("change") is not None and m["item"]["change"] > -100]
    now = sum(v for v, _ in known)
    before = sum(v / (1 + c / 100) for v, c in known)
    return (now / before - 1) * 100 if before else None


def trend_color(p, T=themes.STANDARD):
    return T.faint if p is None else T.up if p > .5 else T.down if p < -.5 else T.dim


def age_text(sec):
    m = int(sec / 60)
    return t("just now") if m < 1 else t("{m} min ago", m=m) if m < 60 else t("{h} h ago", h=m // 60) \
        if m < 48 * 60 else t("{d} days ago", d=m // 1440)


def since_text(day, today=None):
    today = today or datetime.date.today()
    if (today - day).days == 1:
        return t("since yesterday")
    return t("since {d}", d=day.strftime("%d.%m.") if i18n.LANG == "de" else day.strftime("%b %d"))


def tooltip(m, rate, fmt, tip=False):
    """Footer text while the mouse is over a row."""
    i = m["item"]
    parts = [f"{i['name']}:  {money.num(m['count'])} × {fmt(i['divine'], rate)} = {fmt(m['total'], rate)}"]
    if i.get("change") is not None:
        parts.append(t("7 days {p}", p=money.percent(i["change"])))
    v = i.get("volume")
    if m["mark"] == "?":
        parts.append(t("uncertain match"))
    if v is not None:       # same limit as the "~" at the price
        parts.append(t("heavily traded") if v >= 100 else t("moderately traded") if v >= 1 else t("low trade, price fluctuates"))
    if not m.get("counted", True):
        parts.append(t("not in the total"))
    if tip:
        parts.append("★ " + t("Sell tip"))
    return "  ·  ".join(parts)


def sparkline(cv, x, y, w, h, data, k, T):
    """Small price history of the last days."""
    if not data or len(data) < 2:
        return
    pts = [0.0] + list(data)        # history starts at 0 %
    lo, hi = min(pts), max(pts)
    span = hi - lo or 1
    xy = []
    for n, v in enumerate(pts):
        xy += [x + w * n / (len(pts) - 1), y + h - h * (v - lo) / span]
    cv.create_line(*xy, fill=trend_color(pts[-1], T), width=max(1, round(1.2 * k)), tags="ui")


def options(**kw):
    """Drawing options. Missing values: defaults."""
    o = SimpleNamespace(theme=themes.STANDARD, colors=None, fmt=None, tier_of=None, skip_thin=False, tips=True,
                        tip_rise=25.0, tip_min_ex=5.0, stash=None, stash_new=False, notice="")
    o.__dict__.update(kw)
    return o


def draw(cv, k, top, found, data, title, o):
    """Draw the window from (0, 0). top = top edge in the game (1080p).

    Returns (width, height, info): info["rows"] = [(x1, y1, x2, y2, tag, item)], info["buttons"] = {name: bbox},
    info["foot"] = default footer text, info["fills"] = base color per row tag.
    """
    T, fmt, rate = o.theme, o.fmt, data["rates"]["exalted"]
    mono = T.mono
    items = merge(found, o.skip_thin)
    total = total_of(items)
    tip_list = tips(items, rate, o.tip_rise, o.tip_min_ex) if o.tips else []
    tip_ids = {m["item"]["id"] for m in tip_list}
    s = lambda n: int(round(n * k))
    show_stash = o.stash is not None and o.stash["tabs"] > 0
    head = TITLE + SUM + (STASH if show_stash else 0) + CATS + (TIPS if tip_list else 0) + COLHEAD
    room = BOTTOM - top - head - FOOT
    cols = 1 if len(items) * ROW <= room else 2
    used = max(1, -(-len(items) // cols))
    row = max(ROW_MIN, min(ROW, room / used))
    rows = max(1, min(used, int(room // row)))
    h = head + rows * row + FOOT + 2
    info = {"rows": [], "buttons": {}, "fills": {}, "tips": tip_ids}
    ui = "ui"

    # Background, border and header
    if not T.stars:
        cv.create_rectangle(0, 0, W * k, h * k, fill=T.sky, outline="", tags=ui)
    if T.head:
        cv.create_rectangle(0, 0, W * k, TITLE * k, fill=T.head, outline="", tags=ui)
    cv.create_line(0, TITLE * k, W * k, TITLE * k, fill=T.line, tags=ui)
    cv.create_rectangle(0, 0, W * k - 1, h * k - 1, outline=T.border, width=max(1, s(1)), tags=ui)
    if not T.stars:
        cv.create_line(1, 1, W * k - 1, 1, fill=T.accent, width=max(1, s(2)), tags=ui)
    x = W
    for name, sign in BUTTONS:
        x -= 28
        bb = ((x + 6 - 12) * k, 10 * k, (x + 6 + 12) * k, 34 * k)
        themes.round_rect(cv, *bb, 6 * k, fill=T.button, tags=(ui, name + "_bg"))
        cv.create_text((x + 6) * k, 22 * k, text=sign, fill=T.text if name != "close" else T.dim,
                       font=font(s(14), family="Segoe UI Symbol"), tags=ui)
        info["buttons"][name] = bb
    f = font(s(18), True, T.font)
    tt = cv.create_text(PAD * k, 22 * k, anchor="w", fill=T.text, font=f, tags=ui,
                        text=fit(title, f, (W - 230) * k))
    b = cv.bbox(tt)
    if T.stars:                     # short line under the title: purple first, then blue
        y = b[3] + 1 * k
        mid = b[0] + (b[2] - b[0]) * .55
        cv.create_line(b[0], y, mid, y, fill=T.accent, width=max(1, s(2)), tags=ui)
        cv.create_line(mid, y, b[2], y, fill=T.accent2, width=max(1, s(2)), tags=ui)
    cv.create_text(b[2] + 10 * k, 23 * k, anchor="w", fill=T.faint, font=font(s(11), family=T.font), tags=ui,
                   text=t("{n} kinds", n=len(items)))

    # Total, other currency and trend of the whole tab
    y = TITLE + SUM / 2
    big = cv.create_text(PAD * k, y * k, anchor="w", fill="#ffffff", font=font(s(28), True, mono), tags=ui,
                         text=fmt(total, rate))
    cv.create_text(cv.bbox(big)[2] + 10 * k, (y + 3) * k, anchor="w", fill=T.dim, font=font(s(13), family=mono),
                   tags=ui, text="≈ " + money.other(total, rate, fmt.unit))
    p = trend(items)
    cv.create_text((W - PAD) * k, (y - 8) * k, anchor="e", fill=trend_color(p, T), font=font(s(15), True, mono),
                   tags=ui, text=money.percent(p))
    cv.create_text((W - PAD) * k, (y + 11) * k, anchor="e", fill=T.faint, font=font(s(10), family=T.font), tags=ui,
                   text=t("Tab value, 7 days"))
    y0 = TITLE + SUM

    # Stash total over all remembered tabs
    if show_stash:
        st = o.stash
        yc = (y0 + STASH / 2 - 2) * k
        fl, fv = font(s(11), True, T.font), font(s(12), True, mono)
        a = cv.create_text(PAD * k, yc, anchor="w", text=t("STASH TOTAL"), fill=T.faint, font=font(s(10), True, T.font),
                           tags=ui)
        a = cv.create_text(cv.bbox(a)[2] + 8 * k, yc, anchor="w", text=fmt(st["total"], rate), fill=T.text, font=fv,
                           tags=ui)
        if st["delta"] is not None:
            d = st["delta"]
            col = T.up if d > 0 else T.down if d < 0 else T.dim
            a = cv.create_text(cv.bbox(a)[2] + 8 * k, yc, anchor="w", fill=col, font=fl, tags=ui,
                               text=f"{money.signed(d, rate, fmt.unit)} {since_text(st['since'])}")
        note = t("{n} tabs", n=st["tabs"]) if st["tabs"] != 1 else t("1 tab")
        if o.stash_new:
            note = t("new tab added") + "  ·  " + note
        cv.create_text((W - PAD) * k, yc, anchor="e", fill=T.faint, font=font(s(10), family=T.font), tags=ui, text=note)
        y0 += STASH

    # Shares per category: bar and legend
    cats = {}
    for m in items:
        if m["counted"]:
            cats[m["item"]["category"]] = cats.get(m["item"]["category"], 0) + m["total"]
    cats = sorted(cats.items(), key=lambda c: -c[1])
    x, width = PAD * k, (W - 2 * PAD) * k
    for n, (c, v) in enumerate(cats):
        x2 = x + width * v / total if total else x
        cv.create_rectangle(x, y0 * k, max(x + 1, x2 - (1 if n < len(cats) - 1 else 0)), (y0 + 6) * k,
                            fill=CAT_COLORS[n % len(CAT_COLORS)], outline="", tags=ui)
        x = x2
    cx = PAD * k
    f11, f11b = font(s(11), family=T.font), font(s(11), True, mono)
    for n, (c, v) in enumerate(cats):
        name, val = CAT.get(c, c), fmt(v, rate)
        w = 10 * k + f11.measure(name + " ") + f11b.measure(val)
        if cx + w > (W - PAD) * k:
            break
        cy = (y0 + 20) * k
        cv.create_oval(cx, cy - 3 * k, cx + 6 * k, cy + 3 * k, fill=CAT_COLORS[n % len(CAT_COLORS)], outline="", tags=ui)
        cv.create_text(cx + 10 * k, cy, anchor="w", text=name, fill=T.dim, font=f11, tags=ui)
        cv.create_text(cx + 10 * k + f11.measure(name + " "), cy, anchor="w", text=val, fill=T.text, font=f11b, tags=ui)
        cx += w + 14 * k
    y0 += CATS

    # Sell tips
    if tip_list:
        yc = (y0 + TIPS / 2 - 3) * k
        a = cv.create_text(PAD * k, yc, anchor="w", text="★ " + t("Sell tip") + ":", fill=T.accent2 if T.stars else T.warn,
                           font=font(s(11), True, T.font), tags=ui)
        text = "  ·  ".join(f"{short(m['item']['name'])} {money.percent(m['item']['change'])}" for m in tip_list[:4])
        f = font(s(11), family=T.font)
        cv.create_text(cv.bbox(a)[2] + 6 * k, yc, anchor="w", fill=T.text, font=f, tags=ui,
                       text=fit(text, f, (W - PAD) * k - cv.bbox(a)[2] - 6 * k))
        y0 += TIPS

    # Column headers; with a starry sky the table sits on its own surface so it stays easy to read
    if T.stars:
        cv.create_rectangle(1, y0 * k, W * k - 1, (h - FOOT) * k, fill=T.panel, outline="", tags=ui)
    tw = (W - 2 * PAD) / cols
    wide = cols == 1
    yh = (y0 + COLHEAD / 2) * k
    fh = font(s(10), True, T.font)
    cv.create_line(0, (head - 1) * k, W * k, (head - 1) * k, fill=T.line, tags=ui)
    for c in range(cols):
        x0 = PAD + c * tw
        right = x0 + tw - (GAP if not wide and c == 0 else 0)
        heads = [(x0 + (24 if wide else 0), "w", t("ITEM")), (right, "e", t("VALUE")), (right - 80, "e", t("7 DAYS"))]
        if wide:
            heads += [(right - 170, "e", t("EACH")), (right - 248, "e", t("COUNT"))]
        for hx, anchor, txt in heads:
            cv.create_text(hx * k, yh, anchor=anchor, text=txt, fill=T.faint, font=fh, tags=ui)

    # Rows
    top_value = items[0]["total"] if items else 1
    rs = 12 if row >= 21 else 11
    rows_f, small_f = font(s(rs), family=T.font), font(s(10), family=mono)
    val_f, strike_f, cnt_f = font(s(rs), True, mono), font(s(rs), True, mono, True), font(s(rs), family=mono)
    for n, m in enumerate(items[:rows * cols]):
        c, r = divmod(n, rows)
        x0, y = (PAD + c * tw) * k, (head + r * row) * k
        right, bottom, mid = x0 + (tw - (GAP if not wide and c == 0 else 0)) * k, y + row * k, y + row * k / 2
        tag = f"row{n}"
        it = m["item"]
        tier = o.tier_of(m["total"], rate)
        acc, _ = o.colors[tier]
        fill = T.panel_alt if r % 2 else (T.panel if T.stars else T.sky)
        cv.create_rectangle(x0 - 4 * k, y, right + 2 * k, bottom, fill=fill, outline="", tags=(ui, tag + "_bg"))
        info["fills"][tag] = fill
        info["rows"].append((x0 - 4 * k, y, right + 2 * k, bottom, tag, m))
        # data bar: share of the most valuable item
        cv.create_rectangle(x0 - 4 * k, bottom - max(1, s(2)), x0 - 4 * k + (right - x0 + 6 * k) * m["total"] / top_value,
                            bottom, fill=acc if tier and m["counted"] else T.line, outline="", tags=ui)
        tx = x0
        if wide:
            cv.create_text(x0 + 16 * k, mid, anchor="e", text=str(n + 1), fill=T.faint, font=small_f, tags=ui)
            tx = x0 + 24 * k
        cv.create_image(tx + 9 * k, mid, image=icon(it["image"], s(min(20, row - 3))), tags=ui)
        tx += 22 * k
        value = m["mark"] + fmt(m["total"], rate)
        cv.create_text(right, mid, anchor="e", text=value, font=val_f if m["counted"] else strike_f, tags=ui,
                       fill=(acc if tier else T.dim) if m["counted"] else T.faint)
        p = it.get("change")
        trend_x = right - 80 * k
        tip = it["id"] in tip_ids
        cv.create_text(trend_x, mid, anchor="e", text=money.percent(p) if p is not None else "–",
                       fill=trend_color(p, T), font=font(s(10), tip, mono), tags=ui)
        star = "★ " if tip else ""
        if wide:
            sparkline(cv, trend_x - 84 * k, mid - 5 * k, 26 * k, 10 * k, it.get("spark"), k, T)    # before the percentage
            cv.create_text(right - 170 * k, mid, anchor="e", text=fmt(it["divine"], rate), fill=T.dim, font=small_f,
                           tags=ui)
            cv.create_text(right - 248 * k, mid, anchor="e", text=money.num(m["count"]), fill=T.text, font=cnt_f, tags=ui)
            name_end = right - 290 * k
            a = tx
            if star:
                a = cv.bbox(cv.create_text(tx, mid, anchor="w", text=star, fill=T.accent2 if T.stars else T.warn,
                                           font=rows_f, tags=ui))[2]
            cv.create_text(a, mid, anchor="w", text=fit(short(it["name"]), rows_f, name_end - a), fill=T.text,
                           font=rows_f, tags=ui)
        else:
            cnt = f" ×{money.num(m['count'])}"
            name_end = trend_x - 44 * k
            nm = fit(star + short(it["name"]), rows_f, name_end - tx - small_f.measure(cnt))
            a = cv.create_text(tx, mid, anchor="w", text=nm, fill=T.text, font=rows_f, tags=ui)
            cv.create_text(cv.bbox(a)[2], mid + 1 * k, anchor="w", text=cnt, fill=T.dim, font=small_f, tags=ui)
    if not wide:
        x = (PAD + tw - GAP / 2) * k
        cv.create_line(x, head * k, x, (head + rows * row) * k, fill=T.line, tags=ui)

    # Footer
    unknown = sum(e["total"] is None for e in found)
    age = time.time() - data["time"]
    rest = t("+{n} more", n=len(items) - rows * cols) + "  ·  " if len(items) > rows * cols else ""
    skipped = [m for m in items if not m["counted"]]
    skip = t("{n} with low trade not counted", n=len(skipped)) + "  ·  " if skipped else ""
    info["foot"] = o.notice or (rest + skip + t("{n} without price", n=unknown) + "  ·  " +
                                t("1 div = {r} ex", r=money.num(rate)) + "  ·  poe.ninja " + age_text(age) +
                                "  ·  " + t("~ low trade  ·  ? uncertain"))
    yf = (h - FOOT / 2 - 1) * k
    cv.create_line(0, (h - FOOT) * k, W * k, (h - FOOT) * k, fill=T.line, tags=ui)
    f = font(s(10), family=T.font)
    cv.create_text(PAD * k, yf, anchor="w", fill=T.warn if age > 3 * 3600 else T.faint, font=f, tags=(ui, "foot"),
                   text=fit(info["foot"], f, (W - 2 * PAD) * k))
    info["items"] = items
    return int(W * k), int(h * k), info


def hit(info, x, y):
    """What is under the mouse: ("button", name), ("row", tag, item) or None."""
    for name, (x1, y1, x2, y2) in info.get("buttons", {}).items():
        if x1 <= x <= x2 and y1 <= y <= y2:
            return ("button", name)
    for x1, y1, x2, y2, tag, m in info.get("rows", []):
        if x1 <= x <= x2 and y1 <= y <= y2:
            return ("row", tag, m)
    return None
