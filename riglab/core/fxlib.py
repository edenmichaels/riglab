"""RigLab's lighting effects (3.18): 70 effects, all RigLab's own code.

Clean-room: each effect was written from its general idea ("plasma", "fire", "rain") using standard public
maths - sine waves, value noise, smoothstep easing, Gaussian glows and colour blending.
No code, effect tables or palette tables were taken from WLED, FastLED, OpenRGB or any other project.
The noise is RigLab's own small value noise (hash + smooth blend), so no noise library is used.

Every effect is a smooth function of (time, position). There's no hidden randomness: "random" sparkles come from a
fixed integer hash of a position or a time slot, so the same moment always looks the same. That makes effects
identical at any frame rate, and the JavaScript copy (riglab/web/js/fxlib.js) draws exactly the same picture.

An effect gets a Ctx: the LED positions (fxspace.Space), effect time t (speed is already folded in), wall-clock
time, its settings, the palette and the live inputs (music, temperatures, load, health, screen, events).
It returns an (n, 3) array of colours 0..1. The engine (fxengine.py) does brightness, gamma and smoothing.
"""
from __future__ import annotations

import math

import numpy as np

from . import fxcat, fxpal

M32 = 0xFFFFFFFF
TAU = 2 * math.pi


# ---------------------------------------------------------------------------- maths helpers (public, standard)
def hash32(v) -> np.ndarray:
    """A well-mixed 32-bit integer hash (shift-xor-multiply). Same results as hash32() in fxlib.js."""
    x = np.asarray(v, dtype=np.int64).astype(np.uint64) & np.uint64(M32)
    x ^= x >> np.uint64(16)
    x = (x * np.uint64(0x7FEB352D)) & np.uint64(M32)
    x ^= x >> np.uint64(15)
    x = (x * np.uint64(0x846CA68B)) & np.uint64(M32)
    x ^= x >> np.uint64(16)
    return x.astype(np.int64)


def h1(i) -> np.ndarray:
    return hash32(i) / 4294967296.0


def h3i(i, j, k) -> np.ndarray:
    i, j, k = (np.asarray(q, dtype=np.int64) for q in (i, j, k))
    return hash32((i + hash32((j + hash32(k)) & M32)) & M32)


def h3(i, j, k) -> np.ndarray:
    return h3i(i, j, k) / 4294967296.0


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


_DX = np.array([0, 1, 0, 1, 0, 1, 0, 1])
_DY = np.array([0, 0, 1, 1, 0, 0, 1, 1])
_DZ = np.array([0, 0, 0, 0, 1, 1, 1, 1])


def vnoise(x, y, z) -> np.ndarray:
    """Smooth value noise in 3D, 0..1 (lattice hash + quintic blend, so there are no visible creases)."""
    x, y, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float), np.asarray(z, float))
    xi, yi, zi = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - xi, y - yi, z - zi
    ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    uy = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    uz = fz * fz * fz * (fz * (fz * 6 - 15) + 10)
    xi, yi, zi = xi.astype(np.int64), yi.astype(np.int64), zi.astype(np.int64)
    # all eight corners of the cube round each point, hashed in one go
    sh = (8,) + (1,) * xi.ndim
    h = h3(xi[None] + _DX.reshape(sh), yi[None] + _DY.reshape(sh), zi[None] + _DZ.reshape(sh))
    x00 = h[0] + (h[1] - h[0]) * ux
    x10 = h[2] + (h[3] - h[2]) * ux
    x01 = h[4] + (h[5] - h[4]) * ux
    x11 = h[6] + (h[7] - h[6]) * ux
    y0 = x00 + (x10 - x00) * uy
    y1 = x01 + (x11 - x01) * uy
    return y0 + (y1 - y0) * uz


def fbm(x, y, z, octaves: int = 2) -> np.ndarray:
    """Layers of value noise, each twice as fine and half as strong. 0..1."""
    tot, amp, norm = 0.0, 1.0, 0.0
    for o in range(int(octaves)):
        f = 2.0 ** o
        tot = tot + amp * vnoise(np.asarray(x) * f + o * 17.13, np.asarray(y) * f + o * 7.31, np.asarray(z) * f + o * 3.77)
        norm += amp
        amp *= 0.5
    return tot / norm


def bump(d, w):
    """A soft Gaussian glow: 1 at d = 0, fading smoothly with distance."""
    return np.exp(-(np.asarray(d, float) / w) ** 2)


def cdist(a, b):
    """Distance between two positions on a loop of length 1."""
    return np.abs(((np.asarray(a, float) - b + 0.5) % 1.0) - 0.5)


def frac(v):
    v = np.asarray(v, float)
    return v - np.floor(v)


def mix(a, b, k):
    k = np.asarray(k, float)[..., None] if np.ndim(k) else k
    return a * (1 - k) + b * k


def grad(stops: list[str], v) -> np.ndarray:
    """Colours along a fixed list (clamped at the ends) - temperature, load and time-of-day colours."""
    return fxpal.sample(np.array([fxpal.hex_rgb(c) for c in stops]), v, wrap=False)


TEMP_STOPS = ["#1f6bff", "#00d0ff", "#2dff8a", "#ffe14d", "#ff8a1f", "#ff2a2a"]
LOAD_STOPS = ["#18e06a", "#9be34a", "#ffd23d", "#ff8a1f", "#ff2a2a"]
# the sky through a day (hour, horizon, sky) - RigLab's own picks
SKY = [(0, "#0a0f2e", "#03051a"), (5, "#2a1d4f", "#0b0d33"), (6, "#ff6a3d", "#5a3a7a"), (7.5, "#ffcf8a", "#8fc4ff"),
       (12, "#dff1ff", "#6fb6ff"), (16.5, "#ffe0a0", "#7fb8ff"), (18.5, "#ff5533", "#6a2a8a"), (20, "#2a1d55", "#0b0d33"),
       (24, "#0a0f2e", "#03051a")]
