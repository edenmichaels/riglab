"""RigLab's own client for the OpenRGB SDK network protocol (replaces the openrgb-python package, 3.13).

Why: openrgb-python is GPL-3.0, and importing it into RigLab would make RigLab itself GPL - not allowed for
closed-source software you sell. OpenRGB itself stays a separate program (it runs on its own and RigLab talks to
it over a local network socket, which the GPL allows). This module was written from OpenRGB's public protocol
description only - no GPL code - and implements just what RigLab needs:

  connect + name, protocol version handshake, device list (count + controller data), resize a zone,
  set a mode by name (UPDATEMODE), switch to custom/direct (SETCUSTOMMODE), send LED colours (UPDATELEDS),
  and the "device list changed" notice the server sends by itself.

The objects look like the ones lighting.py already uses (client.devices, device.zones, z.leds, set_colors...).
Everything is little-endian. Packet: "ORGB" + u32 device index + u32 packet id + u32 payload size + payload.
"""
from __future__ import annotations

import socket
import struct
import threading
import time
from dataclasses import dataclass, field

MAGIC = b"ORGB"
HEADER = struct.Struct("<4sIII")
PROTOCOL = 3                 # the version RigLab speaks (OpenRGB 0.7+ servers; newer servers talk down to it)

REQUEST_CONTROLLER_COUNT = 0
REQUEST_CONTROLLER_DATA = 1
REQUEST_PROTOCOL_VERSION = 40
SET_CLIENT_NAME = 50
DEVICE_LIST_UPDATED = 100
REQUEST_RESCAN_DEVICES = 140
RGBCONTROLLER_RESIZEZONE = 1000
RGBCONTROLLER_UPDATELEDS = 1050
RGBCONTROLLER_SETCUSTOMMODE = 1100
RGBCONTROLLER_UPDATEMODE = 1101

DEVICE_TYPES = ["MOTHERBOARD", "DRAM", "GPU", "COOLER", "LEDSTRIP", "KEYBOARD", "MOUSE", "MOUSEMAT", "HEADSET",
                "HEADSET_STAND", "GAMEPAD", "LIGHT", "SPEAKER", "VIRTUAL", "STORAGE", "CASE", "MICROPHONE",
                "ACCESSORY", "KEYPAD", "LAPTOP", "MONITOR"]


class OpenRGBError(Exception):
    pass


@dataclass
class RGBColor:
    red: int = 0
    green: int = 0
    blue: int = 0

    def pack(self) -> bytes:
        return bytes((self.red & 255, self.green & 255, self.blue & 255, 0))


class DeviceType:
    """Prints like openrgb-python's enum ("DeviceType.KEYBOARD"), which lighting.py shows in the UI."""

    def __init__(self, n: int):
        self.value = n
        self.name = DEVICE_TYPES[n] if 0 <= n < len(DEVICE_TYPES) else "UNKNOWN"

    def __str__(self):
        return "DeviceType." + self.name

    __repr__ = __str__


# ------------------------------------------------------------------ reading and writing packet data
class Reader:
    def __init__(self, data: bytes):
        self.d, self.i = data, 0

    def take(self, fmt: str):
        s = struct.calcsize(fmt)
        if self.i + s > len(self.d):
            raise OpenRGBError("controller data ended early")
        v = struct.unpack_from("<" + fmt, self.d, self.i)
        self.i += s
        return v[0] if len(v) == 1 else v

    def string(self) -> str:
        n = self.take("H")
        raw = self.d[self.i:self.i + n]
        if len(raw) != n:
            raise OpenRGBError("controller data ended early")
        self.i += n
        return raw.rstrip(b"\x00").decode("utf-8", "replace")


def pack_string(s: str) -> bytes:
    b = s.encode("utf-8") + b"\x00"
    return struct.pack("<H", len(b)) + b


