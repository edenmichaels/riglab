"""The list of RigLab's lighting effects (3.18): names, categories, plain descriptions, search words, badges and
the controls each one has. The drawing code is in fxlib.py (and its mirror riglab/web/js/fxlib.js).

Every effect is RigLab's own, written from the general idea only (see docs/LIGHTING-EFFECTS.md). The names come
from Eden's list. Effects are saved by name, so profiles, presets, the assistant and "reapply the last effect"
keep working. Older effect names are upgraded with MIGRATION.
"""
from __future__ import annotations

CATEGORIES = ["Smooth & Ambient", "Motion & Flow", "Nature & Elements", "Energy & Sci-Fi", "Reactive", "Simple"]
DIRECTIONS = ["Left to right", "Right to left", "Bottom to top", "Top to bottom", "Towards you", "Away from you",
              "Outward", "Inward"]
SOURCES = ["CPU", "GPU"]


def R(id_, label, lo, hi, default, step=None, *, simple=False, unit=""):
    """A slider control. Advanced view shows every control; Simple view only the ones marked simple."""
    return {"id": id_, "label": label, "kind": "range", "min": lo, "max": hi, "default": default,
            "step": step if step is not None else (1 if isinstance(default, int) and not isinstance(default, bool) and hi > 4 else 0.01),
            "simple": simple, "unit": unit}


def C(id_, label, choices, default, *, simple=True):
    return {"id": id_, "label": label, "kind": "choice", "choices": list(choices), "default": default, "simple": simple}


def COL(id_, label, default):
    return {"id": id_, "label": label, "kind": "colour", "default": default, "simple": True}


SIZE = R("size", "Pattern size", 0.3, 3.0, 1.0)


def E(name, cat, desc, moods, *, palette="Rainbow", direction=None, params=(), music=False, screen=False,
      flashing=False, animated=True, colours=0):
    """palette: default palette, or None if the effect has its own colours. direction: default, or None if it
    doesn't travel in one direction. colours: how many colour pickers it uses (1 or 2)."""
    return {"name": name, "category": cat, "desc": desc, "moods": moods, "palette": palette, "direction": direction,
            "params": list(params), "music": music, "screen": screen, "flashing": flashing, "animated": animated,
            "colours": colours}