DAY = [(0, "#1a2a8f"), (5, "#3b2a8f"), (6.5, "#ff7a4d"), (9, "#ffd9a0"), (12, "#fff3e0"), (16, "#ffd08a"),
       (18.5, "#ff5a3d"), (20, "#7a2a9f"), (22, "#2a2a9f"), (24, "#1a2a8f")]


def by_hour(table, hour, col=1) -> np.ndarray:
    hour = np.asarray(hour, float) % 24
    hs = np.array([r[0] for r in table], float)
    cs = np.array([fxpal.hex_rgb(r[col]) for r in table])
    i = np.clip(np.searchsorted(hs, hour, side="right") - 1, 0, len(hs) - 2)
    f = (hour - hs[i]) / (hs[i + 1] - hs[i])
    f = f * f * (3 - 2 * f)
    return cs[i] * (1 - f)[..., None] + cs[i + 1] * f[..., None]


# ---------------------------------------------------------------------------- what an effect gets
class Ctx:
    def __init__(self, space, t: float, settings: dict, *, wall_hour: float = 12.0, inputs: dict | None = None,
                 c1: str = "#00c8ff", c2: str = "#ff00a0", custom=None):
        s = space
        self.s, self.n, self.t, self.hour = s, s.n, float(t), float(wall_hour)
        self.P = settings
        self.x, self.y, self.z, self.a, self.fi, self.nf = s.x, s.y, s.z, s.a, s.fi, s.nf
        self.ring, self.r = s.ring, s.r
        self.cx, self.cy, self.cz = s.cx, s.cy, s.cz
        self.X, self.Y, self.Z = s.norm("x"), s.norm("y"), s.norm("z")
        self.u = s.along(settings.get("direction"))
        self.lo, self.hi = s.lo, s.hi
        self.size = float(settings.get("size", 1.0) or 1.0)
        # motion blur: at higher speeds, moving lights get a little wider so they never jump from LED to LED
        self.blur = 1 + 0.5 * max(0.0, float(settings.get("speed", 1.0) or 1.0) - 1)
        self.inputs = inputs or {}
        self.cols = fxpal.colours(settings.get("palette", "Rainbow"), c1, c2, custom)

    def pal(self, v):
        return fxpal.sample(self.cols, v, wrap=True)

    def palc(self, v):
        return fxpal.sample(self.cols, v, wrap=False)

    def colour(self, key="color", default="#ffffff"):
        return np.array(fxpal.hex_rgb(self.P.get(key) or default))

    def full(self, rgb) -> np.ndarray:
        return np.tile(np.asarray(rgb, float), (self.n, 1))

    def p(self, key, default):
        v = self.P.get(key, default)
        return default if v is None else v


def V(v):
    return np.asarray(v, float)[:, None]


# ---------------------------------------------------------------------------- Smooth & Ambient
def plasma(c):
    s, t = 3.0 / c.size, c.t
    X, Y, Z = c.x * s, c.y * s, c.z * s
    v = (np.sin(X * 1.3 + t * 0.9) + np.sin(Y * 1.7 - t * 0.7) + np.sin((X + Y + Z) * 0.9 + t * 0.5)
         + np.sin(np.sqrt(X * X + Y * Y + 0.25 * Z * Z) * 1.5 - t * 0.8))
    return c.pal(v / 8 + 0.5 + t * 0.02)


def noise(c):
    s = 2.0 / c.size
    n = fbm(c.x * s, c.y * s + c.z * 0.7 * s, c.t * 0.15, int(c.p("detail", 2)))
    return c.pal(n * 1.6 + c.t * 0.01)


def palette_flow(c):
    w = c.u / c.size + c.p("swirl", 0.4) * 0.5 * (vnoise(c.x * 2, c.y * 2, c.t * 0.1) - 0.5) - c.t * 0.08
    return c.pal(w)


def aurora(c):
    k_n = int(c.p("ribbons", 2))
    hgt = float(c.p("height", 0.6))
    out = c.full(c.pal(0.0)) * 0.08
    for k in range(k_n):
        yc = 0.08 + 0.8 * vnoise(c.x * 1.2 + k * 5.3, c.z * 0.8, c.t * 0.08 + k)
        w = 0.06 + 0.16 * hgt
        b = bump(c.Y - yc, w) * (0.55 + 0.45 * vnoise(c.x * 4 + k, c.z * 3, c.t * 0.3))
        out = out + c.pal(0.22 * k + 0.15 * c.x + c.t * 0.02) * V(b)
    return out


def lava_lamp(c):
    k_n = int(c.p("blobs", 5))
    field = np.zeros(c.n)
    for k in range(k_n):
        bx = 0.5 + 0.35 * np.sin(c.t * 0.13 * (1 + 0.3 * h1(k)) + k * 2.1)
        by = 0.5 + 0.45 * np.sin(c.t * 0.09 * (1 + 0.5 * h1(k + 7)) + k * 1.3)
        bz = 0.5 + 0.4 * np.sin(c.t * 0.07 + k * 3.7)
        d2 = (c.X - bx) ** 2 + (c.Y - by) ** 2 + 0.5 * (c.Z - bz) ** 2
        field = field + (0.19 * c.size) ** 2 / (d2 + 0.004)
    v = smoothstep(0.8, 1.6, field)
    return c.pal(0.15 + 0.6 * np.clip(field / 3, 0, 1) + c.t * 0.01) * V(0.18 + 0.82 * v)


