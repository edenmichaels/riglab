"""One shared space for every LED (3.18), so effects are drawn across the whole setup: a wave really travels from
the case fans to the speakers and the keyboard instead of each device doing its own thing.

Units: the PC case is 1 tall. x runs left -> right as you look at the desk, y runs up, z runs towards you.
The case sits at x -0.23..0.23, y 0..1, z -0.5..0.5 (front panel at z = 0.5, facing you). The desk is in front
of it: keyboard, mouse and speakers. This matches the 3D PC on Home: front fans on the front panel, the rear
fan at the back, top fans on top, the cooler near the CPU, the graphics card in the middle, RAM beside the CPU.

Every device is split into pieces: a fan ring, a strip (line), a point, or a key grid. Users can drag pieces
to new places (Lighting -> Layout, Advanced view); that's saved as a new centre for the piece.
Mirrored in riglab/web/js/fxlib.js (layout()) for the previews - tests check both give the same positions.
"""
from __future__ import annotations

import math
import re

import numpy as np

CPU = (0.0, 0.66, -0.05)                      # where the CPU sits: "outward" effects start here
FAN_R = 0.11                                  # a 120 mm fan in a case this size
CASE_FAN_SLOTS = [  # (centre, plane) in fill order: front, rear, top, then a second column at the front
    ((0.0, 0.78, 0.5), "xy"), ((0.0, 0.52, 0.5), "xy"), ((0.0, 0.26, 0.5), "xy"),
    ((0.0, 0.78, -0.5), "xy"),
    ((0.0, 1.0, -0.22), "xz"), ((0.0, 1.0, 0.04), "xz"), ((0.0, 1.0, 0.3), "xz"),
    ((0.0, 0.0, 0.2), "xz"), ((0.0, 0.0, -0.1), "xz"),
]
SPEAKER_SPOTS = {"left": (-0.95, 0.15, 0.95), "right": (0.95, 0.15, 0.95)}


def role(d: dict) -> str:
    """What kind of thing a device is, from its type and name (same rules as fxlib.js role())."""
    t, n = str(d.get("type") or "").lower(), str(d.get("name") or "").lower()
    if re.search(r"lighting node|commander|fan hub|fan controller|ihub|controller hub", n):
        return "hub"
    if t == "cooler" or re.search(r"\baio\b|pump|kraken|cooler", n):
        return "cooler"
    if t in ("gpu",):
        return "gpu"
    if t in ("dram", "ram"):
        return "ram"
    if t == "motherboard":
        return "board"
    if t in ("keyboard", "keypad"):
        return "keyboard"
    if t == "mouse":
        return "mouse"
    if t == "mousemat":
        return "mousemat"
    if t in ("speaker",):
        return "speaker"
    if t in ("headset", "headsetstand", "microphone"):
        return "headset"
    if t == "ledstrip":
        return "strip"
    return "other"


def _side(zone: str, i: int) -> str:
    z = zone.lower()
    return "left" if "left" in z else "right" if "right" in z else ("left" if i % 2 == 0 else "right")


