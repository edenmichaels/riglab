"""RigLab 3.19: per-LED control on real devices, honest capability labels, and a Lighting diagram that shows exactly
what was sent. Everything runs against a fake lighting service (the same objects the OpenRGB client gives the
engine), so it checks the real engine code end to end: LED counts, Direct mode, every frame sent, the diagram's
mapping, the layout and the labels."""
from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from riglab.core import fxcat, fxengine, fxspace, lighting
from riglab.core.orgb import ModeData, RGBColor

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "riglab" / "web" / "js"


# ---------------------------------------------------------------------------- a fake lighting service
class FakeZone:
    def __init__(self, dev, name, n, lo=None, hi=None, sticks=True):
        self.dev, self.name = dev, name
        self.leds = [None] * n
        self.leds_min, self.leds_max = (n, n) if lo is None else (lo, hi)
        self.sticks = sticks            # False: the service ignores the size (a broken channel)

    def resize(self, n):
        self.dev.log.append(("resize", self.name, n))
        if self.sticks:
            self.leds = [None] * n


class FakeType:
    def __init__(self, name):
        self.name = name

    def __str__(self):
        return "DeviceType." + self.name


class FakeDevice:
    def __init__(self, i, name, dtype, zones, modes=("Direct", "Static", "Rainbow Wave"), start_mode=2):
        self.id, self.name, self.type = i, name, FakeType(dtype)
        self.metadata = None
        self.modes = [ModeData(k, m) for k, m in enumerate(modes)]
        self.active_mode = start_mode               # devices start in their own built-in effect
        self.hw_mode = start_mode                   # what the hardware is really doing
        self.zones = [FakeZone(self, *z) for z in zones]
        self.log, self.sent = [], []

    @property
    def leds(self):
        return [None] * sum(len(z.leds) for z in self.zones)

    def set_mode(self, name):
        m = next(x for x in self.modes if x.name.lower() == str(name).lower())
        self.active_mode = self.hw_mode = m.id
        self.log.append(("mode", m.name))

    def set_colors(self, cols, fast=False):
        self.sent.append([(c.red, c.green, c.blue) for c in cols])

    def set_color(self, c, fast=False):
        self.set_colors([c] * max(1, len(self.leds)))


class FakeClient:
    def __init__(self, devices):
        self.devices = devices

    def update(self):
        return self.devices

    def controller(self, i):
        d = self.devices[i]

        class Back:
            colors = [RGBColor(*c) for c in (d.sent[-1] if d.sent else [])]
        return Back()


class Cfg:
    def __init__(self, data=None):
        self.data = data if data is not None else {}

    def __getitem__(self, k):
        return self.data.setdefault(k, {})

    def save(self):
        pass


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def eden_devices():
    """Eden's PC: a Lighting Node Pro (two channels the service reports as empty), Apex 3, G560, a GPU."""
    return [
        FakeDevice(0, "Corsair Lighting Node Pro", "LEDSTRIP", [("Channel 1", 0, 0, 204), ("Channel 2", 0, 0, 204)]),
        FakeDevice(1, "SteelSeries Apex 3", "KEYBOARD", [("Keyboard", 10)]),
        FakeDevice(2, "Logitech G560 Gaming Speaker", "SPEAKER", [(z, 1) for z in ("Left Front", "Right Front", "Left Rear", "Right Rear")]),
        FakeDevice(3, "Gigabyte GeForce RTX 3060", "GPU", [("GPU Zone", 1)]),
        FakeDevice(4, "Logitech G305 Lightspeed", "MOUSE", [("Logo", 1)]),
    ]


def engine(tmp_path, monkeypatch, devices=None, data=None, effect="Rainbow Wave"):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    cfg = Cfg(data)
    e = lighting.LightingEngine(cfg)
    e.fx.clock = Clock()
    e.client = FakeClient(devices if devices is not None else eden_devices())
    e.fx.set_state({"effect": effect})
    return e


def setup_channels(e):
    """What "Set up my lighting" saves: Channel 1 = 3 LL120 fans (16 LEDs) at the front, Channel 2 = 1 at the back."""
    e.set_zone("Corsair Lighting Node Pro", "Channel 1", size=48, per=16, mount="front")
    e.set_zone("Corsair Lighting Node Pro", "Channel 2", size=16, per=16, mount="rear")