def ocean_tide(c):
    s = c.size
    wave = 0.5 + 0.5 * np.sin(c.u * 6 / s - c.t * 0.9 + 0.8 * np.sin(c.u * 2.3 / s + c.t * 0.3))
    base = c.pal(0.2 + 0.5 * wave + 0.1 * vnoise(c.x * 3, c.z * 3, c.t * 0.2)) * V(0.35 + 0.65 * wave)
    foam = c.p("foam", 0.5) * smoothstep(0.82, 1.0, wave) * (0.6 + 0.4 * vnoise(c.x * 8, c.z * 8, c.t * 0.5))
    return base + np.array([0.9, 0.95, 1.0]) * V(foam)


def nebula(c):
    s = 1.5 / c.size
    qx = fbm(c.x * s, c.y * s, c.t * 0.05)
    qy = fbm(c.x * s + 5.2, c.y * s + 1.3, c.t * 0.05)
    n = fbm(c.x * s + qx * 1.5, c.y * s + qy * 1.5, c.z * 0.5 + c.t * 0.04)
    con = float(c.p("contrast", 0.6))
    b = np.clip((n - (1 - con) * 0.5) * 2.2, 0, 1) ** 1.5
    return c.pal(n * 1.2 + c.t * 0.01) * V(0.12 + 0.88 * b)


def smoke(c):
    s = 2.0 / c.size
    n = fbm(c.x * s + 0.5 * np.sin(c.y * 2 + c.t * 0.3), c.y * s - c.t * 0.25 * (0.3 + c.p("rise", 0.5)), c.z * 1.5 * s / 2 + c.t * 0.05)
    return c.pal(n + c.t * 0.01) * V(0.04 + 0.9 * smoothstep(0.42, 0.75, n))


def ink_in_water(c):
    s = 1.2 / c.size
    sw = float(c.p("swirl", 0.6))
    q = fbm(c.x * s, c.y * s, c.t * 0.06)
    w = fbm(c.x * s + sw * 2 * q, c.y * s - sw * 2 * q, c.z * 0.6 * s + c.t * 0.05)
    return c.pal(w * 2 + c.t * 0.015)


def liquid_metal(c):
    s = 2.0 / c.size
    shine = float(c.p("shine", 0.6))
    n = fbm(c.x * s, c.y * s + c.t * 0.12, c.z * s, 2)
    ridge = 1 - np.abs(2 * n - 1)
    spec = ridge ** (6 + shine * 14)
    return c.full(c.pal(0.5)) * 0.07 + c.pal(n * 0.5 + c.t * 0.02) * V(spec * (0.6 + 0.4 * shine)) + V(spec * spec * 0.45)


def silk(c):
    f = float(c.p("folds", 2))
    w = 0.5 + 0.5 * np.sin(c.y * 2.5 * f + 1.5 * np.sin(c.x * 1.7 + c.t * 0.3) + c.t * 0.2)
    return c.pal(w * 0.6 + c.t * 0.02 + 0.2 * np.sin(c.z + c.t * 0.1)) * V(0.5 + 0.5 * w)


def caustics(c):
    k = 6.0 / c.size
    t = c.t
    p1 = np.sin(c.x * k + t * 0.8 + np.sin(c.y * k * 0.7 - t * 0.5))
    p2 = np.sin(c.y * k * 0.9 - t * 0.6 + np.sin(c.z * k * 0.8 + t * 0.4))
    p3 = np.sin((c.x + c.z) * k * 0.6 + t * 0.7)
    q = np.abs(p1 + p2 + p3) / 3
    lines = (1 - q) ** (2 + c.p("sharp", 0.5) * 8)
    return c.pal(0.25 + 0.2 * q + t * 0.01) * 0.3 + c.pal(0.7) * V(lines) + V(lines * 0.25)


def mist(c):
    s = 1.0 / c.size
    n = fbm(c.x * s, c.y * s, c.z * 0.7 * s + c.t * 0.05, 2)
    return c.pal(0.3 + 0.3 * n + c.t * 0.01) * V(0.22 + 0.35 * c.p("density", 0.4) + 0.25 * n)


def colour_drift(c):
    return c.pal(c.t * 0.03 + c.p("spread", 0.3) * 0.5 * c.X)


def twilight(c):
    return c.pal(c.u * 0.55 + 0.1 * np.sin(c.t * 0.07) + c.t * 0.004) * V(0.45 + 0.55 * (1 - 0.5 * c.u))


def pastel_dream(c):
    s = 1.3 / c.size
    n = fbm(c.x * s, c.y * s, c.z * s * 0.8 + c.t * 0.07, 2)
    return c.pal(n * 1.4 + c.t * 0.02) * 0.85


def glacier(c):
    s = 1.6 / c.size
    n = fbm(c.x * s, c.y * s + c.t * 0.03, c.z * s, 2)
    glint = c.p("sparkle", 0.3) * smoothstep(0.8, 1.0, vnoise(c.x * 9, c.y * 9 + c.z * 5, c.t * 0.4))
    return c.pal(0.1 + n * 0.7) * V(0.55 + 0.45 * n) + V(glint * 0.7)


# ---------------------------------------------------------------------------- Motion & Flow
def rainbow_wave(c):
    return c.pal(c.u * 0.85 / c.size - c.t * 0.25)


def gradient_sweep(c):
    return c.pal(c.u * 0.7 / c.size - c.t * 0.2)


def colour_wipe(c):
    e = float(c.p("edge", 0.15))
    cyc = c.t * 0.25
    k = math.floor(cyc)
    f = cyc - k
    p = f * (1 + 4 * e) - 2 * e
    m = smoothstep(p + e, p - e, c.u)
    return mix(c.full(c.pal(k * 0.29)), c.full(c.pal((k + 1) * 0.29)), m)


