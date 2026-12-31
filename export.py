"""Export lists: to the clipboard (to paste into Excel or Discord) or as a CSV file.

Numbers without thousands separators and with the decimal mark of the language, so Excel recognizes them.
CSV uses a comma in English and a semicolon in German; always UTF-8 with BOM, otherwise Excel garbles umlauts.
"""
import csv
import ctypes
import io
from ctypes import wintypes

import i18n
import money
from i18n import t

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
u32.OpenClipboard.argtypes = [wintypes.HWND]
u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
u32.SetClipboardData.restype = wintypes.HANDLE
k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
k32.GlobalAlloc.restype = wintypes.HGLOBAL
k32.GlobalLock.argtypes = k32.GlobalUnlock.argtypes = k32.GlobalFree.argtypes = [wintypes.HGLOBAL]
k32.GlobalLock.restype = ctypes.c_void_p


def header():
    return [t("Tab"), t("Item"), t("Category"), t("Count"), t("Unit price (div)"), t("Unit price (ex)"),
            t("Value (div)"), t("Value (ex)"), t("7 days (%)"), t("Trade volume (div)"), t("Note")]


def row(tab, item, count, rate, note=""):
    unit = item.get("divine") or 0
    ch, vol = item.get("change"), item.get("volume")
    return [tab, item["name"], item.get("category", ""), str(int(count)), money.plain(unit, 6),
            money.plain(unit * rate, 3), money.plain(unit * count, 4), money.plain(unit * count * rate, 2),
            money.plain(ch, 1) if ch is not None else "", money.plain(vol, 1) if vol is not None else "", note]


def note(m, tip=False):
    """Notes on a row as text."""
    parts = []
    if m.get("mark") == "?":
        parts.append(t("uncertain match"))
    if m.get("thin"):
        parts.append(t("low trade"))
    if not m.get("counted", True):
        parts.append(t("not counted"))
    if tip:
        parts.append(t("Sell tip"))
    return ", ".join(parts)


def tab_rows(title, merged, rate, tip_ids=()):
    """Rows of one tab from panel.merge()."""
    return [row(title, m["item"], m["count"], rate, note(m, m["item"]["id"] in tip_ids)) for m in merged]


def stash_rows(stash, by_id, rate):
    """All remembered tabs, the items of each tab sorted by value."""
    out = []
    for n, tab in enumerate(stash.tabs, 1):
        counts = {}
        for id_, _, _, c in tab["items"]:
            counts[id_] = counts.get(id_, 0) + c
        items = [(by_id[i], c) for i, c in counts.items() if i in by_id]
        items.sort(key=lambda ic: -(ic[0].get("divine") or 0) * ic[1])
        name = f"{n}. {t(tab['title'])}"
        out += [row(name, i, c, rate) for i, c in items]
    return out


def tsv(rows):
    """Text for the clipboard: tabs, Windows line endings."""
    clean = lambda s: str(s).replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return "\r\n".join("\t".join(clean(c) for c in r) for r in [header()] + rows) + "\r\n"


def csv_text(rows):
    buf = io.StringIO()
    csv.writer(buf, delimiter=";" if i18n.LANG == "de" else ",", lineterminator="\r\n").writerows([header()] + rows)
    return buf.getvalue()


def save_csv(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        f.write(csv_text(rows))


def copy(text):
    """Put text on the Windows clipboard. It stays there after the program exits (unlike tkinter's clipboard)."""
    data = text.encode("utf-16-le") + b"\0\0"
    for _ in range(10):                 # another program may hold the clipboard for a moment
        if u32.OpenClipboard(None):
            break
        k32.Sleep(20)
    else:
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(data))      # GMEM_MOVEABLE
        if not h:
            return False
        p = k32.GlobalLock(h)
        if not p:
            k32.GlobalFree(h)
            return False
        ctypes.memmove(p, data, len(data))
        k32.GlobalUnlock(h)
        if not u32.SetClipboardData(13, h):          # CF_UNICODETEXT; afterwards Windows owns the memory
            k32.GlobalFree(h)
            return False
        return True
    finally:
        u32.CloseClipboard()


def paste():
    """Text from the clipboard, used by the tests."""
    u32.GetClipboardData.restype = wintypes.HANDLE
    if not u32.OpenClipboard(None):
        return None
    try:
        h = u32.GetClipboardData(13)
        if not h:
            return None
        p = k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p)
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()