def run(e, seconds=1.0, fps=60, t0=0.0):
    for i in range(int(seconds * fps)):
        t = t0 + i / fps
        e.fx.clock.t = t
        e.send_frame(t, now=1000 + t)


# ---------------------------------------------------------------------------- 1. LED counts on the Node Pro
def test_node_pro_channels_get_their_led_counts_through_the_sdk(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch)
    e.discover()
    node = e.client.devices[0]
    # nothing set up yet: a provisional size so it lights, honestly marked "not set up" (one colour)
    assert ("resize", "Channel 1", lighting.PROVISIONAL) in node.log
    caps = {d["key"]: d for d in e.device_list()}
    assert caps["Corsair Lighting Node Pro"]["cap"] == "notsetup"
    assert [z["cap"] for z in caps["Corsair Lighting Node Pro"]["zones"]] == ["notsetup", "notsetup"]
    # the wizard's answers are sent as LED counts per channel ...
    setup_channels(e)
    assert ("resize", "Channel 1", 48) in node.log and ("resize", "Channel 2", 16) in node.log
    assert [len(z.leds) for z in node.zones] == [48, 16]
    # ... and again every time RigLab starts (the service forgets them): a fresh engine, a fresh service
    data = e.cfg.data
    fresh = eden_devices()
    e2 = engine(tmp_path, monkeypatch, devices=fresh, data=data)
    e2.discover()
    assert ("resize", "Channel 1", 48) in fresh[0].log and ("resize", "Channel 2", 16) in fresh[0].log
    d = next(x for x in e2.device_list() if x["key"] == "Corsair Lighting Node Pro")
    assert d["cap"] == "perled" and [z["leds"] for z in d["zones"]] == [48, 16] and not d["needs_setup"]


def test_a_channel_that_wont_take_its_size_is_said_plainly(tmp_path, monkeypatch):
    devs = eden_devices()
    devs[0].zones[0].sticks = False
    e = engine(tmp_path, monkeypatch, devices=devs, data={"lighting": {"devices": {"Corsair Lighting Node Pro": {
        "zones": {"Channel 1": {"size": 48, "per": 16}}}}}})
    e.discover()
    z = next(x for x in e.device_list() if x["key"] == "Corsair Lighting Node Pro")["zones"][0]
    assert "asked for 48 LEDs" in (z["problem"] or "")


# ---------------------------------------------------------------------------- 2. Direct mode
def test_every_device_goes_to_direct_mode_and_stays_there(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch)
    e.discover()                                                          # start: every device switched to Direct
    assert all(d.modes[d.hw_mode].name == "Direct" for d in e.client.devices)
    # sleep: the hardware drops back to its own effect, but the service still thinks it's in Direct
    for d in e.client.devices:
        d.hw_mode = 2
        d.log.clear()
    e.reapply()                                                           # wake-from-sleep check calls this
    assert all(("mode", "Direct") in d.log and d.modes[d.hw_mode].name == "Direct" for d in e.client.devices)
    # restart: a fresh service with devices in their own effects
    fresh = eden_devices()
    e2 = engine(tmp_path, monkeypatch, devices=fresh, data=e.cfg.data)
    e2.discover()
    assert all(d.modes[d.hw_mode].name == "Direct" for d in fresh)
    # reapplying an effect never takes a device out of Direct (and puts one back if something else moved it)
    fresh[1].active_mode = fresh[1].hw_mode = 1
    e2.set_state(effect="Comet")
    assert fresh[1].modes[fresh[1].hw_mode].name == "Direct"
    assert all(x["direct"] for x in e2.device_list())


# ---------------------------------------------------------------------------- 3. one colour per LED, every frame
def test_each_led_on_a_fan_gets_its_own_colour(tmp_path, monkeypatch):
    for effect in ("Comet", "Rainbow Wave"):
        e = engine(tmp_path, monkeypatch, effect=effect)
        e.discover()
        setup_channels(e)
        run(e, 3.0)
        node = e.client.devices[0]
        frame = node.sent[-1]
        assert len(frame) == 64                                           # a full array: one colour per LED
        distinct_per_fan = []
        for f in range(4):
            distinct_per_fan.append(max(len(set(fr[f * 16:(f + 1) * 16])) for fr in node.sent))
            # across the whole run, the LEDs on one fan really differ from each other
            spread = max(np.abs(np.array(fr[f * 16:(f + 1) * 16], float) - np.array(fr[f * 16:(f + 1) * 16], float).mean(0)).sum(1).max()
                         for fr in node.sent)
            assert spread > 60, (effect, f, spread)
        assert max(distinct_per_fan) >= 8, (effect, distinct_per_fan)