@dataclass
class ModeData:
    id: int
    name: str
    value: int = 0
    flags: int = 0
    speed_min: int = 0
    speed_max: int = 0
    brightness_min: int = 0
    brightness_max: int = 0
    colors_min: int = 0
    colors_max: int = 0
    speed: int = 0
    brightness: int = 0
    direction: int = 0
    color_mode: int = 0
    colors: list = field(default_factory=list)

    def pack(self, version: int) -> bytes:
        out = pack_string(self.name) + struct.pack("<iIII", self.value, self.flags, self.speed_min, self.speed_max)
        if version >= 3:
            out += struct.pack("<II", self.brightness_min, self.brightness_max)
        out += struct.pack("<III", self.colors_min, self.colors_max, self.speed)
        if version >= 3:
            out += struct.pack("<I", self.brightness)
        out += struct.pack("<IIH", self.direction, self.color_mode, len(self.colors))
        out += b"".join(c.pack() for c in self.colors)
        return out


class _ZoneData:
    def __init__(self, leds_min, leds_max):
        self.leds_min, self.leds_max = leds_min, leds_max


class Zone:
    def __init__(self, device, idx, name, ztype, leds_min, leds_max, count):
        self.device, self.id, self.name, self.type = device, idx, name, ztype
        self.leds_min, self.leds_max = leds_min, leds_max
        self.data = _ZoneData(leds_min, leds_max)
        self.leds = [None] * count

    def resize(self, n: int):
        self.device._client._send(self.device.id, RGBCONTROLLER_RESIZEZONE, struct.pack("<ii", self.id, int(n)))
        self.device._client.update()


class Metadata:
    def __init__(self, vendor="", description="", version="", serial="", location=""):
        self.vendor, self.description, self.version, self.serial, self.location = vendor, description, version, serial, location


class Device:
    def __init__(self, client, idx: int):
        self._client, self.id = client, idx
        self.name = ""
        self.type = DeviceType(-1)
        self.metadata = Metadata()
        self.modes: list[ModeData] = []
        self.active_mode = 0
        self.zones: list[Zone] = []
        self.leds: list = []
        self.colors: list[RGBColor] = []

    @classmethod
    def parse(cls, client, idx: int, data: bytes, version: int) -> "Device":
        r = Reader(data)
        r.take("I")                                       # data size
        d = cls(client, idx)
        d.type = DeviceType(r.take("i"))
        d.name = r.string()
        vendor = r.string() if version >= 1 else ""
        d.metadata = Metadata(vendor, r.string(), r.string(), r.string(), r.string())
        n_modes = r.take("H")
        d.active_mode = r.take("i")
        for mi in range(n_modes):
            m = ModeData(mi, r.string())
            m.value, m.flags, m.speed_min, m.speed_max = r.take("iIII")
            if version >= 3:
                m.brightness_min, m.brightness_max = r.take("II")
            m.colors_min, m.colors_max, m.speed = r.take("III")
            if version >= 3:
                m.brightness = r.take("I")
            m.direction, m.color_mode = r.take("II")
            m.colors = [RGBColor(*r.take("BBBB")[:3]) for _ in range(r.take("H"))]
            d.modes.append(m)
        for zi in range(r.take("H")):
            name = r.string()
            ztype, lo, hi, count = r.take("iIII")
            mlen = r.take("H")
            if mlen:
                r.i += mlen                                # LED matrix map: not needed (RigLab uses its own layout)
            d.zones.append(Zone(d, zi, name, ztype, lo, hi, count))
        leds = []
        for _ in range(r.take("H")):
            leds.append(r.string())
            r.take("I")                                    # LED value (unused)
        d.leds = leds
        d.colors = [RGBColor(*r.take("BBBB")[:3]) for _ in range(r.take("H"))]
        if d.active_mode >= len(d.modes):
            d.active_mode = 0
        return d

    # ---------------------------------------------------------------- commands
    def set_mode(self, name):
        m = name if isinstance(name, ModeData) else next((x for x in self.modes if x.name.lower() == str(name).lower()), None)
        if m is None:
            raise OpenRGBError(f"{self.name} has no mode called {name!r}")
        body = struct.pack("<i", m.id) + m.pack(self._client.version)
        self._client._send(self.id, RGBCONTROLLER_UPDATEMODE, struct.pack("<I", len(body) + 4) + body)
        self.active_mode = m.id

    def set_custom_mode(self):
        self._client._send(self.id, RGBCONTROLLER_SETCUSTOMMODE, b"")

    def set_color(self, color: RGBColor, fast: bool = False):
        """Whole device one colour."""
        self.set_colors([color] * max(1, len(self.leds)), fast=fast)

    def set_colors(self, colors, fast: bool = False):
        cols = list(colors)
        body = struct.pack("<H", len(cols)) + b"".join(c.pack() for c in cols)
        self._client._send(self.id, RGBCONTROLLER_UPDATELEDS, struct.pack("<I", len(body) + 4) + body)
        if not fast:
            self.colors = cols


