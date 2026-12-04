"""Finding and starting OpenRGB, the separate lighting service RigLab talks to, plus a few small helpers.

Effects live in fxlib.py / fxengine.py (3.18); the older effect player that used to be here was removed.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

log = logging.getLogger(__name__)

def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(c: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*c)


# ---------------------------------------------------------------- finding / starting OpenRGB
def find_openrgb(hint: str | None = None) -> str | None:
    """Path to OpenRGB.exe: user's choice, a running copy, common install folders, or the uninstall registry."""
    import os
    import sys
    from pathlib import Path
    cands = []
    if hint:
        cands.append(Path(hint))
    try:
        import psutil
        for p in psutil.process_iter(["name", "exe"]):
            if (p.info.get("name") or "").lower() == "openrgb.exe" and p.info.get("exe"):
                cands.insert(0, Path(p.info["exe"]))
    except Exception:  # noqa: BLE001
        pass
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"), os.environ.get("LOCALAPPDATA")):
        if base:
            cands.append(Path(base) / "OpenRGB" / "OpenRGB.exe")
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    if winget.is_dir():
        cands += list(winget.glob("*OpenRGB*/**/OpenRGB.exe"))
    if sys.platform == "win32":
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for key in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                        r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
                try:
                    with winreg.OpenKey(root, key) as k:
                        for i in range(winreg.QueryInfoKey(k)[0]):
                            try:
                                with winreg.OpenKey(k, winreg.EnumKey(k, i)) as sub:
                                    name = str(winreg.QueryValueEx(sub, "DisplayName")[0])
                                    if "openrgb" not in name.lower():
                                        continue
                                    for val in ("InstallLocation", "DisplayIcon"):
                                        try:
                                            v = str(winreg.QueryValueEx(sub, val)[0]).strip('"').split(",")[0]
                                            p = Path(v)
                                            cands.append(p if p.suffix.lower() == ".exe" else p / "OpenRGB.exe")
                                        except OSError:
                                            pass
                            except OSError:
                                continue
                except OSError:
                    continue
    for c in cands:
        try:
            if c.is_file():
                return str(c)
        except OSError:
            continue
    return None


def start_openrgb(exe: str):
    """Launch OpenRGB minimised with its SDK server on. If it's already open without the server, it is
    restarted so the server switch takes effect."""
    import subprocess
    try:
        import psutil
        for p in psutil.process_iter(["name"]):
            if (p.info.get("name") or "").lower() == "openrgb.exe":
                p.terminate()
                p.wait(5)
    except Exception:  # noqa: BLE001
        pass
    from pathlib import Path
    subprocess.Popen([exe, "--server", "--startminimized"], cwd=str(Path(exe).parent),
                     creationflags=0x00000008 if __import__("sys").platform == "win32" else 0)  # DETACHED_PROCESS


# ---------------------------------------------------------------- OpenRGB connection
@dataclass
class DeviceInfo:
    index: int
    name: str
    type: str
    leds: int
    modes: list[str]
    active_mode: str
    zones: list = None          # [{index, name, leds, min, max, resizable}]
    needs_setup: bool = False   # a resizable zone (fan channel) has 0 LEDs configured


# LEDs per fan/strip on Corsair Lighting Node Pro / Core / Commander Pro channels
CORSAIR_LED_COUNTS = {"LL120 / LL140": 16, "QL120 / QL140": 34, "HD120 RGB": 12, "ML120 / ML140 Pro RGB": 4,
                      "SP120 RGB Elite": 8, "Lighting Node LED strip": 10, "LS100 strip (250 mm)": 15}


def _zone_attr(z, name):
    v = getattr(z, name, None)
    if v is None and getattr(z, "data", None) is not None:
        v = getattr(z.data, name, None)
    return v
