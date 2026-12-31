"""Stashify: shows market prices right in your Path of Exile 2 stash.

Only reads the screen; sends no input to the game and reads no game memory.
GGG rule: at most ONE screen capture per manual key press. grab() may therefore only run via the scan key
(scan -> work), never via timers, buttons or any other automation.
Hiding (Esc, own key, button) does not read the screen and sends nothing to the game.
"""
import ctypes
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
import traceback
from ctypes import wintypes

os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")   # leave CPU cores to the game
import cv2
import mss
import numpy as np

import config
import export
import i18n
import money
import panel
import prices
import recognize as R
import stash
import tabs
import theme
from i18n import t
from paths import DATA, RES

VERSION = config.VERSION
NAME = "Stashify"
WINDOW = os.environ.get("STASHIFY_WINDOW") or "Path of Exile 2"       # other title only for tools/e2e.py
CLICK_THROUGH = 0x20 | 0x80000 | 0x8000000 | 0x80    # no clicks, no focus, no taskbar entry
KEY = "#010203"          # drawn transparent
BTN = (469, 772, 180, 30)   # position of the button at 1080p
THIN_DIV = stash.THIN_DIV   # less trade (in div) counts as a thin market
VK_ESCAPE = 0x1B
PLATE = "#0d0b12"        # background of the price tags
HILITE = "#ffffff"       # outline of items whose row in the value window is under the mouse
u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
HWND, LP = wintypes.HWND, ctypes.c_ssize_t
u32.GetForegroundWindow.restype = u32.GetParent.restype = HWND
u32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
u32.GetClientRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
u32.ClientToScreen.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
u32.GetParent.argtypes = u32.SetForegroundWindow.argtypes = [HWND]
u32.GetWindowLongPtrW.argtypes, u32.GetWindowLongPtrW.restype = [HWND, ctypes.c_int], LP
u32.SetWindowLongPtrW.argtypes, u32.SetWindowLongPtrW.restype = [HWND, ctypes.c_int, LP], LP
u32.RegisterHotKey.argtypes = [HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
u32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
u32.GetAsyncKeyState.argtypes, u32.GetAsyncKeyState.restype = [ctypes.c_int], ctypes.c_short
k32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
k32.CreateEventW.restype = wintypes.HANDLE
k32.SetEvent.argtypes = [wintypes.HANDLE]
k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
game_hwnd = None


def game_rect(title=WINDOW):
    """Client area of the game (x, y, w, h), only while it is in the foreground."""
    global game_hwnd
    h = u32.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(256)
    u32.GetWindowTextW(h, buf, 256)
    if not h or buf.value.strip() != title:
        return None
    game_hwnd = h
    rc, pt = wintypes.RECT(), wintypes.POINT(0, 0)
    u32.GetClientRect(h, ctypes.byref(rc))
    u32.ClientToScreen(h, ctypes.byref(pt))
    return (pt.x, pt.y, rc.right, rc.bottom) if rc.bottom > 0 else None


def grab(rect):
    x, y, w, h = rect
    with mss.MSS() as s:
        return np.array(s.grab({"left": x, "top": y, "width": w, "height": h}))[:, :, :3].copy()


def grab_1080(rect):
    """Whole game window, scaled to 1080 rows."""
    img, f = grab(rect), 1080 / rect[3]
    return img if abs(f - 1) < .001 else cv2.resize(img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)


class Fmt:
    """Price in Divine -> text, in the chosen unit."""

    def __init__(self, unit="auto"):
        self.unit = unit

    def __call__(self, div, rate):
        return money.fmt(div, rate, self.unit)


fmt = Fmt()


def tier_of(div, rate, limits):
    """Value tier 0 (low value) to 3 by the configured limits [ex, ex, div]."""
    ex = div * rate
    return 3 if div >= limits[2] else 2 if ex >= limits[1] else 1 if ex >= limits[0] else 0


def evaluate(found, data, limits):
    rate = data["rates"]["exalted"]
    for e in found:
        i = e["item"]
        e["total"] = i["divine"] * e["count"] if i and i["divine"] else None
        e["tier"] = tier_of(e["total"] or 0, rate, limits)
        e["mark"] = "" if not i else "?" if not e["sure"] else "~" if (i.get("volume") or 0) < THIN_DIV else ""
    return found


def plate(cv, x1, y1, x2, y2, r, **kw):
    """Rectangle with rounded corners."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2,
           x1, y2 - r, x1, y1 + r, x1, y1]
    return cv.create_polygon(pts, smooth=True, **kw)


def draw_labels(cv, k, found, data, colors, show_small, fmt=fmt):
    """Draw price tags on the slots in the stash.

    Tier 0: subtle grey tag. Tiers 1 and 2: dark tag with border and text in the tier color.
    Tier 3: tag filled with the tier color. The icon stays visible and valuable items stand out.
    """
    rate = data["rates"]["exalted"]
    for e in found:
        tier = e["tier"]
        if not e["item"] or (not tier and not show_small):
            continue
        x, y, size, small = e["x"] * k, e["y"] * k, e["size"] * k, e["size"] < 40
        base = y + e.get("h", e["size"]) * k        # bottom edge, also for items spanning several cells
        acc, on = colors[tier]
        if tier:
            cv.create_rectangle(x + 2, y + 2, x + size - 2, base - 2, outline=acc,
                                width=max(1, round((1 if small or tier == 1 else 2) * k)))
        if small:       # quad tab: only label items worth it, the rest is listed in the value window
            if not tier:
                continue
            txt, high, px = money.short(fmt(e["total"], rate)), 12, 9
        elif e["total"] is None:
            txt, high, px = t("no price"), 14, 10
        else:
            txt = e["mark"] + fmt(e["total"], rate)
            high, px = (17, 12) if tier else (14, 10.5)
            if e["size"] < 50:
                high, px = high - 1, px - .5
        f = panel.font(max(8, int(round(px * k))), bold=tier > 0)
        w = min(size - 3 * k, f.measure(txt) + 9 * k)
        cx, top = x + size / 2, base - (high + 3) * k
        if tier == 3:
            fill, line, text = acc, "#000000", on
        elif tier:
            fill, line, text = PLATE, acc, acc
        else:
            fill, line, text = PLATE, "#3a3444", on
        plate(cv, cx - w / 2, top, cx + w / 2, base - 3 * k, 3 * k, fill=fill, outline=line, width=1)
        cv.create_text(cx, (top + base - 3 * k) / 2, text=panel.fit(txt, f, w - 4 * k), fill=text, font=f)


def handle(win):
    win.update_idletasks()
    return u32.GetParent(win.winfo_id()) or win.winfo_id()


def ex_style(win, flags):
    h = handle(win)
    u32.SetWindowLongPtrW(h, -20, u32.GetWindowLongPtrW(h, -20) | flags)


def no_taskbar(win, owner):
    """Normal window without taskbar entry: owned by an invisible window. Call before showing it."""
    h = handle(win)
    u32.SetWindowLongPtrW(h, -8, handle(owner))
    u32.SetWindowLongPtrW(h, -16, u32.GetWindowLongPtrW(h, -16) & ~0x20000)     # no taskbar entry, no minimizing


class Hotkeys(threading.Thread):
    """Global hotkeys in their own message loop; can be changed at runtime."""

    def __init__(self, q):
        super().__init__(daemon=True)
        self.q, self.want, self.tid, self.ready = q, {}, None, threading.Event()

    def set(self, keys):
        self.want = dict(keys)
        self.ready.wait(3)
        u32.PostThreadMessageW(self.tid, 0x8001, 0, 0)

    def run(self):
        self.tid, active, msg = k32.GetCurrentThreadId(), {}, wintypes.MSG()
        u32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)      # create the message queue
        self.ready.set()
        while u32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312:
                self.q.put(("key", active.get(msg.wParam)))
            elif msg.message == 0x8001:
                for n in active:
                    u32.UnregisterHotKey(None, n)
                active, failed = {}, []
                for n, (action, text) in enumerate(self.want.items(), 1):
                    hk = config.parse_hotkey(text)
                    if not hk:
                        continue
                    if u32.RegisterHotKey(None, n, hk[0] | 0x4000, hk[1]):
                        active[n] = action
                    else:
                        failed.append(text)
                self.q.put(("hotkeys", failed))


class App:
    def __init__(self):
        self.cfg, self.q = config.load(), queue.Queue()
        i18n.set_lang(self.cfg["lang"])
        self.T = theme.get(self.cfg["theme"])
        self.visible = self.busy = self.dragging = self.esc_down = self.stash_new = False
        self.data = self.matcher = self.timer = self.last = self.settings = self.tray = None
        self.status, self.status_kind, self.leagues, self.wake = t("Loading prices ..."), "load", [], threading.Event()
        self.rect = self.hover_row = self.panel_info = self.sky = self.stash = self.esc_job = self.notice_job = None
        self.by_id, self.by_id_time = {}, None
        self.root = tk.Tk()
        self.root.title(NAME)
        self.root.iconbitmap(default=str(RES / "app.ico"))          # applies to all windows
        self.window(self.root)
        self.root.attributes("-transparentcolor", KEY)              # resets the window styles, so it comes first
        ex_style(self.root, CLICK_THROUGH)
        self.owner = tk.Toplevel(self.root)                         # always stays invisible
        self.owner.withdraw()
        self.cv = tk.Canvas(self.root, bg=KEY, highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.pw = self.window(tk.Toplevel(self.root))
        self.pc = tk.Canvas(self.pw, bg=self.T.sky, highlightthickness=0)
        self.pc.pack(fill="both", expand=True)
        theme.round_corners(handle(self.pw))
        self.drag(self.pc, self.pw, self.panel_moved, self.panel_clicked)
        self.pc.bind("<Motion>", self.panel_hover)
        self.pc.bind("<Leave>", lambda _: self.highlight(None))
        self.btn, self.btn_label = self.make_button(self.hide)
        self.btn2, self.btn2_label = self.make_button(self.toggle_panel)
        self.hotkeys = Hotkeys(self.q)

    @staticmethod
    def window(win, flags=0):
        """Borderless window above the game that does not take its focus."""
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        ex_style(win, flags | 0x8000000 | 0x80)
        return win

    def drag(self, widget, win, moved, clicked):
        """Left mouse button: dragging moves the window, a short click calls clicked."""
        st = {}

        def press(e):
            st.update(x=e.x_root, y=e.y_root, wx=win.winfo_x(), wy=win.winfo_y(), on=False)
            self.refocus()

        def move(e):
            if not st:
                return
            dx, dy = e.x_root - st["x"], e.y_root - st["y"]
            if st["on"] or abs(dx) + abs(dy) > 7:
                st["on"] = self.dragging = True
                st["pos"] = st["wx"] + dx, st["wy"] + dy
                win.geometry("+%d+%d" % st["pos"])

        def release(e):
            if not st:
                return
            pos, self.dragging = st.get("pos"), False
            st.clear()
            moved(win, *pos) if pos else clicked(e)
        widget.bind("<ButtonPress-1>", press)
        widget.bind("<B1-Motion>", move)
        widget.bind("<ButtonRelease-1>", release)

    def refocus(self):
        """Give the focus back to the game in case Windows moved it."""
        if game_hwnd and u32.GetForegroundWindow() != game_hwnd:
            u32.SetForegroundWindow(game_hwnd)

    def make_button(self, action):
        win = self.window(tk.Toplevel(self.root))
        lab = tk.Label(win, cursor="hand2", highlightthickness=1)
        lab.pack(fill="both", expand=True)
        self.style_button(lab)
        self.drag(lab, win, self.button_moved, lambda _: self.root.after(40, action))
        lab.bind("<Enter>", lambda _: lab.config(bg=self.T.button_hover))
        lab.bind("<Leave>", lambda _: lab.config(bg=self.T.button))
        theme.round_corners(handle(win), small=True)
        return win, lab

    def style_button(self, lab):
        T = self.T
        lab.config(bg=T.button, fg=T.text, highlightbackground=T.accent if T.stars else T.border)

    def run(self):
        self.hotkeys.start()
        self.hotkeys.set(self.cfg["hotkeys"])
        threading.Thread(target=self.refresher, daemon=True).start()
        self.start_tray()
        self.root.after(50, self.pump)
        self.root.after(500, self.tick)
        if not self.cfg["setup_done"]:
            self.open_settings()
        self.root.mainloop()

    def start_tray(self):
        try:
            import pystray
            from PIL import Image
            put = lambda what: lambda *_: self.q.put((what, None))
            self.tray = pystray.Icon(NAME, Image.open(RES / "app.ico"), NAME, pystray.Menu(
                pystray.MenuItem(lambda _: t("Settings"), put("settings"), default=True),
                pystray.MenuItem(lambda _: t("Reset window and buttons"), put("reset")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(lambda _: t("Quit"), put("quit"))))
            self.tray.run_detached()
        except Exception:
            traceback.print_exc()

    def quit(self):
        if self.sky:
            self.sky.stop()
        if self.tray:
            self.tray.stop()
        self.root.destroy()

    def refresher(self):
        while True:
            league = self.cfg["league"]
            try:
                if not self.leagues:
                    self.leagues = prices.leagues()
                league = league or self.leagues[0]
                data = prices.load(league, self.cfg["refresh_min"])
                if not self.data or data["time"] != self.data["time"] or data.get("league") != self.data.get("league"):
                    data["league"] = league
                    self.matcher, self.data = R.Matcher(data["items"]), data
                self.status, self.status_kind = t("{n} prices loaded ({league})", n=len(data["items"]), league=league), "ok"
            except Exception as e:
                traceback.print_exc()
                if self.data and self.data.get("league") != league:
                    self.data = self.matcher = None         # never show prices of another league
                self.status = t("No prices for {league}: {e}", league=league or t("the league"), e=e)
                self.status_kind = "error"
            self.q.put(("status", None))
            self.wake.wait(120)
            self.wake.clear()

    def pump(self):
        try:
            while True:
                kind, arg = self.q.get_nowait()
                if kind == "quit":
                    self.quit()
                    return
                if kind == "key":
                    {"scan": self.scan, "hide": self.hide, "panel": self.toggle_panel,
                     "settings": self.open_settings}.get(arg, int)()
                elif kind == "result":
                    self.busy = False
                    self.show(*arg)
                elif kind == "error":
                    self.busy = False
                    self.message(*arg)
                elif kind == "settings":
                    self.open_settings()
                elif kind == "reset":
                    self.reset_positions()
                elif kind in ("status", "hotkeys") and self.settings:
                    self.settings.notify(kind, arg)
                elif kind == "hotkeys" and arg:
                    self.open_settings()
                    self.settings.notify(kind, arg)
        except queue.Empty:
            pass
        except Exception:
            traceback.print_exc()
        self.root.after(50, self.pump)

    # ---------- Settings ----------
    def open_settings(self):
        if self.settings:
            self.settings.focus()
            return
        import settings
        self.hide()
        self.settings = settings.Settings(self, wizard=not self.cfg["setup_done"], prepare=lambda w: no_taskbar(w, self.owner))

    def apply(self, cfg):
        """Apply and save new settings."""
        league = cfg["league"] != self.cfg["league"]
        self.cfg = cfg
        self.save()
        self.hotkeys.set(cfg["hotkeys"])
        self.restyle()
        if league:
            self.status, self.status_kind = t("Loading prices ..."), "load"
            self.stash = None
            self.wake.set()

    def restyle(self):
        """Apply language and design from the settings."""
        i18n.set_lang(self.cfg["lang"])
        T = self.T = theme.get(self.cfg["theme"])
        for lab in (self.btn_label, self.btn2_label):
            self.style_button(lab)
        self.pc.config(bg=T.sky)
        if not T.stars and self.sky:
            self.sky.clear()
            self.sky = None
        if self.tray:
            try:
                self.tray.update_menu()
            except Exception:
                pass
        self.place_panel()
        self.place_buttons()

    def save(self):
        try:
            config.save(self.cfg)
        except OSError:
            traceback.print_exc()

    def reset_positions(self):
        self.cfg["panel_pos"] = self.cfg["button_pos"] = None
        self.save()
        self.place_panel()

    # ---------- Buttons ----------
    def tick(self):
        """Keeps the buttons at the game window. Only reads its title and position, never the screen."""
        try:
            if not self.dragging:
                self.rect = game_rect()
                self.place_buttons()
        except Exception:
            traceback.print_exc()
        self.root.after(500, self.tick)

    def hide_hint(self):
        """Key for hiding, shown in the button label, e.g. " (Esc)"."""
        keys = (["Esc"] if self.cfg["esc_hides"] else []) + ([config.key_label(self.cfg["hotkeys"]["hide"])]
                                                              if self.cfg["hotkeys"]["hide"] else [])
        return f" ({keys[0]})" if keys else ""

    def place_buttons(self):
        show = self.cfg["show_buttons"] and self.visible and self.last and self.rect and not self.dragging
        k = self.rect[3] / 1080 if self.rect else 1
        bx, by, w, h = (int(v * k) for v in BTN)
        if self.cfg["button_pos"]:
            bx, by = (int(v * k) for v in self.cfg["button_pos"])
        side = -1 if bx >= w + 8 else 1
        for win, lab, on, dx, text in (
                (self.btn, self.btn_label, show, 0, t("Hide values") + self.hide_hint()),
                (self.btn2, self.btn2_label, show, side,
                 t("Hide window") if self.cfg["show_panel"] else t("Show window"))):
            if not on:
                if win.winfo_viewable() and not self.dragging:
                    win.withdraw()
                continue
            lab.config(text=text, font=(self.T.font, -max(9, int(13 * k)), "bold"))
            self.put(win, bx + dx * (w + 8), by, w, h)

    def put(self, win, x, y, w, h):
        """Place a window relative to the game and show it."""
        geo = f"{w}x{h}+{self.rect[0] + x}+{self.rect[1] + y}"
        if win.geometry() != geo or not win.winfo_viewable():
            win.geometry(geo)
            win.deiconify()
            win.attributes("-topmost", True)

    def rel(self, win, x, y):
        """Position of a window in the game, in 1080p units and inside the picture."""
        k = self.rect[3] / 1080
        x = min(max(0, x - self.rect[0]), max(0, self.rect[2] - win.winfo_width()))
        y = min(max(0, y - self.rect[1]), max(0, self.rect[3] - win.winfo_height()))
        return [round(x / k), round(y / k)]

    def button_moved(self, win, x, y):
        if not self.rect:
            return
        x, y = self.rel(win, x, y)
        if win is self.btn2:        # the position of the main button is what gets saved
            x += (BTN[2] + 8) * (1 if self.btn.winfo_x() > self.btn2.winfo_x() or x < BTN[2] else -1)
        self.cfg["button_pos"] = [min(max(0, x), int(self.rect[2] / self.rect[3] * 1080) - BTN[2]), y]
        self.save()
        self.place_buttons()

    # ---------- Scan ----------
    def scan(self):
        """Scan key: reads the screen exactly once, also when values are already shown (then anew)."""
        rect = game_rect()
        if self.busy or not rect:
            return
        self.rect = rect
        if not self.matcher:
            self.message(self.status, rect)
            return
        self.busy = True
        shown = self.visible or self.btn.winfo_viewable() or self.btn2.winfo_viewable()
        if shown:       # hide our own windows first, otherwise they would be in the picture
            self.hide()
        start = lambda: threading.Thread(target=self.work, args=(rect,), daemon=True).start()
        self.root.after(150 if shown else 0, start)

    def work(self, rect):
        try:
            img, data, matcher = grab_1080(rect), self.data, self.matcher
            tab = tabs.read(img, matcher)
            if tab is None:
                self.q.put(("error", (t("No open stash found"), rect)))
                return
            if self.cfg["save_scans"]:      # last scan per tab kind, only the stash area
                (DATA / "scans").mkdir(exist_ok=True)
                ok, png = cv2.imencode(".png", img[:800, :700])
                (DATA / "scans" / (re.sub(r"\W+", "_", tab["title"]) + ".png")).write_bytes(png.tobytes())
            found = evaluate(tab["found"], data, self.cfg["limits"])
            if not any(e["total"] for e in found):
                self.q.put(("error", (t("{title}: no items with a market price found", title=t(tab["title"])), rect)))
                return
            self.q.put(("result", (rect, found, data, tab["title"], tabs.list_bottom(img))))
        except Exception:
            traceback.print_exc()
            self.q.put(("error", (t("Scan failed, see log.txt in the data folder"), rect)))

    # ---------- Display ----------
    def place(self, rect):
        x, y, w, h = rect
        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.cv.delete("all")
        ex_style(self.root, CLICK_THROUGH)
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        ex_style(self.root, CLICK_THROUGH)
        self.visible = True
        self.esc_down = bool(u32.GetAsyncKeyState(VK_ESCAPE) & 0x8000)     # also clears the "pressed since last call" bit
        if not self.esc_job:
            self.esc_job = self.root.after(20, self.esc_poll)

    def esc_poll(self):
        """Esc in the game hides the values. Only reads whether the key is pressed; the game still receives it."""
        self.esc_job = None
        if not self.visible:
            return
        state = u32.GetAsyncKeyState(VK_ESCAPE)
        down = bool(state & 0x8000)
        # pressed = down now and not before, or tapped briefly between two polls (lowest bit)
        pressed, self.esc_down = (down and not self.esc_down) or bool(state & 1), down
        if pressed and self.cfg["esc_hides"] and game_hwnd and u32.GetForegroundWindow() == game_hwnd:
            self.hide()
            return
        self.esc_job = self.root.after(20, self.esc_poll)

    def hide(self):
        for job in ("timer", "esc_job", "notice_job"):
            if getattr(self, job):
                self.root.after_cancel(getattr(self, job))
                setattr(self, job, None)
        if self.sky:
            self.sky.stop()
        self.root.withdraw()
        self.pw.withdraw()
        self.visible, self.last = False, None
        self.cv.delete("all")
        self.place_buttons()

    def message(self, text, rect):
        self.place(rect)
        T = self.T
        t_ = self.cv.create_text(30, 80, text=text, fill=T.text, anchor="w", font=(T.font, 13, "bold"))
        b = self.cv.bbox(t_)
        box = theme.round_rect(self.cv, b[0] - 12, b[1] - 7, b[2] + 12, b[3] + 7, 8, fill=T.panel, outline=T.accent, width=1)
        self.cv.tag_lower(box)
        self.timer = self.root.after(2500, self.hide)

    def show(self, rect, found, data, title, list_bottom):
        if game_rect() != rect or self.settings:
            return
        self.place(rect)
        k, colors = rect[3] / 1080, config.tiers(self.cfg)
        draw_labels(self.cv, k, found, data, colors, self.cfg["show_small"], Fmt(self.cfg["unit"]))
        # default place: below the expanded tab list, so tabs can still be switched
        self.auto_top = min(list_bottom + 8, 420) if list_bottom else panel.TOP
        self.remember(found, data, title)
        self.last = (found, data, title)
        self.place_panel()
        self.place_buttons()
        self.timer = self.root.after(500, self.watch, rect)

    def remember(self, found, data, title):
        """Add the scan to the stash total and keep today's value."""
        try:
            league = data.get("league") or ""
            if not self.stash or self.stash.league != league:
                self.stash = stash.Stash(league)
            if self.by_id_time != data["time"]:
                self.by_id, self.by_id_time = {i["id"]: i for i in data["items"]}, data["time"]
            _, self.stash_new = self.stash.record(title, found)
            self.stash.note_day(self.stash.total(self.by_id, self.cfg["exclude_thin"]))
            self.stash.save()
        except Exception:
            traceback.print_exc()

    def place_panel(self):
        """Draw the value window and put it at its saved or automatic place."""
        if not (self.visible and self.last and self.cfg["show_panel"] and self.rect):
            self.pw.withdraw()
            if self.sky:
                self.sky.stop()
            return
        found, data, title = self.last
        k, pos, limits, T = self.rect[3] / 1080, self.cfg["panel_pos"], self.cfg["limits"], self.T
        self.pc.delete("ui")
        self.cv.delete("hl")
        summary = None
        if self.stash and self.cfg["stash_total"]:
            summary = self.stash.summary(self.by_id, self.cfg["exclude_thin"])
        o = panel.options(theme=T, colors=config.tiers(self.cfg), fmt=Fmt(self.cfg["unit"]),
                          tier_of=lambda d, r: tier_of(d, r, limits), skip_thin=self.cfg["exclude_thin"],
                          tips=self.cfg["tips"], tip_rise=self.cfg["tip_rise"], tip_min_ex=limits[0],
                          stash=summary, stash_new=self.stash_new)
        w, h, self.panel_info = panel.draw(self.pc, k, panel.TOP if pos else self.auto_top, found, data, t(title), o)
        self.hover_row = None
        if T.stars:
            if not self.sky:
                self.sky = theme.Starfield(self.pc, T.sky, k)
            self.sky.k = k
            self.sky.resize(w, h)
            self.sky.lower()
            self.sky.start(self.cfg["animate"])
        x, y = [int(v * k) for v in (pos or (panel.X, self.auto_top))]
        self.put(self.pw, max(0, min(x, self.rect[2] - w)), max(0, min(y, self.rect[3] - h)), w, h)

    def panel_moved(self, win, x, y):
        if self.rect:
            self.cfg["panel_pos"] = self.rel(win, x, y)
            self.save()
            self.place_panel()

    def panel_clicked(self, e):
        h = panel.hit(self.panel_info or {}, e.x, e.y)
        if not h or h[0] != "button":
            return
        action = {"close": self.toggle_panel, "gear": self.open_settings, "copy": self.copy_tab}[h[1]]
        self.root.after(40, action)

    def copy_tab(self):
        """Copy the table of the tab to the clipboard, to paste it into Excel or Discord."""
        if not self.last or not self.panel_info:
            return
        _, data, title = self.last
        rows = export.tab_rows(t(title), self.panel_info["items"], data["rates"]["exalted"], self.panel_info["tips"])
        ok = export.copy(export.tsv(rows))
        self.notice(t("✓ {n} rows copied, paste them into Excel for example", n=len(rows)) if ok
                    else t("Clipboard is busy, please try again"))

    def notice(self, text):
        """Short message in the footer of the value window."""
        if self.notice_job:
            self.root.after_cancel(self.notice_job)
        f = panel.font(max(7, int(10 * self.rect[3] / 1080)), family=self.T.font)
        self.pc.itemconfigure("foot", text=panel.fit(text, f, (panel.W - 2 * panel.PAD) * self.rect[3] / 1080),
                              fill=self.T.ok)
        self.notice_job = self.root.after(3000, self.end_notice)

    def end_notice(self):
        self.notice_job = None
        if self.panel_info:
            f = panel.font(max(7, int(10 * self.rect[3] / 1080)), family=self.T.font)
            self.pc.itemconfigure("foot", fill=self.T.faint, text=panel.fit(
                self.panel_info["foot"], f, (panel.W - 2 * panel.PAD) * self.rect[3] / 1080))

    def panel_hover(self, e):
        if not self.rect:
            return
        h = panel.hit(self.panel_info or {}, e.x, e.y)
        for name in panel.BUTTONS:
            self.pc.itemconfigure(name[0] + "_bg", fill=self.T.button_hover if h == ("button", name[0]) else self.T.button)
        self.pc.config(cursor="hand2" if h and h[0] == "button"
                       else "fleur" if e.y < panel.DRAG * self.rect[3] / 1080 else "")
        self.highlight(h[1] if h and h[0] == "row" else None, h[2] if h and h[0] == "row" else None)

    def highlight(self, tag, m=None):
        """Row of the value window under the mouse: outline the items in the stash, details in the footer."""
        if tag == self.hover_row or not self.last or not self.panel_info:
            return
        info = self.panel_info
        if self.hover_row:
            self.pc.itemconfigure(self.hover_row + "_bg", fill=info["fills"].get(self.hover_row, ""))
        self.cv.delete("hl")
        self.hover_row = tag
        k = self.rect[3] / 1080
        f = panel.font(max(7, int(10 * k)), family=self.T.font)
        width = (panel.W - 2 * panel.PAD) * k
        if not m:
            if not self.notice_job:
                self.pc.itemconfigure("foot", text=panel.fit(info["foot"], f, width))
            return
        self.pc.itemconfigure(tag + "_bg", fill=self.T.hover)
        found, data, _ = self.last
        for e in found:
            if e["item"] and e["item"]["id"] == m["item"]["id"]:
                x, y = e["x"] * k, e["y"] * k
                self.cv.create_rectangle(x, y, x + e["size"] * k, y + e.get("h", e["size"]) * k, outline=HILITE,
                                         width=max(2, round(3 * k)), tags="hl")
        if not self.notice_job:
            tip = panel.tooltip(m, data["rates"]["exalted"], Fmt(self.cfg["unit"]), m["item"]["id"] in info["tips"])
            self.pc.itemconfigure("foot", text=panel.fit(tip, f, width))

    def toggle_panel(self):
        """Toggle only the value window; the tags in the stash stay. Remembered."""
        self.cfg["show_panel"] = not self.cfg["show_panel"]
        self.save()
        self.place_panel()
        self.place_buttons()

    def watch(self, rect):
        """Hides as soon as the game loses focus or its window moves. Does not read the screen."""
        if not self.dragging and game_rect() != rect:
            self.hide()
            return
        self.timer = self.root.after(300, self.watch, rect)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":       # checks the built program without the game
        img = cv2.imdecode(np.fromfile(sys.argv[2], np.uint8), cv2.IMREAD_COLOR)
        data = prices.load(prices.leagues()[0], 30)
        tab = tabs.read(img, R.Matcher(data["items"]))
        found = evaluate(tab["found"], data, config.DEFAULT["limits"])
        lines = [tab["title"]] + [f"{e['count']}x {e['item']['name']} {fmt(e['total'], data['rates']['exalted'])}"
                                  for e in sorted((e for e in found if e["total"]), key=lambda e: -e["total"])]
        (DATA / "selftest.txt").write_text("\n".join(lines), encoding="utf-8")
        return
    # single instance: a second start opens the settings of the running one
    ev = k32.CreateEventW(None, False, False, "Local\\Stashify")
    if ctypes.get_last_error() == 183:
        k32.SetEvent(ev)
        return
    log = open(DATA / "log.txt", "w", encoding="utf-8", buffering=1)
    if sys.stdout is None or getattr(sys, "frozen", False):
        sys.stdout = sys.stderr = log
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Stashify.Overlay")    # own taskbar icon
    app = App()

    def other_start():
        while True:
            if k32.WaitForSingleObject(ev, 0xFFFFFFFF) == 0:
                app.q.put(("settings", None))
    threading.Thread(target=other_start, daemon=True).start()
    app.run()


if __name__ == "__main__":
    main()