def test_whole_devices_and_channels_not_set_up_really_get_one_colour(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch, effect="Rainbow Wave")
    e.discover()                                       # both Node Pro channels not set up
    e.set_device("Logitech G560 Gaming Speaker", method="static")
    run(e, 1.0)
    node, spk = e.client.devices[0], e.client.devices[2]
    ch1 = node.sent[-1][:lighting.PROVISIONAL]
    assert len(set(ch1)) == 1                          # a channel nobody set up: one colour, as its label says
    assert len(spk.sent[-1]) == 4 and len(set(spk.sent[-1])) == 1     # Compatibility mode: one colour, labelled so
    caps = {d["key"]: d["cap"] for d in e.device_list()}
    assert caps["Logitech G560 Gaming Speaker"] == "whole"


def test_frames_reach_each_device_at_a_steady_rate(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch, effect="Rainbow Wave")
    e.discover()
    setup_channels(e)
    run(e, 3.0)
    for d, want in ((e.client.devices[0], 30), (e.client.devices[1], 30), (e.client.devices[2], 20),
                    (e.client.devices[3], 15), (e.client.devices[4], 10)):    # the G305 is wireless
        assert abs(len(d.sent) / 3.0 - want) <= 1, (d.name, len(d.sent))
    ts = [t for t in e._rate["Corsair Lighting Node Pro"]]
    gaps = np.diff(ts)
    assert np.allclose(gaps, 1 / 30, atol=1e-6)        # evenly spaced, nothing bunched up or queued
    fv = {f["key"]: f for f in e.frame_view()}
    assert fv["Corsair Lighting Node Pro"]["status"] in ("live", "stale")


# ---------------------------------------------------------------------------- 4. the diagram shows what was sent
def _js(code: str) -> dict:
    head = "".join(f"fs.readFileSync({json.dumps(str(JS / n))},'utf8')+" for n in ("fx_meta.js", "fxlib.js", "lightdiagram.js"))
    full = f'''const fs=require("fs"); const h=()=>({{}}); const icon=()=>null;
const lib=new Function("h","icon",{head}"; return {{FxLib, LightDiagram}};")(h, icon); const FxLib=lib.FxLib, LightDiagram=lib.LightDiagram;
{code}'''
    return json.loads(subprocess.run(["node", "-e", full], capture_output=True, text=True, check=True).stdout)


def test_preview_colours_are_exactly_the_frame_sent_to_each_device(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch, effect="Comet")
    e.discover()
    setup_channels(e)
    e.set_device("SteelSeries Apex 3", reverse=True, order="GRB")     # a reversed keyboard with swapped colour wires
    run(e, 1.5)
    devs = e.device_list()
    frame = e.frame_view()
    got = _js(f'''const devs={json.dumps(devs)}, frame={json.dumps(frame)};
const ps=FxLib.pieces(devs.filter(d=>d.settings.enabled), {{}});
process.stdout.write(JSON.stringify({{ps: ps.map(p=>[p.key,p.zone,p.start,p.count]), cols: LightDiagram.mapFrame(frame, ps)}}));''')
    # what each device's set_colors really received (turned back from the wire order to the intended colour)
    order = {d["key"]: d["settings"]["order"] for d in devs}
    back = {}
    for d, k in zip(e.devices, e.keys):
        wire = d.sent[-1]
        o = order[k]
        back[k] = [tuple(c[o.index(ch)] for ch in "RGB") for c in wire]
    checked = 0
    for (key, zone, start, count), cols in zip(got["ps"], got["cols"]):
        dev = e.devices[e.keys.index(key)]
        sizes = [(z.name, len(z.leds)) for z in dev.zones]
        off = sum(n for name, n in sizes[:[s[0] for s in sizes].index(zone)])
        n = dict(sizes)[zone]
        rev = e.dev_settings(key)["reverse"]
        for k in range(count):
            idx = start + k
            sent = back[key][off + (n - 1 - idx if rev else idx)]
            assert tuple(cols[k]) == sent, (key, zone, idx)
            checked += 1
    assert checked == sum(len(d.leds) for d in e.devices)       # every LED of every device checked


