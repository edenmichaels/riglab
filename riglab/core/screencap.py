"""Screen colours for Screen Ambient (3.18). RigLab's own code using Windows' built-in drawing functions (GDI).

About 10 times a second the whole screen is shrunk by Windows to a tiny 16 x 9 picture (Windows does the
shrinking, so it costs very little), and the effect reads that. Nothing is saved or sent anywhere.

Protected video (Netflix and the like) shows up as black to every screen capture. When the picture stays
completely black for 2 seconds, Screen Ambient pauses on its last colours instead of going dark, and
says so in the Hub.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time

import numpy as np

W, H = 16, 9


def black_for(img: np.ndarray | None) -> bool:
    return img is not None and float(np.asarray(img).max()) < 0.01


class Capture:
    def __init__(self, fps: float = 10.0):
        self.fps = fps
        self.img: np.ndarray | None = None          # (9, 16, 3) colours 0..1
        self.paused = False                         # True while the screen is protected / all black
        self.error: str | None = None
        self._black_since: float | None = None
        self._stop = threading.Event()
        self._th: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self._th and self._th.is_alive())

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self._th = threading.Thread(target=self._run, name="ScreenAmbient", daemon=True)
        self._th.start()

    def stop(self):
        self._stop.set()

    def accept(self, img: np.ndarray, now: float | None = None) -> None:
        """A new picture: keep it, unless the screen has been black for 2 s (then hold the last colours)."""
        now = time.monotonic() if now is None else now
        if black_for(img):
            self._black_since = self._black_since or now
            if now - self._black_since >= 2.0 and self.img is not None:
                self.paused = True
                return
        else:
            self._black_since = None
            self.paused = False
        self.img = img

    def _grab(self) -> np.ndarray:
        u32, g32 = ctypes.windll.user32, ctypes.windll.gdi32
        sw, sh = u32.GetSystemMetrics(78), u32.GetSystemMetrics(79)          # the whole desktop
        sx, sy = u32.GetSystemMetrics(76), u32.GetSystemMetrics(77)
        src = u32.GetDC(None)
        dc = g32.CreateCompatibleDC(src)
        bmp = g32.CreateCompatibleBitmap(src, W, H)
        old = g32.SelectObject(dc, bmp)
        try:
            g32.SetStretchBltMode(dc, 4)                                      # HALFTONE: averages, no shimmer
            g32.StretchBlt(dc, 0, 0, W, H, src, sx, sy, sw, sh, 0x00CC0020)  # SRCCOPY
            buf = (ctypes.c_ubyte * (W * H * 4))()
            hdr = (ctypes.c_uint32 * 10)(40, W, (-H) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
            g32.GetDIBits(dc, bmp, 0, H, buf, hdr, 0)
            a = np.frombuffer(buf, dtype=np.uint8).reshape(H, W, 4)[:, :, 2::-1].astype(float) / 255   # BGRA -> RGB
            return a
        finally:
            g32.SelectObject(dc, old)
            g32.DeleteObject(bmp)
            g32.DeleteDC(dc)
            u32.ReleaseDC(None, src)

    def _run(self):
        if sys.platform != "win32":
            self.error = "Screen Ambient needs Windows."
            return
        while not self._stop.is_set():
            try:
                self.accept(self._grab())
                self.error = None
            except Exception as e:  # noqa: BLE001
                self.error = f"RigLab couldn't read the screen: {e}"
            self._stop.wait(1 / self.fps)
