"""RigLab lighting v3: one engine, one data stream to every device.

  ManagedOpenRGB   RigLab runs its *own* copy of the official OpenRGB, hidden, as a local server (127.0.0.1,
                   port 6743, private settings folder). RigLab only talks to it over the OpenRGB SDK network
                   protocol. A user's own OpenRGB is never closed: RigLab uses it or waits for it.
  LightingEngine   Discovers every device and zone, keeps per-device settings (enabled, LED counts, fan type,
                   brightness, colour order, direction), and streams each device as much detail as it can
                   really show - every LED, its zones, or one colour - from one clock. What was sent is kept
                   (frame_view) so the Lighting diagram shows exactly that, never a separate simulation.
"""
from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import ledmap
from .config import app_dir, vendor_dir

log = logging.getLogger(__name__)
NOWIN = 0x08000000 if sys.platform == "win32" else 0
WIRELESS_HINTS = ("lightspeed", "wireless")
PROVISIONAL = 48                # LEDs assumed on an unconfigured channel until the user confirms
ORDERS = ("RGB", "RBG", "GRB", "GBR", "BRG", "BGR")


def _port_up(port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


# ======================================================================== managed OpenRGB
def _hidden_startup():
    """No window, no taskbar button: OpenRGB runs as a background server only (it has no tray icon without --gui)."""
    if sys.platform != "win32":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0                          # SW_HIDE
    return si


class _KillWithRigLab:
    """A Windows job object: if RigLab closes or crashes, Windows ends its OpenRGB too (no orphan left running)."""

    def __init__(self):
        self.h = None
        if sys.platform != "win32":
            return
        try:
            import ctypes
            from ctypes import wintypes

            class IO(ctypes.Structure):
                _fields_ = [(n, ctypes.c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

            class Basic(ctypes.Structure):
                _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                            ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                            ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                            ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                            ("SchedulingClass", wintypes.DWORD)]

            class Ext(ctypes.Structure):
                _fields_ = [("Basic", Basic), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                            ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                            ("PeakJobMemoryUsed", ctypes.c_size_t)]

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateJobObjectW.restype = wintypes.HANDLE
            h = k32.CreateJobObjectW(None, None)
            info = Ext()
            info.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            if h and k32.SetInformationJobObject(wintypes.HANDLE(h), 9, ctypes.byref(info), ctypes.sizeof(info)):
                self.h, self.k32 = h, k32           # 9 = JobObjectExtendedLimitInformation
        except Exception:  # noqa: BLE001 - only a safety net
            log.exception("job object")

    def add(self, proc):
        if self.h:
            try:
                from ctypes import wintypes
                self.k32.AssignProcessToJobObject(wintypes.HANDLE(self.h), wintypes.HANDLE(int(proc._handle)))
            except Exception:  # noqa: BLE001
                log.exception("assign job")


def _norm(p) -> str:
    try:
        return str(Path(p).resolve()).lower()
    except OSError:
        return str(p).lower()


class ManagedOpenRGB:
    """RigLab's own copy of the official OpenRGB, running hidden as a local server on 127.0.0.1:6743 with its own
    settings folder. It never touches an OpenRGB the user runs themselves: if one is open, RigLab uses that one's
    SDK server (port 6742) if it's switched on, and otherwise waits for it to close. If RigLab's copy crashes it is
    started again (up to 5 times in 10 minutes) and the engine re-applies the last lighting."""

    MAX_RESTARTS = 5
    WINDOW = 600

    def __init__(self, cfg):
        from .bundled import OPENRGB_PORT
        self.cfg = cfg
        self.proc: subprocess.Popen | None = None
        self.config_dir = app_dir() / "openrgb"
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.status = "stopped"
        self.error: str | None = None
        self.port = OPENRGB_PORT
        self.using_user_copy = False
        self.crashes: list[float] = []
        self.restarts = 0
        self._stopping = False
        self._job = None

    def bundled(self) -> Path:
        return vendor_dir() / "openrgb" / "OpenRGB.exe"

    def exe(self) -> str | None:
        if self.bundled().exists():
            return str(self.bundled())
        from .rgb import find_openrgb                     # developer runs without the installer
        return find_openrgb(self.cfg["openrgb"].get("exe") or None)

    def running(self) -> bool:
        if self.using_user_copy:
            from .bundled import OPENRGB_USER_PORT
            return _port_up(OPENRGB_USER_PORT)
        return self.proc is not None and self.proc.poll() is None and _port_up(self.port)

    def other_copies(self) -> list[dict]:
        """OpenRGB programs the user started themselves (anything that isn't RigLab's copy)."""
        out = []
        try:
            import psutil
            mine = self.proc.pid if self.proc and self.proc.poll() is None else None
            ours = _norm(self.bundled())
            for p in psutil.process_iter(["name", "pid", "exe"]):
                if (p.info.get("name") or "").lower() != "openrgb.exe" or p.info["pid"] == mine:
                    continue
                exe = p.info.get("exe") or ""
                out.append({"pid": p.info["pid"], "exe": exe, "ours": bool(exe) and _norm(exe) == ours})
        except Exception:  # noqa: BLE001
            pass
        return out

    def crashed(self) -> bool:
        """Our copy ended without RigLab asking it to."""
        return (not self.using_user_copy and not self._stopping and self.proc is not None
                and self.proc.poll() is not None)

    def note_crash(self) -> bool:
        """Record a crash; False once it has crashed too often (then RigLab stops retrying and says so)."""
        now = time.time()
        self.crashes = [t for t in self.crashes if now - t < self.WINDOW] + [now]
        self.restarts += 1
        code = self.proc.returncode if self.proc else None
        self.proc = None
        log.warning("OpenRGB stopped unexpectedly (exit %s) - restart %d", code, len(self.crashes))
        if len(self.crashes) > self.MAX_RESTARTS:
            self.status = "error"
            self.error = ("The lighting service keeps stopping, so RigLab has stopped restarting it. "
                          "Press Restart on the Lighting page to try again.")
            return False
        return True

    def start(self, progress=None) -> bool:
        from .bundled import OPENRGB_USER_PORT
        say = progress or (lambda m: None)
        if self.running():
            return True
        if self.status == "error" and len(self.crashes) > self.MAX_RESTARTS:
            return False
        self._end_stale_copies()
        users = [c for c in self.other_copies() if not c["ours"]]
        if users:                                         # never close or fight the user's own OpenRGB
            if _port_up(OPENRGB_USER_PORT):
                self.using_user_copy, self.status, self.error = True, "running", None
                return True
            self.using_user_copy, self.status = False, "user_openrgb"
            self.error = ("Your own OpenRGB is open. Two programs can't control the same lights, so RigLab is "
                          "waiting. Close OpenRGB (RigLab then takes over by itself), or turn on its SDK Server "
                          "so RigLab can use it.")
            return False
        self.using_user_copy = False
        exe = self.exe()
        if not exe:
            self.status, self.error = "missing", "The lighting service is missing - reinstall RigLab to put it back."
            return False
        args = [exe, "--server", "--server-port", str(self.port), "--config", str(self.config_dir), "--noautoconnect"]
        say("Starting lighting service…")
        self.status = "starting"
        try:
            logf = open(self.config_dir / "riglab_openrgb_console.log", "w", encoding="utf-8", errors="replace")
            self._stopping = False
            self.proc = subprocess.Popen(args, cwd=str(Path(exe).parent), stdout=logf, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, creationflags=NOWIN, startupinfo=_hidden_startup())
            if self._job is None:
                self._job = _KillWithRigLab()
            self._job.add(self.proc)
        except OSError as e:
            self.status, self.error = "error", f"Couldn't start the lighting service: {e}"
            return False
        end = time.time() + 90                       # first detection can take a while
        while time.time() < end:
            if self.proc.poll() is not None:
                self.status, self.error = "error", f"The lighting service stopped straight away (code {self.proc.returncode})."
                return False
            if _port_up(self.port, 0.4):
                self.status, self.error = "running", None
                return True
            say("Detecting your RGB devices…")
            time.sleep(0.5)
        self.status, self.error = "error", "The lighting service started but never became ready."
        return False

    def stop(self):
        self._stopping = True
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.proc = None
        self.using_user_copy = False
        self.status = "stopped"

    def reset_crashes(self):
        self.crashes = []
        if self.status == "error":
            self.status, self.error = "stopped", None

    def _end_stale_copies(self):
        """Only RigLab's own copy left over from an earlier RigLab run is closed - never the user's OpenRGB."""
        try:
            import psutil
            for c in self.other_copies():
                if c["ours"]:
                    p = psutil.Process(c["pid"])
                    p.terminate()
                    try:
                        p.wait(5)
                    except Exception:  # noqa: BLE001
                        p.kill()
        except Exception:  # noqa: BLE001
            pass

    def log_find(self, words: list[str], n: int = 40) -> list[str]:
        """Every line of the lighting service's logs that mentions one of words (e.g. "1b1c", "lighting node"),
        so a device that went missing during detection can be traced. Last n lines."""
        ws = [w.lower() for w in words if w]
        out = []
        files = [self.config_dir / "riglab_openrgb_console.log",
                 *sorted((self.config_dir / "logs").glob("*.log"), key=os.path.getmtime)[-1:]]
        for f in files:
            if not f.exists() or not ws:
                continue
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                if any(w in line.lower() for w in ws):
                    out.append(line.strip())
        return out[-n:]

    def log_tail(self, n: int = 30) -> list[str]:
        out = []
        for f in [self.config_dir / "riglab_openrgb_console.log",
                  *sorted((self.config_dir / "logs").glob("*.log"), key=os.path.getmtime)[-1:]]:
            if f.exists():
                out += [f"--- {f.name} ---"] + f.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]
        return out


# ======================================================================== engine
def _zattr(z, name):
    v = getattr(z, name, None)
    if v is None and getattr(z, "data", None) is not None:
        v = getattr(z.data, name, None)
    return v


def _limits(z) -> tuple[int, int]:
    """(min, max) LEDs for a zone. Newer OpenRGB builds don't always report them over the SDK; an empty
    zone is then an addressable header / fan channel that can be sized."""
    lo, hi = _zattr(z, "leds_min"), _zattr(z, "leds_max")
    n = len(z.leds)
    if lo is None or hi is None:
        return (0, 1024) if n == 0 else (n, n)
    return int(lo), int(hi)


def _reorder(c, order: str):
    if order == "RGB":
        return c
    m = {"R": c[0], "G": c[1], "B": c[2]}
    # the hardware reads our bytes in its own order: send them so that it shows the intended colour
    out = [0, 0, 0]
    for i, ch in enumerate(order):
        out[i] = m[ch]
    return tuple(out)


def split_zones(cols: list, zones: list, per_device: int = 48) -> list[dict]:
    """[(r,g,b), ...] for a whole device + [(zone name, LED count)] -> [{name, cols}], each zone thinned so the whole
    device sends at most about per_device colours (the 3D picture doesn't need more)."""
    out, i = [], 0
    total = max(1, len(cols))
    for name, n in zones:
        part = cols[i:i + n]
        i += n
        if not part:
            continue
        keep = max(1, round(per_device * len(part) / total))
        if len(part) > keep:
            step = len(part) / keep
            part = [part[int(j * step)] for j in range(keep)]
        out.append({"name": name, "cols": [list(c) for c in part]})
    return out


DIRECT_MODES = ("direct", "custom", "static")
TEST_SECONDS = 20                # a device Test runs at most this long (two trips round its LEDs)
LIVE_AGE = 3.0                   # a device counts as live if a frame reached it in the last 3 s


class LightingEngine:
    def __init__(self, cfg, hub=None):
        self.cfg = cfg
        self.hub = hub
        self.host = ManagedOpenRGB(cfg)
        self.client = None
        self.devices: list = []         # openrgb Device objects
        self.keys: list[str] = []       # stable unique key per device (same order)
        self.lock = threading.RLock()
        self.tests: dict = {}           # (key, zone) -> LED-count wizard pattern
        self.dev_tests: dict = {}       # key -> {"start": t} - the per-device "Test": one dot through every LED
        self.stats = {"fps": 0.0, "leds": 0, "frames": 0, "errors": 0}
        self.msg = ""
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last: dict = {}
        # 3.19: what was REALLY sent to each device, frame by frame - the one source for the Lighting diagram and
        # the 3D PC. key -> {"cols": [(r, g, b)] in the device's own LED order, "zones": [(name, n)], "reverse",
        # "at", "seq", "method"}
        self._sent: dict = {}
        self._fail: dict = {}           # key -> {"at", "error"} the last send that went wrong
        self._due: dict = {}            # key -> when its next frame is due
        self._rate: dict = {}           # key -> [send times in the last second] (measured updates a second)
        self.zone_problems: dict = {}   # (key, zone) -> plain words (e.g. the LED count didn't stick)
        self.checks: list = []          # the last colour check (what the lighting service holds vs what was sent)
        self.seq = 0
        self._fx = None
        self.paused = False
        self.native: list = []
        self.native_error: str | None = None
        self.L = cfg.data.setdefault("lighting", {})
        self.L.setdefault("devices", {})
        self.L.setdefault("state", {"effect": "Rainbow Wave", "color": "#00c8ff", "color2": "#ff00a0", "speed": 1.0,
                                    "brightness": 1.0})
        if self.L.get("space") and self.L.get("space_v") != 2:
            self.L["space"] = {}        # 3.18 saved drag positions in the old top-down layout: start fresh
        self.L["space_v"] = 2
        from .fxengine import FxEngine
        self.fx = FxEngine(self.L, hub)        # 3.18: the effect engine (upgrades older saved effects on load)

    # ------------------------------------------------------------------ connection & discovery
    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="LightingEngine", daemon=True)
        self._thread.start()

    def _find_native(self):
        """RigLab's own clean-room USB drivers (off unless switched on in Lighting settings - see docs/DEVICES.md)."""
        from . import devices
        for n in self.native:
            n.close(hand_back=False)
        self.native = devices.find_devices(enabled=bool(self.L.get("own_drivers")))
        self.native_error = None
        for n in list(self.native):
            try:
                n.open()
            except Exception as e:  # noqa: BLE001
                log.exception("native open failed")
                self.native_error = f"{n.name}: {e} - is the maker's own app (G HUB, iCUE, GG) running? Close it and press Restart."
                self.native.remove(n)

    def _openrgb_devices(self) -> list:
        """OpenRGB's devices, minus any that RigLab's own driver is already handling (one program per device)."""
        devs = list(self.client.devices) if self.client else []
        return [d for d in devs if not any(n.handles(d.name) for n in self.native)]

    def connect(self) -> bool:
        with self.lock:
            if self.client is not None and self.host.running():
                return True                     # someone else (a fresh scan) connected while we waited
            if not self.host.running():
                self._find_native()
            if not self.host.start(progress=lambda m: setattr(self, "msg", m)):
                self.msg = self.host.error or "Lighting service not running"
                return False
            try:
                from .bundled import OPENRGB_USER_PORT
                from .orgb import OpenRGBClient
                port = OPENRGB_USER_PORT if self.host.using_user_copy else self.host.port
                try:                                    # 127.0.0.1 only: nothing leaves this PC
                    self.client = OpenRGBClient("127.0.0.1", port, name="RigLab")
                except Exception:  # noqa: BLE001 - older OpenRGB builds speak an older SDK protocol
                    self.client = OpenRGBClient("127.0.0.1", port, name="RigLab", protocol_version=3)
            except Exception as e:  # noqa: BLE001
                self.client = None
                self.msg = f"Couldn't talk to the lighting service: {e}"
                return False
            self.discover()
            self.msg = self.native_error or ""
        threading.Thread(target=self._check_later, daemon=True).start()
        return True

    def _check_later(self, wait: float = 6.0):
        """A few seconds after connecting: compare what the lighting service holds with what RigLab sent."""
        self._stop.wait(wait)
        if self.client is not None and not self._stop.is_set():
            try:
                self.verify(log_it=True)
            except Exception:  # noqa: BLE001
                log.exception("colour check")

    def discover(self):
        """Refresh devices, give each a stable key, apply saved LED counts, switch all to Direct (stream) mode."""
        with self.lock:
            try:
                self.client.update()
            except Exception:  # noqa: BLE001
                pass
            devs = self._openrgb_devices() + list(self.native)
            keys, seen = [], {}
            for d in devs:
                seen[d.name] = seen.get(d.name, 0) + 1
                keys.append(d.name if seen[d.name] == 1 else f"{d.name} #{seen[d.name]}")
            self.devices, self.keys = devs, keys
            wanted = {}
            for d, k in zip(devs, keys):
                ds = self.dev_settings(k)
                for z in d.zones:
                    zs = ds["zones"].get(z.name)
                    lo, hi = _limits(z)
                    if zs is None and lo != hi and len(z.leds) == 0:
                        # nothing reports how many LEDs hang off an addressable header/channel (a Lighting Node Pro
                        # can't tell what's plugged in): start with a provisional size so the channel lights up
                        # now - as ONE colour, honestly labelled "Not set up" - and ask the user to set it up
                        zs = ds["zones"][z.name] = {"size": max(lo, min(hi, PROVISIONAL)), "unconfirmed": True}
                    want = (zs or {}).get("size")
                    if want is not None:
                        want = max(lo, min(hi, int(want)))
                        wanted[(k, z.name)] = want
                        if len(z.leds) != want:
                            try:
                                z.resize(want)            # sets the channel's LED count through the SDK
                            except Exception:  # noqa: BLE001
                                log.warning("resize %s/%s failed", k, z.name)
            try:
                self.client.update()
                self.devices = self._openrgb_devices() + list(self.native)
            except Exception:  # noqa: BLE001
                pass
            self._check_sizes(wanted)
            for d, k in zip(self.devices, self.keys):
                self._prepare(d, self.dev_settings(k), force=True)   # every device to Direct, even if it says it is
            self._last.clear()
            self._fx = None
            if keys:                                    # remembered so a later check knows what to wait for
                from .lightwatch import remember
                remember(self.L, keys)                  # added to the list, never replaced by a partial scan
            self.cfg.save()

    def _check_sizes(self, wanted: dict):
        """Did each channel really take the LED count RigLab asked for? Say so plainly if not."""
        self.zone_problems = {}
        for d, k in zip(self.devices, self.keys):
            for z in d.zones:
                want = wanted.get((k, z.name))
                if want is not None and len(z.leds) != want:
                    self.zone_problems[(k, z.name)] = (f"RigLab asked for {want} LEDs but the lighting service kept "
                                                       f"{len(z.leds)}. Press Rescan; if it stays, restart the PC.")
                    log.warning("%s/%s has %d LEDs, wanted %d", k, z.name, len(z.leds), want)

    def full_rescan(self) -> bool:
        """A real fresh hardware scan: restart RigLab's private lighting service, which detects every device
        again (plain re-reading the list never finds hardware that wasn't ready when the service started)."""
        with self.lock:
            self.client = None
            try:
                self.host.stop()
            except Exception:  # noqa: BLE001
                log.exception("stopping the lighting service for a rescan")
            for n in self.native:
                try:
                    n.close(hand_back=False)
                except Exception:  # noqa: BLE001
                    pass
            self.native = []
            return self.connect()

    def reapply(self):
        """Send the current effect to every device again (after a rescan, wake from sleep or a device coming back).
        Devices can drop back to their own built-in effect while the PC sleeps, so Direct mode is sent again too."""
        with self.lock:
            self._last.clear()
            self._fx = None
            for d, k in zip(self.devices, self.keys):
                self._prepare(d, self.dev_settings(k), force=True)
        self.set_state(**dict(self.L["state"]))

    def invalidate(self):
        self._fx = None

    @staticmethod
    def _direct_name(d) -> str | None:
        names = [m.name.lower() for m in getattr(d, "modes", [])]
        return next((w for w in DIRECT_MODES if w in names), None)

    def _prepare(self, d, ds, force: bool = False):
        """Switch a device to its per-LED Direct mode (or the closest it has). force: send it even if the device
        already says it's in that mode - after a restart or sleep the hardware may have gone back on its own."""
        if ds["method"] == "static" or not getattr(d, "modes", None):
            return
        want = self._direct_name(d)
        if not want:
            return
        try:
            if force or d.modes[d.active_mode].name.lower() != want:
                d.set_mode(want)
        except Exception:  # noqa: BLE001
            log.warning("couldn't switch %s to %s mode", getattr(d, "name", "?"), want)

    def keep_direct(self):
        """Every streamed device still in Direct mode? (Checked whenever an effect is applied.)"""
        with self.lock:
            for d, k in zip(self.devices, self.keys):
                self._prepare(d, self.dev_settings(k))

    def dev_settings(self, key: str) -> dict:
        ds = self.L["devices"].setdefault(key, {})
        ds.setdefault("enabled", True)
        ds.setdefault("brightness", 1.0)
        ds.setdefault("order", "RGB")
        ds.setdefault("reverse", False)
        ds.setdefault("method", "stream")
        ds.setdefault("gamma", "auto")          # colour correction (3.18): auto / off / standard / strong
        ds.setdefault("zones", {})
        return ds

    # ------------------------------------------------------------------ state for the UI
    def device_list(self) -> list[dict]:
        from .fxspace import capability
        out = []
        with self.lock:
            for i, (d, k) in enumerate(zip(self.devices, self.keys)):
                ds = self.dev_settings(k)
                zones = []
                for zi, z in enumerate(d.zones):
                    lo, hi = _limits(z)
                    zs = ds["zones"].get(z.name) or {}
                    zones.append({"index": zi, "name": z.name, "leds": len(z.leds), "min": lo, "max": hi,
                                  "resizable": lo != hi,
                                  "per": zs.get("per", 0), "empty": zs.get("empty", False),
                                  "mount": zs.get("mount", "auto"),
                                  "unconfirmed": bool(zs.get("unconfirmed")),
                                  "problem": self.zone_problems.get((k, z.name))})
                needs = any(z["resizable"] and (z["leds"] == 0 or z["unconfirmed"]) and not z["empty"] for z in zones)
                meta = getattr(d, "metadata", None)
                item = {"index": i, "key": k, "name": d.name, "type": str(d.type).split(".")[-1].replace("DEVICE_TYPE_", "").title(),
                        "vendor": getattr(meta, "vendor", "") if meta else "", "leds": len(d.leds),
                        "modes": [m.name for m in d.modes], "active_mode": d.modes[d.active_mode].name if d.modes else "",
                        "direct": self._direct_name(d) is not None and bool(d.modes) and
                                  d.modes[d.active_mode].name.lower() == self._direct_name(d),
                        "zones": zones, "needs_setup": needs, "settings": {x: ds[x] for x in
                                                                          ("enabled", "brightness", "order", "reverse", "method", "gamma")},
                        "wireless": any(h in d.name.lower() for h in WIRELESS_HINTS),
                        "native": bool(getattr(d, "native", False)), "testing": k in self.dev_tests}
                cap, zc = capability(item)
                item["cap"] = cap
                for z in zones:
                    z["cap"] = zc.get(z["name"], "whole")
                out.append(item)
        return out

    def status_of(self, key: str, enabled: bool = True, now: float | None = None) -> dict:
        """Is this device getting frames? live / error / waiting / off, with plain words."""
        now = time.time() if now is None else now
        sent, fail = self._sent.get(key), self._fail.get(key)
        rate = len([t for t in self._rate.get(key, []) if now - t <= 1.0])
        if not enabled:
            return {"state": "off", "say": "Switched off in RigLab", "rate": 0}
        if fail and (not sent or fail["at"] >= sent["at"]):
            return {"state": "error", "say": f"Couldn't send the last frame: {fail['error']}", "rate": rate}
        if not sent:
            return {"state": "waiting", "say": "Waiting for the first frame…", "rate": 0}
        age = now - sent["at"]
        if age > LIVE_AGE:
            when = f"{int(age)} s" if age < 120 else f"{int(age // 60)} min" if age < 7200 else "a long time"
            return {"state": "stale", "say": f"Not responding - nothing reached it for {when}", "rate": rate}
        return {"state": "live", "say": "Live", "rate": rate}

    def frame_view(self) -> list[dict]:
        """The exact colours last sent to every device (the Lighting diagram and the 3D PC draw only this)."""
        now = time.time()
        out = []
        with self.lock:
            for d, k in zip(self.devices, self.keys):
                ds = self.dev_settings(k)
                s = self._sent.get(k)
                st = self.status_of(k, ds["enabled"], now)
                out.append({"key": k, "name": d.name, "status": st["state"], "say": st["say"], "rate": st["rate"],
                            "age": (now - s["at"]) if s else None, "seq": s["seq"] if s else 0,
                            "zones": [list(z) for z in s["zones"]] if s else [], "reverse": bool(s and s["reverse"]),
                            "method": s["method"] if s else ds["method"],
                            "cols": [list(c) for c in s["cols"]] if s else [], "testing": k in self.dev_tests})
        return out

    def live_colours(self, per_device: int = 256, max_age: float = 3.0) -> list[dict]:
        """What each device is showing right now (exactly what was sent), for the 3D picture on Home, split into
        its zones in layout order (a reversed device is turned back round). Very long devices are thinned."""
        now = time.time()
        out = []
        with self.lock:
            for d, k in zip(self.devices, self.keys):
                got = self._sent.get(k)
                if not got or now - got["at"] > max_age:
                    continue
                cols = layout_order(got["cols"], got["zones"], got["reverse"])
                pers = {z: (self.dev_settings(k)["zones"].get(z) or {}).get("per", 0) for z, _n in got["zones"]}
                zs = split_zones(cols, got["zones"], per_device)
                for z in zs:
                    z["per"] = pers.get(z["name"], 0)
                out.append({"key": k, "name": d.name, "leds": len(got["cols"]), "zones": zs})
        return out

    def fixtures(self) -> list[dict]:
        if self._fx is not None:
            return self._fx
        devs = [{"name": d["key"], "type": d["type"], "leds": d["leds"], "zones": d["zones"]}
                for d in self.device_list() if d["settings"]["enabled"]]
        meta = {f"{k}|{zn}": {"per": z.get("per", 0)} for k, ds in self.L["devices"].items()
                for zn, z in ds.get("zones", {}).items()}
        self._fx = ledmap.auto_map(devs, meta, self.L.get("map"))
        return self._fx

    # ------------------------------------------------------------------ settings changes
    def set_state(self, **kw):
        self.fx.set_state(kw)
        self.cfg.save()
        try:
            self.keep_direct()                  # applying an effect never leaves a device out of Direct mode
        except Exception:  # noqa: BLE001
            log.exception("keep direct")

    def set_device(self, key: str, **kw):
        ds = self.dev_settings(key)
        ds.update({k: v for k, v in kw.items() if v is not None and k in ("enabled", "brightness", "order", "reverse", "method", "gamma")})
        if ds.get("gamma") not in ("auto", "off", "standard", "strong"):
            ds["gamma"] = "auto"
        self.cfg.save()
        self._fx = None
        with self.lock:
            idx = self.keys.index(key) if key in self.keys else None
            if idx is not None and "method" in kw:
                self._prepare(self.devices[idx], ds, force=True)
            self._last.pop(key, None)

    def set_zone(self, key: str, zone: str, size: int | None = None, per: int | None = None, empty: bool | None = None,
                 mount: str | None = None):
        ds = self.dev_settings(key)
        zs = ds["zones"].setdefault(zone, {})
        if size is not None:
            zs["size"] = int(size)
        if per is not None:
            zs["per"] = int(per)
        if empty is not None:
            zs["empty"] = bool(empty)
        if mount is not None:
            from .fxspace import LANES, MOUNTS
            zs["mount"] = mount if mount == "auto" or mount in MOUNTS or mount in LANES else "auto"
        if size is not None or per is not None or empty is not None:
            zs.pop("unconfirmed", None)
        self.cfg.save()
        self._fx = None
        if size is not None:
            self._resize(key, zone, int(size))
        self._last.pop(key, None)

    def restore_zone(self, key: str, zone: str, saved: dict | None):
        """Undo: put a zone's whole setup back the way it was."""
        ds = self.dev_settings(key)
        if saved:
            ds["zones"][zone] = dict(saved)
        else:
            ds["zones"].pop(zone, None)
        self.cfg.save()
        self._fx = None
        if saved and saved.get("size") is not None:
            self._resize(key, zone, int(saved["size"]))
        self._last.pop(key, None)

    def _resize(self, key: str, zone: str, size: int):
        with self.lock:
            if key not in self.keys or self.client is None:
                return
            d = self.devices[self.keys.index(key)]
            z = next((z for z in d.zones if z.name == zone), None)
            if z is None or len(z.leds) == size:
                return
            lo, hi = _limits(z)
            want = max(lo, min(hi, size))
            try:
                z.resize(want)
                if not getattr(d, "native", False):
                    self.client.update()
                    self.devices = self._openrgb_devices() + list(self.native)
            except Exception:  # noqa: BLE001
                log.exception("resize failed")
            d = self.devices[self.keys.index(key)]
            z = next((z for z in d.zones if z.name == zone), None)
            if z is not None and len(z.leds) != want:
                self.zone_problems[(key, zone)] = (f"RigLab asked for {want} LEDs but the lighting service kept "
                                                   f"{len(z.leds)}. Press Rescan; if it stays, restart the PC.")
            else:
                self.zone_problems.pop((key, zone), None)
            self._prepare(d, self.dev_settings(key), force=True)
            self._fx = None

    def reset(self):
        """Fresh start for every LED: clear wizard/identify patterns and effect memory, take every device
        out of whatever effect it was running on its own (onboard/saved effects) and back to direct streaming,
        then resend everything on the next frame."""
        self.tests.clear()
        self.dev_tests.clear()
        self.fx.smooth.clear()
        with self.lock:
            for d, k in zip(self.devices, self.keys):
                ds = self.dev_settings(k)
                try:
                    if getattr(d, "native", False):
                        d.reset()
                    else:
                        self._prepare(d, ds, force=True)     # re-sent even if already active: drops onboard effects
                except Exception:  # noqa: BLE001
                    log.exception("reset %s failed", k)
            self._last.clear()
        self._fx = None

    def set_test(self, key: str, zone: str, spec: dict | None):
        if spec:
            if spec.get("kind") != "solid" and spec.get("size"):
                self._resize(key, zone, int(spec["size"]))     # temporary size while the wizard is open
            self.tests[(key, zone)] = spec
        else:
            self.tests.pop((key, zone), None)
            want = (self.dev_settings(key)["zones"].get(zone) or {}).get("size")
            if want is not None:
                self._resize(key, zone, int(want))
        self._last.pop(key, None)

    def device_test(self, key: str, on: bool = True, now: float | None = None) -> bool:
        """The per-device Test button: one bright dot runs through every LED (or zone) in order, so you can check
        on the real hardware that the order and places match the diagram. Stops by itself after two trips."""
        if not on:
            self.dev_tests.pop(key, None)
        elif key in self.keys:
            self.dev_tests[key] = {"start": time.monotonic() if now is None else now}
        else:
            return False
        self._last.pop(key, None)
        return True

    # ------------------------------------------------------------------ the stream
    def render(self, t: float) -> dict:
        """Colours for every LED, ready to send (brightness, smoothing and colour correction already done)."""
        devs = [d for d in self.device_list() if d["settings"]["enabled"]]
        frame = self.fx.frame(devs, self.dev_settings)
        for (key, zone), spec in self.tests.items():   # LED-count wizard patterns win over the effect
            frame[(key, zone)] = test_pattern(spec, t)
        now = time.monotonic()
        for key, spec in list(self.dev_tests.items()):
            d = next((x for x in devs if x["key"] == key), None)
            if d is None or now - spec["start"] > TEST_SECONDS:
                self.dev_tests.pop(key, None)
                self._last.pop(key, None)
                continue
            frame.update(dot_pattern(d, now - spec["start"]))
        return frame

    def send_frame(self, tick: float, now: float | None = None) -> int:
        """Work out one frame and send it to every device that's due an update. Returns LEDs streamed.
        What's recorded in _sent is exactly what went out (before the colour-order byte swap)."""
        from .fxengine import rate_for
        from .orgb import RGBColor
        frame = self.render(tick)
        total = 0
        now = time.time() if now is None else now
        with self.lock:
            for d, k in zip(self.devices, self.keys):
                ds = self.dev_settings(k)
                if not ds["enabled"]:
                    continue
                cols = []
                sizes = []
                for z in d.zones:
                    zm = frame.get((k, z.name), {})
                    zc = [zm.get(i, (0, 0, 0)) for i in range(len(z.leds))]
                    if ds["reverse"]:
                        zc.reverse()
                    cols += zc
                    sizes.append((z.name, len(z.leds)))
                if not cols:
                    continue
                static = ds["method"] == "static"
                shown = [cols[0]] * len(cols) if static else cols       # Compatibility mode: one colour, really
                wire = [_reorder(c, ds["order"]) for c in shown]
                total += len(wire)
                last = self._last.get(k)
                if last and last[0] == wire and now - last[1] < 2.0:
                    continue                        # unchanged: only refresh every 2 s
                rate = rate_for({"name": d.name, "type": str(d.type).split(".")[-1].replace("DEVICE_TYPE_", "").title(),
                                 "wireless": any(h in d.name.lower() for h in WIRELESS_HINTS)})
                due = self._due.get(k)
                if last and due is not None and now < due - 0.002:
                    continue                        # each device at the steady rate it can take (fxengine.RATES)
                # the next frame is due one step later - counted from when this one was due, so the pace stays even
                # however the loop wobbles; if the PC fell behind, carry on from now (never a queue of old frames)
                due = (due if due is not None and now - due < 1.0 / rate else now) + 1.0 / rate
                self._due[k] = due
                try:
                    if static:
                        self._static(d, wire[0])
                    else:
                        d.set_colors([RGBColor(*c) for c in wire], fast=True)
                    self._last[k] = (wire, now)
                    self.seq += 1
                    self._sent[k] = {"cols": [tuple(c) for c in shown], "zones": sizes, "reverse": bool(ds["reverse"]),
                                     "at": now, "seq": self.seq, "method": ds["method"]}
                    rt = self._rate.setdefault(k, [])
                    rt.append(now)
                    while rt and now - rt[0] > 1.0:
                        rt.pop(0)
                except (ConnectionError, OSError, BrokenPipeError) as e:
                    self._fail[k] = {"at": now, "error": str(e) or e.__class__.__name__}
                    if not getattr(d, "native", False):
                        raise
                    self.stats["errors"] += 1          # USB hiccup: reopen on the next frame
                    self.native_error = f"{d.name}: {e}"
                    d.close(hand_back=False)
                except Exception as e:  # noqa: BLE001
                    self._fail[k] = {"at": now, "error": str(e) or e.__class__.__name__}
                    self.stats["errors"] += 1
        self.stats["leds"] = total
        return total

    def _run(self):
        t0 = time.perf_counter()
        frames, fps_t = 0, time.time()
        fine = _fine_timer(True)                # Windows: wake on time (1 ms), not every 15.6 ms
        nxt = time.perf_counter()
        try:
            self._loop(t0, frames, fps_t, nxt)
        finally:
            if fine:
                _fine_timer(False)

    def _loop(self, t0, frames, fps_t, nxt):
        step = 1 / 60
        while not self._stop.is_set():
            if self.client is not None and self.host.crashed():
                # the lighting service crashed: start it again and carry on with the same effect (the effect
                # comes from the saved lighting state, so it is re-applied automatically after reconnecting)
                self.client = None
                again = self.host.note_crash()
                self.msg = ("The lighting service stopped - restarting it…" if again else self.host.error)
                if self.hub is not None and hasattr(self.hub, "events"):
                    try:
                        self.hub.events.add("lighting", "Lighting service restarted after it stopped unexpectedly")
                    except Exception:  # noqa: BLE001
                        pass
                if not again:
                    self.paused = True
                continue
            if self.client is None:
                if self.paused:
                    self._stop.wait(1)
                    continue
                if not self.connect():
                    self._stop.wait(15)
                    continue
            tick = time.perf_counter()
            try:
                self.send_frame(tick - t0)
                frames += 1
                self.stats["frames"] += 1
                if time.time() - fps_t >= 1:
                    self.stats["fps"] = frames / (time.time() - fps_t)
                    frames, fps_t = 0, time.time()
            except (ConnectionError, OSError, BrokenPipeError) as e:
                log.warning("lighting stream lost: %s", e)
                self.client = None
                self.msg = "Lost the lighting service - reconnecting…"
                continue
            except Exception:  # noqa: BLE001
                log.exception("lighting frame failed")
                self.stats["errors"] += 1
            # a steady 60 frames a second, by the clock: each loop starts on its own 1/60 s mark; if the PC was
            # busy and missed some, skip ahead instead of rushing to catch up
            nxt += step
            now = time.perf_counter()
            if nxt < now - step:
                nxt = now
            self._stop.wait(max(0.0, nxt - now))

    def verify(self, log_it: bool = False) -> list[dict]:
        """Ask the lighting service which colours it holds for each device and compare them with the last frame
        RigLab sent. A difference means something else changed the lights (another RGB app, the device's own
        effect) or the frame never arrived. Written to the startup log when log_it."""
        out = []
        with self.lock:
            if self.client is None or not hasattr(self.client, "controller"):
                return out
            for i, (d, k) in enumerate(zip(self.devices, self.keys)):
                if getattr(d, "native", False) or not self.dev_settings(k)["enabled"] or k in self.dev_tests:
                    continue
                last = self._last.get(k)
                if not last:
                    continue
                try:
                    back = self.client.controller(d.id)
                except Exception as e:  # noqa: BLE001
                    out.append({"key": k, "ok": None, "say": f"Couldn't read the colours back: {e}"})
                    continue
                held = [(c.red, c.green, c.blue) for c in back.colors]
                want = [tuple(c) for c in last[0]]
                if self.dev_settings(k)["method"] == "static":
                    held, want = held[:1], want[:1]
                diff = sum(1 for a, b in zip(held, want) if max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) > 2)
                diff += abs(len(held) - len(want))
                ok = diff == 0
                say = ("matches what RigLab sent" if ok else
                       f"{diff} of {max(len(want), 1)} LEDs differ from what RigLab sent - another RGB program or the "
                       f"device's own effect may be changing them")
                out.append({"key": k, "ok": ok, "say": say, "differ": diff, "leds": len(want)})
        self.checks = out
        if log_it and self.hub is not None and hasattr(self.hub, "events"):
            for c in out:
                if c["ok"] is False:
                    try:
                        self.hub.events.add("lighting", f"Colour check: {c['key']} - {c['say']}")
                    except Exception:  # noqa: BLE001
                        pass
        bad = [c for c in out if c["ok"] is False]
        if bad:
            log.warning("colour check: %s", bad)
        return out

    def _static(self, d, c):
        from .orgb import RGBColor
        names = [m.name.lower() for m in d.modes]
        if "static" in names and d.modes[d.active_mode].name.lower() != "static":
            d.set_mode("static")
        d.set_color(RGBColor(*c))

    def stop(self, keep_service: bool = True):
        self._stop.set()
        self.client = None
        if self._thread:
            self._thread.join(timeout=3)
        for n in self.native:
            n.close(hand_back=True)
        self.native = []
        if not keep_service:
            self.host.stop()


