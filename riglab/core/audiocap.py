"""Hearing what your PC plays, for the music effects (3.18). RigLab's own code, no audio library.

Windows lets a program listen to the speakers' output ("loopback") through its own audio system (WASAPI).
Capture talks to it with ctypes, reading the mix every ~20 ms. Analyser turns those samples into what the
effects use: 16 frequency bands (bass on the left, treble on the right), the overall level, the bass level and a
2-second history of the level, all eased (fast to rise, slower to fall) so the lights never flicker.

Nothing is recorded or saved. Capture only runs while a music effect is on, and stops when you pick another.
FakeSource makes steady pretend music for demo mode and the tests.
"""
from __future__ import annotations

import ctypes
import logging
import math
import sys
import threading
import time

import numpy as np

log = logging.getLogger(__name__)
BANDS = 16
HIST = 64


class Analyser:
    """Samples -> bands, level, bass, history. Pure numpy, tested without sound hardware."""

    def __init__(self, rate: int = 48000):
        self.rate = rate
        self.bands = np.zeros(BANDS)
        self.level = 0.0
        self.bass = 0.0
        self.hist = np.zeros(HIST)
        self.peak = np.full(BANDS, 1e-3)              # each band's recent loudest, so quiet music still shows
        self.last = 0.0
        n = 2048
        freqs = np.fft.rfftfreq(n, 1 / rate)
        edges = np.geomspace(40, 16000, BANDS + 1)    # even steps to the ear: bass to treble
        self.bins = [np.where((freqs >= edges[i]) & (freqs < edges[i + 1]))[0] for i in range(BANDS)]
        self.window = np.hanning(n)
        self.n = n
        self.buf = np.zeros(n)

    def feed(self, mono: np.ndarray, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        dt = min(0.2, max(0.005, now - self.last)) if self.last else 0.02
        self.last = now
        mono = np.asarray(mono, float)
        if len(mono) >= self.n:
            self.buf = mono[-self.n:].copy()
        elif len(mono):
            self.buf = np.concatenate([self.buf[len(mono):], mono])
        spec = np.abs(np.fft.rfft(self.buf * self.window)) / self.n
        raw = np.array([spec[b].mean() if len(b) else 0.0 for b in self.bins])
        # slowly forget old peaks (about 6 s), so the bars use the whole height for loud and quiet songs alike
        self.peak = np.maximum(raw, self.peak * math.exp(-dt / 6.0))
        target = np.clip(raw / np.maximum(self.peak, 1e-4), 0, 1) * (raw > 1e-5)
        up, down = 1 - math.exp(-dt / 0.04), 1 - math.exp(-dt / 0.25)   # rise in ~40 ms, fall in ~250 ms
        k = np.where(target > self.bands, up, down)
        self.bands = self.bands + (target - self.bands) * k
        lvl = float(np.sqrt(np.mean(self.buf ** 2)))
        lvl = min(1.0, lvl * 4)
        bass_t = float(self.bands[:3].mean())
        self.level += (lvl - self.level) * (up if lvl > self.level else down)
        self.bass += (bass_t - self.bass) * (up if bass_t > self.bass else down)
        self.hist = np.concatenate([[self.level], self.hist[:-1]])

    def silence(self, now: float | None = None) -> None:
        self.feed(np.zeros(256), now)

    def snapshot(self) -> dict:
        return {"bands": self.bands.copy(), "level": self.level, "bass": self.bass, "hist": self.hist.copy()}


class FakeSource:
    """Pretend music at 120 beats a minute (demo mode, tests)."""

    def __init__(self, rate: int = 48000):
        self.rate, self.t = rate, 0.0

    def read(self, seconds: float = 0.02) -> np.ndarray:
        n = int(self.rate * seconds)
        tt = self.t + np.arange(n) / self.rate
        self.t += seconds
        beat = np.exp(-((tt * 2) % 1.0) * 8)                          # a kick every half second
        return 0.5 * beat * np.sin(2 * np.pi * 60 * tt) + 0.15 * np.sin(2 * np.pi * 440 * tt) + 0.05 * np.sin(2 * np.pi * 5000 * tt)


# --------------------------------------------------------------------------- Windows loopback capture (WASAPI)
def _guid(s: str):
    import uuid

    class GUID(ctypes.Structure):
        _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16), ("d4", ctypes.c_ubyte * 8)]
    g = GUID()
    ctypes.memmove(ctypes.byref(g), uuid.UUID(s).bytes_le, 16)
    return g