def test_device_test_runs_one_dot_through_the_leds_in_order(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch)
    e.discover()
    setup_channels(e)
    d = next(x for x in e.device_list() if x["key"] == "Corsair Lighting Node Pro")
    seen = []
    for i in range(16):
        pat = lighting.dot_pattern(d, i / 8)
        lit = [(z, k) for (key, z), leds in pat.items() for k, c in leds.items() if c == (255, 255, 255)]
        assert len(lit) == 1                                            # exactly one dot
        seen.append(lit[0])
    assert seen[:3] == [("Channel 1", 0), ("Channel 1", 1), ("Channel 1", 2)]   # in order, LED by LED
    kb = next(x for x in e.device_list() if x["key"] == "SteelSeries Apex 3")
    assert [k for k, c in lighting.dot_pattern(kb, 1.2)[("SteelSeries Apex 3", "Keyboard")].items() if c[0] == 255] == [3]
    assert e.device_test("SteelSeries Apex 3")
    run(e, 0.2)
    assert any(c == (255, 255, 255) for c in e.client.devices[1].sent[-1])
    assert any(f["testing"] for f in e.frame_view() if f["key"] == "SteelSeries Apex 3")


def test_colour_check_compares_what_the_service_holds(tmp_path, monkeypatch):
    e = engine(tmp_path, monkeypatch, effect="Static Colour")
    e.discover()
    setup_channels(e)
    run(e, 0.5)
    assert all(c["ok"] for c in e.verify())
    e.client.devices[1].sent.append([(1, 2, 3)] * 10)                  # something else changed the keyboard
    bad = [c for c in e.verify() if c["ok"] is False]
    assert [c["key"] for c in bad] == ["SteelSeries Apex 3"] and "differ" in bad[0]["say"]


# ---------------------------------------------------------------------------- 5. the layout
def _rigs():
    eden = [dict(d, settings={"method": "stream"}) for d in [
        {"key": "Node", "name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 48, "per": 16, "mount": "front"},
                                                                                           {"name": "Channel 2", "leds": 16, "per": 16, "mount": "rear"}]},
        {"key": "Board", "name": "A520I AC", "type": "Motherboard", "zones": [{"name": "D_LED", "leds": 48, "unconfirmed": True}, {"name": "LED_C", "leds": 1}]},
        {"key": "GPU", "name": "RX 7900 GRE", "type": "Gpu", "zones": [{"name": f"Zone {i}", "leds": 1} for i in range(5)]},
        {"key": "Apex", "name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "Keyboard", "leds": 10}]},
        {"key": "G560", "name": "G560", "type": "Speaker", "zones": [{"name": z, "leds": 1} for z in ("Left Front", "Right Front", "Left Rear", "Right Rear")]},
        {"key": "G305", "name": "G305", "type": "Mouse", "zones": [{"name": "Logo", "leds": 1}]}]]
    big = [{"key": "Hub A", "name": "Corsair Commander Core", "type": "Cooler", "zones": [{"name": "Fans", "leds": 34 * 3, "per": 34}]},
           {"key": "Hub B", "name": "Lighting Node Core", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 96, "per": 16, "mount": "top"},
                                                                                         {"name": "Channel 2", "leds": 60}]},
           {"key": "RAM", "name": "Vengeance", "type": "Dram", "zones": [{"name": f"Stick {i}", "leds": 10} for i in range(4)]},
           {"key": "Strip", "name": "Case strip", "type": "Ledstrip", "zones": [{"name": "Strip", "leds": 120}]},
           {"key": "Keys", "name": "Per-key keyboard", "type": "Keyboard", "zones": [{"name": "Keys", "leds": 104}]},
           {"key": "Mat", "name": "Mousemat", "type": "Mousemat", "zones": [{"name": "Edge", "leds": 20}]},
           {"key": "Set", "name": "Headset", "type": "Headset", "zones": [{"name": "Logo", "leds": 2}]},
           {"key": "Spk", "name": "Speakers", "type": "Speaker", "zones": [{"name": "Left", "leds": 1}, {"name": "Right", "leds": 1}]},
           {"key": "Mouse", "name": "Mouse", "type": "Mouse", "zones": [{"name": "Logo", "leds": 1}, {"name": "Wheel", "leds": 1}]}]
    return {"eden": eden, "big": big}


