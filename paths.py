"""Storage locations: bundled resources and the user's writable data folder."""
import os
import shutil
import sys
from pathlib import Path

APP = "Stashify"
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
_appdata = Path(os.environ.get("APPDATA", Path.home()))
DATA = Path(os.environ.get("STASHIFY_DATA") or _appdata / APP)
OLD_DATA = _appdata / "PoE2-Stash-Werte"            # data folder of versions up to 1.2 ("PoE2 Stash-Werte")

if not os.environ.get("STASHIFY_DATA") and not DATA.exists() and OLD_DATA.is_dir():
    try:                                            # take over settings, prices and stash; the old folder stays
        shutil.copytree(OLD_DATA, DATA, ignore=shutil.ignore_patterns("log.txt", "*.tmp"))
    except OSError:
        pass
DATA.mkdir(parents=True, exist_ok=True)