def pieces(devices: list[dict], moved: dict | None = None) -> list[dict]:
    """devices: [{key, name, type, zones: [{name, leds, per, resizable}]}] (only switched-on devices).
    Returns pieces: {id, key, zone, start, count, shape: ring|line|point|grid, centre, plane, a, b, ...}."""
    moved = moved or {}
    out: list[dict] = []
    slot = 0
    seen: dict[str, int] = {}
    for d in devices:
        r = role(d)
        k = seen.get(r, 0)
        seen[r] = k + 1
        zones = [z for z in (d.get("zones") or []) if int(z.get("leds") or 0) > 0]
        for zi, z in enumerate(zones):
            n, per, zn = int(z["leds"]), int(z.get("per") or 0), z["name"]
            base = {"key": d["key"], "zone": zn, "role": r}

            def add(pid, start, count, **geo):
                out.append({**base, "id": f"{d['key']}|{zn}#{pid}", "start": start, "count": count, **geo})

            if r in ("hub", "cooler") and per and n >= per:
                for i in range(n // per):
                    if r == "cooler":
                        add(i, i * per, per, shape="ring", centre=(0.0, 0.7 - 0.05 * i, -0.12), plane="yz", radius=0.08)
                    else:
                        c, pl = CASE_FAN_SLOTS[slot % len(CASE_FAN_SLOTS)]
                        if slot >= len(CASE_FAN_SLOTS):
                            c = (c[0] + 0.05 * (slot // len(CASE_FAN_SLOTS)), c[1], c[2])
                        slot += 1
                        add(i, i * per, per, shape="ring", centre=c, plane=pl, radius=FAN_R)
                rest = n % per
                if rest:
                    add("rest", n - rest, rest, shape="line", a=(-0.2, 0.06, 0.45), b=(-0.2, 0.06, -0.45))
            elif r == "cooler":
                add(0, 0, n, shape="ring" if n >= 4 else "point", centre=(0.0, 0.7, -0.12), plane="yz", radius=0.08)
            elif r == "hub":                         # a hub channel with no fans set up yet: a strip inside the case
                y = 0.08 + 0.06 * zi
                add(0, 0, n, shape="line", a=(-0.2, y, 0.45), b=(-0.2, y, -0.45))
            elif r == "gpu":
                add(0, 0, n, shape="line" if n > 1 else "point", a=(0.05, 0.36, 0.3), b=(0.05, 0.36, -0.3),
                    centre=(0.05, 0.36, 0.0))
            elif r == "ram":
                zz = 0.06 + 0.035 * (k * len(zones) + zi)
                add(0, 0, n, shape="line" if n > 1 else "point", a=(0.0, 0.62, zz), b=(0.0, 0.86, zz), centre=(0.0, 0.74, zz))
            elif r == "board":
                if n > 2:                            # an addressable header: a strip round the bottom of the case
                    y = 0.04 + 0.05 * zi
                    add(0, 0, n, shape="line", a=(-0.2, y, 0.45), b=(-0.2, y, -0.45))
                else:
                    add(0, 0, n, shape="point", centre=(-0.05, 0.5 - 0.08 * zi, -0.05))
            elif r == "strip":
                y = 0.96 - 0.05 * k
                add(0, 0, n, shape="line", a=(-0.2, y, 0.45), b=(-0.2, y, -0.45))
            elif r == "keyboard":
                if n > 24:
                    add(0, 0, n, shape="grid", rows=6, a=(-0.55, 0.0, 1.18), b=(0.55, 0.0, 1.46))
                else:
                    # one zone per section, sections left -> right across the keyboard
                    w = 1.1 / len(zones)
                    x0 = -0.55 + w * zi
                    add(0, 0, n, shape="line" if n > 1 else "point", a=(x0, 0.0, 1.32), b=(x0 + w, 0.0, 1.32),
                        centre=(x0 + w / 2, 0.0, 1.32))
            elif r == "mouse":
                add(0, 0, n, shape="point", centre=(0.8 + 0.06 * zi, 0.0, 1.36))
            elif r == "mousemat":
                add(0, 0, n, shape="line", a=(0.62, -0.01, 1.2), b=(1.0, -0.01, 1.52))
            elif r == "speaker":
                s = _side(zn, zi)
                cx, cy, cz = SPEAKER_SPOTS[s]
                cz += -0.06 if "rear" in zn.lower() else 0.06
                add(0, 0, n, shape="point", centre=(cx, cy, cz))
            elif r == "headset":
                add(0, 0, n, shape="point", centre=(-0.75, 0.3, 1.0))
            else:                                   # anything else (a light bar, a monitor light): behind, up high
                add(0, 0, n, shape="line", a=(-0.6, 1.15, -0.65), b=(0.6, 1.15, -0.65))
    for p in out:                                     # where a user dragged a piece to
        m = moved.get(p["id"])
        if isinstance(m, dict) and all(isinstance(m.get(c), (int, float)) for c in "xyz"):
            move_to(p, (float(m["x"]), float(m["y"]), float(m["z"])))
    return out


def centre(p: dict) -> tuple[float, float, float]:
    if p["shape"] in ("ring", "point"):
        return tuple(p["centre"])
    a, b = p["a"], p["b"]
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)


def move_to(p: dict, c) -> None:
    old = centre(p)
    d = (c[0] - old[0], c[1] - old[1], c[2] - old[2])
    for k in ("centre", "a", "b"):
        if k in p:
            p[k] = tuple(p[k][i] + d[i] for i in range(3))
    p["moved"] = True


def led_xyz(p: dict) -> list[tuple[float, float, float, float]]:
    """(x, y, z, a) for every LED of a piece. a = 0..1 around a fan or along a strip."""
    n = max(1, p["count"])
    out = []
    if p["shape"] == "ring":
        cx, cy, cz = p["centre"]
        r = p.get("radius", FAN_R)
        for k in range(n):
            a = k / n
            s, c = math.sin(2 * math.pi * a), math.cos(2 * math.pi * a)
            if p["plane"] == "xy":
                out.append((cx + r * s, cy + r * c, cz, a))
            elif p["plane"] == "xz":
                out.append((cx + r * s, cy, cz + r * c, a))
            else:
                out.append((cx, cy + r * c, cz + r * s, a))
    elif p["shape"] == "line":
        a, b = p["a"], p["b"]
        for k in range(n):
            f = k / (n - 1) if n > 1 else 0.5
            out.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f, f))
    elif p["shape"] == "grid":
        a, b, rows = p["a"], p["b"], p.get("rows", 6)
        cols = max(1, math.ceil(n / rows))
        for k in range(n):
            r, c = divmod(k, cols)
            fx = c / (cols - 1) if cols > 1 else 0.5
            fz = r / (rows - 1) if rows > 1 else 0.5
            out.append((a[0] + (b[0] - a[0]) * fx, a[1], a[2] + (b[2] - a[2]) * fz, fx))
    else:
        cx, cy, cz = p["centre"]
        out = [(cx, cy, cz, k / n) for k in range(n)]
    return out