@pytest.mark.parametrize("rig", ["eden", "big"])
def test_layout_has_no_overlapping_leds_or_devices(rig):
    ps = fxspace.pieces(_rigs()[rig])
    pts = [(p["id"], k, x, y) for p in ps for k, (x, y, _z, _a) in enumerate(fxspace.led_xyz(p))]
    worst = []
    for i in range(len(pts)):
        for j in range(i + 1, len(pts)):
            a, b = pts[i], pts[j]
            if a[0] == b[0]:
                continue
            d = math.hypot(a[2] - b[2], a[3] - b[3])
            if d < 0.03:
                worst.append((a[0], b[0], round(d, 3)))
    assert not worst, worst[:5]
    # fan frames (drawn 1.15 x the LED ring) never overlap each other
    rings = [p for p in ps if p["shape"] == "ring"]
    for i in range(len(rings)):
        for j in range(i + 1, len(rings)):
            a, b = rings[i], rings[j]
            d = math.hypot(a["centre"][0] - b["centre"][0], a["centre"][1] - b["centre"][1])
            assert d >= 1.15 * (a["radius"] + b["radius"]) - 1e-9 or a["role"] == "cooler", (a["id"], b["id"], d)


def test_diagram_draws_without_overlaps_in_the_browser_check():
    """The diagram's own self-check (also run on every screenshot): nothing overlaps at three sizes."""
    rigs = _rigs()
    got = _js(f'''
global.ResizeObserver = class {{ observe() {{}} }};
const rigs = {json.dumps(rigs)}, out = {{}};
for (const [name, devs] of Object.entries(rigs)) for (const W of [380, 640, 1100]) {{
  const D = Object.create(LightDiagram.Diagram.prototype);
  D.o = {{}}; D.devs = devs.map(d => Object.assign({{}}, d, {{ settings: d.settings || {{ method: "stream" }}, cap: FxLib.capability(d)[0] }}));
  D.ps = FxLib.pieces(D.devs, {{}}); D.gs = LightDiagram.groups(D.devs, D.ps);
  D.bodyList = D.bodies();
  const bb = D.bbox(D.ps); for (const b of D.bodyList) {{ bb.x0 = Math.min(bb.x0, b.x0); bb.x1 = Math.max(bb.x1, b.x1); bb.y0 = Math.min(bb.y0, b.y0); bb.y1 = Math.max(bb.y1, b.y1); }}
  const k = (W - 28) / (bb.x1 - bb.x0);
  D.view = {{ k, ox: 14 - bb.x0 * k, oy: 34 + bb.y1 * k, W, H: (bb.y1 - bb.y0) * k + 74 }};
  D.shp = D.shapes(); D.placed = [];
  out[name + W] = D.problems();
}}
process.stdout.write(JSON.stringify(out));''')
    assert all(not v for v in got.values()), {k: v[:3] for k, v in got.items() if v}