def comet(c):
    head = frac(c.t * 0.35)
    size, tail = float(c.p("size", 0.08)) * c.blur, float(c.p("tail", 0.35))
    d = frac(head - c.u)
    v = np.maximum(bump(cdist(c.u, head), size), 0.85 * np.exp(-d / max(0.02, tail * 0.5)) * smoothstep(0, size, d))
    return c.pal(c.t * 0.05 - c.u * 0.2) * V(v)


def scanner(c):
    pos = 0.5 - 0.5 * math.cos(c.t * 1.2)
    v = bump(c.u - pos, float(c.p("width", 0.12)))
    return c.pal(0.3 + 0.3 * pos) * V(v)


def dual_scanner(c):
    p1 = 0.5 - 0.5 * math.cos(c.t * 1.1)
    w = float(c.p("width", 0.1))
    return c.full(c.pal(0.15)) * V(bump(c.u - p1, w)) + c.full(c.pal(0.65)) * V(bump(c.u - (1 - p1), w))


def pulse_ripple(c):
    k_n, w = int(c.p("rings", 2)), float(c.p("width", 0.12))
    out = np.zeros((c.n, 3))
    for k in range(k_n):
        ph = frac(c.t * 0.3 + k / k_n)
        rad = ph * 1.2
        v = bump(c.r - rad, w) * (1 - ph) ** 1.2 * smoothstep(0, 0.1, ph)
        out = out + c.full(c.pal(rad * 0.5 + c.t * 0.03)) * V(v)
    return out


def ripple_rain(c):
    k_n, w = int(c.p("drops", 4)), float(c.p("width", 0.1))
    span = c.hi - c.lo
    diag = float(np.sqrt((span ** 2).sum())) or 1.0
    out = np.zeros((c.n, 3))
    for k in range(k_n):
        q = c.t * 0.45 + k / k_n
        slot, f = math.floor(q), q - math.floor(q)
        px = c.lo[0] + span[0] * float(h3(slot, k, 1))
        py = c.lo[1] + span[1] * float(h3(slot, k, 2))
        pz = c.lo[2] + span[2] * float(h3(slot, k, 3))
        d = np.sqrt((c.x - px) ** 2 + (c.y - py) ** 2 + (c.z - pz) ** 2) / diag
        v = bump(d - f * 0.9, w) * (1 - f) ** 1.5 * smoothstep(0, 0.08, f)
        out = out + c.full(c.pal(float(h3(slot, k, 4)))) * V(v)
    return out


def spiral(c):
    tw = float(c.p("twist", 1.0))
    a = np.where(c.ring, c.a, c.X)
    return c.pal(a + (c.cy * 1.5 + c.cz * 0.8) * tw - c.t * 0.25)


def vortex(c):
    arms = float(c.p("arms", 2))
    sign = np.where(c.fi % 2 == 0, 1.0, -1.0)
    a = np.where(c.ring, c.a, c.X)
    v = (0.5 + 0.5 * np.cos(TAU * (a * arms - c.t * 0.6 * sign))) ** 2
    return c.pal(a + c.fi * 0.2 + c.t * 0.05) * V(0.06 + 0.94 * v)


def orbit(c):
    k_n, size = int(c.p("dots", 3)), float(c.p("size", 0.1))
    a = np.where(c.ring, c.a, c.X)
    out = np.zeros((c.n, 3))
    for j in range(k_n):
        ang = frac(c.t * (0.25 + 0.15 * h1(c.fi * 7 + j)) + h1(c.fi * 3 + j * 11))
        v = bump(cdist(a, ang), size)
        out = out + c.pal(j / k_n + c.fi * 0.1) * V(v)
    return out


def pendulum_wave(c):
    k = c.u * float(c.p("count", 12))
    disp = np.sin(TAU * (20 + k) / 30 * c.t * 0.5)
    v = (0.5 + 0.5 * disp) ** 3
    return c.pal(c.u * 0.8 + 0.1 * disp) * V(0.05 + 0.95 * v)


def bouncing_balls(c):
    k_n, size = int(c.p("balls", 3)), float(c.p("size", 0.08)) * c.blur
    out = np.zeros((c.n, 3))
    for k in range(k_n):
        per = 2.2 + 0.5 * k
        f = frac(c.t / per + float(h1(k)))
        hgt = 4 * f * (1 - f) * 0.86 + 0.08
        out = out + c.full(c.pal(k / k_n)) * V(bump(c.u - hgt, size))
    return out


def chase(c):
    dots, size = float(c.p("dots", 4)), float(c.p("size", 0.25))
    v = (0.5 + 0.5 * np.cos(TAU * (c.u * dots - c.t * 0.6))) ** (1 + (1 - size) * 8)
    return c.pal(c.u * 0.5 + c.t * 0.05) * V(0.04 + 0.96 * v)


def wave_interference(c):
    k = 10.0 / c.size
    cy = (c.lo[1] + c.hi[1]) / 2
    d1 = np.sqrt((c.x - c.lo[0]) ** 2 + (c.y - cy) ** 2 + (c.z - 0.5) ** 2)
    d2 = np.sqrt((c.x - c.hi[0]) ** 2 + (c.y - cy) ** 2 + (c.z - 0.5) ** 2)
    b = (np.sin(d1 * k - c.t * 2) + np.sin(d2 * k - c.t * 2.26)) / 4 + 0.5
    return c.pal(b * 0.7 + c.t * 0.02) * V(0.15 + 0.85 * b * b)


def heartbeat(c):
    per = 60.0 / float(c.p("bpm", 70))
    tau = frac(c.t / per - c.r * 0.15) * per             # seconds into this beat (a little later further out)
    env = np.clip(bump(tau - 0.1, 0.06) + 0.6 * bump(tau - 0.32, 0.06), 0, 1)
    return c.full(c.colour("color", "#ff2030")) * V(0.06 + 0.94 * env)