SA, MF, NE, ES, RE, SI = CATEGORIES
EFFECTS: list[dict] = [
    # ---------------------------------------------------------------- Smooth & Ambient
    E("Plasma", SA, "Soft blobs of colour flowing into each other", "calm smooth psychedelic flowing trippy", palette="Neon", params=[SIZE]),
    E("Noise", SA, "Gentle cloudy patches of colour drifting about", "calm organic cloudy smooth", palette="Aurora",
      params=[SIZE, R("detail", "Detail", 1, 4, 2, 1)]),
    E("Palette Flow", SA, "Your palette flowing slowly across everything", "calm smooth flowing", palette="Ocean",
      direction="Left to right", params=[SIZE, R("swirl", "Swirl", 0.0, 1.0, 0.4)]),
    E("Aurora", SA, "Northern-lights ribbons drifting slowly", "calm night sky green relaxing", palette="Aurora",
      params=[R("ribbons", "Ribbons", 1, 4, 2, 1), R("height", "Ribbon height", 0.2, 1.0, 0.6)]),
    E("Lava Lamp", SA, "Soft blobs rising, merging and splitting", "calm retro warm blobs", palette="Lava",
      params=[R("blobs", "Blobs", 2, 8, 5, 1), SIZE]),
    E("Ocean Tide", SA, "Rolling waves with gentle foam highlights", "calm water sea blue relaxing", palette="Ocean",
      direction="Towards you", params=[SIZE, R("foam", "Foam", 0.0, 1.0, 0.5)]),
    E("Nebula", SA, "Slow cosmic clouds in two or three colours", "calm space cosmic purple", palette="Galaxy",
      params=[SIZE, R("contrast", "Contrast", 0.2, 1.0, 0.6)]),
    E("Smoke", SA, "Wispy, curling colour", "calm moody soft", palette="Mono White",
      params=[SIZE, R("rise", "Rise", 0.0, 1.0, 0.5)]),
    E("Ink in Water", SA, "Colours bleeding and swirling into each other", "calm artistic swirl", palette="Royal",
      params=[SIZE, R("swirl", "Swirl", 0.0, 1.0, 0.6)]),
    E("Liquid Metal", SA, "Shiny highlights sliding over a dark base", "sleek chrome metal premium", palette="Mono White",
      params=[SIZE, R("shine", "Shine", 0.0, 1.0, 0.6)]),
    E("Silk", SA, "Slow folding gradients", "calm elegant soft smooth", palette="Rose Gold",
      params=[R("folds", "Folds", 1, 5, 2, 1)]),
    E("Caustics", SA, "Underwater light rippling", "calm water pool blue", palette="Ocean",
      params=[SIZE, R("sharp", "Sharpness", 0.0, 1.0, 0.5)]),
    E("Mist", SA, "Very soft, low-contrast drifting fog", "calm subtle quiet minimal", palette="Ice",
      params=[SIZE, R("density", "Density", 0.0, 1.0, 0.4)]),
    E("Colour Drift", SA, "The whole palette slowly turning", "calm simple slow", palette="Rainbow",
      params=[R("spread", "Spread", 0.0, 1.0, 0.3)]),
    E("Twilight", SA, "A sunset gradient that slowly shifts", "calm warm evening sunset", palette="Sunset",
      direction="Bottom to top"),
    E("Pastel Dream", SA, "Soft pastel colours gently blending", "calm cute soft pastel", palette="Pastel", params=[SIZE]),
    E("Glacier", SA, "Icy blues and whites slowly shifting", "calm cold ice blue winter", palette="Ice",
      params=[SIZE, R("sparkle", "Glints", 0.0, 1.0, 0.3)]),
    # ---------------------------------------------------------------- Motion & Flow
    E("Rainbow Wave", MF, "A rainbow travelling across every device", "classic gaming rainbow colourful", palette="Rainbow",
      direction="Left to right", params=[R("size", "Wave size", 0.2, 3.0, 1.0)]),
    E("Gradient Sweep", MF, "A smooth gradient travelling across all devices", "smooth flowing", palette="Synthwave",
      direction="Left to right", params=[R("size", "Wave size", 0.2, 3.0, 1.0)]),
    E("Colour Wipe", MF, "Colours wiping across, one after another, with soft edges", "smooth bold", palette="Candy",
      direction="Left to right", params=[R("edge", "Edge softness", 0.02, 0.5, 0.15)]),
    E("Comet", MF, "A bright head with a fading tail", "fast sporty racing", palette="Cyberpunk",
      direction="Left to right", params=[R("tail", "Tail length", 0.05, 1.0, 0.35), R("size", "Head size", 0.05, 0.3, 0.08)]),
    E("Scanner", MF, "A light sweeping back and forth", "retro sci-fi robot", palette="Lava",
      direction="Left to right", params=[R("width", "Width", 0.03, 0.5, 0.12)]),
    E("Dual Scanner", MF, "Two scanners crossing each other", "retro sci-fi", palette="Cyberpunk",
      direction="Left to right", params=[R("width", "Width", 0.03, 0.5, 0.1)]),
    E("Pulse Ripple", MF, "Rings spreading out from the middle of the PC", "smooth calm rings", palette="Neon",
      params=[R("rings", "Rings", 1, 4, 2, 1), R("width", "Ring width", 0.03, 0.4, 0.12)]),
    E("Ripple Rain", MF, "Drops landing and making rings", "calm water rain rings", palette="Ocean",
      params=[R("drops", "Drops", 1, 8, 4, 1), R("width", "Ring width", 0.03, 0.4, 0.1)]),
    E("Spiral", MF, "Colour spiralling across all your fans", "fans spinning colourful", palette="Rainbow",
      params=[R("twist", "Twist", 0.0, 3.0, 1.0)]),
    E("Vortex", MF, "Every fan spinning in colour", "fans spinning fast gaming", palette="Neon",
      params=[R("arms", "Arms", 1, 4, 2, 1)]),
    E("Orbit", MF, "Dots circling each fan at different speeds", "fans playful", palette="Candy",
      params=[R("dots", "Dots per fan", 1, 4, 3, 1), R("size", "Dot size", 0.03, 0.3, 0.1)]),
    E("Pendulum Wave", MF, "Lights swinging in and out of step", "hypnotic smooth physics", palette="Aurora",
      direction="Left to right", params=[R("count", "Pendulums", 4, 24, 12, 1)]),
    E("Bouncing Balls", MF, "Glowing balls bouncing smoothly", "playful fun physics", palette="Candy",
      direction="Bottom to top", params=[R("balls", "Balls", 1, 5, 3, 1), R("size", "Ball size", 0.06, 0.3, 0.1)]),
    E("Chase", MF, "Soft dots chasing each other along", "classic marquee", palette="Neon",
      direction="Left to right", params=[R("dots", "Dots", 1, 12, 4, 1), R("size", "Dot size", 0.05, 0.5, 0.25)]),
    E("Wave Interference", MF, "Two waves overlapping into patterns", "hypnotic science smooth", palette="Aurora", params=[SIZE]),
    E("Heartbeat", MF, "A double pulse like a heartbeat", "alive pulse red", palette=None, colours=1,
      params=[COL("color", "Colour", "#ff2030"), R("bpm", "Beats a minute", 40, 140, 70, 1)]),
    # ---------------------------------------------------------------- Nature & Elements
    E("Fire", NE, "Smooth rolling flames, no harsh flicker", "warm cosy fire hot orange", palette="Fire",
      params=[R("height", "Flame height", 0.3, 1.0, 0.7), SIZE]),
    E("Candle", NE, "A gentle, calm candle glow", "calm warm cosy night", palette=None, colours=1,
      params=[COL("color", "Colour", "#ff9330"), R("flicker", "Flicker", 0.0, 1.0, 0.4)]),
    E("Embers", NE, "Glowing coals slowly brightening and fading", "warm cosy calm", palette="Lava",
      params=[R("glow", "Glow", 0.0, 1.0, 0.6)]),
    E("Starfield", NE, "Stars softly fading in and out", "calm night space twinkle", palette="Ice",
      params=[R("density", "Stars", 0.1, 1.0, 0.5)]),
    E("Fireflies", NE, "Small lights drifting and glowing", "calm night summer cute", palette="Toxic",
      params=[R("count", "Fireflies", 2, 16, 8, 1)]),
    E("Rain", NE, "Drops falling down the case", "calm water rain moody", palette="Ocean",
      params=[R("density", "Drops", 0.1, 1.0, 0.5), R("tail", "Tail", 0.05, 0.6, 0.2)]),
    E("Snowfall", NE, "Snowflakes drifting gently down", "calm winter christmas white", palette="Ice",
      params=[R("density", "Snow", 0.1, 1.0, 0.5)]),
    E("Lightning Storm", NE, "Dark clouds with now-and-then soft flashes", "storm dramatic weather", palette="Ice",
      flashing=True, params=[R("rate", "Flashes", 0.05, 1.0, 0.3)]),
    E("Forest Canopy", NE, "Dappled green light through leaves", "calm nature green", palette="Forest",
      params=[R("wind", "Wind", 0.0, 1.0, 0.5)]),
    E("Sunrise / Sunset", NE, "A sky that follows the real time of day", "time day night sky warm", palette=None),
    E("Galaxy Spin", NE, "A slow spiral galaxy across the fans", "space cosmic calm", palette="Galaxy",
      params=[R("arms", "Arms", 1, 4, 2, 1), R("twist", "Twist", 0.0, 3.0, 1.2)]),
    E("Meteor Shower", NE, "Shooting stars streaking past", "space night fast", palette="Ice",
      params=[R("count", "Meteors", 1, 8, 4, 1), R("tail", "Tail", 0.05, 0.8, 0.3)]),
    E("Bioluminescence", NE, "Glowing blues and greens pulsing like sea life", "calm sea glow night", palette="Aurora",
      params=[R("density", "Glows", 0.1, 1.0, 0.5)]),
    # ---------------------------------------------------------------- Energy & Sci-Fi
    E("Neon Pulse", ES, "Neon colours pulsing to a beat", "party club neon energy", palette="Neon",
      params=[R("bpm", "Beats a minute", 60, 180, 120, 1)]),
    E("Cyber Grid", ES, "Grid lines scanning across your devices", "sci-fi tron futuristic", palette="Cyberpunk",
      direction="Left to right", params=[R("size", "Grid size", 0.3, 3.0, 1.0)]),
    E("Data Stream", ES, "Falling streams of light, like digital rain", "hacker sci-fi matrix green", palette="Toxic",
      params=[R("density", "Streams", 0.1, 1.0, 0.5), R("tail", "Tail", 0.05, 0.8, 0.35)]),
    E("Reactor Core", ES, "A glowing core pulsing outwards from the CPU", "sci-fi power energy", palette="Neon",
      params=[R("core", "Core size", 0.1, 1.0, 0.4)]),
    E("Hyperspace", ES, "Streaks rushing past", "space fast sci-fi", palette="Ice",
      params=[R("density", "Streaks", 0.1, 1.0, 0.5)]),
    E("Holo Shimmer", ES, "Shifting holographic colours", "futuristic shiny iridescent", palette="Pastel", params=[SIZE]),
    E("Synthwave", ES, "Purple, pink and teal retro gradients", "retro 80s outrun", palette="Synthwave",
      params=[R("horizon", "Horizon height", 0.2, 0.8, 0.4)]),
    E("Energy Shield", ES, "A ripple whenever something happens on your PC", "sci-fi shield reactive", palette="Cyberpunk",
      params=[R("width", "Ripple width", 0.03, 0.4, 0.12)]),
    E("Glitch", ES, "Sharp digital glitches", "glitchy chaotic cyber", palette="Cyberpunk", flashing=True,
      params=[R("amount", "Glitches", 0.0, 1.0, 0.4)]),
    # ---------------------------------------------------------------- Reactive
    E("Audio Spectrum", RE, "Bars reacting to the music's bass, middle and treble", "music audio party", palette="Neon",
      direction="Left to right", music=True, params=[R("sens", "Sensitivity", 0.2, 3.0, 1.0, simple=True)]),
    E("Audio Pulse", RE, "Your whole rig breathing to the beat", "music audio party", palette="Synthwave",
      music=True, params=[R("sens", "Sensitivity", 0.2, 3.0, 1.0, simple=True)]),
    E("Audio Wave", RE, "Colour waves moving with the music", "music audio flowing", palette="Ocean",
      music=True, params=[R("sens", "Sensitivity", 0.2, 3.0, 1.0, simple=True)]),
    E("Bass Glow", RE, "Glows on bass hits only", "music bass audio", palette=None, music=True, colours=1,
      params=[COL("color", "Colour", "#7a2cff"), R("sens", "Sensitivity", 0.2, 3.0, 1.0, simple=True)]),
    E("Temperature Colour", RE, "Blue when cool, through to red when hot", "temperature heat monitor", palette=None,
      params=[C("source", "Follow", SOURCES, "CPU"), R("low", "Cool at", 20, 60, 40, 1, unit="°C"),
              R("high", "Hot at", 60, 100, 85, 1, unit="°C")]),
    E("Load Meter", RE, "Lights fill up as your PC works harder", "load usage monitor", palette=None,
      params=[C("source", "Follow", SOURCES, "CPU")]),
    E("Health Glow", RE, "Matches your PC Health colour", "health status monitor", palette=None),
    E("Screen Ambient", RE, "Matches the colours on your screen", "screen ambient movie game immersive", palette=None,
      screen=True, params=[R("sat", "Colour boost", 0.0, 2.0, 1.2)]),
    E("Time of Day", RE, "Colours change through the day", "time day night clock", palette=None),
    # ---------------------------------------------------------------- Simple
    E("Static Colour", SI, "One solid colour", "simple solid plain", palette=None, animated=False, colours=1,
      params=[COL("color", "Colour", "#00c8ff")]),
    E("Static Gradient", SI, "A still gradient across every device", "simple still gradient", palette="Sunset",
      direction="Left to right", animated=False),
    E("Breathing", SI, "One colour gently fading in and out", "simple calm slow", palette=None, colours=1,
      params=[COL("color", "Colour", "#00c8ff"), R("depth", "Depth", 0.2, 1.0, 0.85)]),
    E("Colour Cycle", SI, "Every light slowly changing colour together", "simple slow", palette="Rainbow"),
    E("Two-Tone Split", SI, "Half one colour, half another", "simple bold two colours", palette=None, colours=2,
      direction="Left to right", animated=False,
      params=[COL("color", "Colour 1", "#00c8ff"), COL("color2", "Colour 2", "#ff00a0"), R("blend", "Blend", 0.01, 0.5, 0.08)]),
    E("Dim Night Mode", SI, "Very low, warm light for night time", "night sleep dim warm", palette=None, animated=False,
      colours=1, params=[COL("color", "Colour", "#ff9a3c"), R("level", "Level", 0.01, 0.2, 0.06)]),
]
# not in the Hub's grid but kept: your own LED-by-LED design (LED map & paint), and lights off
EXTRA = [
    E("Custom Paint", SI, "Your own design, LED by LED (LED map & paint)", "custom paint design", palette=None,
      animated=False, colours=1, params=[COL("color", "Fill colour", "#00c8ff")]),
    E("Off", SI, "Lights out", "off dark", palette=None, animated=False),
]
BY_NAME = {e["name"]: e for e in EFFECTS + EXTRA}
NAMES = [e["name"] for e in EFFECTS]
FLASHING = {e["name"] for e in EFFECTS if e["flashing"]}

