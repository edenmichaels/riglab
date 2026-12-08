"""One shared layout for every LED (3.19). The SAME layout is used to work out effect colours AND to draw the
Lighting diagram, so what you see on screen sits exactly where the effect thinks it is.

The picture: the PC case seen from its glass side (front on the right, back on the left, top up), with the desk
in front of it: the keyboard below the case, the mouse to its right, speakers to the left and right.

Units: the case is 1 tall and runs x -0.46 (back) .. 0.46 (front). x runs left -> right on screen, y runs up and
z runs towards you (case parts z = 0, desk parts z = 1). Fans are drawn as rings of LEDs facing you.

Every device is split into pieces: a fan ring, a strip (line), a point, a block of zones, or a key grid. Users can
drag pieces to new places (Lighting -> Layout, Advanced view); that's saved as a new centre for the piece.

Why 3.19 changed this (the "fans change in unison" fix):
  * 3.18 put an unset fan-hub channel on one line running front-to-back through the case. A left-to-right
    effect gives every LED on that line the same colour, and the old preview drew it as one diagonal line.
  * Even with fans set up, a 12 cm fan was a tiny patch of the whole desk, so every LED on it got almost the
    same colour. Effects now work out fans with a wider ring (FX_RING) so movement shows round each fan.
Mirrored in riglab/web/js/fxlib.js (pieces()) - tests check both give the same positions.
"""
from __future__ import annotations

import math
import re

import numpy as np

CPU = (-0.10, 0.70, 0.0)                      # where the CPU sits: "outward" effects start here
FAN_R = 0.115                                 # a 120 mm fan, as drawn (its frame is drawn 1.15 x wider)
FX_RING = 2.5                                 # effects see each fan this much wider, so detail moves round it
CASE = {"x0": -0.46, "x1": 0.46, "y0": 0.0, "y1": 1.0}
DESK_Z = 1.0
# where fans go, by where they're mounted (fill order inside each list)
MOUNTS = {
    "front": [(0.30, 0.80), (0.30, 0.53), (0.30, 0.26)],
    "rear": [(-0.30, 0.80), (-0.30, 0.53)],
    "top": [(0.27, 1.14), (0.0, 1.14), (-0.27, 1.14)],
    "bottom": [(0.23, -0.14), (-0.04, -0.14)],
    "extra": [(-0.66, 0.80), (-0.66, 0.53), (-0.66, 0.26), (0.66, 0.80), (0.66, 0.53), (0.66, 0.26)],
}
MOUNT_NAMES = {"auto": "Automatic", "front": "Front", "rear": "Back", "top": "Top", "bottom": "Bottom"}
# "Automatic": the usual order fans are fitted in a case
AUTO_ORDER = [("front", 0), ("front", 1), ("front", 2), ("rear", 0), ("top", 0), ("top", 1), ("top", 2),
              ("bottom", 0), ("bottom", 1), ("rear", 1)]
COOLER_SLOTS = [(CPU[0], CPU[1]), (0.02, 0.53)]
COOLER_R = 0.075
# straight strips: where they run inside the case (a = start, b = end)
LANES = {
    "top": [((-0.36, 0.955), (0.36, 0.955))],
    "bottom": [((-0.38, 0.05), (0.12, 0.05)), ((-0.38, 0.10), (0.12, 0.10)), ((-0.38, 0.15), (0.12, 0.15)),
               ((-0.38, 0.20), (0.12, 0.20))],
    "front": [((0.435, 0.10), (0.435, 0.92))],
    "rear": [((-0.435, 0.10), (-0.435, 0.92))],
}
STRIP_AUTO = ["top", "bottom", "front", "rear"]
GPU_LINE = ((-0.36, 0.37), (0.12, 0.37))
RAM_X0, RAM_DX, RAM_Y = 0.04, 0.03, (0.62, 0.84)
POINTS_ROW = [(-0.38 + 0.06 * i, 0.27) for i in range(4)] + [(-0.38 + 0.06 * i, 0.31) for i in range(4)]
KEYBOARD = {"x0": -0.62, "x1": 0.62, "y": -0.40, "grid_top": -0.30, "grid_bottom": -0.56}
MOUSE = (0.86, -0.42)
MOUSEMAT = ((0.74, -0.56), (1.04, -0.56))
HEADSET = (-0.88, -0.42)
SPEAKER_X = {"left": -1.0, "right": 1.0}
SPEAKER_Y = {"front": 0.16, "back": 0.40, "other": 0.28}
SPEAKER_Z = 0.8
OTHER_LINE = ((-0.6, 1.42), (0.6, 1.42))
# kept for the effect-list export (older name)
SPEAKER_SPOTS = {s: (x, 0.28, SPEAKER_Z) for s, x in SPEAKER_X.items()}
CASE_FAN_SLOTS = [MOUNTS[m][i] for m, i in AUTO_ORDER]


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