class OpenRGBClient:
    """client = OpenRGBClient("127.0.0.1", 6743, name="RigLab"); client.devices; client.update()"""

    def __init__(self, address: str = "127.0.0.1", port: int = 6742, name: str = "RigLab", protocol_version: int | None = None,
                 timeout: float = 5.0):
        self.address, self.port, self.name, self.timeout = address, port, name, timeout
        self.lock = threading.RLock()
        self.sock = socket.create_connection((address, port), timeout=timeout)
        self.sock.settimeout(timeout)
        self.list_changed = False
        want = PROTOCOL if protocol_version is None else min(PROTOCOL, int(protocol_version))
        self.version = self._negotiate(want)
        self._send(0, SET_CLIENT_NAME, name.encode("utf-8") + b"\x00")
        self.devices: list[Device] = []
        self.update()

    # ---------------------------------------------------------------- plumbing
    def _send(self, dev: int, pkt: int, payload: bytes = b""):
        with self.lock:
            self.sock.sendall(HEADER.pack(MAGIC, dev, pkt, len(payload)) + payload)

    def _recv_exact(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise OpenRGBError("the lighting service closed the connection")
            buf += chunk
        return buf

    def _read(self, want_pkt: int) -> bytes:
        """Wait for the reply to want_pkt; notices the server sends by itself (device list changed) are noted."""
        deadline = time.monotonic() + self.timeout
        while True:
            if time.monotonic() > deadline:
                raise OpenRGBError("the lighting service didn't answer")
            magic, _dev, pkt, size = HEADER.unpack(self._recv_exact(HEADER.size))
            if magic != MAGIC:
                raise OpenRGBError("not an OpenRGB server")
            data = self._recv_exact(size) if size else b""
            if pkt == DEVICE_LIST_UPDATED:
                self.list_changed = True
                if want_pkt == DEVICE_LIST_UPDATED:
                    return data
                continue
            if pkt == want_pkt:
                return data

    def _negotiate(self, want: int) -> int:
        """Ask the server's protocol version. Very old servers don't answer this at all: then use version 0."""
        with self.lock:
            self._send(0, REQUEST_PROTOCOL_VERSION, struct.pack("<I", want))
            old = self.sock.gettimeout()
            self.sock.settimeout(1.0)
            try:
                server = struct.unpack("<I", self._read(REQUEST_PROTOCOL_VERSION)[:4])[0]
            except (socket.timeout, OpenRGBError, struct.error):
                server = 0
            finally:
                self.sock.settimeout(old)
            return min(want, server)

    # ---------------------------------------------------------------- public
    def update(self):
        """Fetch the device list again (devices the service has found since the last look appear here)."""
        with self.lock:
            self._send(0, REQUEST_CONTROLLER_COUNT)
            count = struct.unpack("<I", self._read(REQUEST_CONTROLLER_COUNT)[:4])[0]
            devs = []
            for i in range(count):
                self._send(i, REQUEST_CONTROLLER_DATA, struct.pack("<I", self.version) if self.version else b"")
                devs.append(Device.parse(self, i, self._read(REQUEST_CONTROLLER_DATA), self.version))
            self.devices = devs
            self.list_changed = False
            return devs

    def controller(self, i: int) -> "Device":
        """Read one device again (its colours as the lighting service holds them right now) - used to check that
        what RigLab sent really arrived."""
        with self.lock:
            self._send(i, REQUEST_CONTROLLER_DATA, struct.pack("<I", self.version) if self.version else b"")
            return Device.parse(self, i, self._read(REQUEST_CONTROLLER_DATA), self.version)

    def rescan(self):
        """Ask the service to look for hardware again (newer OpenRGB only; RigLab also restarts it when needed)."""
        self._send(0, REQUEST_RESCAN_DEVICES)

    def disconnect(self):
        try:
            self.sock.close()
        except OSError:
            pass