# effects from RigLab 3.17 and earlier -> the closest new one. Anything built on fast random flicker or strobing
# was dropped and moves to a smooth effect.
MIGRATION = {
    # built-in list
    "Static": "Static Colour", "Breathing": "Breathing", "Spectrum cycle": "Colour Cycle", "Rainbow wave": "Rainbow Wave",
    "Colour wave": "Gradient Sweep", "Gradient": "Static Gradient", "Twinkle": "Starfield", "Strobe": "Neon Pulse",
    "Temperature reactive": "Temperature Colour", "Load reactive": "Load Meter", "Off": "Off",
    # across-your-fans effects
    "Spin": "Vortex", "Comet": "Comet", "Rainbow sweep": "Rainbow Wave", "Colour sweep": "Gradient Sweep",
    "Fan cycle": "Spiral", "Breathing wave": "Pulse Ripple", "Custom paint": "Custom Paint",
    # the old effect pack
    "Palette flow": "Palette Flow", "Running lights": "Chase", "Theater chase": "Chase", "Larson scanner": "Scanner",
    "Sinelon": "Scanner", "Juggle": "Orbit", "BPM": "Neon Pulse", "Meteor": "Meteor Shower", "Fire": "Fire",
    "Candle": "Candle", "Confetti": "Fireflies", "Glitter": "Holo Shimmer", "Twinklefox": "Starfield",
    "Fireworks": "Ripple Rain", "Lightning": "Lightning Storm", "Police": "Dual Scanner", "Heartbeat": "Heartbeat",
    "Dissolve": "Ink in Water", "Bouncing balls": "Bouncing Balls", "Rain": "Data Stream", "Plasma": "Plasma",
    "Noise": "Noise", "Aurora": "Aurora", "Pacifica": "Ocean Tide", "Ripple": "Ripple Rain",
    "Colour waves": "Gradient Sweep",
}


