"""Load, validate and save the settings."""
import copy
import json
import re

import i18n
import money
import theme
from i18n import t
from paths import DATA

VERSION = "1.3"
FILE = DATA / "config.json"
PRESETS = {
    "Default": ["#24212b", "#f0c75e", "#ff8a3d", "#ff4fa8"],
    "Colorblind-friendly": ["#26232d", "#f0e442", "#56b4e9", "#e8743b"],
    "Subtle": ["#23222a", "#8d7a45", "#8a5480", "#3f8a5c"],
    "Fire": ["#2a2020", "#ffc24a", "#ff7a2f", "#ff3b3b"],
    "Ice": ["#20242a", "#9fd8ff", "#5aa9e6", "#c9a0ff"],
}
OLD_DEFAULT = ["#26232d", "#ffd23f", "#ff5fcb", "#35f07d"]     # version 1.1
OLD_THEMES = {"kosmisch": "cosmic"}                             # theme keys of the German-coded 1.3 preview
DEFAULT = {
    "setup_done": False, "league": "", "refresh_min": 30,
    "hotkeys": {"scan": "F7", "hide": "", "panel": "", "settings": ""},
    "esc_hides": True,                                              # Esc in the game hides the values
    "colors": PRESETS["Default"], "limits": [5.0, 50.0, 1.0],      # ex, ex, div
    "unit": "auto",                                                 # auto, ex or div
    "show_buttons": True, "show_panel": True, "show_small": True, "save_scans": False,
    "panel_pos": None, "button_pos": None,                          # None = automatic
    "theme": "standard", "animate": True, "lang": "en",
    "tips": True, "tip_rise": 25.0,                                 # sell tips from this % rise in 7 days
    "exclude_thin": False,                                          # leave thinly traded items out of totals
    "stash_total": True,                                            # stash total in the value window
}
MODS = {"Ctrl": 2, "Alt": 1, "Shift": 4}
NAMED = {"Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23, "PageUp": 0x21, "PageDown": 0x22,
         "Pause": 0x13, "ScrollLock": 0x91}
OLD_NAMES = {"Einfg": "Insert", "Entf": "Delete", "Pos1": "Home", "Ende": "End", "Bild auf": "PageUp",
             "Bild ab": "PageDown", "Rollen": "ScrollLock"}     # key names saved by versions up to 1.2
KEYS = {**{f"F{n}": 0x6F + n for n in range(1, 25)}, **{chr(c): c for c in [*range(48, 58), *range(65, 91)]}, **NAMED}
VK = {v: k for k, v in KEYS.items()}


def parse_hotkey(text):
    """"Ctrl+F7" -> (modifiers, vk) or None."""
    if not text:
        return None
    *mods, key = text.split("+")
    if key not in KEYS or any(m not in MODS for m in mods):
        return None
    return sum(MODS[m] for m in mods), KEYS[key]


def key_label(text):
    """Hotkey for display in the current language, e.g. "Ctrl+Insert" -> "Strg+Einfg" in German."""
    return "+".join(t(part) for part in text.split("+")) if text else ""


def _pos(v):
    return [int(v[0]), int(v[1])] if isinstance(v, list) and len(v) == 2 \
        and all(isinstance(n, (int, float)) for n in v) else None


def _hotkey(v):
    """Saved hotkey, with old German key names translated."""
    if not isinstance(v, str):
        return None
    *mods, key = v.split("+")
    return "+".join(mods + [OLD_NAMES.get(key, key)])


def load():
    """Load the settings; anything missing or broken is replaced by its default."""
    cfg = copy.deepcopy(DEFAULT)
    try:
        raw = json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if not isinstance(raw, dict):
        return cfg
    for k, d in DEFAULT.items():
        v = raw.get(k, d)
        if k in ("panel_pos", "button_pos"):
            cfg[k] = _pos(v)
        elif isinstance(d, bool):
            cfg[k] = bool(v)
        elif k == "league":
            cfg[k] = str(v or "")
        elif k == "unit":
            cfg[k] = v if v in money.UNITS else d
        elif k == "theme":
            v = OLD_THEMES.get(v, v)
            cfg[k] = v if v in theme.THEMES else d
        elif k == "lang":
            cfg[k] = v if v in i18n.LANGS else d
        elif k == "tip_rise":
            cfg[k] = float(v) if isinstance(v, (int, float)) and 1 <= v <= 1000 else d
    for k in cfg["hotkeys"]:
        v = _hotkey((raw.get("hotkeys") or {}).get(k, cfg["hotkeys"][k]))
        cfg["hotkeys"][k] = v if v == "" or (v and parse_hotkey(v)) else DEFAULT["hotkeys"][k]
    if not cfg["hotkeys"]["scan"]:          # no key, no scan: the buttons never trigger one
        scan = DEFAULT["hotkeys"]["scan"]
        cfg["hotkeys"] = {k: "" if v == scan else v for k, v in cfg["hotkeys"].items()}
        cfg["hotkeys"]["scan"] = scan
    c = raw.get("colors")
    if isinstance(c, list) and len(c) == 4 and all(re.fullmatch(r"#[0-9a-fA-F]{6}", str(x)) for x in c) \
            and [x.lower() for x in c] != OLD_DEFAULT:      # old default colors: switch to the new ones
        cfg["colors"] = c
    m = raw.get("limits")
    if isinstance(m, list) and len(m) == 3 and all(isinstance(x, (int, float)) and x > 0 for x in m):
        cfg["limits"] = [float(x) for x in m]
    return cfg


def save(cfg):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(FILE)


def text_on(color):
    """Readable text color on the given color."""
    r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return "#120f0a" if .299 * r + .587 * g + .114 * b > .45 else "#e6e0d2"


def tiers(cfg):
    """[(tag color, text color)] for value tiers 0 to 3."""
    out = [(c, text_on(c)) for c in cfg["colors"]]
    if cfg["colors"][0] == DEFAULT["colors"][0]:
        out[0] = (out[0][0], "#a8a294")     # low-value items deliberately muted
    return out