def _place(zone: str) -> str:
    z = zone.lower()
    return "back" if re.search(r"rear|back|secondary|ambient|top", z) else "front" if re.search(r"front|primary|main", z) else "other"


# --------------------------------------------------------------------------- what each device can do
CAP_WORDS = {
    "perled": ("Per-LED", "Every LED is set on its own."),
    "zones": ("Zones", "A few areas, each with its own colour."),
    "whole": ("Whole device", "One colour for the whole device."),
    "notsetup": ("Not set up", "RigLab doesn't know how many LEDs are here yet, so it can only show one colour."),
}


def capability(d: dict) -> tuple[str, dict]:
    """(device capability, {zone name: zone capability}) - what the device can really show.
    perled = every LED on its own, zones = a few areas, whole = one colour, notsetup = a channel nobody has set up
    yet (RigLab sends it one colour until it knows the LED count)."""
    r = role(d)
    method = ((d.get("settings") or {}).get("method")) or "stream"
    zones = [z for z in (d.get("zones") or []) if int(z.get("leds") or 0) > 0]
    zc = {}
    for z in zones:
        n = int(z["leds"])
        if method == "static":
            zc[z["name"]] = "whole"
        elif z.get("unconfirmed"):
            zc[z["name"]] = "notsetup"
        elif n == 1:
            zc[z["name"]] = "whole"
        else:
            zc[z["name"]] = "perled"
    total = sum(int(z["leds"]) for z in zones)
    if not zones:
        return "whole", zc
    if method == "static" or total == 1:
        return "whole", zc
    if all(v == "notsetup" for v in zc.values()):
        return "notsetup", zc
    ready = [z for z in zones if zc[z["name"]] != "notsetup"]       # a channel not set up is labelled on its own
    if r in ("keyboard", "speaker", "mouse", "headset", "mousemat") and total <= 24:
        for z in zones:
            if zc[z["name"]] == "perled":
                zc[z["name"]] = "zones"
        return "zones", zc
    if all(zc[z["name"]] == "whole" for z in ready):
        return ("whole" if len(ready) == 1 else "zones"), zc
    return "perled", zc


# --------------------------------------------------------------------------- the layout
def _adder(out: list, key: str, zn: str, r: str):
    def add(pid, start, count, **geo):
        out.append({"key": key, "zone": zn, "role": r, "id": f"{key}|{zn}#{pid}", "start": start, "count": count, **geo})
    return add