# ---------------------------------------------------------------------------- 6. capability labels
def test_capability_labels_say_what_each_device_can_really_do():
    c = fxspace.capability
    assert c({"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 48, "per": 16}]})[0] == "perled"
    assert c({"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 48, "unconfirmed": True}]})[0] == "notsetup"
    assert c({"name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "Keyboard", "leds": 10}]})[0] == "zones"
    assert c({"name": "Logitech G560", "type": "Speaker", "zones": [{"name": z, "leds": 1} for z in ("Left Front", "Right Front")]})[0] == "zones"
    assert c({"name": "G305", "type": "Mouse", "zones": [{"name": "Logo", "leds": 1}]})[0] == "whole"
    assert c({"name": "Per-key", "type": "Keyboard", "zones": [{"name": "Keys", "leds": 104}]})[0] == "perled"
    assert c({"name": "Strip", "type": "Ledstrip", "settings": {"method": "static"}, "zones": [{"name": "S", "leds": 60}]})[0] == "whole"
    board = c({"name": "A520I", "type": "Motherboard", "zones": [{"name": "D_LED", "leds": 48, "unconfirmed": True}, {"name": "LED_C", "leds": 1}]})
    assert board == ("whole", {"D_LED": "notsetup", "LED_C": "whole"})       # the header is labelled on its own
    assert {k: v[0] for k, v in fxspace.CAP_WORDS.items()} == {"perled": "Per-LED", "zones": "Zones", "whole": "Whole device",
                                                              "notsetup": "Not set up"}
    # the screens use the same rules (fxlib.js capability)
    devs = [{"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "C", "leds": 48, "unconfirmed": True}]},
            {"name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "K", "leds": 10}]},
            {"name": "A520I", "type": "Motherboard", "zones": [{"name": "D_LED", "leds": 48, "unconfirmed": True}, {"name": "LED_C", "leds": 1}]},
            {"name": "Strip", "type": "Ledstrip", "settings": {"method": "static"}, "zones": [{"name": "S", "leds": 60}]}]
    got = _js(f'process.stdout.write(JSON.stringify({json.dumps(devs)}.map(d => FxLib.capability(d))));')
    assert [tuple(x) for x in got] == [c(d) for d in devs]


def test_screens_never_claim_every_led_changes_on_its_own():
    page = (JS / "pages_lighting.js").read_text(encoding="utf-8")
    assert "every LED, one stream" not in page and "individually controlled" not in (JS / "ledmap.js").read_text(encoding="utf-8")
    assert "can only show one colour" in page and "Set up now" in page and "Set up my lighting" in page


# ---------------------------------------------------------------------------- 7. effects across the whole setup
def test_comet_travels_across_the_whole_setup_in_order(tmp_path, monkeypatch):
    """Left to right: left speaker, the keyboard's left end, the fans, the keyboard's right end, the right speaker."""
    sp = fxspace.Space(fxspace.pieces(_rigs()["eden"]))
    from riglab.core import fxlib
    st = dict(fxcat.defaults("Comet"), direction="Left to right")
    times = np.arange(0, 1 / 0.35, 1 / 120)
    lum = np.array([fxlib.render("Comet", sp, t, st) @ np.array([0.2126, 0.7152, 0.0722]) for t in times])
    first = lambda pred: [i for i, w in enumerate(sp.where) if pred(w)]      # noqa: E731
    when = lambda idx: times[int(np.argmax(lum[:, idx].mean(axis=1)))]       # noqa: E731
    left = when(first(lambda w: w[1] == "Left Front"))
    kb_l = when(first(lambda w: w[0] == "Apex" and w[2] == 0))
    fans = when(first(lambda w: w[0] == "Node" and w[1] == "Channel 1"))
    kb_r = when(first(lambda w: w[0] == "Apex" and w[2] == 9))
    right = when(first(lambda w: w[1] == "Right Front"))
    assert left < kb_l < fans < kb_r < right


# ---------------------------------------------------------------------------- 8. older settings, Undo
def test_older_settings_still_load(tmp_path, monkeypatch):
    old = {"lighting": {"state": {"effect": "Rainbow Wave", "speed": 1.0}, "fx": {"Rainbow Wave": {"speed": 1.0}},
                        "space": {"Apex 3|Keyboard#0": {"x": 0.1, "y": 0.0, "z": 1.3}},          # 3.18's top-down layout
                        "devices": {"Corsair Lighting Node Pro": {"enabled": True, "zones": {"Channel 1": {"size": 48, "per": 16}}}}}}
    e = engine(tmp_path, monkeypatch, data=old)
    assert e.L["space"] == {} and e.L["space_v"] == 2          # old drag positions don't fit the new picture: reset
    e.discover()
    z = next(x for x in e.device_list() if x["key"] == "Corsair Lighting Node Pro")["zones"][0]
    assert z["mount"] == "auto" and z["leds"] == 48 and z["cap"] == "perled"


def test_channel_setup_is_logged_with_undo(tmp_path, monkeypatch):
    from riglab.api import Api
    from riglab.core.changes import ChangeLog
    e = engine(tmp_path, monkeypatch)
    e.discover()
    a = Api.__new__(Api)
    a._light, a._cfg, a._changes = e, e.cfg, ChangeLog(tmp_path / "changes.json")
    a._app = None
    a.light_state = lambda: {}
    a.light_zone("Corsair Lighting Node Pro", "Channel 1", 48, 16, False, "front")
    entry = a._changes.list()[0] if isinstance(a._changes.list(), list) else a._changes.list()["items"][0]
    assert "set up (3 fans × 16 LEDs)" in entry["title"]
    assert e.dev_settings("Corsair Lighting Node Pro")["zones"]["Channel 1"]["mount"] == "front"
    assert a.change_undo(entry["id"])["ok"]
    zs = e.dev_settings("Corsair Lighting Node Pro")["zones"]["Channel 1"]
    assert zs.get("unconfirmed") and "per" not in zs              # back to "not set up"