# ---------------------------------------------------------------------------- Nature & Elements
def fire(c):
    s = 1.0 / c.size
    n = fbm(c.x * 3 * s, c.Y * 2.5 * s - c.t * 1.2, c.z * 2 * s + c.t * 0.2, 3)
    heat = np.clip((1 - c.Y / max(0.2, float(c.p("height", 0.7)))) * 0.9 + (n - 0.5) * 0.9, 0, 1)
    return c.palc(heat)


def candle(c):
    fl = float(c.p("flicker", 0.4))
    n = fbm(c.t * 1.8 * (0.3 + fl), c.fi * 1.3 + 0.5 * np.cos(TAU * c.a), 0.5 + c.Y * 0.8 + 0.5 * np.sin(TAU * c.a), 2)
    k = np.clip(0.8 + (n - 0.5) * 0.7 * fl, 0, 1)
    return c.full(c.colour("color", "#ff9330")) * V(k)


def embers(c):
    g = smoothstep(0.35, 0.9, vnoise(c.x * 5, c.y * 5 + c.t * 0.05, c.z * 5 + c.t * 0.12))
    b = vnoise(c.x * 3 + 9, c.y * 3, c.t * 0.25)
    heat = 0.08 + float(c.p("glow", 0.6)) * g * (0.4 + 0.6 * b)
    return c.palc(np.clip(heat * 1.4, 0, 1))


def _star_id(c):
    r = lambda v: np.floor(v + 0.5).astype(np.int64)    # noqa: E731 - round halves up, same as JavaScript
    return r(c.x * 997), r(c.y * 991), r(c.z * 983) + c.fi * 7


def starfield(c):
    i, j, k = _star_id(c)
    on = (h3(i, j, k) < float(c.p("density", 0.5))).astype(float)
    per = 3 + 3 * h3(i + 1, j, k)
    b = (0.5 - 0.5 * np.cos(TAU * (c.t / per + h3(i, j + 1, k)))) ** 3
    return c.full(c.pal(0.6)) * 0.03 + c.pal(h3(i, j, k + 1)) * V(b * on)


def fireflies(c):
    # 3.19: each firefly glows up on a light somewhere in your setup, fades out, then appears on another one - so
    # every device (fans, keyboard, speakers) gets fireflies, not just the middle of the picture
    k_n = int(c.p("count", 8))
    out = np.zeros((c.n, 3))
    if not c.n:
        return out
    for k in range(k_n):
        cyc = c.t * 0.25 * (0.6 + 0.8 * float(h1(k + 2))) + float(h1(k + 3))
        slot = math.floor(cyc)
        g = (0.5 - 0.5 * math.cos(TAU * (cyc - slot))) ** 2
        pf = min(c.nf - 1, int(float(h3(slot, k, 7)) * c.nf))      # a light (fan, zone, strip...), then a spot on it
        on = np.flatnonzero(c.fi == pf)
        j = int(on[min(len(on) - 1, int(float(h3(slot, k, 8)) * len(on)))]) if len(on) else 0
        px = c.x[j] + 0.06 * math.sin(c.t * 0.7 + k)
        py = c.y[j] + 0.05 * math.sin(c.t * 0.53 + 2 * k)
        pz = c.z[j]
        d = np.sqrt((c.x - px) ** 2 + (c.y - py) ** 2 + (c.z - pz) ** 2)
        out = out + c.full(c.pal(float(h1(k + 4)))) * V(bump(d, 0.12) * g)
    return out


def _column(c):
    return np.floor(c.x * 6).astype(np.int64) + 31 * np.floor(c.z * 6).astype(np.int64)


def _falling(c, speed, tail, head_w):
    cid = _column(c)
    head_w = head_w * c.blur
    q = c.t * speed * (0.6 + 0.6 * h1(cid)) * 0.5 + h1(cid + 5)
    slot = np.floor(q).astype(np.int64)                 # each drop: a new roll of the dice for whether it falls
    f = q - slot
    top = 1 + 3 * head_w                               # each drop starts out of sight above the top and slides in
    drop = top - f * (top + 0.2 + tail * 4 + 3 * head_w)
    d = c.Y - drop
    head = bump(d, head_w)
    # the trail fades in just above the head (no hard edge as a drop passes an LED)
    trail = np.exp(-np.maximum(d, 0) / max(0.02, tail)) * smoothstep(-head_w, head_w, d) * 0.6
    return cid, head, trail, slot


def rain(c):
    cid, head, trail, slot = _falling(c, 0.7, float(c.p("tail", 0.2)), 0.06)
    on = (h3(cid, slot, 9) < float(c.p("density", 0.5))).astype(float)
    return c.pal(0.5 + 0.2 * h1(cid)) * V(np.maximum(head, trail) * on)


def snowfall(c):
    cid = _column(c)
    f = frac(c.t * 0.08 * (0.6 + 0.6 * h1(cid)) + h1(cid + 5))
    drop = 1.15 - f * 1.3
    sway = 0.03 * np.sin(c.t * 0.8 + cid)
    v = bump(c.Y - drop + sway, 0.05) * (h1(cid + 9) < float(c.p("density", 0.5)))
    return c.full(c.pal(0.1)) * 0.04 + c.pal(0.0) * V(v)


