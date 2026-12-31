"""Look of the interface: colors and fonts per design, rounded shapes and the animated starry sky.

Two designs: "standard" (graphite with a light blue accent) and "cosmic" (outer space with a starry sky).
The colors of the price tags in the stash are set separately under "Colors"; they do not depend on the design.
"""
import ctypes
import math
import random
import tkinter as tk
from ctypes import wintypes
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageTk


@dataclass(frozen=True)
class Theme:
    key: str
    sky: str            # window background
    panel: str          # cards and surfaces
    panel_alt: str      # every other table row
    head: str           # header of the value window ("" = transparent)
    line: str           # separator lines
    border: str         # borders
    text: str
    dim: str
    faint: str
    accent: str
    accent_hover: str
    accent_text: str    # text on the accent color
    accent2: str        # second accent, e.g. in the line under the title
    button: str
    button_hover: str
    disabled: str
    error: str
    ok: str
    up: str
    down: str
    warn: str
    hover: str          # row under the mouse
    stars: bool         # starry sky behind the interface
    font: str = "Segoe UI"
    mono: str = "Segoe UI"  # font for values and inputs


STANDARD = Theme(
    key="standard", sky="#0f1115", panel="#161a21", panel_alt="#13161c", head="#171b22", line="#252a33",
    border="#323843", text="#eceae5", dim="#a1a6af", faint="#6f7581", accent="#45b4f5", accent_hover="#76c9f8",
    accent_text="#04131f", accent2="#8ad0fa", button="#20252e", button_hover="#2b313c", disabled="#2a2e36",
    error="#ff6b6b", ok="#5fd38d", up="#5fd38d", down="#ff6b6b", warn="#e9a65a", hover="#1f2a36", stars=False)

COSMIC = Theme(
    key="cosmic", sky="#05060d", panel="#0d1024", panel_alt="#0a0c1e", head="", line="#1f2350", border="#2b2f6b",
    text="#e8eaff", dim="#8a8fc4", faint="#5f6494", accent="#7c5cff", accent_hover="#9a80ff", accent_text="#ffffff",
    accent2="#3fb8ff", button="#1a1e42", button_hover="#262b5c", disabled="#2a2d45", error="#ff5c7a", ok="#4ade80",
    up="#4ade80", down="#ff5c7a", warn="#ffb86b", hover="#1a1e42", stars=True, mono="Consolas")

THEMES = {"standard": STANDARD, "cosmic": COSMIC}
NAMES = {"standard": "Standard", "cosmic": "Cosmic"}


def get(key):
    return THEMES.get(key, STANDARD)


# ---------- Windows ----------
def motion_allowed():
    """False if "Animation effects" are turned off in Windows. The sky then stays still."""
    v = wintypes.BOOL(1)
    try:
        if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0):     # SPI_GETCLIENTAREAANIMATION
            return bool(v.value)
    except Exception:
        pass
    return True


def round_corners(hwnd, small=False):
    """Rounded window corners from Windows 11 on; on Windows 10 the window stays square."""
    try:
        v = ctypes.c_int(3 if small else 2)        # DWMWCP_ROUNDSMALL / DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 33, ctypes.byref(v), ctypes.sizeof(v))
    except Exception:
        pass


# ---------- Shapes ----------
def _mix(a, b, f):
    """Color between a (f=0) and b (f=1)."""
    ca, cb = (int(a[i:i + 2], 16) for i in (1, 3, 5)), (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * f) for x, y in zip(ca, cb))


mix = _mix


def round_points(x1, y1, x2, y2, r, steps=6):
    r = max(0, min(r, (x2 - x1) / 2, (y2 - y1) / 2))
    pts = []
    for cx, cy, a0 in ((x2 - r, y1 + r, -90), (x2 - r, y2 - r, 0), (x1 + r, y2 - r, 90), (x1 + r, y1 + r, 180)):
        for i in range(steps + 1):
            a = math.radians(a0 + 90 * i / steps)
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
    return pts


def round_rect(cv, x1, y1, x2, y2, r, **kw):
    """Rectangle with rounded corners. outline/width as with create_polygon."""
    kw.setdefault("outline", "")
    return cv.create_polygon(round_points(x1, y1, x2, y2, r), **kw)


