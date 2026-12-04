"""RigLab's own colour palettes (3.18). Every colour here was picked for RigLab.
No palette table was copied from WLED, FastLED or any other project.

A palette is a loop of colours. sample(v) blends smoothly between neighbours, and v wraps round (1.0 = 0.0),
so a palette can scroll forever without a seam. Two special palettes are built from the user's own choices:
"Your colours" (colour 1 and colour 2) and "Custom" (2-5 colours from the palette builder).
The same table is written into riglab/web/js/fx_meta.js by tools/export_fx.py for the live previews.
"""
from __future__ import annotations

import numpy as np

PALETTES: dict[str, list[str]] = {
    "Sunset": ["#2b0f3a", "#7a1f5c", "#d9415a", "#ff8a3d", "#ffc65c", "#ff6f61"],
    "Ocean": ["#021a3a", "#0a4d8c", "#1b8fd1", "#42d3e8", "#a8f0f0", "#0d6aa8"],
    "Forest": ["#0b2a12", "#1f5e2a", "#3f8f3a", "#8cc152", "#2e7d4f", "#164a2b"],
    "Lava": ["#1a0200", "#5c0a00", "#b3200a", "#ff5a1f", "#ffb347", "#8a1300"],
    "Ice": ["#e8f7ff", "#9ad9ff", "#3fa7f0", "#1b5fb8", "#bfe9ff", "#ffffff"],
    "Aurora": ["#052b2a", "#19c48b", "#3ee6c4", "#2a7de1", "#7b4be0", "#0f8f6f"],
    "Neon": ["#ff2bd6", "#7a2cff", "#00e5ff", "#39ff88", "#fff23a", "#ff5b2b"],
    "Synthwave": ["#1a0b3d", "#6b2fd6", "#ff3ea5", "#ff9e4f", "#2de2e6", "#3b1a8f"],
    "Pastel": ["#ffb5c8", "#ffd8a8", "#fff3a8", "#bff2c4", "#b8e1ff", "#d9c2ff"],
    "Mono White": ["#ffffff", "#c8ccd4", "#ffffff", "#8a909c"],
    "Warm White": ["#ffd9a0", "#ffe8c4", "#ffc27a", "#fff1dc"],
    "Galaxy": ["#0a0820", "#2b1661", "#6a2bb8", "#d65cff", "#ffd1f5", "#3a1f8f", "#1b2b80"],
    "Candy": ["#ff5fa2", "#ffd166", "#5ee6c4", "#7c8cff", "#ff8fd8", "#b5ff6b"],
    "Fire": ["#120000", "#6e0b00", "#d1300a", "#ff7b00", "#ffd04d", "#fff4c2"],
    "Toxic": ["#0a1f00", "#3aff00", "#b6ff3b", "#00ffa2", "#1c6b00", "#e6ff00"],
    "Royal": ["#1a0f4d", "#3d2ab8", "#7d5cff", "#d4af37", "#f7e7a1", "#5a1a8f"],
    "Rose Gold": ["#b76e79", "#e8b4a0", "#f7d6c9", "#c9897a", "#ffe3d8"],
    "Cyberpunk": ["#fdf500", "#ff2a6d", "#05d9e8", "#d1f7ff", "#b026ff", "#01012b"],
    "Earth": ["#3b2a1a", "#7a5230", "#b08d57", "#6b8e23", "#2f4f2f", "#c2a878"],
    "Rainbow": ["#ff2a2a", "#ffa31a", "#fff23a", "#3dff5a", "#22d3ff", "#3b5bff", "#b03bff"],
}
SPECIAL = ("Your colours", "Custom")
NAMES = [*SPECIAL, *PALETTES]
# palettes from 3.17 and earlier -> the closest new one
OLD_PALETTES = {"Party": "Candy", "Heat": "Fire"}


def hex_rgb(h: str) -> tuple[float, float, float]:
    h = str(h or "").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255)
    except ValueError:
        return (1.0, 1.0, 1.0)


def valid_hex(h) -> bool:
    import re
    return isinstance(h, str) and bool(re.fullmatch(r"#[0-9a-fA-F]{6}", h))


def clean_custom(cols) -> list[str] | None:
    """The palette builder: 2-5 colours like #ff8800, or None if that isn't what was given."""
    if not isinstance(cols, (list, tuple)) or not 2 <= len(cols) <= 5 or not all(valid_hex(c) for c in cols):
        return None
    return [c.lower() for c in cols]


def resolve(name: str | None) -> str:
    name = OLD_PALETTES.get(name or "", name or "")
    return name if name in NAMES else "Rainbow"


def colours(name: str, c1: str = "#00c8ff", c2: str = "#ff00a0", custom=None) -> np.ndarray:
    """The palette's colours as an (n, 3) array of 0..1 values."""
    name = resolve(name)
    if name == "Your colours":
        cols = [c1, c2]
    elif name == "Custom":
        cols = clean_custom(custom) or [c1, c2]
    else:
        cols = PALETTES[name]
    return np.array([hex_rgb(c) for c in cols], dtype=float)


def sample(cols: np.ndarray, v, wrap: bool = True) -> np.ndarray:
    """Colours at positions v (any shape). wrap: v loops round the palette; else 0..1 runs first -> last colour."""
    v = np.asarray(v, dtype=float)
    n = len(cols)
    if wrap:
        x = (v - np.floor(v)) * n
        i0 = np.floor(x).astype(int) % n
        i1 = (i0 + 1) % n
    else:
        x = np.clip(v, 0.0, 1.0) * (n - 1)
        i0 = np.minimum(np.floor(x).astype(int), n - 2) if n > 1 else np.zeros_like(x, dtype=int)
        i1 = np.minimum(i0 + 1, n - 1)
    f = (x - np.floor(x)) if wrap else (x - i0)
    f = f * f * (3 - 2 * f)                                     # ease between colours: no hard joins
    return cols[i0] * (1 - f)[..., None] + cols[i1] * f[..., None]