def lightning_storm(c):
    rate = float(c.p("rate", 0.3))
    n = fbm(c.x * 1.5, c.y * 1.5, c.t * 0.1)
    out = c.full(np.array([0.05, 0.07, 0.16])) * V(0.3 + 0.7 * n)
    q = c.t * rate * 0.8
    slot, f = math.floor(q), q - math.floor(q)
    if float(h1(slot)) < 0.6:
        env = math.exp(-((f - 0.3) / 0.02) ** 2) + 0.6 * math.exp(-((f - 0.36) / 0.015) ** 2)
        where = bump(c.X - float(h1(slot + 1)), 0.5)
        out = out + c.full(c.pal(0.0) * 0.6 + 0.4) * V(env * where)
    return out


def forest_canopy(c):
    base = c.pal(0.2 + 0.3 * fbm(c.x * 2, c.y * 2, c.t * 0.05))
    sway = float(c.p("wind", 0.5)) * 0.3 * math.sin(c.t * 0.7)
    spot = smoothstep(0.62, 0.85, vnoise(c.x * 6 + sway * 2, c.y * 6 + c.t * 0.1, c.z * 6))
    return base * 0.35 + np.array([1.0, 0.95, 0.6]) * V(spot * 0.8) + base * V(spot * 0.3)


def sunrise_sunset(c):
    hz, sk = by_hour(SKY, c.hour, 1), by_hour(SKY, c.hour, 2)
    return mix(c.full(hz), c.full(sk), smoothstep(0, 1, c.Y))


def galaxy_spin(c):
    arms, tw = float(c.p("arms", 2)), float(c.p("twist", 1.2))
    half = max(1e-6, max(c.hi[0] - c.lo[0], c.hi[1] - c.lo[1]) / 2)   # spread over the whole setup
    dx, dy = (c.x - (c.lo[0] + c.hi[0]) / 2) / half, (c.y - (c.lo[1] + c.hi[1]) / 2) / half
    ang = np.arctan2(dy, dx) / TAU
    rad = np.sqrt(dx * dx + dy * dy + (c.z * 0.3) ** 2)
    arm = (0.5 + 0.5 * np.cos(TAU * (ang * arms + rad * tw * 2 - c.t * 0.08))) ** 3
    core = bump(rad, 0.15)
    return c.pal(rad * 0.8 + c.t * 0.01) * V(0.06 + 0.9 * arm * (1 - 0.3 * np.minimum(rad, 1))) + V(core * 0.6)


def meteor_shower(c):
    k_n, tail = int(c.p("count", 4)), float(c.p("tail", 0.3))
    dx, dy = 0.514, -0.857                                  # down and to the right
    span = c.hi - c.lo
    out = np.zeros((c.n, 3))
    for k in range(k_n):
        q = c.t * 0.26 * (0.7 + 0.6 * float(h1(k))) + float(h1(k + 1))      # same speed as before, longer path
        slot, f = math.floor(q), q - math.floor(q)
        sx = c.lo[0] + span[0] * float(h3(slot, k, 1)) - 0.6
        sy = c.hi[1] + 0.3
        hx, hy = sx + dx * f * 3.0, sy + dy * f * 3.0          # long enough to reach the desk
        s = (c.x - hx) * dx + (c.y - hy) * dy                # along the streak (negative = behind the head)
        q2 = -(c.x - hx) * dy + (c.y - hy) * dx              # across it
        hw = 0.08 * c.blur
        v = bump(q2, 0.07) * (bump(s, hw) + np.exp(np.minimum(s, 0) / max(0.02, tail)) * smoothstep(hw, -hw, s) * 0.8)
        env = float(smoothstep(0, 0.1, f) * smoothstep(1, 0.8, f))
        out = out + c.full(c.pal(0.8)) * V(v * env)
    return out


def bioluminescence(c):
    n = vnoise(c.x * 4, c.y * 4, c.z * 4 + c.t * 0.15)
    g = (0.5 + 0.5 * np.sin(c.t * 0.8 + TAU * vnoise(c.x * 3 + 4, c.y * 3, c.z * 3))) ** 2
    v = smoothstep(1 - float(c.p("density", 0.5)) * 0.6, 1.0, n) * g
    return c.full(np.array([0.0, 0.04, 0.09])) + c.pal(n + 0.3) * V(v)


# ---------------------------------------------------------------------------- Energy & Sci-Fi
def neon_pulse(c):
    beat = c.t * float(c.p("bpm", 120)) / 60 - c.r * 0.3
    k = np.floor(beat)
    ph = beat - k
    env = (0.5 + 0.5 * np.cos(TAU * ph)) ** 2
    col = mix(c.pal(k * 0.17), c.pal((k + 1) * 0.17), smoothstep(0.4, 0.6, ph))
    return col * V(0.22 + 0.78 * env)


def cyber_grid(c):
    s = 4.0 / c.size
    line = np.maximum.reduce([bump(np.abs(frac(q * s + 0.5) - 0.5), 0.08) for q in (c.x, c.y, c.z)])
    scan = bump(cdist(c.u, frac(c.t * 0.3)), 0.06)
    return c.pal(0.35) * V(line * 0.35) + c.pal(0.05) * V(scan) + c.pal(0.7) * V(line * scan)


def data_stream(c):
    cid, head, trail, slot = _falling(c, 0.9, float(c.p("tail", 0.35)), 0.09)
    on = (h3(cid, slot, 9) < float(c.p("density", 0.5))).astype(float)
    return c.pal(0.3) * V(trail * on) + V(head * on * 0.85)


def reactor_core(c):
    core = bump(c.r, 0.15 + float(c.p("core", 0.4)) * 0.4) * (0.7 + 0.3 * math.sin(c.t * 2))
    ph = frac(c.t * 0.4)
    ring = bump(c.r - ph, 0.08) * (1 - 0.6 * ph) * smoothstep(0, 0.08, ph) * smoothstep(1, 0.85, ph)   # reaches the desk
    return c.full(c.pal(0.6)) * V(core) + c.pal(0.2 + c.r * 0.3) * V(ring) + c.full(c.pal(0.9)) * 0.05


