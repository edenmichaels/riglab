"""PawnIO: the signed sensor driver (replaced WinRing0 in 3.13). RigLab never needs a driver of its own.

Why: Windows Defender flags the old WinRing0 driver. LibreHardwareMonitor 0.9.5+ and OpenRGB 1.0+ use PawnIO
instead. PawnIO is needed for CPU temperatures and power, motherboard sensors and fan control, and some RAM and
motherboard lighting.

How it gets onto the PC (the user only ever installs RigLab):
  * The RigLab installer asks "Install the sensor driver?" (ticked) and runs the official, unchanged, signed
    PawnIO installer with -install -silent. If PawnIO is already there it is left alone (never reinstalled or
    downgraded).
  * Settings > RigLab setup can add it later, or remove it (only if RigLab put it there - other apps may use it).
  * The official installer is bundled once PawnIO's author allows it (see riglab/core/bundled.py); until then it
    is downloaded from the author's GitHub at that moment and its Windows signature is checked before running.
Without PawnIO, RigLab still works; affected cards say "Needs the sensor driver" with an Install button.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

NOWIN = 0x08000000 if sys.platform == "win32" else 0
OK_CODES = (0, 3010)          # 3010 = installed, Windows wants a restart to finish
WINRING0_NAMES = ("winring0x64.sys", "winring0.sys", "winring0x64.dll", "winring0.dll", "winring0x32.sys")


def installed() -> bool | None:
    """True / False on Windows, None elsewhere (the PawnIO driver service exists)."""
    if sys.platform != "win32":
        return None
    from .diagnostics import pawnio_installed
    return pawnio_installed()


def installed_by_riglab() -> bool:
    """The RigLab installer (or RigLab's Install button) put PawnIO here - only then does RigLab offer to remove it."""
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\RigLab") as k:
            return str(winreg.QueryValueEx(k, "PawnIOByRigLab")[0]) == "1"
    except OSError:
        return False


def _mark(by_riglab: bool):
    if sys.platform != "win32":
        return
    import winreg
    try:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\RigLab", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "PawnIOByRigLab", 0, winreg.REG_SZ, "1" if by_riglab else "0")
    except OSError:
        pass


def setup_exe() -> Path | None:
    """The official installer: bundled in RigLab's folder (or kept there by the RigLab installer)."""
    from .config import vendor_dir
    p = vendor_dir() / "pawnio" / "PawnIO_setup.exe"
    return p if p.exists() else None


def signature(path: Path) -> str:
    """Windows' verdict on the file's digital signature: 'Valid | <signer>' or the problem."""
    if sys.platform != "win32":
        return "not Windows"
    p = subprocess.run(["powershell", "-NoProfile", "-Command",
                        f"$s = Get-AuthenticodeSignature -LiteralPath '{path}'; \"$($s.Status) | $($s.SignerCertificate.Subject)\""],
                       capture_output=True, text=True, creationflags=NOWIN)
    return (p.stdout or p.stderr or "").strip()


def fetch_setup(dest: Path) -> Path:
    """Download the official installer (pinned version, checked SHA-256 when pinned) and check its signature."""
    from . import bundled as B
    dest.parent.mkdir(parents=True, exist_ok=True)
    for url in (B.PAWNIO_SETUP, B.PAWNIO_SETUP_LATEST):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "RigLab"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            break
        except Exception:  # noqa: BLE001
            data = None
    if not data:
        raise RuntimeError("Couldn't download the sensor driver - check the internet and try again.")
    if B.PAWNIO_SETUP_SHA256 and url == B.PAWNIO_SETUP and hashlib.sha256(data).hexdigest() != B.PAWNIO_SETUP_SHA256:
        raise RuntimeError("The downloaded sensor driver didn't match the expected file, so it wasn't used.")
    dest.write_bytes(data)
    sig = signature(dest)
    if not sig.startswith("Valid"):
        dest.unlink()
        raise RuntimeError(f"The sensor driver's digital signature isn't valid ({sig}), so it wasn't installed.")
    return dest


class Installer:
    """Install or remove PawnIO from Settings, in the background, with plain-words progress."""

    def __init__(self):
        self.state = {"busy": False, "msg": "", "ok": None, "restart": False}

    def start(self, remove: bool = False):
        if self.state["busy"]:
            return self.state
        self.state = {"busy": True, "msg": "Removing the sensor driver…" if remove else "Getting the sensor driver…",
                      "ok": None, "restart": False}
        threading.Thread(target=self.run, args=(remove,), daemon=True, name="PawnIO").start()
        return self.state

    def run(self, remove: bool = False):
        st = self.state
        try:
            if not remove and installed():
                st.update(msg="The sensor driver is already installed.", ok=True)
                return
            if remove and not installed():
                st.update(msg="The sensor driver isn't installed.", ok=True)
                return
            exe = setup_exe()
            if not exe:
                from .config import vendor_dir
                exe = fetch_setup(vendor_dir() / "pawnio" / "PawnIO_setup.exe")
            st["msg"] = "Removing the sensor driver…" if remove else "Installing the sensor driver (PawnIO)…"
            p = subprocess.run([str(exe), "-uninstall" if remove else "-install", "-silent"],
                               capture_output=True, text=True, creationflags=NOWIN, timeout=300)
            if p.returncode not in OK_CODES:
                raise RuntimeError(f"the PawnIO installer stopped with code {p.returncode}")
            if not remove:
                _mark(True)
            st.update(ok=True, restart=p.returncode == 3010,
                      msg=("Sensor driver removed." if remove else "Sensor driver installed.")
                      + (" Restart your PC to finish." if p.returncode == 3010 else " Restart RigLab to see every sensor."))
        except Exception as e:  # noqa: BLE001
            st.update(ok=False, msg=str(e))
        finally:
            st["busy"] = False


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
