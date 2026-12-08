"""The effect engine (3.18): one smooth clock for every effect, the shared space, and a gentle pipeline from the
effect's colours to what each device can show without stutter or flicker.

    effect colours (fxlib, 0..1)
      -> few-LED devices take the average of a small patch round their spot (never a random flicker)
      -> crossfade for 0.6 s when you switch effect
      -> brightness (overall x the device's own)
      -> smoothing over time, matched to how fast the device can update
      -> colour correction (gamma with a soft toe, so dim fades don't step)
      -> 0..255 for the device

The clock: effect time moves forward by (real seconds passed x speed). Frame rate doesn't matter - 30, 60 or 144
updates a second all land on the same picture at the same moment - and changing the speed never makes the
effect jump. If the PC stalls (sleep, a long freeze) the clock moves at most 0.25 s, so it carries on smoothly.

Each device gets updates at the rate it can take (RATES); the lighting loop (lighting.py) sends at that rate.
"""
from __future__ import annotations

import collections
import math
import time

import numpy as np

from . import fxcat, fxlib, fxpal, fxspace

# updates a second each kind of device can take safely (SMBus graphics cards and RAM are slow; USB hubs fast)
# 3.19: every rate divides the 60-a-second loop evenly, so each device gets frames at a truly steady pace (3.18's
# "40" for fan hubs really came out as 30, every second loop)
RATES = {"hub": 30, "cooler": 30, "board": 30, "strip": 30, "gpu": 15, "ram": 15, "keyboard": 30, "mouse": 20,
         "mousemat": 20, "speaker": 20, "headset": 20, "other": 20}
WIRELESS_RATE = 10
# addressable fans and strips show raw values, so they get colour correction; keyboards, mice, speakers, graphics
# cards and RAM already correct colours themselves
GAMMA_AUTO = {"hub": 2.2, "cooler": 2.2, "board": 2.2, "strip": 2.2, "other": 2.2}
GAMMAS = {"auto": None, "off": 1.0, "standard": 2.2, "strong": 2.6}
FADE = 0.6
FEW_OFFSETS = np.array([[0.07, 0, 0], [-0.07, 0, 0], [0, 0.07, 0], [0, -0.07, 0], [0, 0, 0.07], [0, 0, -0.07]])
HEALTH_RGB = {"good": (0.1, 0.85, 0.45), "warn": (1.0, 0.75, 0.15), "bad": (1.0, 0.2, 0.2), "none": (0.3, 0.5, 1.0)}
OLD_USES_COLOURS = {"Static", "Breathing", "Colour wave", "Gradient", "Twinkle", "Strobe", "Comet", "Colour sweep",
                    "Breathing wave", "Custom paint", "Larson scanner", "Meteor", "Candle", "Heartbeat", "Dissolve",
                    "Rain", "Police"}


def rate_for(device: dict) -> int:
    if device.get("wireless"):
        return WIRELESS_RATE
    return RATES.get(fxspace.role(device), 25)


def gamma_for(device: dict, setting: str | None) -> float:
    g = GAMMAS.get(setting or "auto")
    return g if g is not None else GAMMA_AUTO.get(fxspace.role(device), 1.0)


def apply_gamma(v: np.ndarray, g: float) -> np.ndarray:
    """Colour correction with a soft toe: below 2 % it's a straight line, so the dimmest steps stay gentle."""
    if g == 1.0:
        return v
    toe = 0.02
    return np.where(v < toe, v * (toe ** g / toe), np.power(np.maximum(v, toe), g))


# --------------------------------------------------------------------------- settings
def build_state(name: str, saved: dict | None, patch: dict, prev: dict) -> dict:
    """A full lighting state for effect `name`: its saved settings, then the patch, then cleaned."""
    merged = {**(saved or {}), **{k: v for k, v in patch.items() if v is not None}}
    s = fxcat.clean_settings(name, merged)
    st = {"effect": name, "brightness": prev.get("brightness", 1.0), "color": prev.get("color", "#00c8ff"),
          "color2": prev.get("color2", "#ff00a0"), **s}
    for k in ("color", "color2"):                       # "Your colours" palette source, and colour pickers
        if fxpal.valid_hex(patch.get(k)):
            st[k] = patch[k].lower()
    if patch.get("brightness") is not None:
        try:
            st["brightness"] = min(1.0, max(0.0, float(patch["brightness"])))
        except (TypeError, ValueError):
            pass
    return st


def per_effect(st: dict) -> dict:
    """The part of a state saved for that effect (everything except the overall brightness)."""
    name = st["effect"]
    keep = set(fxcat.defaults(name)) | {"color", "color2"}
    return {k: v for k, v in st.items() if k in keep}