def hyperspace(c):
    dx, dy = c.x, c.y - 0.55
    lane = np.floor((np.arctan2(dy, dx) / TAU + 0.5) * 48).astype(np.int64)
    rad = np.sqrt(dx * dx + dy * dy)
    f = frac(c.t * 0.6 * (0.6 + 0.8 * h1(lane)) + h1(lane + 3))
    head = f * 1.6 - 0.1
    hw = 0.08 * c.blur
    v = (bump(rad - head, hw) + np.exp(-np.maximum(head - rad, 0) / 0.2) * smoothstep(hw, -hw, rad - head) * 0.5) * smoothstep(0, 0.15, f)
    on = (h1(lane + 5) < float(c.p("density", 0.5))).astype(float)
    return c.pal(0.2 + 0.3 * h1(lane)) * V(v * on)


def holo_shimmer(c):
    s = 2.0 / c.size
    n = fbm(c.x * s + c.t * 0.1, c.y * s, c.z * s - c.t * 0.07, 2)
    w = n * 2 + (c.x + c.z) * 0.5 + c.t * 0.05
    return (c.pal(w) * 0.7 + 0.3) * V(0.7 + 0.3 * np.sin(c.t * 0.9 + n * 6))


def synthwave(c):
    hz = float(c.p("horizon", 0.4))
    above = c.Y >= hz
    sky = c.pal(0.1 + (c.Y - hz) * 0.8) * V(0.55 + 0.45 * (1 - c.Y))
    sun = c.full(c.pal(0.55)) * V(bump(c.Y - hz, 0.08))
    g = frac((hz - c.Y) * 8 + c.t * 0.5)
    lines = bump(np.minimum(g, 1 - g), 0.08)
    ground = c.full(c.pal(0.75)) * V(lines * 0.8) + c.full(c.pal(0.0)) * 0.15
    return np.where(above[:, None], sky, ground) + sun


def energy_shield(c):
    w = float(c.p("width", 0.12))
    out = c.full(c.pal(0.3)) * V(0.07 + 0.05 * vnoise(c.x * 6, c.y * 6, c.t * 0.3))
    for age in (c.inputs.get("pulses") or [])[-5:]:
        rad = age * 0.8
        v = bump(c.r - rad, w) * math.exp(-age * 0.8) * float(smoothstep(0, 0.08, age))
        out = out + c.pal(0.6 + rad * 0.2) * V(v)
    return out


def glitch(c):
    amt = float(c.p("amount", 0.4))
    out = c.pal(c.u * 0.5 + c.t * 0.02)
    slot = math.floor(c.t * 6)
    if float(h1(slot)) < amt * 0.6:
        a0 = float(h1(slot + 1))
        inside = (c.u > a0) & (c.u < a0 + 0.2 + 0.2 * float(h1(slot + 4)))
        out = np.where(inside[:, None], c.full(c.pal(float(h1(slot + 2)))), out)
    if float(h1(slot + 3)) < amt * 0.1:
        out = c.full(np.array([1.0, 1.0, 1.0]))
    return out


# ---------------------------------------------------------------------------- Reactive
def _audio(c):
    a = c.inputs.get("audio") or {}
    bands = np.asarray(a.get("bands") if a.get("bands") is not None else np.zeros(16), float)
    hist = np.asarray(a.get("hist") if a.get("hist") is not None else np.zeros(64), float)
    return bands, float(a.get("level", 0.0)), float(a.get("bass", 0.0)), hist


def _interp(arr, idx):
    n = len(arr)
    idx = np.clip(np.asarray(idx, float), 0, n - 1)
    i0 = np.minimum(np.floor(idx).astype(int), n - 2) if n > 1 else np.zeros_like(idx, dtype=int)
    f = idx - i0
    return arr[i0] * (1 - f) + arr[np.minimum(i0 + 1, n - 1)] * f


def audio_spectrum(c):
    bands, _l, _b, _h = _audio(c)
    lvl = np.clip(_interp(bands, c.u * (len(bands) - 1)) * float(c.p("sens", 1.0)), 0, 1)
    v = 0.1 + 0.9 * smoothstep(0, 0.15, lvl - c.Y * 0.9 + 0.05)
    return c.pal(c.u * 0.8 + lvl * 0.2) * V(v * (0.3 + 0.7 * lvl))


def audio_pulse(c):
    _b, level, _bass, _h = _audio(c)
    v = 0.12 + 0.88 * min(1.0, level * float(c.p("sens", 1.0)))
    return c.pal(c.t * 0.03 + c.r * 0.3) * v


def audio_wave(c):
    _b, _l, _bass, hist = _audio(c)
    v = np.clip(_interp(hist, c.r * 40) * float(c.p("sens", 1.0)), 0, 1)
    return c.pal(c.r * 0.6 - c.t * 0.05) * V(0.08 + 0.92 * v)


def bass_glow(c):
    _b, _l, bass, _h = _audio(c)
    v = min(1.0, bass * float(c.p("sens", 1.0))) ** 1.5
    return c.full(c.colour("color", "#7a2cff")) * (0.03 + 0.97 * v)


def temperature_colour(c):
    temps = c.inputs.get("temp") or {}
    t = temps.get(c.p("source", "CPU"))
    lo, hi = float(c.p("low", 40)), float(c.p("high", 85))
    k = 0.0 if t is None else min(1.0, max(0.0, (float(t) - lo) / max(1.0, hi - lo)))
    return c.full(grad(TEMP_STOPS, np.array([k]))[0])