class Capture:
    """Listens to the default speakers. start() / stop(); snapshot() gives the analyser's latest numbers."""

    CLSID_MMDeviceEnumerator = "BCDE0395-E52F-467C-8E3D-C4579291692E"
    IID_IMMDeviceEnumerator = "A95664D2-9614-4F35-A746-DE8DB63617E6"
    IID_IAudioClient = "1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"
    IID_IAudioCaptureClient = "C8ADBD64-E71E-48A0-A4DE-185C395CD317"

    def __init__(self):
        self.an = Analyser()
        self.error: str | None = None
        self._stop = threading.Event()
        self._th: threading.Thread | None = None
        self.lock = threading.Lock()

    @property
    def running(self) -> bool:
        return bool(self._th and self._th.is_alive())

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self._th = threading.Thread(target=self._run, name="AudioLoopback", daemon=True)
        self._th.start()

    def stop(self):
        self._stop.set()

    def snapshot(self) -> dict:
        with self.lock:
            return self.an.snapshot()

    def _run(self):
        if sys.platform != "win32":
            self.error = "Music effects need Windows."
            return
        ole = ctypes.windll.ole32
        ole.CoInitializeEx(None, 0)
        client = capture = enum = dev = None
        try:
            enum = ctypes.c_void_p()
            hr = ole.CoCreateInstance(ctypes.byref(_guid(self.CLSID_MMDeviceEnumerator)), None, 0x17,
                                      ctypes.byref(_guid(self.IID_IMMDeviceEnumerator)), ctypes.byref(enum))
            if hr:
                raise OSError(f"audio devices unavailable ({hr & 0xFFFFFFFF:#x})")
            dev = ctypes.c_void_p()
            f = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))
            vt = ctypes.cast(enum, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            if f(vt[4])(enum, 0, 0, ctypes.byref(dev)):                       # GetDefaultAudioEndpoint(eRender, eConsole)
                raise OSError("no speakers or headphones found")
            client = ctypes.c_void_p()
            vt = ctypes.cast(dev, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            act = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
            if act(vt[3])(dev, ctypes.byref(_guid(self.IID_IAudioClient)), 0x17, None, ctypes.byref(client)):   # Activate
                raise OSError("couldn't open the speakers")
            vt = ctypes.cast(client, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            fmt = ctypes.c_void_p()
            if ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(vt[8])(client, ctypes.byref(fmt)):  # GetMixFormat
                raise OSError("couldn't read the sound format")
            raw = ctypes.string_at(fmt, 18)
            tag, chans, rate = int.from_bytes(raw[0:2], "little"), int.from_bytes(raw[2:4], "little"), int.from_bytes(raw[4:8], "little")
            bits = int.from_bytes(raw[14:16], "little")
            is_float = tag == 3 or (tag == 0xFFFE and bits == 32)
            init = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_int, ctypes.c_uint32, ctypes.c_longlong,
                                      ctypes.c_longlong, ctypes.c_void_p, ctypes.c_void_p)
            if init(vt[3])(client, 0, 0x00020000, 2_000_000, 0, fmt, None):     # Initialize(shared, LOOPBACK, 200 ms)
                raise OSError("couldn't listen to the speakers")
            capture = ctypes.c_void_p()
            gs = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
            if gs(vt[14])(client, ctypes.byref(_guid(self.IID_IAudioCaptureClient)), ctypes.byref(capture)):  # GetService
                raise OSError("couldn't start listening")
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vt[10])(client)                                 # Start
            with self.lock:
                self.an = Analyser(rate)
            cv = ctypes.cast(capture, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            get_buf = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_uint32),
                                         ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p, ctypes.c_void_p)(cv[3])
            rel_buf = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_uint32)(cv[4])
            next_pk = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32))(cv[5])
            self.error = None
            while not self._stop.is_set():
                got = []
                pk = ctypes.c_uint32()
                while not next_pk(capture, ctypes.byref(pk)) and pk.value:
                    data, frames, flags = ctypes.c_void_p(), ctypes.c_uint32(), ctypes.c_uint32()
                    if get_buf(capture, ctypes.byref(data), ctypes.byref(frames), ctypes.byref(flags), None, None):
                        break
                    n = frames.value * chans
                    if flags.value & 0x2 or not data.value:                     # AUDCLNT_BUFFERFLAGS_SILENT
                        got.append(np.zeros(frames.value))
                    elif is_float:
                        a = np.ctypeslib.as_array(ctypes.cast(data, ctypes.POINTER(ctypes.c_float)), (n,)).astype(float)
                        got.append(a.reshape(-1, chans).mean(axis=1))
                    else:
                        a = np.ctypeslib.as_array(ctypes.cast(data, ctypes.POINTER(ctypes.c_int16)), (n,)).astype(float) / 32768
                        got.append(a.reshape(-1, chans).mean(axis=1))
                    rel_buf(capture, frames.value)
                with self.lock:
                    if got:
                        self.an.feed(np.concatenate(got))
                    else:
                        self.an.silence()                                         # nothing playing: ease down to dark
                self._stop.wait(0.02)
            ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vt[11])(client)                                 # Stop
        except Exception as e:  # noqa: BLE001
            self.error = f"RigLab couldn't hear your PC's sound: {e}"
            log.warning("audio loopback: %s", e)
        finally:
            for o in (capture, client, dev, enum):
                try:
                    if o:
                        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(
                            ctypes.cast(o, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents[2])(o)   # Release
                except Exception:  # noqa: BLE001
                    pass
            ole.CoUninitialize()
