"""PawnIO: the signed hardware-access driver that replaced WinRing0 (3.13).

Why: Windows Defender now flags the old WinRing0 driver (used by older LibreHardwareMonitor and OpenRGB builds)
as "HackTool:Win32/Winring0" / "VulnerableDriver:WinNT/Winring0" and removes it. LibreHardwareMonitor 0.9.5+
and OpenRGB 1.0+ use PawnIO instead, so RigLab ships those versions and never installs WinRing0.

PawnIO is installed system-wide by its own signed installer (made by its author, namazso). RigLab doesn't bundle
it (its licence is freeware, not open source): RigLab setup's "Install PawnIO" button installs the official
winget package, with the user's OK. Without PawnIO, RigLab still works - only CPU temperature/power and
motherboard fan sensors (and some RAM/motherboard lighting) are missing, and RigLab says so in plain words.
"""
from __future__ import annotations

import sys
from pathlib import Path

WINRING0_NAMES = ("winring0x64.sys", "winring0.sys", "winring0x64.dll", "winring0.dll", "winring0x32.sys")


def installed() -> bool | None:
    """True / False on Windows, None elsewhere. (Installing it is RigLab setup's "Install PawnIO" button, which
    uses the official winget package - see diagnostics.py.)"""
    if sys.platform != "win32":
        return None
    from .diagnostics import pawnio_installed
    return pawnio_installed()


def winring0_present(folders: list[Path]) -> list[str]:
    """Any WinRing0 files in RigLab's own folders (there shouldn't be - the build removes them)."""
    found = []
    for f in folders:
        if f.exists():
            found += [str(p) for p in f.rglob("*") if p.name.lower() in WINRING0_NAMES]
    return found


def remove_winring0(folders: list[Path]) -> list[str]:
    """Delete WinRing0 files from RigLab's own folders (build time and every start), so Defender never finds any."""
    gone = []
    for p in winring0_present(folders):
        try:
            Path(p).unlink()
            gone.append(p)
        except OSError:
            pass
    return gone
