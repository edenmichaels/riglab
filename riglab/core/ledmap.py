"""LED map: every fan / strip as a "fixture" with a position, so effects can address each LED individually.

A fixture is one physical fan (a ring of LEDs) or strip (a line). Fixtures are cut out of device zones using
the fan type chosen for that channel (e.g. LL120 = 16 LEDs per fan), and laid out on a simple grid for the
LED map & paint screen. Effects themselves are drawn in the shared space (fxspace.py / fxengine.py, 3.18).
"""
from __future__ import annotations

import math

WRAP = 5






# ---------------------------------------------------------------- building the map
def auto_map(devices: list[dict], meta: dict, saved: list[dict] | None = None) -> list[dict]:
    """devices: rgb_state()['devices']. meta: {"Device|Zone": {"per": leds_per_fan}}.
    Saved fixtures keep their position/kind/label if the same fixture still exists."""
    fixtures: list[dict] = []
    for row, d in enumerate(devices):
        x = 0
        for z in d.get("zones") or [{"name": "All", "leds": d.get("leds", 0)}]:
            n = int(z.get("leds") or 0)
            if n <= 0:
                continue
            key = f"{d['name']}|{z['name']}"
            per = int((meta.get(key) or {}).get("per") or 0)
            if per and n >= per:
                for i in range(n // per):
                    fixtures.append({"id": f"{key}#{i}", "device": d["name"], "zone": z["name"], "start": i * per,
                                     "count": per, "kind": "fan", "label": f"{z['name']} · fan {i + 1}", "x": x, "y": row})
                    x += 1
                rest = n % per
                if rest:
                    fixtures.append({"id": f"{key}#rest", "device": d["name"], "zone": z["name"], "start": n - rest,
                                     "count": rest, "kind": "strip", "label": f"{z['name']} · extra", "x": x, "y": row})
                    x += 1
            else:
                fan_like = d.get("type") in ("Cooler",) and n in (4, 8, 12, 16, 18, 34)
                fixtures.append({"id": f"{key}#0", "device": d["name"], "zone": z["name"], "start": 0, "count": n,
                                 "kind": "fan" if fan_like else "strip", "label": z["name"] if z["name"] != "All" else d["name"],
                                 "x": x, "y": row})
                x += 1
    for i, f in enumerate(fixtures):          # compact default layout: wrap after WRAP lights
        f["x"], f["y"] = i % WRAP, i // WRAP
    by_id = {f["id"]: f for f in (saved or [])}
    for f in fixtures:
        s = by_id.get(f["id"])
        if s and s.get("count") == f["count"]:
            for k in ("x", "y", "kind", "label"):
                if k in s:
                    f[k] = s[k]
    return fixtures


def led_positions(f: dict) -> list[tuple[float, float, float]]:
    """(x, y, angle 0..1) for every LED of a fixture."""
    n = max(1, f["count"])
    out = []
    for k in range(n):
        a = k / n
        if f["kind"] == "fan":
            out.append((f["x"] + 0.42 * math.cos(2 * math.pi * a), f["y"] + 0.42 * math.sin(2 * math.pi * a), a))
        else:
            out.append((f["x"] - 0.45 + 0.9 * (k / max(1, n - 1)), f["y"], a))
    return out
