"""RigLab's own OpenRGB SDK client (replaces the GPL openrgb-python package). Tested against a small fake
OpenRGB server that speaks the same packets."""
import socket
import struct
import threading

import pytest

from riglab.core import orgb


def s(text):
    b = text.encode() + b"\x00"
    return struct.pack("<H", len(b)) + b


def controller(name, ztype=1, leds=3, version=3, modes=("Direct", "Static", "Breathing")):
    d = struct.pack("<i", 5) + s(name) + (s("SteelSeries") if version >= 1 else b"") + s("desc") + s("1.0") + s("SN") + s("HID: x")
    d += struct.pack("<Hi", len(modes), 1)
    for i, m in enumerate(modes):
        d += s(m) + struct.pack("<iIII", i, 0, 0, 0)
        if version >= 3:
            d += struct.pack("<II", 0, 100)
        d += struct.pack("<III", 0, 0, 0)
        if version >= 3:
            d += struct.pack("<I", 100)
        d += struct.pack("<IIH", 0, 1, 1) + bytes((255, 0, 0, 0))
    d += struct.pack("<H", 1) + s("Keyboard") + struct.pack("<iIIIH", ztype, 0, 60, leds, 4) + b"\x00" * 4
    d += struct.pack("<H", leds) + b"".join(s(f"Key {i}") + struct.pack("<I", i) for i in range(leds))
    d += struct.pack("<H", leds) + bytes((0, 0, 0, 0)) * leds
    return struct.pack("<I", len(d) + 4) + d


class FakeServer:
    def __init__(self, devices, server_version=4, answer_version=True):
        self.devices, self.server_version, self.answer_version = devices, server_version, answer_version
        self.got = []
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def send(self, c, dev, pkt, data):
        c.sendall(b"ORGB" + struct.pack("<III", dev, pkt, len(data)) + data)

    def serve(self):
        c, _ = self.sock.accept()
        while True:
            h = b""
            while len(h) < 16:
                x = c.recv(16 - len(h))
                if not x:
                    return
                h += x
            magic, dev, pkt, size = struct.unpack("<4sIII", h)
            data = b""
            while len(data) < size:
                data += c.recv(size - len(data))
            self.got.append((dev, pkt, data))
            if pkt == orgb.REQUEST_PROTOCOL_VERSION and self.answer_version:
                self.send(c, 0, pkt, struct.pack("<I", self.server_version))
            elif pkt == orgb.REQUEST_CONTROLLER_COUNT:
                self.send(c, 0, orgb.DEVICE_LIST_UPDATED, b"")      # an unprompted notice in between
                self.send(c, 0, pkt, struct.pack("<I", len(self.devices)))
            elif pkt == orgb.REQUEST_CONTROLLER_DATA:
                v = struct.unpack("<I", data)[0] if data else 0
                self.send(c, dev, pkt, self.devices[dev](v))


def test_reads_devices_zones_modes_and_speaks_version_3():
    srv = FakeServer([lambda v: controller("SteelSeries Apex 3", version=v), lambda v: controller("Logitech G560", ztype=0, leds=4, version=v)])
    c = orgb.OpenRGBClient("127.0.0.1", srv.port, name="RigLab")
    assert c.version == 3                                       # server speaks 4, RigLab asks for 3
    assert [d.name for d in c.devices] == ["SteelSeries Apex 3", "Logitech G560"]
    kb = c.devices[0]
    assert str(kb.type) == "DeviceType.KEYBOARD" and kb.metadata.vendor == "SteelSeries"
    assert [m.name for m in kb.modes] == ["Direct", "Static", "Breathing"] and kb.active_mode == 1
    z = kb.zones[0]
    assert (z.name, len(z.leds), z.leds_min, z.leds_max, z.data.leds_max) == ("Keyboard", 3, 0, 60, 60)
    assert len(kb.leds) == 3 and len(c.devices[1].leds) == 4
    assert any(p == orgb.SET_CLIENT_NAME and d == b"RigLab\x00" for _, p, d in srv.got)


def test_sends_colours_and_modes():
    srv = FakeServer([lambda v: controller("Apex", version=v)])
    c = orgb.OpenRGBClient("127.0.0.1", srv.port)
    kb = c.devices[0]
    kb.set_colors([orgb.RGBColor(255, 0, 0), orgb.RGBColor(0, 255, 0), orgb.RGBColor(0, 0, 255)], fast=True)
    kb.set_mode("direct")
    kb.set_color(orgb.RGBColor(1, 2, 3))
    import time
    time.sleep(0.2)
    leds = [d for _, p, d in srv.got if p == orgb.RGBCONTROLLER_UPDATELEDS]
    assert leds[0] == struct.pack("<IH", 4 + 2 + 12, 3) + bytes((255, 0, 0, 0, 0, 255, 0, 0, 0, 0, 255, 0))
    assert leds[1][6:10] == bytes((1, 2, 3, 0)) and len(leds[1]) == 6 + 12
    mode = [d for _, p, d in srv.got if p == orgb.RGBCONTROLLER_UPDATEMODE][0]
    assert struct.unpack_from("<Ii", mode) == (len(mode), 0) and b"Direct\x00" in mode
    with pytest.raises(orgb.OpenRGBError):
        kb.set_mode("Rainbow nonsense")


def test_old_server_that_never_answers_the_version_question():
    srv = FakeServer([lambda v: controller("Old RAM", version=v)], answer_version=False)
    c = orgb.OpenRGBClient("127.0.0.1", srv.port)
    assert c.version == 0 and c.devices[0].name == "Old RAM" and c.devices[0].metadata.vendor == ""


def test_broken_data_is_an_error_not_a_crash():
    with pytest.raises(orgb.OpenRGBError):
        orgb.Device.parse(None, 0, b"\x10\x00\x00\x00\x05\x00", 3)


def test_no_gpl_rgb_library_is_used():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    req = (root / "requirements.txt").read_text()
    assert "openrgb-python" not in req
    for f in (root / "riglab").rglob("*.py"):
        t = f.read_text(encoding="utf-8")
        assert "from openrgb" not in t and "import openrgb" not in t, f
