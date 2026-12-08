"""RigLab 3.18 lighting effects: the 70 effects, the shared clock, the flicker check, the shared space, palettes,
old -> new effect upgrades, the Effects Hub's search / categories / favourites, and the JavaScript copy matching
the Python one exactly."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import numpy as np
import pytest

from riglab.core import audiocap, fxcat, fxengine, fxlib, fxpal, fxspace, screencap

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "riglab" / "web" / "js"
LUM = np.array([0.2126, 0.7152, 0.0722])

# Eden's own setup (from his diagnostic report) plus a per-key keyboard, a single-zone GPU and RAM
EDEN = [
    {"key": "Corsair Lighting Node Pro", "name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 48, "per": 16}]},
    {"key": "A520I AC", "name": "A520I AC", "type": "Motherboard", "zones": [{"name": "D_LED", "leds": 48}, {"name": "LED_C", "leds": 1}]},
    {"key": "G560", "name": "G560 Gaming Speaker", "type": "Speaker",
     "zones": [{"name": z, "leds": 1} for z in ("Left Front", "Right Front", "Left Rear", "Right Rear")]},
    {"key": "Apex 3", "name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "Keyboard", "leds": 10}]},
    {"key": "GPU", "name": "Gigabyte GeForce RTX 3060", "type": "Gpu", "zones": [{"name": "GPU Zone", "leds": 1}]},
    {"key": "Mouse", "name": "G305", "type": "Mouse", "zones": [{"name": "Primary", "leds": 1}]},
]
MANY = [{"key": "Per-key", "name": "Per-key keyboard", "type": "Keyboard", "zones": [{"name": "Keys", "leds": 104}]},
        {"key": "Strip", "name": "Case strip", "type": "Ledstrip", "zones": [{"name": "Strip", "leds": 120}]},
        {"key": "RAM", "name": "RAM", "type": "Dram", "zones": [{"name": "Stick", "leds": 8}]}]
INPUTS = {"audio": {"bands": np.linspace(1, 0.1, 16), "level": 0.6, "bass": 0.8, "hist": np.abs(np.sin(np.arange(64) / 5))},
          "temp": {"CPU": 61.5, "GPU": 48}, "load": {"CPU": 0.47, "GPU": 0.2}, "pulses": [0.5, 2.0],
          "health": (1, 0.75, 0.15), "screen": np.random.RandomState(3).rand(9, 16, 3)}


def space(devs=EDEN):
    return fxspace.Space(fxspace.pieces(devs))


# ---------------------------------------------------------------------------- the list
def test_the_seventy_effects_from_edens_list():
    assert len(fxcat.EFFECTS) == 70 and len(set(fxcat.NAMES)) == 70
    counts = {c: sum(e["category"] == c for e in fxcat.EFFECTS) for c in fxcat.CATEGORIES}
    assert counts == {"Smooth & Ambient": 17, "Motion & Flow": 16, "Nature & Elements": 13, "Energy & Sci-Fi": 9,
                      "Reactive": 9, "Simple": 6}
    assert fxcat.FLASHING == {"Lightning Storm", "Glitch"}              # only these two flash, both labelled
    assert {e["name"] for e in fxcat.EFFECTS if e["music"]} == {"Audio Spectrum", "Audio Pulse", "Audio Wave", "Bass Glow"}
    assert {e["name"] for e in fxcat.EFFECTS if e["screen"]} == {"Screen Ambient"}
    assert set(fxlib.FX) == set(fxcat.BY_NAME)
    for e in fxcat.EFFECTS:                                              # plain, short descriptions
        assert 10 < len(e["desc"]) <= 70 and e["moods"], e["name"]


def test_dropped_strobe_style_effects_are_gone():
    for old in ("Strobe", "Sparkle", "Dissolve", "Random Blink", "Confetti", "Glitter", "Twinklefox", "Police", "Theater chase"):
        assert old not in fxcat.BY_NAME


# ---------------------------------------------------------------------------- every effect, valid colours
@pytest.mark.parametrize("devs", [EDEN, MANY, [EDEN[4]]], ids=["eden", "many-leds", "single-zone"])
def test_every_effect_gives_valid_colours_over_time(devs):
    sp = space(devs)
    for name in fxcat.BY_NAME:
        for t in (0.0, 0.016, 1.37, 59.9, 3600.5):
            for speed in (0.1, 1.0, 3.0):
                st = dict(fxcat.defaults(name), speed=speed)
                c = fxlib.render(name, sp, t, st, inputs=INPUTS, wall_hour=7.25)
                assert c.shape == (sp.n, 3) and np.isfinite(c).all() and c.min() >= 0 and c.max() <= 1, name


def test_reactive_effects_without_any_inputs():
    sp = space()
    for name in ("Audio Spectrum", "Audio Pulse", "Audio Wave", "Bass Glow", "Temperature Colour", "Load Meter",
                 "Health Glow", "Screen Ambient", "Energy Shield"):
        c = fxlib.render(name, sp, 3.0, fxcat.defaults(name), inputs={})
        assert np.isfinite(c).all() and c.shape == (sp.n, 3), name


# ---------------------------------------------------------------------------- the flicker check
def _max_step(name, sp, speed, frames, start=0.0):
    st = dict(fxcat.defaults(name), speed=speed)
    prev, worst = None, 0.0
    for i in range(frames):
        lum = fxlib.render(name, sp, start + i / 60 * speed, st, inputs=INPUTS, wall_hour=19.2) @ LUM
        if prev is not None:
            worst = max(worst, float(np.abs(lum - prev).max()))
        prev = lum
    return worst


def test_no_sudden_brightness_jumps_in_non_flashing_effects():
    """At 60 frames a second no LED changes brightness by more than 30 % between frames at normal speed, or 50 % at
    the fastest speed - so nothing looks like flicker or strobing. (Lightning Storm and Glitch flash on purpose and
    carry a warning.)"""
    sp = space()
    bad = []
    for name in fxcat.NAMES:
        if name in fxcat.FLASHING:
            continue
        s1 = max(_max_step(name, sp, 1.0, 300), _max_step(name, sp, 1.0, 150, start=91.3))
        s3 = _max_step(name, sp, 3.0, 180)
        if s1 > 0.30 or s3 > 0.50:
            bad.append((name, round(s1, 3), round(s3, 3)))
    assert not bad, bad


def test_flashing_effects_really_flash():
    sp = space()
    assert _max_step("Glitch", sp, 1.0, 600) > 0.5
    assert _max_step("Lightning Storm", sp, 1.0, 60 * 12) > 0.15


# ---------------------------------------------------------------------------- the shared clock
class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def _engine(effect="Plasma", **extra):
    clk = Clock()
    L = {"state": {"effect": effect, "brightness": 1.0, **extra}}
    e = fxengine.FxEngine(L, clock=clk)
    return e, clk, L


def test_same_speed_at_any_frame_rate():
    devs = [dict(d, settings={}) for d in EDEN]
    pictures = []
    for fps in (30, 60, 144):
        e, clk, _L = _engine("Rainbow Wave", speed=1.7)
        for i in range(int(fps * 4) + 1):
            clk.t = i / fps
            e.frame(devs, lambda k: {})
        assert e.phase == pytest.approx(4 * 1.7, abs=1e-9)
        pictures.append(e.colours(e.state(), e.phase, fxengine.time.localtime(), {}))
    assert np.allclose(pictures[0], pictures[1]) and np.allclose(pictures[1], pictures[2])


def test_changing_speed_never_jumps_and_stalls_dont_skip():
    devs = [dict(d, settings={}) for d in EDEN]
    e, clk, _L = _engine("Rainbow Wave")
    for i in range(61):
        clk.t = i / 60
        e.frame(devs, lambda k: {})
    before = e.phase
    e.set_state({"speed": 3.0})
    clk.t += 1 / 60
    e.frame(devs, lambda k: {})
    assert e.phase - before == pytest.approx(3.0 / 60)          # carries on from where it was, just faster
    clk.t += 30.0                                                # the PC froze for 30 s
    e.frame(devs, lambda k: {})
    assert e.phase - before < 3.0 / 60 + 0.25 * 3 + 1e-9        # moves at most 0.25 s, so no big jump


def test_switching_effects_crossfades():
    devs = [dict(d, settings={}) for d in EDEN]
    e, clk, _L = _engine("Static Colour", color="#ff0000")
    clk.t = 0.0
    e.frame(devs, lambda k: {})
    e.set_state({"effect": "Static Colour", "color": "#ff0000"})
    e.set_state({"effect": "Dim Night Mode"})
    out = []
    for i in range(1, 50):
        clk.t = i / 60
        f = e.frame(devs, lambda k: {})
        out.append(f[("Corsair Lighting Node Pro", "Channel 1")][0][0])
    steps = np.abs(np.diff(out))
    assert out[0] > out[-1] and steps.max() < 80                 # red fades down over ~0.6 s, no hard cut


# ---------------------------------------------------------------------------- devices: few LEDs, rates, gamma
def test_single_led_devices_show_a_smooth_patch_not_a_point():
    e, clk, _L = _engine("Starfield")
    devs = [dict(d, settings={}) for d in EDEN]
    clk.t = 0
    e.frame(devs, lambda k: {})
    sp, (big, idx) = e._space[0], e._space[1]
    few_keys = {k for k, _z, _i in (sp.where[i] for i in idx)}
    assert few_keys == {"G560", "GPU", "Mouse", "A520I AC"} or "G560" in few_keys
    assert big.n == sp.n + len(idx) * 6


def test_device_rates_and_colour_correction():
    assert fxengine.rate_for({"name": "Gigabyte RTX 3060", "type": "Gpu"}) == 15
    assert fxengine.rate_for({"name": "Corsair Lighting Node Pro", "type": "Ledstrip"}) == 30
    assert all(60 % r == 0 for r in fxengine.RATES.values()) and 60 % fxengine.WIRELESS_RATE == 0   # steady pace
    assert fxengine.rate_for({"name": "G305", "type": "Mouse", "wireless": True}) == 10
    assert fxengine.gamma_for({"name": "Corsair Lighting Node Pro", "type": "Ledstrip"}, "auto") == 2.2
    assert fxengine.gamma_for({"name": "SteelSeries Apex 3", "type": "Keyboard"}, "auto") == 1.0
    assert fxengine.gamma_for({"name": "x", "type": "Keyboard"}, "strong") == 2.6
    v = np.linspace(0, 1, 1001)
    g = fxengine.apply_gamma(v, 2.2)
    assert np.all(np.diff(g) >= 0) and g[0] == 0 and g[-1] == pytest.approx(1)      # smooth, no reversals
    assert np.abs(np.diff(g[:30])).max() < 0.0004                                  # the soft toe: dim steps stay tiny


def test_slow_devices_are_smoothed_between_updates():
    devs = [dict(d, settings={}) for d in EDEN]
    e, clk, _L = _engine("Glitch")
    worst = 0
    prev = None
    for i in range(600):
        clk.t = i / 60
        e.frame(devs, lambda k: {})
        v = e.smooth["GPU"][0] @ LUM
        if prev is not None:
            worst = max(worst, abs(v - prev))
        prev = v
    assert worst < 0.6                                       # even a flashing effect is eased on the slow GPU


# ---------------------------------------------------------------------------- the shared space
def test_layout_puts_things_where_they_are():
    """3.19: the PC from its glass side (front on the right), keyboard below, speakers left and right."""
    ps = fxspace.pieces(EDEN)
    by = {p["id"]: p for p in ps}
    fans = [p for p in ps if p["shape"] == "ring"]
    assert len(fans) == 3 and all(p["mount"] == "front" and p["centre"][0] > 0.2 for p in fans)    # down the front
    assert [p["label"] for p in fans] == ["Fan 1", "Fan 2", "Fan 3"] and fans[0]["centre"][1] > fans[2]["centre"][1]
    assert by["G560|Left Front#0"]["centre"][0] < -0.8 and by["G560|Right Front#0"]["centre"][0] > 0.8
    assert by["G560|Left Rear#0"]["centre"][1] > by["G560|Left Front#0"]["centre"][1]           # back block above the front one
    kb = by["Apex 3|Keyboard#0"]
    assert kb["a"][1] < 0 and kb["a"][0] < kb["b"][0] and kb["zones_total"] == 10                # a row of 10 below the case
    sp = fxspace.Space(ps)
    u = sp.along("Left to right")
    left_spk = [i for i, w in enumerate(sp.where) if w[1] == "Left Front"][0]
    right_spk = [i for i, w in enumerate(sp.where) if w[1] == "Right Front"][0]
    assert u[left_spk] == 0 and u[right_spk] == 1                                  # a wave crosses from one speaker to the other
    out = sp.along("Outward")
    assert out[[i for i, w in enumerate(sp.where) if w[0] == "GPU"][0]] < out[left_spk]   # outward: case first, then desk
    # fans are widened for the effects only (FX_RING), never on the diagram
    ring = [i for i, w in enumerate(sp.where) if w[0] == "Corsair Lighting Node Pro" and w[2] < 16]
    assert np.ptp(sp.x[ring]) == pytest.approx(2 * fxspace.FAN_R * fxspace.FX_RING, rel=0.02)
    assert max(abs(x - 0.30) for x, *_ in fxspace.led_xyz(fans[0])) == pytest.approx(fxspace.FAN_R, rel=0.02)


def test_fan_mounts_and_channels_that_are_not_set_up():
    devs = [{"key": "Hub", "name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [
        {"name": "Channel 1", "leds": 32, "per": 16, "mount": "top"}, {"name": "Channel 2", "leds": 48, "per": 16}]},
        {"key": "Board", "name": "Board", "type": "Motherboard", "zones": [{"name": "ARGB", "leds": 30, "unconfirmed": True}]}]
    ps = fxspace.pieces(devs)
    top = [p for p in ps if p["zone"] == "Channel 1"]
    auto = [p for p in ps if p["zone"] == "Channel 2"]
    assert [p["mount"] for p in top] == ["top", "top"] and all(p["centre"][1] > 1 for p in top)   # a choice wins
    assert [p["mount"] for p in auto] == ["front", "front", "front"]
    board = next(p for p in ps if p["key"] == "Board")
    assert board["single"] and board["shape"] == "line"                         # not set up: shown and sent as one colour
    assert fxspace.Space(ps).single.sum() == 30


def test_moving_a_piece_and_unknown_devices():
    moved = {"Apex 3|Keyboard#0": {"x": 0.9, "y": 0.2, "z": 0.3}}
    p = {q["id"]: q for q in fxspace.pieces(EDEN, moved)}["Apex 3|Keyboard#0"]
    assert fxspace.centre(p) == pytest.approx((0.9, 0.2, 0.3)) and p["moved"]
    odd = fxspace.pieces([{"key": "x", "name": "Monitor light", "type": "Light", "zones": [{"name": "Bar", "leds": 30}]}])
    assert odd[0]["shape"] == "line" and fxspace.role({"type": "Light"}) == "other"
    assert fxspace.Space([]).n == 0 and fxlib.render("Plasma", fxspace.Space([]), 1, {}).shape == (0, 3)


# ---------------------------------------------------------------------------- palettes
def test_twenty_original_palettes_and_custom_ones():
    assert len(fxpal.PALETTES) == 20 and fxpal.NAMES[:2] == ["Your colours", "Custom"]
    for name, cols in fxpal.PALETTES.items():
        assert 4 <= len(cols) <= 7 and all(fxpal.valid_hex(c) for c in cols), name
    cols = fxpal.colours("Ocean")
    a, b = fxpal.sample(cols, 0.0), fxpal.sample(cols, 1.0)
    assert np.allclose(a, b)                                                       # loops with no seam
    assert fxpal.clean_custom(["#FF0000", "#00ff00"]) == ["#ff0000", "#00ff00"]
    assert fxpal.clean_custom(["#ff0000"]) is None and fxpal.clean_custom(["#ff0000"] * 6) is None
    assert fxpal.clean_custom(["red", "#00ff00"]) is None
    assert np.allclose(fxpal.colours("Custom", custom=["#ff0000", "#0000ff"])[1], (0, 0, 1))
    assert fxpal.resolve("Party") == "Candy" and fxpal.resolve("Heat") == "Fire" and fxpal.resolve("nope") == "Rainbow"


def test_settings_and_custom_palette_are_saved_per_effect():
    e, _clk, L = _engine("Plasma")
    e.set_state({"effect": "Comet", "palette": "Custom", "custom": ["#ff0000", "#00ff00", "#0000ff"], "tail": 0.9, "speed": 2})
    e.set_state({"effect": "Aurora", "palette": "Ice"})
    assert L["custom_palette"] == ["#ff0000", "#00ff00", "#0000ff"]
    e.set_state({"effect": "Comet"})                                               # back to Comet: its own settings return
    assert L["state"]["palette"] == "Custom" and L["state"]["tail"] == 0.9 and L["state"]["speed"] == 2
    assert L["fx"]["Aurora"]["palette"] == "Ice"
    e.set_state({"tail": 99, "speed": -5, "direction": "Sideways", "palette": "Party"})  # out of range: cleaned
    assert L["state"]["tail"] == 1.0 and L["state"]["speed"] == 0.1 and L["state"]["direction"] == "Left to right"
    assert L["state"]["palette"] == "Candy"
    e.set_state({"custom": ["#ff0000"]})                                           # a one-colour "palette" is refused
    assert L["custom_palette"] == ["#ff0000", "#00ff00", "#0000ff"]


def test_preview_doesnt_save_and_goes_back():
    e, clk, L = _engine("Plasma")
    saved = dict(L["state"])
    e.set_preview({"effect": "Fire"})
    assert e.state()["effect"] == "Fire" and L["state"] == saved and "Fire" not in L.get("fx", {})
    e.set_preview(None)
    assert e.state()["effect"] == "Plasma"
    e.set_preview({"effect": "Fire"})
    clk.t += 121                                                                   # Hub left open / window closed
    assert e.state()["effect"] == "Plasma"


# ---------------------------------------------------------------------------- old -> new effects
OLD_EFFECTS = ["Static", "Breathing", "Spectrum cycle", "Rainbow wave", "Colour wave", "Gradient", "Twinkle", "Strobe",
               "Temperature reactive", "Load reactive", "Off", "Spin", "Comet", "Rainbow sweep", "Colour sweep",
               "Fan cycle", "Breathing wave", "Custom paint", "Palette flow", "Running lights", "Theater chase",
               "Larson scanner", "Sinelon", "Juggle", "BPM", "Meteor", "Fire", "Candle", "Confetti", "Glitter",
               "Twinklefox", "Fireworks", "Lightning", "Police", "Heartbeat", "Dissolve", "Bouncing balls", "Rain",
               "Plasma", "Noise", "Aurora", "Pacifica", "Ripple", "Colour waves"]


def test_every_old_effect_has_a_new_home():
    assert set(OLD_EFFECTS) == set(fxcat.MIGRATION)
    for old in OLD_EFFECTS:
        new = fxcat.MIGRATION[old]
        assert new in fxcat.BY_NAME, old
        assert not (new in fxcat.FLASHING and old not in ("Lightning",)), old           # never upgrade into a flashing effect


@pytest.mark.parametrize("old", OLD_EFFECTS)
def test_saved_lighting_from_3_17_loads(old):
    L = {"state": {"effect": old, "color": "#ff7a00", "color2": "#0044ff", "speed": 4.5, "brightness": 0.4,
                   "intensity": 0.7, "palette": "Your colours"}, "last_effect": "Twinklefox"}
    note = fxengine.migrate(L)
    st = L["state"]
    assert st["effect"] == fxcat.MIGRATION[old]
    assert st["brightness"] == 0.4 and st["speed"] == 3.0 and "intensity" not in st
    assert st["color"] == "#ff7a00" and st["color2"] == "#0044ff"                         # colours kept
    e = fxcat.BY_NAME[st["effect"]]
    if e["palette"]:
        assert st["palette"] == "Your colours"
    if e["colours"]:
        assert st["color"] == "#ff7a00"
    assert L["last_effect"] == "Starfield"
    assert (note is None) == (old.lower() == st["effect"].lower())
    assert fxengine.migrate(L) is None and L["state"] == st                              # once only


def test_old_palettes_and_undo_of_an_old_change():
    L = {"state": {"effect": "Plasma", "palette": "Party", "speed": 1}}
    fxengine.migrate(L)
    assert L["state"]["palette"] == "Candy"
    e = fxengine.FxEngine(L, clock=Clock())
    e.set_state({"effect": "Larson scanner", "color": "#123456"})                       # Undo replays an old saved state
    assert L["state"]["effect"] == "Scanner"


# ---------------------------------------------------------------------------- the Hub: search, tabs, favourites
def test_hub_search_categories_and_favourites():
    assert fxcat.search("music") == ["Audio Spectrum", "Audio Pulse", "Audio Wave", "Bass Glow"]
    assert "Fire" in fxcat.search("fire") and fxcat.search("fire")[0] == "Fire"
    calm = fxcat.search("calm")
    assert len(calm) >= 15 and "Glitch" not in calm
    assert fxcat.search("flashing") == ["Lightning Storm", "Glitch"]
    assert fxcat.search("zzzz") == []
    assert len(fxcat.search("", category="Reactive")) == 9
    assert fxcat.search("", favourites=["Fire", "Nope", "Aurora"], category="Favourites") == ["Fire", "Aurora"]
    assert fxcat.search("", recent=["Comet", "Off"], category="Recently used") == ["Comet"]


def test_api_favourites_recent_and_upgrade_note(tmp_path):
    from riglab.api import Api

    class Cfg:
        def save(self):
            pass

    class Light:
        def __init__(self):
            self.L = {"state": {"effect": "Rainbow sweep"}}
            self.fx = fxengine.FxEngine(self.L, clock=Clock())

        def set_state(self, **kw):
            self.fx.set_state(kw)

    a = Api.__new__(Api)
    a._light, a._cfg, a._changes = Light(), Cfg(), None
    a._log = lambda *x, **k: None
    assert a._light.L["upgrade_note"] == {"old": "Rainbow sweep", "new": "Rainbow Wave"}
    a.light_note_seen()
    assert "upgrade_note" not in a._light.L
    assert a.light_favourite("Fire", True)["favourites"] == ["Fire"]
    assert a.light_favourite("Aurora", True)["favourites"] == ["Aurora", "Fire"]
    assert a.light_favourite("Fire", False)["favourites"] == ["Aurora"]
    assert a.light_favourite("Not an effect")["ok"] is False
    a.light_set({"effect": "Comet"})
    a.light_set({"effect": "Plasma"})
    a.light_set({"effect": "Larson scanner"})
    assert a._light.L["hub"]["recent"][:3] == ["Scanner", "Plasma", "Comet"]
    assert a.light_preview({"effect": "Fire"})["preview"]["effect"] == "Fire"
    assert a.light_preview(None)["preview"] is None


# ---------------------------------------------------------------------------- music and screen inputs
def test_music_analyser_is_smooth_and_goes_quiet():
    an, src, t = audiocap.Analyser(), audiocap.FakeSource(), 0.0
    levels = []
    for _ in range(300):
        an.feed(src.read(0.02), now=t)
        t += 0.02
        levels.append(an.level)
    s = an.snapshot()
    assert len(s["bands"]) == 16 and len(s["hist"]) == 64 and 0 <= s["bass"] <= 1 and s["bands"].max() <= 1
    assert max(abs(np.diff(levels))) < 0.35                     # eased: rises fast but never jumps
    for _ in range(150):
        an.silence(now=t)
        t += 0.02
    assert an.level < 0.01 and an.bass < 0.01


def test_screen_ambient_pauses_on_protected_video():
    cap = screencap.Capture()
    pic = np.full((9, 16, 3), 0.5)
    cap.accept(pic, now=0)
    black = np.zeros((9, 16, 3))
    cap.accept(black, now=1.0)
    assert not cap.paused and cap.img is black                 # a dark scene is shown for a moment...
    cap.accept(black, now=3.5)
    assert cap.paused and cap.img is black or cap.paused       # ...but 2 s of pure black = protected video: hold
    cap.accept(pic, now=4)
    assert not cap.paused and cap.img is pic


# ---------------------------------------------------------------------------- the JavaScript copy
def test_javascript_draws_exactly_the_same_as_python():
    devs = EDEN + MANY[:1]
    sp = space(devs)
    times = [0.0, 1.37, 42.1, 123.456]
    inputs = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in INPUTS.items()}
    inputs["audio"] = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in INPUTS["audio"].items()}
    code = f'''
const fs=require("fs"); const F=new Function(fs.readFileSync({json.dumps(str(JS / "fx_meta.js"))},"utf8")+fs.readFileSync({json.dumps(str(JS / "fxlib.js"))},"utf8")+"; return FxLib;")();
const devs={json.dumps(devs)}, inputs={json.dumps(inputs)}, times={json.dumps(times)};
const S=F.space(F.pieces(devs)); const out={{pos:[S.x,S.y,S.z,S.a,S.r], fx:{{}}, few:{{}}, search:F.search("calm water")}};
for (const n of Object.keys(F.BY_NAME)) out.fx[n]=times.map(t=>F.render(n,S,t,Object.assign(F.defaults(n),{{speed:1.6}}),{{hour:19.25,inputs,c1:"#ff0000",c2:"#00ff00"}}));
out.few=F.renderAvg("Plasma",S,3.3,F.defaults("Plasma"),{{inputs}});
process.stdout.write(JSON.stringify(out));'''
    r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert np.abs(np.array(r["pos"]) - np.array([sp.x, sp.y, sp.z, sp.a, sp.r])).max() < 1e-12
    for name in fxcat.BY_NAME:
        py = [fxlib.render(name, sp, t, dict(fxcat.defaults(name), speed=1.6), inputs=INPUTS, wall_hour=19.25, c1="#ff0000", c2="#00ff00") for t in times]
        assert np.abs(np.array(r["fx"][name]) - np.array(py)).max() < 1e-6, name
    # few-LED averaging: the same as the engine
    e = fxengine.FxEngine({"state": {"effect": "Plasma"}}, clock=Clock())
    e.space([dict(d) for d in devs])
    st = dict(fxcat.defaults("Plasma"), effect="Plasma")
    eng = e.colours(st, 3.3, fxengine.time.localtime(), dict(INPUTS))
    assert np.abs(np.array(r["few"]) - eng).max() < 1e-6
    assert r["search"] == fxcat.search("calm water")


def test_fx_meta_is_up_to_date():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ex", ROOT / "tools" / "export_fx.py")
    ex = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ex)
    assert (JS / "fx_meta.js").read_text(encoding="utf-8") == ex.build(), "run python tools/export_fx.py"


# ---------------------------------------------------------------------------- licence clean-up
def test_no_wled_or_fastled_code_or_names_left():
    """3.18 licence audit, kept as a test: the old effect pack is gone and nothing names or copies WLED / FastLED."""
    assert not (ROOT / "riglab" / "core" / "fx.py").exists() and not (JS / "fx.js").exists()
    distinctive = ["Twinklefox", "Pacifica", "Sinelon", "Juggle", "Larson", "Theater chase", "Police", "Confetti",
                   "Glitter", "Dissolve", "Fireworks", "PartyColors", "HeatColors", "CRGBPalette", "fill_rainbow", "beatsin",
                   "inoise8", "SEGMENT", "SEGENV", "WS2812FX", "FastLED.", "mode_", "WLED"]
    allowed = {"riglab/core/fxcat.py", "riglab/core/fxengine.py", "riglab/web/js/fx_meta.js"}   # the upgrade table names old effects
    hits = []
    for p in list((ROOT / "riglab").rglob("*.py")) + list((ROOT / "riglab").rglob("*.js")) + list((ROOT / "tools").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if "/vendor/" in rel or rel in allowed:
            continue
        # lines that say nothing was taken from WLED / FastLED are fine
        text = "\n".join(ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines()
                         if not re.search(r"(no|nothing|never|not)\b.*\b(WLED|FastLED)", ln, re.I))
        for w in distinctive:
            if re.search(rf"\b{re.escape(w)}", text):
                hits.append((rel, w))
    assert not hits, hits