def migrate(L: dict) -> dict | None:
    """Bring saved lighting from RigLab 3.17 or earlier up to date. Returns {"old", "new"} if the effect changed."""
    st = L.get("state") or {}
    old_name = st.get("effect") or "Rainbow Wave"
    if "fx" in L and old_name in fxcat.BY_NAME:
        return None                                     # already saved by 3.18 or later
    old = old_name if old_name in fxcat.MIGRATION else None      # a 3.17-or-earlier effect (even if the name stayed)
    name = fxcat.MIGRATION[old] if old else fxcat.resolve(old_name)[0]     # the old "Rain" was digital rain -> Data Stream
    fx = L.setdefault("fx", {})
    patch = dict(st)
    patch.pop("effect", None)
    try:                                                # old speeds went to 5x; new ones to 3x
        patch["speed"] = min(3.0, max(0.1, float(patch.get("speed", 1.0))))
    except (TypeError, ValueError):
        patch["speed"] = 1.0
    pal = patch.get("palette")
    if pal:
        patch["palette"] = fxpal.resolve(pal)
    e = fxcat.BY_NAME[name]
    if old and e["palette"] and (old in OLD_USES_COLOURS or pal == "Your colours"):
        patch["palette"] = "Your colours"               # keep the colours they picked
    patch.pop("intensity", None)
    new = build_state(name, fx.get(name), patch, st)
    L["state"] = new
    fx[name] = per_effect(new)
    if L.get("last_effect"):
        L["last_effect"] = fxcat.resolve(L["last_effect"])[0]
    if old and old.lower() != name.lower():             # say so only if the name really changed
        L["upgrade_note"] = {"old": old, "new": name}
        return L["upgrade_note"]
    return None


