"""Logitech HID++ 2.0 lighting (used for the Logitech G560) - clean-room, from public documentation only.

Sources (details and links in docs/DEVICES.md):
  * HID++ 2.0 protocol description (Logitech's published HID++ 2.0 documents, as mirrored in the public
    "cpg-docs" HID++ 2.0 notes): report 0x10 = 7-byte short message, 0x11 = 20-byte long message; byte 1 device
    index (0xFF = the device on this USB connection), byte 2 feature index, byte 3 = function << 4 | software id,
    then parameters. Feature index 0 is always IRoot; IRoot function 0 (getFeature) turns a feature ID into the
    device's index for it. A reply with feature index 0xFF is an error.
  * Feature 0x8070 "Color LED Effects": function 0 getInfo (byte 0 = number of zones), function 2
    getZoneEffectInfo(zone, effect index) -> effect ID, function 3 setZoneEffect(zone, effect index, effect
    parameters). Effect ID 0x0001 = fixed colour. (Feature list: Solaar's public feature table; function numbers
    and the fixed-colour layout: public write-ups of the Linux kernel's 0x8070 support and of OpenLogi.)

Status: EXPERIMENTAL. Feature discovery is read-only and safe. Setting colours follows the documents above but has
not been checked on a real G560 yet - tools/device_probe.py does that check (see docs/DEVICES.md).
"""
from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger(__name__)

SHORT, LONG = 0x10, 0x11
SHORT_LEN, LONG_LEN = 7, 20
DEVICE_INDEX = 0xFF
SW_ID = 0x0A                       # any 1..15: lets us recognise our own replies
F_ROOT = 0x0000
F_COLOR_LED_EFFECTS = 0x8070
EFFECT_FIXED = 0x0001
VENDOR_PAGES = (0xFF43, 0xFF00)    # HID++ lives on a vendor-defined usage page


class HidppError(Exception):
    pass


def pick_interface(infos: list[dict]) -> dict | None:
    """The HID interface that carries HID++ (vendor usage page). None if the device isn't plugged in."""
    for page in VENDOR_PAGES:
        for i in infos:
            if i.get("usage_page") == page:
                return i
    return None


def build(feature_index: int, function: int, params: bytes = b"", long: bool | None = None) -> bytes:
    if long is None:
        long = len(params) > SHORT_LEN - 4
    n = LONG_LEN if long else SHORT_LEN
    if len(params) > n - 4:
        raise ValueError("too many parameters")
    msg = bytes([LONG if long else SHORT, DEVICE_INDEX, feature_index & 0xFF, ((function & 0x0F) << 4) | SW_ID]) + params
    return msg + bytes(n - len(msg))


def parse(reply: bytes, feature_index: int, function: int) -> bytes | None:
    """Parameters of our reply, None for an unrelated message, HidppError for an error reply."""
    if len(reply) < 4 or reply[0] not in (SHORT, LONG) or reply[1] != DEVICE_INDEX:
        return None
    if reply[2] == 0xFF and reply[3] == feature_index and (reply[4] >> 4) == function:
        raise HidppError(f"device error {reply[5]:#04x} (feature {feature_index}, function {function})")
    if reply[2] == feature_index and reply[3] == (((function & 0x0F) << 4) | SW_ID):
        return bytes(reply[4:])
    return None


class Transport:
    def __init__(self, path: bytes):
        import hid
        self.d = hid.device()
        self.d.open_path(path)
        self.lock = threading.Lock()

    def request(self, feature_index: int, function: int, params: bytes = b"", timeout_ms: int = 500) -> bytes:
        msg = build(feature_index, function, params)
        with self.lock:
            self.d.write(msg)
            end = time.time() + timeout_ms / 1000
            while time.time() < end:
                r = self.d.read(64, max(1, int((end - time.time()) * 1000)))
                if not r:
                    continue
                got = parse(bytes(r), feature_index, function)
                if got is not None:
                    return got
        raise HidppError("no reply")

    def close(self):
        try:
            self.d.close()
        except Exception:  # noqa: BLE001
            pass


class _Mode:
    def __init__(self, name):
        self.name = name


class _Zone:
    def __init__(self, idx, name):
        self.idx, self.name = idx, name
        self.leds = [0]                 # each 0x8070 zone is one colour
        self.leds_min = self.leds_max = 1

    def resize(self, n):
        pass


class HidppLighting:
    """Looks like an OpenRGB device to the lighting engine: name, zones, modes, set_colors."""

    native = True
    type = "DeviceType.SPEAKER"
    metadata = None

    def __init__(self, name: str, info: dict, transport_factory=Transport):
        self.name, self.info = name, info
        self.factory = transport_factory
        self.t = None
        self.feature = None
        self.fixed: dict[int, int] = {}          # zone -> effect index of "fixed colour"
        self.zones: list[_Zone] = []
        self.modes = [_Mode("Direct")]
        self.active_mode = 0
        self.error: str | None = None
        self.last: dict[int, tuple] = {}

    @property
    def leds(self):
        return [0] * len(self.zones)

    def handles(self, openrgb_name: str) -> bool:
        return self.name.split()[-1].lower() in (openrgb_name or "").lower()

    def status(self) -> str:
        return "open" if self.t else (self.error or "closed")

    def open(self):
        self.t = self.factory(self.info["path"])
        idx = self.t.request(0, 0, bytes([F_COLOR_LED_EFFECTS >> 8, F_COLOR_LED_EFFECTS & 0xFF]))[0]
        if idx == 0:
            self.close()
            raise HidppError("this device doesn't offer the Color LED Effects feature (0x8070)")
        self.feature = idx
        zones = self.t.request(idx, 0)[0]
        self.zones, self.fixed = [], {}
        for z in range(zones):
            for e in range(16):                         # find the "fixed colour" effect in this zone's list
                try:
                    r = self.t.request(idx, 2, bytes([z, e]))
                except HidppError:
                    break
                if int.from_bytes(r[2:4], "big") == EFFECT_FIXED:
                    self.fixed[z] = e
                    break
            if z in self.fixed:
                self.zones.append(_Zone(z, f"Zone {z + 1}"))
        if not self.zones:
            self.close()
            raise HidppError("no zone offers a fixed colour")

    def set_mode(self, _name):
        pass

    def set_color(self, c):
        self.set_colors([c] * len(self.zones))

    def set_colors(self, colours, fast=True):
        if not self.t:
            self.open()
        for z, c in zip(self.zones, colours):
            rgb = (c.red, c.green, c.blue) if hasattr(c, "red") else tuple(c)
            if self.last.get(z.idx) == rgb:
                continue
            # zone, effect index, effect parameters (colour first, rest zero), then the persistence byte.
            # 0x01 is our reading of the public notes for "this session only, don't save to the device";
            # tools/device_probe.py checks this on the real speaker before the driver leaves "experimental".
            params = bytes([z.idx, self.fixed[z.idx], *rgb]) + bytes(8) + bytes([0x01])
            self.t.request(self.feature, 3, params)
            self.last[z.idx] = rgb

    def close(self, hand_back: bool = True):
        if self.t:
            self.t.close()
        self.t = None
        self.last.clear()