def resolve(name) -> tuple[str, str | None]:
    """-> (new effect name, old name if it was upgraded). Unknown names fall back to Rainbow Wave."""
    if name in BY_NAME:
        return name, None
    if isinstance(name, str):
        low = {k.lower(): k for k in BY_NAME}
        if name.lower() in low:                    # "static colour", "rainbow wave" from the assistant
            return low[name.lower()], None
        if name in MIGRATION:
            return MIGRATION[name], name
    return "Rainbow Wave", (name if isinstance(name, str) and name else None)


def defaults(name: str) -> dict:
    """Every setting an effect has, at its default: speed, palette, direction and its own controls."""
    e = BY_NAME[name]
    d = {"speed": 1.0}
    if e["palette"]:
        d["palette"] = e["palette"]
    if e["direction"]:
        d["direction"] = e["direction"]
    for p in e["params"]:
        d[p["id"]] = p["default"]
    return d


def clean_settings(name: str, s: dict) -> dict:
    """Keep only the settings this effect has, each inside its allowed range."""
    from . import fxpal
    e, out = BY_NAME[name], defaults(name)
    s = s or {}
    try:
        out["speed"] = min(3.0, max(0.1, float(s.get("speed", out["speed"]))))
    except (TypeError, ValueError):
        pass
    if "palette" in out and s.get("palette"):
        out["palette"] = fxpal.resolve(s["palette"])
    if "direction" in out and s.get("direction") in DIRECTIONS:
        out["direction"] = s["direction"]
    for p in e["params"]:
        v = s.get(p["id"])
        if v is None:
            continue
        if p["kind"] == "range":
            try:
                v = min(p["max"], max(p["min"], float(v)))
                out[p["id"]] = int(round(v)) if isinstance(p["default"], int) else v
            except (TypeError, ValueError):
                pass
        elif p["kind"] == "choice" and v in p["choices"]:
            out[p["id"]] = v
        elif p["kind"] == "colour" and fxpal.valid_hex(v):
            out[p["id"]] = v.lower()
    return out


def search(query: str, favourites=(), recent=(), category: str | None = None) -> list[str]:
    """The Hub's search box and tabs. category: one of CATEGORIES, "Favourites" or "Recently used"."""
    if category == "Favourites":
        pool = [n for n in favourites if n in BY_NAME and n in NAMES]
    elif category == "Recently used":
        pool = [n for n in recent if n in NAMES]
    elif category in CATEGORIES:
        pool = [e["name"] for e in EFFECTS if e["category"] == category]
    else:
        pool = list(NAMES)
    words = [w for w in (query or "").lower().split() if w]
    if not words:
        return pool
    def hay(n):
        e = BY_NAME[n]
        extra = " music audio" if e["music"] else ""
        extra += " screen" if e["screen"] else ""
        extra += " flashing" if e["flashing"] else ""
        return f"{n} {e['desc']} {e['moods']} {e['category']}{extra}".lower()
    hits = [n for n in pool if all(w in hay(n) for w in words)]
    return sorted(hits, key=lambda n: (not n.lower().startswith(words[0]), words[0] not in n.lower()))