def load_meter(c):
    load = (c.inputs.get("load") or {}).get(c.p("source", "CPU")) or 0.0
    v = smoothstep(load + 0.04, load - 0.04, c.Y)
    return grad(LOAD_STOPS, c.Y) * V(0.06 + 0.94 * v)


def health_glow(c):
    col = np.asarray(c.inputs.get("health") or (0.1, 0.85, 0.45), float)
    return c.full(col) * (0.75 + 0.25 * math.sin(c.t * 0.6))


def screen_ambient(c):
    img = c.inputs.get("screen")
    if img is None:
        return c.full(np.array([0.25, 0.25, 0.3])) * (0.6 + 0.2 * math.sin(c.t * 0.5))
    img = np.asarray(img, float)
    rows, cols = img.shape[0], img.shape[1]
    ry = np.clip((1 - c.Y) * (rows - 1), 0, rows - 1)
    rx = np.clip(c.X * (cols - 1), 0, cols - 1)
    y0, x0 = np.floor(ry).astype(int), np.floor(rx).astype(int)
    y1, x1 = np.minimum(y0 + 1, rows - 1), np.minimum(x0 + 1, cols - 1)
    fy, fx = (ry - y0)[:, None], (rx - x0)[:, None]
    col = (img[y0, x0] * (1 - fx) + img[y0, x1] * fx) * (1 - fy) + (img[y1, x0] * (1 - fx) + img[y1, x1] * fx) * fy
    grey = col.mean(axis=1, keepdims=True)
    return np.clip(grey + (col - grey) * float(c.p("sat", 1.2)), 0, 1)


def time_of_day(c):
    return by_hour(DAY, c.hour + c.r * 0.3)


# ---------------------------------------------------------------------------- Simple
def static_colour(c):
    return c.full(c.colour("color", "#00c8ff"))


def static_gradient(c):
    return c.pal(c.u * 0.9)


def breathing(c):
    k = (0.5 - 0.5 * math.cos(c.t * 1.2)) ** 1.5
    d = float(c.p("depth", 0.85))
    return c.full(c.colour("color", "#00c8ff")) * (1 - d + d * k)


def colour_cycle(c):
    return c.full(c.pal(c.t * 0.05))


def two_tone_split(c):
    b = float(c.p("blend", 0.08))
    m = smoothstep(0.5 - b, 0.5 + b, c.u)
    return mix(c.full(c.colour("color", "#00c8ff")), c.full(c.colour("color2", "#ff00a0")), m)


def dim_night_mode(c):
    return c.full(c.colour("color", "#ff9a3c")) * float(c.p("level", 0.06))


def custom_paint(c):
    return c.full(c.colour("color", "#00c8ff"))


def off(c):
    return np.zeros((c.n, 3))


FX = {
    "Plasma": plasma, "Noise": noise, "Palette Flow": palette_flow, "Aurora": aurora, "Lava Lamp": lava_lamp,
    "Ocean Tide": ocean_tide, "Nebula": nebula, "Smoke": smoke, "Ink in Water": ink_in_water,
    "Liquid Metal": liquid_metal, "Silk": silk, "Caustics": caustics, "Mist": mist, "Colour Drift": colour_drift,
    "Twilight": twilight, "Pastel Dream": pastel_dream, "Glacier": glacier,
    "Rainbow Wave": rainbow_wave, "Gradient Sweep": gradient_sweep, "Colour Wipe": colour_wipe, "Comet": comet,
    "Scanner": scanner, "Dual Scanner": dual_scanner, "Pulse Ripple": pulse_ripple, "Ripple Rain": ripple_rain,
    "Spiral": spiral, "Vortex": vortex, "Orbit": orbit, "Pendulum Wave": pendulum_wave,
    "Bouncing Balls": bouncing_balls, "Chase": chase, "Wave Interference": wave_interference, "Heartbeat": heartbeat,
    "Fire": fire, "Candle": candle, "Embers": embers, "Starfield": starfield, "Fireflies": fireflies, "Rain": rain,
    "Snowfall": snowfall, "Lightning Storm": lightning_storm, "Forest Canopy": forest_canopy,
    "Sunrise / Sunset": sunrise_sunset, "Galaxy Spin": galaxy_spin, "Meteor Shower": meteor_shower,
    "Bioluminescence": bioluminescence,
    "Neon Pulse": neon_pulse, "Cyber Grid": cyber_grid, "Data Stream": data_stream, "Reactor Core": reactor_core,
    "Hyperspace": hyperspace, "Holo Shimmer": holo_shimmer, "Synthwave": synthwave, "Energy Shield": energy_shield,
    "Glitch": glitch,
    "Audio Spectrum": audio_spectrum, "Audio Pulse": audio_pulse, "Audio Wave": audio_wave, "Bass Glow": bass_glow,
    "Temperature Colour": temperature_colour, "Load Meter": load_meter, "Health Glow": health_glow,
    "Screen Ambient": screen_ambient, "Time of Day": time_of_day,
    "Static Colour": static_colour, "Static Gradient": static_gradient, "Breathing": breathing,
    "Colour Cycle": colour_cycle, "Two-Tone Split": two_tone_split, "Dim Night Mode": dim_night_mode,
    "Custom Paint": custom_paint, "Off": off,
}
assert set(FX) == set(fxcat.BY_NAME), set(FX) ^ set(fxcat.BY_NAME)


def render(name: str, space, t: float, settings: dict, **kw) -> np.ndarray:
    """Colours 0..1 for every LED in the space: an (n, 3) array."""
    if space.n == 0:
        return np.zeros((0, 3))
    c = Ctx(space, t, settings, **kw)
    out = np.asarray(FX[name](c), float)
    if out.ndim == 1:
        out = np.tile(out, (space.n, 1))
    return np.clip(np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)
