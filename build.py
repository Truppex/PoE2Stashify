"""Builds dist/Stashify.exe (one single file) and dist/Stashify.zip for sharing.  Usage: .venv\\Scripts\\python build.py

One file instead of a folder: nothing to unpack for the user. The EXE unpacks itself to a temporary folder on every
start (about 1.5 s slower than a folder build) and removes it again on exit. No UPX, it often causes antivirus false
alarms. Unused parts are left out before packing, which makes the EXE smaller and the start faster.
"""
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
NAME = "Stashify"
DIST = BASE / "dist"
WORK = BASE / "build"
FILES = ["layouts.json", "glyphs.npz", "stash_buttons.png", "app.ico", "LICENSE-Exile-UI.txt"]
# Not needed: video support of OpenCV (41 MB), AVIF images of Pillow, tools for installing packages
UNUSED_BINARIES = ["opencv_videoio_ffmpeg", "_avif"]
EXCLUDE = ["setuptools", "pip", "lib2to3", "tkinter.test", "PIL._avif", "PIL.AvifImagePlugin"]

SPEC = f"""
a = Analysis([{str(BASE / "overlay.py")!r}], pathex=[{str(BASE)!r}],
             datas={[(str(BASE / f), ".") for f in FILES]!r},
             hiddenimports=["pystray._win32"], excludes={EXCLUDE!r})
unused = {UNUSED_BINARIES!r}
a.binaries = [b for b in a.binaries if not any(Path(b[0]).name.startswith(u) for u in unused)]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name={NAME!r}, console=False, upx=False,
          icon={str(BASE / "app.ico")!r})
"""

WORK.mkdir(exist_ok=True)
spec = WORK / f"{NAME}.spec"
spec.write_text("from pathlib import Path\n" + SPEC, encoding="utf-8")
exe = DIST / f"{NAME}.exe"
exe.unlink(missing_ok=True)
shutil.rmtree(DIST / NAME, ignore_errors=True)      # folder of older builds
subprocess.run([sys.executable, "-m", "PyInstaller", str(spec), "--noconfirm", "--distpath", str(DIST),
                "--workpath", str(WORK), "--log-level", "WARN"], check=True)
print(f"EXE: {exe.stat().st_size / 1e6:.1f} MB")

zip_path = DIST / f"{NAME}.zip"
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    z.write(exe, exe.name)
    for f in ("LIESMICH.txt", "README.txt", "LICENSE", "LICENSE-Exile-UI.txt"):
        z.write(BASE / f, f)
print(f"ZIP: {zip_path.stat().st_size / 1e6:.1f} MB")