def _fine_timer(on: bool) -> bool:
    """Ask Windows for 1 ms timer steps while the lights stream (else waits come in 15.6 ms steps and frames stutter)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        winmm = ctypes.WinDLL("winmm")
        return (winmm.timeBeginPeriod(1) if on else winmm.timeEndPeriod(1)) == 0
    except Exception:  # noqa: BLE001
        return False


def layout_order(cols: list, zones: list, reverse: bool) -> list:
    """Colours in the device's own order (as sent) -> layout order (zone by zone, LED 0 first). Only differs
    when the device is set to Reverse."""
    if not reverse:
        return list(cols)
    out, i = [], 0
    for _name, n in zones:
        out += list(reversed(cols[i:i + n]))
        i += n
    return out


def dot_pattern(d: dict, t: float) -> dict:
    """The device Test: one white dot stepping through every LED (or zone) of the device in order, everything
    else dim blue so you can see where the device ends. About 8 LEDs a second (2.5 for a few zones), so one trip
    round a 16-LED fan takes 2 s."""
    zones = [z for z in d.get("zones") or [] if int(z.get("leds") or 0) > 0]
    total = sum(int(z["leds"]) for z in zones)
    if not total:
        return {}
    speed = 2.5 if total <= 12 else 8.0
    pos = int(t * speed) % total
    out, i = {}, 0
    for z in zones:
        n = int(z["leds"])
        out[(d["key"], z["name"])] = {k: ((255, 255, 255) if i + k == pos else (0, 0, 40)) for k in range(n)}
        i += n
    return out


def _hex(h: str):
    h = (h or "#000000").lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


TEST_COLOURS = [(255, 0, 0), (0, 255, 0), (0, 80, 255), (255, 200, 0), (255, 0, 255), (0, 255, 255), (255, 255, 255),
                (255, 90, 0)]


def test_pattern(spec: dict, t: float) -> dict:
    """LED-count wizard patterns.
    fans:  every block of `per` LEDs gets its own colour -> with the right fan type each fan shows ONE colour.
    strip: dim blue, with LED number `count` bright red -> move it until the red LED is the last one on the strip."""
    n = int(spec.get("size") or 0)
    out = {}
    if spec.get("kind") == "solid":
        return {i: (255, 255, 255) for i in range(n)}
    if spec.get("kind") == "fans":
        per = max(1, int(spec.get("per") or 1))
        for i in range(n):
            out[i] = TEST_COLOURS[(i // per) % len(TEST_COLOURS)]
    else:
        last = int(spec.get("count") or n) - 1
        for i in range(n):
            out[i] = (255, 0, 0) if i == last else (0, 0, 60) if i < last else (0, 0, 0)
    return out