class RoundButton(tk.Canvas):
    """Button with rounded corners, hover color and hand cursor. main=True: primary action in the accent color."""

    def __init__(self, parent, text, command, theme, main=False, font=None, padx=16, pady=7, radius=10):
        bg = parent["bg"] if "bg" in parent.keys() else theme.sky
        super().__init__(parent, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self.t, self.main, self.command, self.enabled = theme, main, command, True
        self.f = font or (theme.font, 10, "bold")
        probe = tk.Label(self, font=self.f, text=text)
        z = self.winfo_fpixels("1i") / 96
        w, h = probe.winfo_reqwidth() + 2 * padx * z, probe.winfo_reqheight() + 2 * (pady - 2) * z
        probe.destroy()
        self.config(width=w, height=h)
        self.shape = round_rect(self, 1, 1, w - 1, h - 1, radius * z, fill=self.color(False))
        self.label = self.create_text(w / 2, h / 2, text=text, font=self.f,
                                      fill=theme.accent_text if main else theme.text)
        self.bind("<Enter>", lambda _: self.enabled and self.itemconfigure(self.shape, fill=self.color(True)))
        self.bind("<Leave>", lambda _: self.enabled and self.itemconfigure(self.shape, fill=self.color(False)))
        self.bind("<ButtonRelease-1>", lambda e: self.enabled and 0 <= e.x <= w and 0 <= e.y <= h and self.command())

    def color(self, hover):
        t = self.t
        return (t.accent_hover if hover else t.accent) if self.main else (t.button_hover if hover else t.button)

    def set_enabled(self, on):
        self.enabled = on
        self.itemconfigure(self.shape, fill=self.color(False) if on else self.t.disabled)
        self.itemconfigure(self.label, fill=(self.t.accent_text if self.main else self.t.text) if on else self.t.faint)
        self.config(cursor="hand2" if on else "")


# ---------- Starry sky ----------
class Starfield:
    """Animated starry sky as the bottom layers of a canvas: nebula, stars, shooting stars.

    All its items carry the tag "sky"; draw the interface on top as usual and call lower() afterwards.
    Runs only while start() is active; stop() ends the animation cleanly.
    """
    COUNT = 185                       # at about 600 x 670 pixels, larger areas get proportionally more
    FPS = 30
    SHOOTING_STAR_CHANCE = 0.008
    MAX_SHOOTING_STARS = 2
    LAYERS = ((6, 0.8, 0.05), (3, 1.3, 0.12), (1, 2.0, 0.25))     # share, radius px, speed px per frame
    TONES = ["#ffffff"] * 5 + ["#cfd8ff", "#ffe6c7", "#c9b8ff"]
    NEBULA = ("#2a1660", "#0f2a5c", "#1d1450")
    LEVELS = 14                       # brightness levels for twinkling

    def __init__(self, cv, sky="#05060d", scale=1.0, seed=None):
        self.cv, self.sky, self.k = cv, sky, scale
        self.rnd = random.Random(seed)
        self.job, self.w, self.h, self.t = None, 0, 0, 0.0
        self.stars, self.shoots, self.photo = [], [], None
        self.colors = {tone: [_mix(sky, tone, (n + 1) / self.LEVELS) for n in range(self.LEVELS)]
                       for tone in set(self.TONES)}

    # Setup
    def resize(self, w, h):
        w, h = int(w), int(h)
        if (w, h) == (self.w, self.h) and self.stars:
            return
        self.w, self.h = w, h
        self.cv.delete("sky")
        self.stars, self.shoots = [], []
        self.photo = ImageTk.PhotoImage(self._nebula(w, h))
        self.cv.create_image(0, 0, image=self.photo, anchor="nw", tags=("sky", "nebula"))
        area = (w / self.k) * (h / self.k)
        n = int(min(600, max(60, self.COUNT * area / (600 * 670))))
        total = sum(p for p, _, _ in self.LAYERS)
        for share, radius, speed in self.LAYERS:
            for _ in range(round(n * share / total)):
                x, y, r = self.rnd.uniform(0, w), self.rnd.uniform(0, h), radius * self.k
                tone = self.rnd.choice(self.TONES)
                s = {"x": x, "r": r, "v": speed * self.k, "tone": tone, "base": self.rnd.uniform(.5, 1.0),
                     "phase": self.rnd.uniform(0, 2 * math.pi), "freq": self.rnd.uniform(1, 3), "lvl": -1}
                s["id"] = self.cv.create_oval(x - r, y - r, x + r, y + r, fill=self._color(s), outline="",
                                              tags=("sky", "star"))
                self.stars.append(s)
        self.lower()

    def _nebula(self, w, h):
        """Three soft clouds fading out into the sky color. Computed small and scaled up."""
        sw, sh = max(8, w // 6), max(8, h // 6)
        yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
        img = np.zeros((sh, sw, 3), np.float32) + np.array([int(self.sky[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
        spots = ((.22, .18, .55, .55), (.85, .55, .5, .5), (.35, .92, .6, .45))
        for (fx, fy, fr, strength), color in zip(spots, self.NEBULA):
            r = fr * max(sw, sh)
            d = np.sqrt((xx - fx * sw) ** 2 + (yy - fy * sh) ** 2) / r
            a = (np.clip(1 - d, 0, 1) ** 2 * strength)[:, :, None]
            c = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
            img = img * (1 - a) + c * a
        return Image.fromarray(img.clip(0, 255).astype(np.uint8)).resize((max(1, w), max(1, h)), Image.BICUBIC)

    def lower(self):
        """Push the sky below all other items."""
        for tag in ("shoot", "star", "nebula"):
            self.cv.tag_lower(tag)

    def _color(self, s):
        b = s["base"] * (0.62 + 0.38 * math.sin(s["phase"] + self.t * s["freq"]))
        lvl = max(0, min(self.LEVELS - 1, int(b * self.LEVELS)))
        s["lvl"] = lvl
        return self.colors[s["tone"]][lvl]

    # Motion
    def start(self, animate=True):
        self.stop()
        if animate and motion_allowed():
            self.job = self.cv.after(int(1000 / self.FPS), self._frame)

    def stop(self):
        if self.job:
            try:
                self.cv.after_cancel(self.job)
            except tk.TclError:
                pass
            self.job = None

    def clear(self):
        self.stop()
        try:
            self.cv.delete("sky")
        except tk.TclError:
            pass
        self.stars, self.shoots, self.w, self.h = [], [], 0, 0

    def _frame(self):
        self.job = None
        try:
            if not self.cv.winfo_exists():
                return
            self.step()
        except tk.TclError:
            return
        self.job = self.cv.after(int(1000 / self.FPS), self._frame)

    def step(self):
        cv, self.t = self.cv, self.t + 1 / self.FPS
        for s in self.stars:
            s["x"] -= s["v"]
            dx = -s["v"]
            if s["x"] < -s["r"]:                    # out on the left, back in on the right
                s["x"] += self.w + 2 * s["r"]
                dx += self.w + 2 * s["r"]
            cv.move(s["id"], dx, 0)
            b = s["base"] * (0.62 + 0.38 * math.sin(s["phase"] + self.t * s["freq"]))
            lvl = max(0, min(self.LEVELS - 1, int(b * self.LEVELS)))
            if lvl != s["lvl"]:
                s["lvl"] = lvl
                cv.itemconfigure(s["id"], fill=self.colors[s["tone"]][lvl])
        if len(self.shoots) < self.MAX_SHOOTING_STARS and self.rnd.random() < self.SHOOTING_STAR_CHANCE:
            self._new_shoot()
        for sh in list(self.shoots):
            sh["x"] += sh["vx"]
            sh["y"] += sh["vy"]
            sh["age"] += 1
            f = sh["age"] / sh["life"]
            if f >= 1:
                cv.delete(*sh["ids"])
                self.shoots.remove(sh)
                continue
            fade = min(1, f * 5) * (1 - f) ** 1.5           # fade in quickly, fade out slowly
            x, y, L, ux, uy = sh["x"], sh["y"], sh["len"], sh["ux"], sh["uy"]
            tail, mid, head = sh["ids"]
            cv.coords(tail, x - ux * L, y - uy * L, x - ux * L * .4, y - uy * L * .4)
            cv.coords(mid, x - ux * L * .4, y - uy * L * .4, x, y)
            r = 1.3 * self.k
            cv.coords(head, x - r, y - r, x + r, y + r)
            cv.itemconfigure(tail, fill=_mix(self.sky, "#8fa8ff", fade * .45))
            cv.itemconfigure(mid, fill=_mix(self.sky, "#8fa8ff", fade))
            cv.itemconfigure(head, fill=_mix(self.sky, "#ffffff", fade))

    def _new_shoot(self):
        ang = math.radians(self.rnd.uniform(25, 40))          # diagonally down to the left
        speed = self.rnd.uniform(7, 11) * self.k
        ux, uy = -math.cos(ang), math.sin(ang)
        sh = {"x": self.rnd.uniform(.35, 1.05) * self.w, "y": self.rnd.uniform(-.05, .35) * self.h,
              "vx": ux * speed, "vy": uy * speed, "ux": ux, "uy": uy, "age": 0,
              "life": self.rnd.randint(28, 42), "len": self.rnd.uniform(60, 110) * self.k}
        w = max(1, round(1.4 * self.k))
        sh["ids"] = [self.cv.create_line(0, 0, 0, 0, fill=self.sky, width=w, tags=("sky", "shoot")),
                     self.cv.create_line(0, 0, 0, 0, fill=self.sky, width=w, tags=("sky", "shoot")),
                     self.cv.create_oval(0, 0, 0, 0, fill=self.sky, outline="", tags=("sky", "shoot"))]
        for i in sh["ids"]:                     # above the stars, below the interface
            self.cv.tag_raise(i, "star")
        self.shoots.append(sh)