class Space:
    """Every LED's place, as arrays the effects can use all at once."""

    def __init__(self, ps: list[dict]):
        self.pieces = ps
        rows, self.where = [], []
        fi, ring, cx, cy, cz, few = [], [], [], [], [], []
        per_key: dict[str, int] = {}
        for p in ps:
            per_key[p["key"]] = per_key.get(p["key"], 0) + p["count"]
        for i, p in enumerate(ps):
            c = centre(p)
            for k, (x, y, z, a) in enumerate(led_xyz(p)):
                rows.append((x, y, z, a))
                self.where.append((p["key"], p["zone"], p["start"] + k))
                fi.append(i)
                ring.append(p["shape"] == "ring")
                cx.append(c[0]), cy.append(c[1]), cz.append(c[2])
                few.append(per_key[p["key"]] <= 4)       # a device with 4 or fewer LEDs gets extra smoothing
        arr = np.array(rows, dtype=float).reshape(-1, 4)
        self.n = len(rows)
        self.x, self.y, self.z, self.a = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3]
        self.fi = np.array(fi, dtype=int)
        self.nf = max(1, len(ps))
        self.ring = np.array(ring, dtype=bool)
        self.cx, self.cy, self.cz = np.array(cx), np.array(cy), np.array(cz)
        self.few = np.array(few, dtype=bool)
        if self.n:
            self.lo = np.array([self.x.min(), self.y.min(), self.z.min()])
            self.hi = np.array([self.x.max(), self.y.max(), self.z.max()])
        else:
            self.lo, self.hi = np.zeros(3), np.ones(3)
        d = np.sqrt((self.x - CPU[0]) ** 2 + (self.y - CPU[1]) ** 2 + (self.z - CPU[2]) ** 2)
        self.r = d / max(1e-6, float(d.max()) if self.n else 1.0)

    def norm(self, axis: str) -> np.ndarray:
        i = "xyz".index(axis)
        v = (self.x, self.y, self.z)[i]
        span = self.hi[i] - self.lo[i]
        return (v - self.lo[i]) / span if span > 1e-6 else np.full(self.n, 0.5)

    def along(self, direction: str | None) -> np.ndarray:
        """0..1 along a direction across the whole setup (where a wave starts and ends)."""
        d = direction or "Left to right"
        if d == "Outward":
            return self.r
        if d == "Inward":
            return 1 - self.r
        axis, flip = {"Left to right": ("x", False), "Right to left": ("x", True), "Bottom to top": ("y", False),
                      "Top to bottom": ("y", True), "Towards you": ("z", False), "Away from you": ("z", True)}.get(d, ("x", False))
        u = self.norm(axis)
        return 1 - u if flip else u
