"""Setup on first start and the settings window.

The whole window is one canvas: at the bottom (with the "cosmic" design) the starry sky, above it the title, the tabs
and the cards of a page. Cards are frames placed on rounded surfaces via create_window.
"""
import copy
import datetime
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import colorchooser, filedialog, ttk

import config
import export
import i18n
import money
import panel
import stash as stashmod
import theme
from i18n import t
from paths import DATA

PAGES = ["General", "Hotkeys", "Colors", "Design"]         # also the steps of the setup
TABS = PAGES + ["Stash", "About"]
LEVELS = ["Low value", "Worth it", "Valuable", "Very valuable"]
AUTO = "Automatic (current league)"
WIDTH, HEIGHT = 660, 690                # at 100 % scaling
PADX, GAP = 26, 10


class Settings:
    def __init__(self, app, wizard, prepare):
        self.app, self.cfg, self.wizard = app, copy.deepcopy(app.cfg), wizard
        self.page, self.capture, self.widgets, self.items, self.checks = ("Welcome" if wizard else PAGES[0]), None, [], [], {}
        self.confirm_forget = False
        w = self.win = tk.Toplevel(app.root)
        w.withdraw()
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close)
        self.z = w.winfo_fpixels("1i") / 96
        self.W = int(WIDTH * self.z)
        self.H = int(min(HEIGHT * self.z, w.winfo_screenheight() - 50 * self.z))
        self.cv = tk.Canvas(w, width=self.W, height=self.H, highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)
        self.sky = None
        w.bind("<KeyPress>", self.key)
        self.restyle()
        w.geometry(f"{self.W}x{self.H}+{(w.winfo_screenwidth() - self.W) // 2}+{max(0, (w.winfo_screenheight() - self.H) // 3)}")
        prepare(w)
        self.focus()

    # ---------- Design ----------
    def restyle(self):
        """Apply design and language from self.cfg and redraw everything."""
        T = self.T = theme.get(self.cfg["theme"])
        self.F, self.B = (T.font, 10), (T.font, 10, "bold")
        self.S, self.M = (T.font, 9), (T.mono, 10)
        self.win.config(bg=T.sky)
        self.cv.config(bg=T.sky)
        st = ttk.Style(self.win)
        st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=T.sky, background=T.button, foreground=T.text, arrowcolor=T.accent,
                     bordercolor=T.border, lightcolor=T.border, darkcolor=T.border, padding=5)
        st.map("TCombobox", fieldbackground=[("readonly", T.sky)], foreground=[("readonly", T.text)],
               selectbackground=[("readonly", T.sky)], selectforeground=[("readonly", T.text)],
               bordercolor=[("focus", T.accent)], background=[("active", T.button_hover)])
        for k, v in (("background", T.panel), ("foreground", T.text), ("selectBackground", T.button_hover),
                     ("selectForeground", T.text), ("font", self.F)):
            self.win.option_add("*TCombobox*Listbox." + k, v)
        if self.sky:
            self.sky.clear()
            self.sky = None
        if T.stars:
            self.sky = theme.Starfield(self.cv, T.sky, self.z)
            self.sky.resize(self.W, self.H)
            self.sky.start(self.cfg["animate"])
        self.draw()

    def px(self, n):
        return int(round(n * self.z))

    # ---------- Building blocks ----------
    def button(self, parent, text, cmd, main=False):
        return theme.RoundButton(parent, text, cmd, self.T, main, self.B)

    def text(self, parent, text, color=None, font=None, **kw):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color or self.T.text, font=font or self.F, anchor="w",
                        justify="left", **kw)

    def card(self):
        f = tk.Frame(self.cv, bg=self.T.panel)
        self.items.append(("card", f))
        self.widgets.append(f)
        return f

    def note(self, text, color=None, font=None):
        """Free text right on the window background (above the stars, without its own surface)."""
        self.items.append(("text", text, color or self.T.dim, font or self.S))

    def check(self, parent, key, text, hint=None, command=None):
        T = self.T
        var = tk.BooleanVar(self.win, self.cfg[key])

        def changed():
            self.cfg[key] = var.get()
            if command:
                command()
        box = tk.Checkbutton(parent, text=text, variable=var, bg=T.panel, fg=T.text, font=self.F, selectcolor=T.sky,
                             anchor="w", activebackground=T.panel, activeforeground=T.accent, highlightthickness=0, bd=0,
                             cursor="hand2", command=changed)
        box.var = var
        box.pack(fill="x", pady=1)
        self.checks[key] = box
        if hint:
            self.text(parent, hint, T.dim, self.S, wraplength=self.px(520)).pack(fill="x", padx=(self.px(24), 0))
        return box

    def entry(self, parent, value, width=7):
        T = self.T
        e = tk.Entry(parent, width=width, bg=T.sky, fg=T.text, insertbackground=T.accent, font=self.M, relief="flat",
                     justify="right", highlightthickness=1, highlightbackground=T.border, highlightcolor=T.accent)
        e.insert(0, value)
        return e

    def combo(self, parent, values, current, on_select):
        c = ttk.Combobox(parent, state="readonly", font=self.F, values=values)
        c.set(current)
        c.bind("<<ComboboxSelected>>", lambda _: on_select(c.get()))
        return c

    def heading(self, parent, text):
        return self.text(parent, text, self.T.accent if not self.T.stars else self.T.text, self.B)

    # ---------- Status line ----------
    def say(self, text, kind="info"):
        """Status line at the bottom with a colored dot: ok = green, load/info = blue, error = red."""
        T = self.T
        color = {"ok": T.ok, "error": T.error}.get(kind, T.accent2)
        self.cv.itemconfigure("status_dot", fill=color if text else "")
        self.cv.itemconfigure("status", text=text, fill=T.error if kind == "error" else T.dim)

    # ---------- Pages ----------
    def draw(self):
        self.stop_capture()
        for w in self.widgets:
            w.destroy()
        self.widgets, self.items, self.checks = [], [], {}
        self.cv.delete("page")
        T, cv, px = self.T, self.cv, self.px
        self.win.title("Stashify - " + (t("Setup") if self.wizard else t("Settings")))

        # Header: title with a short line below, then the tabs
        if self.wizard:
            steps = ["Welcome"] + PAGES
            n = steps.index(self.page)
            title = t(self.page) if n else t("Welcome to Stashify")
        else:
            title = "Stashify"
        tt = cv.create_text(px(PADX), px(30), anchor="w", text=title, fill=T.text, font=(T.font, 20, "bold"), tags="page")
        b = cv.bbox(tt)
        y = b[3] + px(4)
        cv.create_line(b[0], y, b[0] + px(34), y, fill=T.accent, width=px(3), tags="page")
        cv.create_line(b[0] + px(34), y, b[0] + px(60), y, fill=T.accent2, width=px(3), tags="page")
        right = t("Step {n} of {m}", n=n, m=len(PAGES)) if self.wizard and n else "" if self.wizard else f"v{config.VERSION}"
        cv.create_text(self.W - px(PADX), px(32), anchor="e", text=right, fill=T.faint, font=self.S, tags="page")
        top = y + px(16)
        if not self.wizard:
            x = px(PADX) - px(10)
            f = tkfont.Font(font=self.B)
            for p in TABS:
                on = p == self.page
                w = f.measure(t(p)) + px(28)
                tag = "tab_" + p
                bg = theme.round_rect(cv, x, top, x + w, top + px(32), px(10), fill=T.panel if on else "",
                                      outline=T.border if on else "", tags=("page", tag))
                tx = cv.create_text(x + w / 2, top + px(16), text=t(p), font=self.B, tags=("page", tag),
                                    fill=(T.accent if not T.stars else T.text) if on else T.dim)
                if on and T.stars:
                    cv.create_line(x + px(12), top + px(30), x + w - px(12), top + px(30), fill=T.accent, width=px(2),
                                   tags="page")
                if not on:
                    cv.tag_bind(tag, "<Enter>", lambda _, i=tx, r=bg: (cv.itemconfigure(i, fill=T.text),
                                                                       cv.itemconfigure(r, fill=T.button)))
                    cv.tag_bind(tag, "<Leave>", lambda _, i=tx, r=bg: (cv.itemconfigure(i, fill=T.dim),
                                                                       cv.itemconfigure(r, fill="")))
                    cv.tag_bind(tag, "<ButtonRelease-1>", lambda _, p=p: self.go(p))
                x += w + px(4)
            top += px(32 + 14)
        self.body_top = top

        {"Welcome": self.welcome, "General": self.general, "Hotkeys": self.keys, "Colors": self.colors,
         "Design": self.design, "Stash": self.stash_page, "About": self.about}[self.page]()
        self.layout()

        # Status line and buttons
        ys = self.H - px(82)
        cv.create_oval(px(PADX), ys - px(4), px(PADX) + px(8), ys + px(4), outline="", tags=("page", "status_dot"))
        cv.create_text(px(PADX) + px(16), ys, anchor="w", font=self.S, width=self.W - 2 * px(PADX) - px(16),
                       tags=("page", "status"))
        buttons = []
        if not self.wizard:
            buttons = [(t("Save"), self.finish, True), (t("Cancel"), self.close, False)]
        elif self.page == "Welcome":
            buttons = [(t("Customize"), lambda: self.go(PAGES[0]), True), (t("Use defaults"), self.finish, False)]
        else:
            n = PAGES.index(self.page)
            last = n == len(PAGES) - 1
            buttons = [(t("Done") if last else t("Next"), self.finish if last else lambda: self.go(PAGES[n + 1]), True),
                       (t("Back"), lambda: self.go((["Welcome"] + PAGES)[n]), False)]
        x = self.W - px(PADX)
        for label, cmd, main in buttons:
            b = theme.RoundButton(cv, label, cmd, T, main, self.B)
            self.widgets.append(b)
            cv.create_window(x, self.H - px(26), window=b, anchor="se", tags="page")
            x -= b.winfo_reqwidth() + px(8)
        if self.sky:
            self.sky.lower()
        self.notify("status", None)

    def layout(self):
        """Stack the cards and texts of the page."""
        cv, T, px = self.cv, self.T, self.px
        x0, x1, y = px(PADX), self.W - px(PADX), self.body_top
        pad_x, pad_y = px(14), px(11)
        for it in self.items:
            if it[0] == "card":
                f = it[1]
                f.update_idletasks()
                h = f.winfo_reqheight()
                theme.round_rect(cv, x0, y, x1, y + h + 2 * pad_y, px(14), fill=T.panel, outline=T.border, tags="page")
                cv.create_window(x0 + pad_x, y + pad_y, window=f, anchor="nw", width=x1 - x0 - 2 * pad_x, tags="page")
                y += h + 2 * pad_y + px(GAP)
            else:
                _, text, color, font = it
                i = cv.create_text(x0 + px(2), y, anchor="nw", text=text, fill=color, font=font, width=x1 - x0 - px(4),
                                   tags="page")
                y = cv.bbox(i)[3] + px(GAP)
        self.body_bottom = y
        if y > self.H - px(100):
            print(f"Settings: page {self.page} is {y - (self.H - px(100))} px too tall")

    def go(self, page):
        if not self.validate():
            return
        self.page, self.confirm_forget = page, False
        self.draw()

    def validate(self):
        """Take over the inputs of the current page; False for invalid values."""
        if self.page == "Colors":
            return self.read_limits()
        if self.page == "Stash":
            return self.read_rise()
        return True

    def welcome(self):
        T = self.T
        self.note(t("Shows what your items are worth, right in your stash."), T.text, (T.font, 12))
        for title, d in ((t("1.  Open your stash and press the key"),
                          t("{key} reads the open tab. After switching tabs, just press {key} again. Esc hides the "
                            "values.", key=self.cfg["hotkeys"]["scan"])),
                         (t("2.  Read the values"),
                          t("Every recognized item gets a price tag. A window next to it lists everything by value, "
                            "plus the total of all tabs you have read.")),
                         (t("3.  Move things where you like"),
                          t("Drag the window by its header and the buttons with the mouse. The position is remembered."))):
            c = self.card()
            self.heading(c, title).pack(fill="x")
            self.text(c, d, wraplength=self.px(560)).pack(fill="x")
        self.note(t("The game must run windowed or borderless. The program reads the screen only once per key"
                    " press to recognize the items and never clicks anything in the game. Prices come from "
                    "poe.ninja and are estimates. This product isn't affiliated with or endorsed by Grinding "
                    "Gear Games in any way."))

    def general(self):
        px = self.px
        c = self.card()
        self.heading(c, t("League")).pack(fill="x")
        self.league = self.combo(c, [t(AUTO)] + self.app.leagues, self.cfg["league"] or t(AUTO),
                                 lambda v: self.cfg.__setitem__("league", "" if v == t(AUTO) else v))
        self.league.pack(fill="x", pady=(px(4), px(8)))
        row = tk.Frame(c, bg=self.T.panel)
        row.pack(fill="x")
        row.columnconfigure(0, weight=3, uniform="a")
        row.columnconfigure(1, weight=2, uniform="a")
        self.heading(row, t("Show prices")).grid(row=0, column=0, sticky="w")
        self.heading(row, t("Language")).grid(row=0, column=1, sticky="w", padx=(px(12), 0))
        units = {k: t(v) for k, v in money.UNITS.items()}
        self.combo(row, list(units.values()), units[self.cfg["unit"]],
                   lambda v: self.cfg.__setitem__("unit", next(k for k, x in units.items() if x == v))
                   ).grid(row=1, column=0, sticky="we", pady=(px(4), 0))
        self.combo(row, list(i18n.LANGS.values()), i18n.LANGS[self.cfg["lang"]], self.set_lang
                   ).grid(row=1, column=1, sticky="we", padx=(px(12), 0), pady=(px(4), 0))
        c = self.card()
        self.heading(c, t("Display")).pack(fill="x", pady=(0, px(3)))
        self.check(c, "show_buttons", t("Show buttons while values are shown"))
        self.check(c, "show_panel", t("Show value window"))
        self.check(c, "show_small", t("Also label low-value items in the stash"))
        self.check(c, "stash_total", t("Show stash total in the value window"))
        row = tk.Frame(c, bg=self.T.panel)
        row.pack(fill="x", pady=(px(8), 0))
        left = tk.Frame(row, bg=self.T.panel)
        left.pack(side="left", fill="x", expand=True)
        self.heading(left, t("Position")).pack(fill="x")
        self.text(left, t("Drag the value window by its header, the buttons directly with the mouse."), self.T.dim, self.S,
                  wraplength=px(330)).pack(fill="x")
        self.button(row, t("Reset"), self.reset).pack(side="right")
        c = self.card()
        self.check(c, "save_scans", t("Save scans for troubleshooting"),
                   t("Keeps the last stash image of each tab type, only on this PC."))
        l = self.text(c, t("Open data folder"), self.T.accent, (self.T.font, 9, "underline"), cursor="hand2")
        l.pack(anchor="w", padx=(px(24), 0))
        l.bind("<ButtonRelease-1>", lambda _: os.startfile(DATA))

    def set_lang(self, name):
        self.cfg["lang"] = next((k for k, v in i18n.LANGS.items() if v == name), "en")
        i18n.set_lang(self.cfg["lang"])
        self.draw()

    def about(self):
        c = self.card()
        self.heading(c, f"Stashify {config.VERSION}").pack(fill="x")
        self.text(c, t("Shows market prices right in your Path of Exile 2 stash."), wraplength=self.px(560)).pack(fill="x")
        for title, body in (
                (t("What the program does"),
                 t("Only when you press the scan key does it read the image of the game window exactly once,"
                   " recognize the items in it and show their prices. It sends no input to the game, reads "
                   "no game memory, changes no game files and never runs automatically, as Grinding Gear "
                   "Games' rules for third-party programs require.")),
                (t("Your data"),
                 t("The image is analyzed only on this PC and never uploaded. From the internet the program "
                   "only downloads prices and icons from poe.ninja, about every 30 minutes, without sending "
                   "anything about you.")),
                (t("Prices"),
                 t("Estimates from poe.ninja based on recent trades. “~” means low trade, so the price can "
                   "swing a lot. “?” means the item was not recognized with certainty. “★” is a sell tip. "
                   "The trend compares with 7 days ago."))):
            c = self.card()
            self.heading(c, title).pack(fill="x")
            self.text(c, body, wraplength=self.px(560)).pack(fill="x")
        self.note("This product isn't affiliated with or endorsed by Grinding Gear Games in any way. " +
                  t("Use at your own risk."))

    def reset(self):
        self.cfg["panel_pos"] = self.cfg["button_pos"] = None
        self.say(t("Position will be reset when you save."), "info")

    # ---------- Hotkeys ----------
    def keys(self):
        px = self.px
        self.note(t("Click a field and press the key you want, also with Ctrl, Alt or Shift. Remove with the ✕."))
        self.fields = {}
        for key, name, d in (("scan", t("Read stash"), t("Reads the open tab, again after switching tabs.")),
                             ("hide", t("Hide values"), t("Hides price tags and window.")),
                             ("panel", t("Toggle the value window only"), t("The price tags in the stash stay.")),
                             ("settings", t("Open settings"), t("Also via the icon next to the clock."))):
            c = self.card()
            l = tk.Frame(c, bg=self.T.panel)
            l.pack(side="left", fill="x", expand=True)
            self.text(l, name, font=self.B).pack(fill="x")
            self.text(l, d, self.T.dim, self.S).pack(fill="x")
            x = tk.Label(c, text="✕", bg=self.T.panel, fg=self.T.dim, font=self.B, cursor="hand2", padx=6)
            x.pack(side="right")
            x.bind("<ButtonRelease-1>", lambda _, k=key: self.set_key(k, ""))
            f = tk.Label(c, bg=self.T.sky, fg=self.T.accent if not self.T.stars else self.T.text, font=(self.T.mono, 10, "bold"),
                         width=18, pady=6, cursor="hand2", highlightthickness=1, highlightbackground=self.T.border)
            f.pack(side="right")
            f.bind("<ButtonRelease-1>", lambda _, k=key: self.start_capture(k))
            self.fields[key] = f
        c = self.card()
        self.check(c, "esc_hides", t("Esc hides the values"),
                   t("Esc still reaches the game and closes the stash there as usual."))
        self.show_keys()

    def show_keys(self):
        for k, f in self.fields.items():
            on = self.capture == k
            f.config(text=t("Press a key ...") if on else config.key_label(self.cfg["hotkeys"][k]) or t("none"),
                     highlightbackground=self.T.accent if on else self.T.border)

    def start_capture(self, key):
        self.capture = key
        self.app.hotkeys.set({})        # otherwise the current key would catch itself
        self.win.focus_force()
        self.show_keys()

    def stop_capture(self):
        if self.capture:
            self.capture = None
            self.app.hotkeys.set(self.app.cfg["hotkeys"])

    def key(self, e):
        if not self.capture:
            return None
        if e.keysym == "Escape":
            self.stop_capture()
            self.show_keys()
            return "break"
        name = config.VK.get(e.keycode)
        if not name:
            return "break"              # Ctrl, Alt etc. alone: keep waiting
        mods = [m for m, bit in (("Ctrl", 0x4), ("Alt", 0x20000), ("Shift", 0x1)) if e.state & bit]
        if not name.startswith("F") and name not in config.NAMED and not {"Ctrl", "Alt"} & set(mods) or name == "F" and not mods:
            self.say(t("Letters and digits only work together with Ctrl or Alt, otherwise you could no longer "
                       "type them."), "error")
            return "break"
        self.set_key(self.capture, "+".join(mods + [name]))
        return "break"

    def set_key(self, key, text):
        if key == "scan" and not text:
            self.say(t("This key is required: it is the only way the program reads the stash."), "error")
            return
        if text and text in [v for k, v in self.cfg["hotkeys"].items() if k != key]:
            self.say(t("You already use {key} for something else here.", key=config.key_label(text)), "error")
            return
        self.cfg["hotkeys"][key] = text
        self.say("")
        self.stop_capture()
        self.show_keys()

    # ---------- Colors ----------
    def colors(self):
        T, px = self.T, self.px
        c = self.card()
        self.heading(c, t("Presets")).pack(fill="x", pady=(0, px(5)))
        row = tk.Frame(c, bg=T.panel)
        row.pack(fill="x")
        for name, cols in config.PRESETS.items():
            p = tk.Frame(row, bg=T.sky, cursor="hand2", highlightthickness=1, highlightbackground=T.border)
            p.pack(side="left", padx=(0, px(7)))
            s = tk.Frame(p, bg=T.sky)
            s.pack(padx=px(9), pady=(px(7), 0))
            for x in cols[1:]:
                tk.Frame(s, bg=x, width=px(18), height=px(12)).pack(side="left", padx=1)
            tk.Label(p, text=t(name), bg=T.sky, fg=T.text, font=self.S).pack(padx=px(9), pady=(px(2), px(6)))
            for w in (p, s, *s.winfo_children(), *p.winfo_children()):
                w.bind("<ButtonRelease-1>", lambda _, x=cols: self.set_colors(list(x)))
                w.bind("<Enter>", lambda _, p=p: p.config(highlightbackground=T.accent))
                w.bind("<Leave>", lambda _, p=p: p.config(highlightbackground=T.border))
        c = self.card()
        self.swatch, self.limit = [], []
        for n, name in enumerate(LEVELS):
            r = tk.Frame(c, bg=T.panel)
            r.pack(fill="x", pady=px(3))
            s = tk.Label(r, width=6, cursor="hand2", highlightthickness=1, highlightbackground=T.border)
            s.pack(side="left")
            s.bind("<ButtonRelease-1>", lambda _, n=n: self.choose(n))
            self.swatch.append(s)
            self.text(r, t(name), font=self.B, width=16).pack(side="left", padx=px(12))
            if n:
                self.text(r, t("from"), T.dim).pack(side="left")
                e = self.entry(r, money.plain(self.cfg["limits"][n - 1], 4))
                e.pack(side="left", padx=px(6), ipady=px(3))
                self.limit.append(e)
                self.text(r, "Divine" if n == 3 else "Exalted", T.dim).pack(side="left")
            else:
                self.text(r, t("everything below"), T.dim).pack(side="left")
        c = self.card()
        self.heading(c, t("Preview")).pack(fill="x", pady=(0, px(5)))
        self.preview = tk.Canvas(c, bg=T.panel, height=px(62), highlightthickness=0)
        self.preview.pack(fill="x")
        self.widgets.append(self.preview)
        self.show_colors()
        self.note(t("These colors are used for the price tags in the stash. The look of the windows is set "
                    "under “Design”."))

    def set_colors(self, cols):
        self.cfg["colors"] = cols
        self.say("")
        self.show_colors()

    def choose(self, n):
        c = colorchooser.askcolor(self.cfg["colors"][n], parent=self.win, title=t("Color for “{name}”", name=t(LEVELS[n])))[1]
        if c:
            self.cfg["colors"] = [c if i == n else x for i, x in enumerate(self.cfg["colors"])]
            self.show_colors()

    def show_colors(self):
        for s, c in zip(self.swatch, self.cfg["colors"]):
            s.config(bg=c)
        v, z = self.preview, self.z
        v.delete("all")
        sample = [money.ex(1.4), money.ex(24), money.ex(117), money.div(3.5)]
        for n, ((acc, on), txt) in enumerate(zip(config.tiers(self.cfg), sample)):
            x, y, s = (4 + n * 78) * z, 3 * z, 56 * z
            v.create_rectangle(x, y, x + s, y + s, fill="#08081c", outline="#4a3d28")
            v.create_oval(x + 17 * z, y + 9 * z, x + 39 * z, y + 31 * z, fill="#4d4a63", outline="#77738f")
            if n:
                v.create_rectangle(x + 2, y + 2, x + s - 2, y + s - 2, outline=acc, width=max(1, round((1 if n == 1 else 2) * z)))
            fill, line, col = (acc, "#000000", on) if n == 3 else ("#0d0b12", acc, acc) if n else ("#0d0b12", "#3a3444", on)
            f = ("Segoe UI", -int((12 if n else 10.5) * z), "bold" if n else "normal")
            w, high = min(s - 3 * z, tkfont.Font(font=f).measure(txt) + 9 * z), (17 if n else 14) * z
            v.create_rectangle(x + s / 2 - w / 2, y + s - high - 3 * z, x + s / 2 + w / 2, y + s - 3 * z, fill=fill, outline=line)
            v.create_text(x + s / 2, y + s - high / 2 - 3 * z, text=txt, fill=col, font=f)

    def read_limits(self):
        """Take over the limits from the input fields; False for invalid input."""
        try:
            v = [float(e.get().strip().replace(",", ".")) for e in self.limit]
            ok = all(0 < x < 1e6 for x in v) and v[0] < v[1]
        except ValueError:
            ok = False
        if not ok:
            self.say(t("Please enter numbers above 0, and “Valuable” must be higher than “Worth it”."), "error")
            return False
        self.cfg["limits"] = v
        return True

    # ---------- Design ----------
    def design(self):
        T, px = self.T, self.px
        c = self.card()
        self.heading(c, t("Window design")).pack(fill="x", pady=(0, px(6)))
        row = tk.Frame(c, bg=T.panel)
        row.pack(fill="x")
        for n, key in enumerate(theme.THEMES):
            row.columnconfigure(n, weight=1, uniform="d")
            tile = self.theme_tile(row, key)
            tile.grid(row=0, column=n, sticky="we", padx=(0 if n == 0 else px(6), 0))
        c = self.card()
        self.check(c, "animate", t("Animate stars"),
                   t("Cosmic design only. Off: a still starry sky that saves a little CPU next to the game. If"
                     " animation effects are turned off in Windows, the sky always stays still."),
                   command=self.restart_sky)
        self.note(t("The design applies to the value window, buttons and settings. The colors of the price "
                    "tags in the stash are set under “Colors”."))

    def theme_tile(self, parent, key):
        """Selection tile with a small preview of the design."""
        T, px, look = self.T, self.px, theme.get(key)
        on = self.cfg["theme"] == key
        w, h = px(282), px(150)
        cv = tk.Canvas(parent, width=w, height=h, bg=T.panel, highlightthickness=0, cursor="hand2")
        theme.round_rect(cv, 2, 2, w - 2, h - 2, px(12), fill=look.sky, outline=T.accent if on else T.border,
                         width=px(2) if on else 1)
        if look.stars:
            rnd = __import__("random").Random(7)
            for _ in range(70):
                x, y, r = rnd.uniform(8, w - 8), rnd.uniform(8, h - 8), rnd.choice((.6, .6, .6, 1, 1.5)) * self.z
                cv.create_oval(x - r, y - r, x + r, y + r, fill=rnd.choice(theme.Starfield.TONES), outline="")
        # Miniature value window
        x0, y0, x1 = px(16), px(16), w - px(16)
        theme.round_rect(cv, x0, y0, x1, y0 + px(84), px(8), fill=look.panel, outline=look.border)
        cv.create_text(x0 + px(10), y0 + px(14), anchor="w", text="Currency", fill=look.text, font=(look.font, 9, "bold"))
        if look.stars:
            cv.create_line(x0 + px(10), y0 + px(24), x0 + px(40), y0 + px(24), fill=look.accent, width=2)
            cv.create_line(x0 + px(40), y0 + px(24), x0 + px(62), y0 + px(24), fill=look.accent2, width=2)
        else:
            cv.create_line(x0 + px(2), y0 + 1, x1 - px(2), y0 + 1, fill=look.accent, width=2)
        cv.create_text(x0 + px(10), y0 + px(40), anchor="w", text=money.div(12.4), fill="#ffffff", font=(look.mono, 13, "bold"))
        cv.create_text(x1 - px(10), y0 + px(40), anchor="e", text="▲ 8 %", fill=look.up, font=(look.mono, 9, "bold"))
        for i, (name, val) in enumerate((("Divine Orb", money.div(6)), ("Chaos Orb", money.div(4.4)))):
            yy = y0 + px(60 + i * 14)
            cv.create_text(x0 + px(10), yy, anchor="w", text=name, fill=look.text, font=(look.font, 8))
            cv.create_text(x1 - px(10), yy, anchor="e", text=val, fill=look.dim, font=(look.mono, 8))
        b = theme.round_rect(cv, x0, h - px(36), x0 + px(64), h - px(14), px(6), fill=look.accent)
        cv.create_text(x0 + px(32), h - px(25), text="OK", fill=look.accent_text, font=(look.font, 8, "bold"))
        cv.create_text(x1, h - px(25), anchor="e", text=("✓ " if on else "") + t(theme.NAMES[key]),
                       fill=T.text if on else T.dim, font=self.B)
        cv.bind("<ButtonRelease-1>", lambda _: self.set_theme(key))
        self.widgets.append(cv)
        return cv

    def set_theme(self, key):
        if key != self.cfg["theme"]:
            self.cfg["theme"] = key
            self.restyle()

    def restart_sky(self):
        if self.sky:
            self.sky.start(self.cfg["animate"])

    # ---------- Stash ----------
    def current_stash(self):
        """Remembered stash of the league whose prices are loaded, and those prices."""
        data = self.app.data
        if not data:
            return None, {}, None
        league = data.get("league") or ""
        st = self.app.stash if self.app.stash and self.app.stash.league == league else stashmod.Stash(league)
        return st, {i["id"]: i for i in data["items"]}, data

    def stash_page(self):
        T, px = self.T, self.px
        st, by_id, data = self.current_stash()
        c = self.card()
        if not st:
            self.heading(c, t("Stash total")).pack(fill="x")
            self.text(c, t("No prices loaded yet."), T.dim).pack(fill="x")
        else:
            rate, fmt = data["rates"]["exalted"], lambda v: money.fmt(v, data["rates"]["exalted"], self.cfg["unit"])
            s = st.summary(by_id, self.cfg["exclude_thin"])
            top = tk.Frame(c, bg=T.panel)
            top.pack(fill="x")
            left = tk.Frame(top, bg=T.panel)
            left.pack(side="left", fill="y")
            self.text(left, t("STASH TOTAL") + f"  ·  {st.league}", T.dim, (T.font, 8, "bold")).pack(fill="x")
            self.text(left, fmt(s["total"]), "#ffffff", (T.mono, 20, "bold")).pack(fill="x")
            d = s["delta"]
            info = (f"{money.signed(d, rate, self.cfg['unit'])} {panel.since_text(s['since'])}  ·  " if d is not None else "") + \
                (t("{n} tabs", n=s["tabs"]) if s["tabs"] != 1 else t("1 tab"))
            self.text(left, info, T.up if d and d > 0 else T.down if d and d < 0 else T.dim, self.S).pack(fill="x")
            chart = tk.Canvas(top, width=px(230), height=px(70), bg=T.panel, highlightthickness=0)
            chart.pack(side="right")
            self.widgets.append(chart)
            self.history_chart(chart, st, rate, px(230), px(70))

            c = self.card()
            head = tk.Frame(c, bg=T.panel)
            head.pack(fill="x")
            self.heading(head, t("Remembered tabs")).pack(side="left")
            self.text(head, t("Value at today's prices"), T.faint, self.S).pack(side="right")
            lst = tk.Canvas(c, height=px(118), bg=T.panel, highlightthickness=0)
            lst.pack(fill="x", pady=(px(4), px(6)))
            self.widgets.append(lst)
            self.tab_list(lst, st, by_id, fmt)
            row = tk.Frame(c, bg=T.panel)
            row.pack(fill="x")
            self.button(row, t("Copy"), lambda: self.export(st, by_id, rate, False)).pack(side="left")
            self.button(row, t("Save as CSV …"), lambda: self.export(st, by_id, rate, True)).pack(side="left", padx=px(6))
            self.forget_btn = self.button(row, t("Really forget all?") if self.confirm_forget else t("Forget all"),
                                          lambda: self.forget_all(st))
            self.forget_btn.pack(side="right")
            if not st.tabs:
                for b in row.winfo_children():
                    b.set_enabled(False)
        c = self.card()
        self.heading(c, t("Price hints")).pack(fill="x", pady=(0, px(3)))
        line = tk.Frame(c, bg=T.panel)
        line.pack(fill="x")
        box = self.check(line, "tips", t("Sell tips (★) from"))
        box.pack_forget()
        box.pack(side="left")
        self.rise = self.entry(line, money.plain(self.cfg["tip_rise"], 1), 5)
        self.rise.pack(side="left", padx=px(4), ipady=px(2))
        self.text(line, t("% rise in 7 days, when heavily traded"), T.text).pack(side="left")
        self.check(c, "exclude_thin", t("Don't count items with low trade (~)"),
                   t("Their price is often an outlier. They stay in the list, but struck through and left out "
                     "of the totals."))

    def history_chart(self, cv, st, rate, w, h):
        """Small history of the total over the last days."""
        T, px = self.T, self.px
        days = sorted(st.days.items())[-14:]
        if len(days) < 2:
            cv.create_text(w - 2, h / 2, anchor="e", text=t("History from the second day"), fill=T.faint, font=self.S)
            return
        vals = [v for _, v in days]
        lo, hi = min(vals), max(vals)
        span = (hi - lo) or max(hi, 1) * .1
        pts = []
        for n, v in enumerate(vals):
            pts += [px(4) + (w - px(8)) * n / (len(vals) - 1), px(8) + (h - px(26)) * (1 - (v - lo) / span)]
        area = pts + [pts[-2], h - px(18), pts[0], h - px(18)]
        cv.create_polygon(area, fill=theme.mix(T.panel, T.accent, .18), outline="")
        cv.create_line(pts, fill=T.accent, width=max(1, px(2)), smooth=False)
        cv.create_oval(pts[-2] - px(3), pts[-1] - px(3), pts[-2] + px(3), pts[-1] + px(3), fill=T.accent2, outline="")
        fmt = lambda d: datetime.date.fromisoformat(d).strftime("%d.%m." if i18n.LANG == "de" else "%b %d")
        cv.create_text(px(4), h - px(8), anchor="w", text=fmt(days[0][0]), fill=T.faint, font=(T.font, 8))
        cv.create_text(w - px(4), h - px(8), anchor="e", text=fmt(days[-1][0]), fill=T.faint, font=(T.font, 8))

    def tab_list(self, cv, st, by_id, fmt):
        """List of remembered tabs with value, age and ✕ to forget. The mouse wheel scrolls."""
        T, px = self.T, self.px
        cv.delete("all")
        if not st.tabs:
            cv.create_text(px(4), px(12), anchor="w", fill=T.dim, font=self.F,
                           text=t("No tabs yet. Open a stash tab in the game and press the scan key."))
            return
        rows = sorted(st.tabs, key=lambda tab: -st.value(tab, by_id, self.cfg["exclude_thin"]))
        h = px(24)
        width = int(cv.winfo_reqwidth()) if cv.winfo_width() <= 1 else cv.winfo_width()
        width = max(width, self.W - 2 * px(PADX) - 2 * px(14))
        for n, tab in enumerate(rows):
            y = n * h
            fill = theme.mix(T.panel, T.sky, .5) if n % 2 else T.panel
            cv.create_rectangle(0, y, width, y + h, fill=fill, outline="")
            cv.create_text(px(6), y + h / 2, anchor="w", fill=T.text, font=self.F,
                           text=f"{t(tab['title'])}  ·  " + t("{n} items", n=len(tab["items"])))
            cv.create_text(width - px(150), y + h / 2, anchor="e", fill=T.text, font=(T.mono, 10, "bold"),
                           text=fmt(st.value(tab, by_id, self.cfg["exclude_thin"])))
            cv.create_text(width - px(36), y + h / 2, anchor="e", fill=T.faint, font=self.S,
                           text=panel.age_text(datetime.datetime.now().timestamp() - tab["time"]))
            x = cv.create_text(width - px(12), y + h / 2, text="✕", fill=T.dim, font=self.B, tags=f"x{tab['id']}")
            cv.tag_bind(x, "<Enter>", lambda _, i=x: (cv.itemconfigure(i, fill=T.error), cv.config(cursor="hand2")))
            cv.tag_bind(x, "<Leave>", lambda _, i=x: (cv.itemconfigure(i, fill=T.dim), cv.config(cursor="")))
            cv.tag_bind(x, "<ButtonRelease-1>", lambda _, i=tab["id"]: self.forget(st, i))
        total_h = len(rows) * h
        cv.config(scrollregion=(0, 0, width, total_h))
        if total_h > cv.winfo_reqheight():
            cv.bind("<MouseWheel>", lambda e: cv.yview_scroll(-1 if e.delta > 0 else 1, "units"))
            cv.config(yscrollincrement=h)

    def forget(self, st, tab_id):
        st.forget(tab_id)
        self.save_stash(st)
        self.say(t("Tab forgotten."), "ok")
        self.keep_status = True
        self.draw()

    def forget_all(self, st):
        if not self.confirm_forget:
            self.confirm_forget = True
            self.draw()
            return
        self.confirm_forget = False
        st.forget()
        self.save_stash(st)
        self.keep_status = True
        self.draw()
        self.say(t("All tabs and the history have been forgotten."), "ok")

    def save_stash(self, st):
        try:
            st.save()
        except OSError as e:
            self.say(str(e), "error")
        if self.app.stash and self.app.stash.league == st.league:
            self.app.stash = st

    def export(self, st, by_id, rate, to_file):
        rows = export.stash_rows(st, by_id, rate)
        if not to_file:
            ok = export.copy(export.tsv(rows))
            self.say(t("✓ {n} rows copied, paste them into Excel for example", n=len(rows)) if ok
                     else t("Clipboard is busy, please try again"), "ok" if ok else "error")
            return
        path = filedialog.asksaveasfilename(parent=self.win, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile=f"stash-{datetime.date.today().isoformat()}.csv",
                                            title=t("Save as CSV …"))
        if not path:
            return
        try:
            export.save_csv(path, rows)
            self.say(t("✓ Saved: {path}", path=path), "ok")
        except OSError as e:
            self.say(t("Could not save: {e}", e=e), "error")

    def read_rise(self):
        if not hasattr(self, "rise") or not self.rise.winfo_exists():
            return True
        try:
            v = float(self.rise.get().strip().replace(",", "."))
            ok = 1 <= v <= 1000
        except ValueError:
            ok = False
        if not ok:
            self.say(t("Please enter a number from 1 to 1000 for sell tips."), "error")
            return False
        self.cfg["tip_rise"] = v
        return True

    # ---------- Finishing ----------
    def notify(self, kind, arg):
        """Messages from the program: price status or keys already in use."""
        if kind == "hotkeys":
            if arg:
                self.say(t("{keys} is already used by another program. Please choose a different key.",
                           keys=", ".join(arg)), "error")
            return
        if getattr(self, "keep_status", False):
            self.keep_status = False
            return
        self.say(self.app.status, self.app.status_kind)
        if self.page == "General" and self.league.winfo_exists():
            self.league.config(values=[t(AUTO)] + self.app.leagues)

    def finish(self):
        if not self.validate():
            return
        first, self.cfg["setup_done"] = self.wizard, True
        self.end()
        self.app.apply(self.cfg)
        if first and self.app.tray:
            try:
                key = self.cfg["hotkeys"]["scan"]
                self.app.tray.notify(t("Now running in the background. Open your stash in the game and press {key}.", key=key),
                                     "Stashify")
            except Exception:
                pass

    def close(self):
        self.end()
        i18n.set_lang(self.app.cfg["lang"])       # the language only changes when saving

    def end(self):
        self.stop_capture()
        if self.sky:
            self.sky.stop()
        self.win.destroy()
        self.app.settings = None
        self.capture = None

    def focus(self):
        self.win.deiconify()
        self.win.attributes("-topmost", True)       # bring to front, then back to normal
        self.win.lift()
        self.win.after(600, lambda: self.win.winfo_exists() and self.win.attributes("-topmost", False))
        self.win.focus_force()