# --------------------------------------------------------------------------- the engine
class FxEngine:
    def __init__(self, L: dict, hub=None, *, clock=time.monotonic, wall=time.localtime):
        self.L, self.hub, self.clock, self.wall = L, hub, clock, wall
        migrate(L)
        self.preview: dict | None = None
        self.preview_at = 0.0
        self.pulses = collections.deque(maxlen=8)
        self.health_fn = None                           # () -> "good" | "warn" | "bad" | "none"
        self.audio = None
        self.screen = None
        self.fake_audio = False
        self._audio_off_at = None
        self._screen_off_at = None
        self._space_sig = None
        self._space = None
        self.phase = 0.0
        self.last: float | None = None
        self.cur: dict | None = None
        self.fade: dict | None = None                   # {"state", "phase", "start"} of the effect fading out
        self.smooth: dict = {}
        self.temps: dict = {}
        self.loads: dict = {}

    # ---------------------------------------------------------------- state
    def state(self) -> dict:
        if self.preview is not None and self.clock() - self.preview_at > 120:
            self.preview = None                         # a preview left behind (window closed): go back
        return self.preview if self.preview is not None else self.L["state"]

    def set_state(self, patch: dict) -> dict:
        """Apply and save. Settings are remembered per effect."""
        patch = dict(patch or {})
        cur = self.L["state"]
        name = fxcat.resolve(patch.get("effect") or cur.get("effect"))[0]
        if fxpal.clean_custom(patch.get("custom")):
            self.L["custom_palette"] = fxpal.clean_custom(patch["custom"])
        saved = (self.L.setdefault("fx", {}).get(name) or {}) if name != cur.get("effect") else per_effect(cur)
        st = build_state(name, saved, patch, cur)
        self.L["state"] = st
        self.L["fx"][name] = per_effect(st)
        self.preview = None
        return st

    def set_preview(self, patch: dict | None) -> dict | None:
        """Try an effect on the real lights without saving it (the Hub). None = back to the saved one."""
        if patch is None:
            self.preview = None
            return None
        cur = self.preview or self.L["state"]
        name = fxcat.resolve(patch.get("effect") or cur.get("effect"))[0]
        saved = self.L.get("fx", {}).get(name) if name != cur.get("effect") else per_effect(cur)
        self.preview = build_state(name, saved, patch, cur)
        self.preview_at = self.clock()
        return self.preview

    def pulse(self):
        """Something happened (a check finished, a setting changed): Energy Shield sends out a ripple."""
        self.pulses.append(self.clock())

    # ---------------------------------------------------------------- inputs
    def _inputs(self, name: str, now: float) -> dict:
        e = fxcat.BY_NAME[name]
        out: dict = {"pulses": [now - p for p in self.pulses if now - p < 8]}
        hub = self.hub
        if hub is not None:
            k = 1 - math.exp(-0.05 / 1.5)
            for key, fn, store in (("CPU", "cpu_temp", self.temps), ("GPU", "gpu_temp", self.temps),
                                   ("CPU", "cpu_load", self.loads), ("GPU", "gpu_load", self.loads)):
                try:
                    s = getattr(hub, fn)()
                    v = None if s is None or s.value is None else float(s.value)
                except Exception:  # noqa: BLE001
                    v = None
                if v is None:
                    continue
                if store is self.loads:
                    v /= 100.0
                store[key] = v if key not in store else store[key] + (v - store[key]) * k   # eased, never jumpy
        out["temp"], out["load"] = dict(self.temps), dict(self.loads)
        state = "none"
        if self.health_fn:
            try:
                state = self.health_fn() or "none"
            except Exception:  # noqa: BLE001
                state = "none"
        out["health"] = HEALTH_RGB.get(state, HEALTH_RGB["none"])
        # music and screen capture only run while an effect needs them
        if e["music"]:
            self._audio_off_at = None
            if self.audio is None:
                from . import audiocap
                self.audio = audiocap.Capture()
            if self.fake_audio:
                if not hasattr(self, "_fake"):
                    from . import audiocap
                    self._fake, self._fake_an = audiocap.FakeSource(), audiocap.Analyser()
                self._fake_an.feed(self._fake.read(0.02), now)
                out["audio"] = self._fake_an.snapshot()
            else:
                self.audio.start()
                out["audio"] = self.audio.snapshot()
        elif self.audio is not None and self.audio.running:
            self._audio_off_at = self._audio_off_at or now
            if now - self._audio_off_at > 2:
                self.audio.stop()
        if e["screen"]:
            self._screen_off_at = None
            if self.screen is None:
                from . import screencap
                self.screen = screencap.Capture()
            self.screen.start()
            out["screen"] = self.screen.img
        elif self.screen is not None and self.screen.running:
            self._screen_off_at = self._screen_off_at or now
            if now - self._screen_off_at > 2:
                self.screen.stop()
        return out

    def notes(self) -> list[str]:
        """Plain words about the live inputs (shown in the Hub)."""
        out = []
        if self.audio is not None and self.audio.error:
            out.append(self.audio.error)
        if self.screen is not None:
            if self.screen.error:
                out.append(self.screen.error)
            elif self.screen.paused:
                out.append("Screen Ambient is paused: the screen is showing protected video, or is all black.")
        return out

    # ---------------------------------------------------------------- space
    def space(self, devices: list[dict]):
        sig = repr([(d["key"], d.get("type"), d.get("cap"), [(z["name"], z.get("leds"), z.get("per"), z.get("mount"),
                                                               bool(z.get("unconfirmed"))) for z in d.get("zones") or []])
                    for d in devices]) + repr(self.L.get("space"))
        if sig != self._space_sig:
            ps = fxspace.pieces(devices, self.L.get("space"))
            sp = fxspace.Space(ps)
            self._space = (sp, self._samples(sp))
            self._space_sig = sig
            self.smooth.clear()
        return self._space[0]

    @staticmethod
    def _samples(sp):
        """For LEDs of few-LED devices: 6 extra points round each one, sharing the main space's scale."""
        idx = np.where(sp.few)[0]
        if not len(idx):
            return None
        big = fxspace.Space.__new__(fxspace.Space)
        big.__dict__.update(sp.__dict__)
        reps = np.repeat(idx, len(FEW_OFFSETS))
        off = np.tile(FEW_OFFSETS, (len(idx), 1))
        for name, col in (("x", 0), ("y", 1), ("z", 2)):
            setattr(big, name, np.concatenate([getattr(sp, name), getattr(sp, name)[reps] + off[:, col]]))
        for name in ("a", "fi", "ring", "cx", "cy", "cz", "few"):
            v = getattr(sp, name)
            setattr(big, name, np.concatenate([v, v[reps]]))
        big.n = len(big.x)
        d = np.sqrt((big.x - fxspace.CPU[0]) ** 2 + (big.y - fxspace.CPU[1]) ** 2 + (big.z - fxspace.CPU[2]) ** 2)
        d0 = np.sqrt((sp.x - fxspace.CPU[0]) ** 2 + (sp.y - fxspace.CPU[1]) ** 2 + (sp.z - fxspace.CPU[2]) ** 2)
        big.r = d / max(1e-6, float(d0.max()))
        return big, idx

    # ---------------------------------------------------------------- one frame
    def colours(self, st: dict, phase: float, now_wall, inputs: dict) -> np.ndarray:
        """Effect colours 0..1 for every LED (few-LED devices averaged over their patch)."""
        sp, extra = self._space
        name = st["effect"]
        settings = {k: v for k, v in st.items() if k not in ("effect", "brightness")}
        kw = {"wall_hour": now_wall.tm_hour + now_wall.tm_min / 60 + now_wall.tm_sec / 3600, "inputs": inputs,
              "c1": st.get("color", "#00c8ff"), "c2": st.get("color2", "#ff00a0"), "custom": self.L.get("custom_palette")}
        if extra is None:
            out = fxlib.render(name, sp, phase, settings, **kw)
        else:
            big, idx = extra
            cols = fxlib.render(name, big, phase, settings, **kw)
            out = cols[:sp.n].copy()
            k = len(FEW_OFFSETS)
            patch = cols[sp.n:].reshape(len(idx), k, 3)
            out[idx] = (out[idx] + patch.sum(axis=1)) / (k + 1)
        if name == "Custom Paint":
            out = self._paint(sp, out)
        return out

    def _paint(self, sp, out):
        paint = self.L.get("paint") or {}
        if not paint:
            return out
        i = 0
        for p in sp.pieces:
            design = paint.get(p["id"]) or {}
            for k in range(p["count"]):
                hx = design.get(str(k))
                if hx:
                    out[i] = fxpal.hex_rgb(hx)
                i += 1
        return out

    def frame(self, devices: list[dict], dev_settings) -> dict:
        """devices: the switched-on devices (device_list() shape). dev_settings(key) -> that device's settings.
        Returns {(key, zone): {led index: (r, g, b)}} ready to send."""
        now = self.clock()
        dt = 0.0 if self.last is None else min(0.25, max(0.0, now - self.last))
        self.last = now
        sp = self.space(devices)
        if sp.n == 0:
            return {}
        st = self.state()
        if self.cur is not None and (self.cur["effect"] != st["effect"] or self.cur.get("palette") != st.get("palette")):
            self.fade = {"state": self.cur, "phase": self.phase, "start": now}
            self.phase = 0.0 if self.cur["effect"] != st["effect"] else self.phase
        self.cur = st
        self.phase += dt * float(st.get("speed", 1.0))
        wall = self.wall()
        cols = self.colours(st, self.phase, wall, self._inputs(st["effect"], now))
        if self.fade:
            k = (now - self.fade["start"]) / FADE
            if k >= 1:
                self.fade = None
            else:
                fs = self.fade["state"]
                self.fade["phase"] += dt * float(fs.get("speed", 1.0))
                old = self.colours(fs, self.fade["phase"], wall, self._inputs(fs["effect"], now))
                k = k * k * (3 - 2 * k)
                cols = old * (1 - k) + cols * k
        bright = float(st.get("brightness", 1.0))
        flashing = st["effect"] in fxcat.FLASHING
        out: dict = {}
        i = 0
        by_key = {d["key"]: d for d in devices}
        slices: dict[str, list] = collections.defaultdict(list)
        for p in sp.pieces:
            slices[p["key"]].append((p, i))
            i += p["count"]
        for key, parts in slices.items():
            d = by_key.get(key) or {"key": key}
            ds = dev_settings(key) or {}
            idx = np.concatenate([np.arange(s, s + p["count"]) for p, s in parts])
            v = cols[idx].copy()
            # honest output (3.19): a device that can only show one colour gets one colour (the average of the
            # effect over it), and so does a fan-hub channel nobody has set up yet
            if d.get("cap") == "whole":
                v[:] = v.mean(axis=0)
            else:
                j = 0
                for p, _s in parts:
                    if p.get("single"):
                        v[j:j + p["count"]] = v[j:j + p["count"]].mean(axis=0)
                    j += p["count"]
            v = v * bright * float(ds.get("brightness", 1.0))
            rate = rate_for(d)
            few = int(sum(p["count"] for p, _ in parts)) <= 4
            tau = 0.5 / rate if flashing else max(0.5 / rate, 0.12 if few else 0.0)
            prev = self.smooth.get(key)
            if prev is not None and prev.shape == v.shape and dt > 0:
                a = 1 - math.exp(-dt / tau)
                v = prev + (v - prev) * a
            self.smooth[key] = v
            g = apply_gamma(np.clip(v, 0, 1), gamma_for(d, ds.get("gamma")))
            q = np.rint(g * 255).astype(int).tolist()
            j = 0
            for p, _s in parts:
                dest = out.setdefault((key, p["zone"]), {})
                n = p["count"]
                dest.update(zip(range(p["start"], p["start"] + n), map(tuple, q[j:j + n])))
                j += n
        return out