def pieces(devices: list[dict], moved: dict | None = None) -> list[dict]:
    """devices: [{key, name, type, settings?, zones: [{name, leds, per, mount, unconfirmed}]}] (switched-on only).
    Returns pieces: {id, key, zone, start, count, shape: ring|line|point|grid, centre / a, b, radius, ...}.
    Extra fields used by the diagram: label ("Fan 2"), fan (number on that channel), mount, single (one colour)."""
    moved = moved or {}
    out: list[dict] = []
    used: set = set()
    lanes_used = {k: 0 for k in LANES}
    points = [0]
    seen: dict[str, int] = {}
    speakers = {"left": [], "right": []}

    def take_fan(mount: str):
        order = [(mount, i) for i in range(len(MOUNTS.get(mount, [])))] if mount in MOUNTS else []
        for slot in order + AUTO_ORDER + [("extra", i) for i in range(len(MOUNTS["extra"]))]:
            if slot not in used:
                used.add(slot)
                return MOUNTS[slot[0]][slot[1]], slot[0]
        return MOUNTS["extra"][-1], "extra"

    def take_lane(pref: str):
        for m in [pref] + STRIP_AUTO:
            if m in LANES and lanes_used[m] < len(LANES[m]):
                a, b = LANES[m][lanes_used[m]]
                lanes_used[m] += 1
                return a, b, m
        k = lanes_used["bottom"]
        lanes_used["bottom"] += 1
        y = 0.05 * (k + 1)
        return (-0.38, y), (0.12, y), "bottom"

    def take_point():
        i = points[0]
        points[0] += 1
        return POINTS_ROW[i] if i < len(POINTS_ROW) else (-0.38 + 0.06 * (i % 4), 0.31 + 0.04 * (i // 4 - 1))

    # fans with a chosen mount get their places first, then the automatic ones, so a choice is never pushed out
    fan_plan: dict = {}
    for pass_auto in (False, True):
        for d in devices:
            if role(d) != "hub":
                continue
            for z in d.get("zones") or []:
                n, per = int(z.get("leds") or 0), int(z.get("per") or 0)
                mount = z.get("mount") or "auto"
                if n <= 0 or not per or n < per or z.get("unconfirmed") or (mount == "auto") != pass_auto:
                    continue
                fan_plan[(d["key"], z["name"])] = [take_fan(mount) for _ in range(n // per)]

    for d in devices:
        r = role(d)
        k = seen.get(r, 0)
        seen[r] = k + 1
        zones = [z for z in (d.get("zones") or []) if int(z.get("leds") or 0) > 0]
        total = sum(int(z["leds"]) for z in zones)
        kb_i = 0
        for zi, z in enumerate(zones):
            n, per, zn = int(z["leds"]), int(z.get("per") or 0), z["name"]
            add = _adder(out, d["key"], zn, r)

            if r == "hub" and (d["key"], zn) in fan_plan:
                for i, (c, mount) in enumerate(fan_plan[(d["key"], zn)]):
                    add(i, i * per, per, shape="ring", centre=(c[0], c[1], 0.0), plane="xy", radius=FAN_R,
                        label=f"Fan {i + 1}", fan=i + 1, mount=mount)
                rest = n % per
                if rest:
                    a, b, m = take_lane("bottom")
                    add("rest", n - rest, rest, shape="line", a=(*a, 0.0), b=(*b, 0.0), label="Extra LEDs", mount=m)
            elif r == "hub":
                a, b, m = take_lane("bottom" if z.get("unconfirmed") else (z.get("mount") if z.get("mount") in LANES else "top"))
                add(0, 0, n, shape="line", a=(*a, 0.0), b=(*b, 0.0), mount=m, single=bool(z.get("unconfirmed")),
                    label="Not set up" if z.get("unconfirmed") else "Strip")
            elif r == "cooler":
                if per and n >= per:
                    for i in range(n // per):
                        cx, cy = COOLER_SLOTS[i] if i < len(COOLER_SLOTS) else COOLER_SLOTS[-1]
                        add(i, i * per, per, shape="ring", centre=(cx, cy, 0.0), plane="xy", radius=COOLER_R,
                            label=f"Fan {i + 1}", fan=i + 1)
                else:
                    cx, cy = COOLER_SLOTS[0]
                    add(0, 0, n, shape="ring" if n >= 4 else "point", centre=(cx, cy, 0.0), plane="xy",
                        radius=COOLER_R, label="Cooler")
            elif r == "gpu":
                (ax, ay), (bx, by) = GPU_LINE
                dy = -0.04 * zi
                if n > 1:
                    add(0, 0, n, shape="line", a=(ax, ay + dy, 0.0), b=(bx, by + dy, 0.0), label="Graphics card")
                else:
                    add(0, 0, n, shape="point", centre=(ax + (bx - ax) * (zi + 0.5) / len(zones), ay, 0.0), label="Graphics card")
            elif r == "ram":
                x = RAM_X0 + RAM_DX * (k * len(zones) + zi)
                if n > 1:
                    add(0, 0, n, shape="line", a=(x, RAM_Y[0], 0.0), b=(x, RAM_Y[1], 0.0), label="RAM")
                else:
                    add(0, 0, n, shape="point", centre=(x, sum(RAM_Y) / 2, 0.0), label="RAM")
            elif r in ("board", "strip"):
                if n > 2:
                    pref = (z.get("mount") if z.get("mount") in LANES else None) or ("bottom" if r == "board" else "top")
                    a, b, m = take_lane(pref)
                    add(0, 0, n, shape="line", a=(*a, 0.0), b=(*b, 0.0), mount=m, single=bool(z.get("unconfirmed")),
                        label="Not set up" if z.get("unconfirmed") else "Strip")
                else:
                    px, py = take_point()
                    add(0, 0, n, shape="point", centre=(px, py, 0.0), label=zn)
            elif r == "keyboard":
                if total > 24:
                    dy = -0.30 * k
                    add(0, 0, n, shape="grid", rows=6, a=(KEYBOARD["x0"], KEYBOARD["grid_top"] + dy, DESK_Z),
                        b=(KEYBOARD["x1"], KEYBOARD["grid_bottom"] + dy, DESK_Z), label="Keys")
                else:
                    # every LED/zone of the keyboard gets its own block, left -> right across the keyboard
                    w = (KEYBOARD["x1"] - KEYBOARD["x0"]) / total
                    y = KEYBOARD["y"] - 0.16 * k
                    a = (KEYBOARD["x0"] + w * (kb_i + 0.5), y, DESK_Z)
                    b = (KEYBOARD["x0"] + w * (kb_i + n - 0.5), y, DESK_Z)
                    if n > 1:
                        add(0, 0, n, shape="line", a=a, b=b, block=w, label=zn, zone_index0=kb_i, zones_total=total)
                    else:
                        add(0, 0, n, shape="point", centre=a, block=w, label=zn, zone_index0=kb_i, zones_total=total)
                    kb_i += n
            elif r == "mouse":
                add(0, 0, n, shape="point", centre=(MOUSE[0] + 0.07 * zi + 0.1 * k, MOUSE[1], DESK_Z), label=zn)
            elif r == "mousemat":
                (ax, ay), (bx, by) = MOUSEMAT
                add(0, 0, n, shape="line" if n > 1 else "point", a=(ax, ay, DESK_Z), b=(bx, by, DESK_Z),
                    centre=((ax + bx) / 2, ay, DESK_Z), label=zn)
            elif r == "speaker":
                s = _side(zn, zi) if len(zones) > 1 else ("left" if k % 2 == 0 else "right")
                speakers[s].append((d, z, add, n))
            elif r == "headset":
                add(0, 0, n, shape="point", centre=(HEADSET[0] + 0.07 * zi, HEADSET[1], DESK_Z), label=zn)
            else:                                   # anything else (a light bar, a monitor light): up above
                (ax, ay), (bx, by) = OTHER_LINE
                dy = 0.06 * (k + zi)
                add(0, 0, n, shape="line" if n > 1 else "point", a=(ax, ay + dy, -0.3), b=(bx, by + dy, -0.3),
                    centre=((ax + bx) / 2, ay + dy, -0.3), label=zn)
    # speakers: each side's zones as separate blocks - the back (rear-facing) light above the front one
    for s, items in speakers.items():
        taken: dict = {}
        for d, z, add, n in items:
            where = _place(z["name"])
            if where in taken:
                where = next((w for w in ("front", "back", "other") if w not in taken), "other")
            taken[where] = taken.get(where, 0) + 1
            y = SPEAKER_Y[where] + 0.07 * (taken[where] - 1) * (1 if where != "front" else -1)
            x = SPEAKER_X[s]
            if n > 1:
                add(0, 0, n, shape="line", a=(x - 0.07, y, SPEAKER_Z), b=(x + 0.07, y, SPEAKER_Z), side=s, place=where,
                    label=where.title())
            else:
                add(0, 0, n, shape="point", centre=(x, y, SPEAKER_Z), side=s, place=where, label=where.title())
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


def led_xyz(p: dict, ring_scale: float = 1.0) -> list[tuple[float, float, float, float]]:
    """(x, y, z, a) for every LED of a piece. a = 0..1 round a fan (clockwise from the top) or along a strip.
    ring_scale > 1 widens rings (what the effects use); the diagram draws them at 1."""
    n = max(1, p["count"])
    out = []
    if p["shape"] == "ring":
        cx, cy, cz = p["centre"]
        r = p.get("radius", FAN_R) * ring_scale
        for k in range(n):
            a = k / n
            s, c = math.sin(2 * math.pi * a), math.cos(2 * math.pi * a)
            out.append((cx + r * s, cy + r * c, cz, a))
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
            fy = r / (rows - 1) if rows > 1 else 0.5
            out.append((a[0] + (b[0] - a[0]) * fx, a[1] + (b[1] - a[1]) * fy, a[2], fx))
    else:
        cx, cy, cz = p["centre"]
        out = [(cx, cy, cz, k / n) for k in range(n)]
    return out


class Space:
    """Every LED's place, as arrays the effects can use all at once (fans widened by FX_RING)."""

    def __init__(self, ps: list[dict]):
        self.pieces = ps
        rows, self.where = [], []
        fi, ring, cx, cy, cz, few, single = [], [], [], [], [], [], []
        per_key: dict[str, int] = {}
        for p in ps:
            per_key[p["key"]] = per_key.get(p["key"], 0) + p["count"]
        for i, p in enumerate(ps):
            c = centre(p)
            for k, (x, y, z, a) in enumerate(led_xyz(p, FX_RING)):
                rows.append((x, y, z, a))
                self.where.append((p["key"], p["zone"], p["start"] + k))
                fi.append(i)
                ring.append(p["shape"] == "ring")
                cx.append(c[0]), cy.append(c[1]), cz.append(c[2])
                few.append(per_key[p["key"]] <= 4)       # a device with 4 or fewer LEDs gets extra smoothing
                single.append(bool(p.get("single")))
        arr = np.array(rows, dtype=float).reshape(-1, 4)
        self.n = len(rows)
        self.x, self.y, self.z, self.a = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 3]
        self.fi = np.array(fi, dtype=int)
        self.nf = max(1, len(ps))
        self.ring = np.array(ring, dtype=bool)
        self.cx, self.cy, self.cz = np.array(cx), np.array(cy), np.array(cz)
        self.few = np.array(few, dtype=bool)
        self.single = np.array(single, dtype=bool)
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
