"""3.14: OpenRGB and PawnIO ship inside RigLab's installer; RigLab's own device drivers are clean-room."""
import re
import struct
import sys
import types
from pathlib import Path

import pytest

from riglab.core import bundled as B
from riglab.core import devices
from riglab.core.devices import hidpp

ROOT = Path(__file__).resolve().parents[1]
ISS = (ROOT / "installer" / "riglab.iss").read_text(encoding="utf-8")
BUILD = (ROOT / "installer" / "build.py").read_text(encoding="utf-8")
THIRD = (ROOT / "docs" / "THIRD-PARTY.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------ installer
def test_installer_offers_the_sensor_driver_ticked_and_explained():
    task = next(line for line in ISS.splitlines() if line.startswith('Name: "sensordriver"'))
    assert "unchecked" not in task                       # default: on
    assert "anti-cheat" in task and "FACEIT" in task and "later" in task
    assert "Check: not PawnIOInstalled" in task          # already installed: not offered, never reinstalled


def test_installer_runs_the_official_pawnio_installer_silently_after_checking_its_signature():
    assert "'-install -silent'" in ISS and "SignatureValid(Setup)" in ISS
    assert "Get-AuthenticodeSignature" in ISS and "Installing the sensor driver" in ISS
    assert "PawnIOByRigLab" in ISS and "(Code = 3010)" in ISS and "NeedRestart" in ISS


def test_uninstall_offers_to_remove_pawnio_only_if_riglab_installed_it_default_keep():
    i = ISS.index("Also remove the sensor driver")
    block = ISS[i - 600:i + 600]
    assert "PawnIOByRigLab" in block and "MB_DEFBUTTON2" in block and "'-uninstall -silent'" in block


def test_installer_keeps_lighting_service_local_only():
    assert 'dir=in action=block program=""{app}\\vendor\\openrgb\\OpenRGB.exe""' in ISS
    assert ISS.count("firewall delete rule") >= 2           # removed again on uninstall


def test_build_ships_official_unmodified_openrgb_with_licence_and_source_pointer():
    assert "B.OPENRGB_ZIP" in BUILD and "LICENSE-OpenRGB-GPL-2.0.txt" in BUILD and "RIGLAB-BUNDLED-VERSION.txt" in BUILD
    assert "copied exactly as released" in BUILD
    assert "winget" not in BUILD[BUILD.index("def openrgb"):BUILD.index("def pawnio")]
    wf = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "B.OPENRGB_SOURCE" in wf and "OpenRGB-*-source.tar.gz" in wf


def test_pawnio_is_only_bundled_when_allowed():
    assert 'os.environ.get("RIGLAB_BUNDLE_PAWNIO") != "1"' in BUILD
    assert "Valid" in BUILD[BUILD.index("def pawnio"):]


def test_docs_name_the_exact_versions_shipped():
    assert f"version {B.OPENRGB_VERSION}" in THIRD and B.OPENRGB_TAG in THIRD and B.OPENRGB_COMMIT in THIRD
    assert "PawnIO 2.2.0" in THIRD and "All rights reserved" in THIRD and "admin@namazso.eu" in THIRD
    assert (ROOT / "docs" / "PAWNIO-PERMISSION-EMAIL.md").exists()


# ------------------------------------------------------------------ managed OpenRGB
class _P:
    def __init__(self, pid, exe):
        self.info = {"name": "OpenRGB.exe", "pid": pid, "exe": exe}
        self.killed = False

    def terminate(self):
        self.killed = True

    def wait(self, t=None):
        pass


def _host(monkeypatch, tmp_path, procs, user_port_up=False):
    from riglab.core import lighting
    monkeypatch.setattr(lighting, "app_dir", lambda: tmp_path)
    monkeypatch.setattr(lighting, "vendor_dir", lambda: tmp_path / "vendor")
    fake = types.SimpleNamespace(process_iter=lambda attrs=None: procs, Process=lambda pid: next(p for p in procs if p.info["pid"] == pid))
    monkeypatch.setitem(sys.modules, "psutil", fake)
    monkeypatch.setattr(lighting, "_port_up", lambda port, timeout=0.5: user_port_up and port == B.OPENRGB_USER_PORT)
    return lighting.ManagedOpenRGB({"openrgb": {}})


def test_never_closes_the_users_own_openrgb(monkeypatch, tmp_path):
    theirs = _P(10, r"C:\Program Files\OpenRGB\OpenRGB.exe")
    h = _host(monkeypatch, tmp_path, [theirs])
    assert h.start() is False and h.status == "user_openrgb" and "Close OpenRGB" in h.error
    assert not theirs.killed


def test_uses_the_users_openrgb_if_its_server_is_on(monkeypatch, tmp_path):
    h = _host(monkeypatch, tmp_path, [_P(10, r"C:\OpenRGB\OpenRGB.exe")], user_port_up=True)
    assert h.start() is True and h.using_user_copy


def test_only_closes_a_stale_riglab_copy(monkeypatch, tmp_path):
    from riglab.core import lighting
    ours_path = tmp_path / "vendor" / "openrgb" / "OpenRGB.exe"
    stale = _P(11, str(ours_path))
    h = _host(monkeypatch, tmp_path, [stale])
    monkeypatch.setattr(lighting, "_norm", lambda p: str(p).lower())
    h._end_stale_copies()
    assert stale.killed


def test_restarts_after_a_crash_but_gives_up_after_too_many(monkeypatch, tmp_path):
    h = _host(monkeypatch, tmp_path, [])
    for i in range(h.MAX_RESTARTS):
        h.proc = types.SimpleNamespace(poll=lambda: 1, returncode=-1)
        assert h.crashed() and h.note_crash() is True
    h.proc = types.SimpleNamespace(poll=lambda: 1, returncode=-1)
    assert h.note_crash() is False and h.status == "error"
    h.reset_crashes()
    assert h.status == "stopped" and not h.crashes


def test_stopping_on_purpose_is_not_a_crash(monkeypatch, tmp_path):
    h = _host(monkeypatch, tmp_path, [])
    h.proc = types.SimpleNamespace(poll=lambda: 0, returncode=0, terminate=lambda: None, wait=lambda t=None: None)
    h.stop()
    assert not h.crashed()


def test_lighting_service_runs_hidden_on_its_own_port_and_settings():
    src = (ROOT / "riglab" / "core" / "lighting.py").read_text(encoding="utf-8")
    start = src[src.index("    def start(self, progress=None)"):src.index("    def stop(self):")]
    assert '"--server", "--server-port", str(self.port), "--config"' in start and "--gui" not in start
    assert "startupinfo=_hidden_startup()" in start and "creationflags=NOWIN" in start
    assert B.OPENRGB_PORT != B.OPENRGB_USER_PORT
    assert '"127.0.0.1"' in src[src.index("def connect(self)"):]


# ------------------------------------------------------------------ clean-room drivers
def test_no_openrgb_derived_code_in_riglab():
    assert not (ROOT / "riglab" / "core" / "native.py").exists()
    assert not (ROOT / "riglab" / "core" / "corsair_direct.py").exists()
    for p in (ROOT / "riglab" / "core" / "devices").glob("*.py"):
        s = p.read_text(encoding="utf-8")
        assert not re.search(r"(as used by|based on|taken from|copied from) OpenRGB", s, re.I), p
        assert not re.search(r"\w+Controller(Detect)?\.(cpp|h)\b|CorsairLightingNodeController", s), p


def test_own_drivers_are_off_unless_switched_on():
    info = [{"vendor_id": 0x046D, "product_string": "G560 Gaming Speaker", "usage_page": 0xFF43, "path": b"x"}]
    assert devices.find_devices(enabled=False, infos=info) == []
    got = devices.find_devices(enabled=True, infos=info)
    assert [d.name for d in got] == ["Logitech G560"] and got[0].handles("Logitech G560 Gaming Speaker")
    assert {s["name"]: s["state"] for s in devices.supported_list()}["SteelSeries Apex 3"] == "needs a USB recording"


def test_hidpp_messages():
    assert hidpp.build(0, 0, b"\x80\x70") == bytes([0x10, 0xFF, 0, 0x0A, 0x80, 0x70, 0])
    long = hidpp.build(3, 3, bytes(13))
    assert len(long) == 20 and long[0] == 0x11 and long[3] == 0x3A
    assert hidpp.parse(bytes([0x11, 0xFF, 3, 0x3A, 1, 2]), 3, 3) == bytes([1, 2])
    assert hidpp.parse(bytes([0x11, 0xFF, 4, 0x3A, 1]), 3, 3) is None           # someone else's reply
    with pytest.raises(hidpp.HidppError):
        hidpp.parse(bytes([0x11, 0xFF, 0xFF, 3, 0x3A, 0x05]), 3, 3)


class FakeG560:
    """Answers like a HID++ 2.0 device with feature 0x8070 at index 7, 2 zones, fixed colour at effect index 1."""

    def __init__(self, path):
        self.sent = []

    def request(self, fi, fn, params=b"", timeout_ms=500):
        self.sent.append((fi, fn, bytes(params)))
        if (fi, fn) == (0, 0):
            return bytes([7, 0, 0]) if params[:2] == b"\x80\x70" else bytes([0, 0, 0])
        if (fi, fn) == (7, 0):
            return bytes([2])
        if (fi, fn) == (7, 2):
            zone, eff = params[0], params[1]
            return bytes([zone, eff, 0, 1 if eff == 1 else 0])
        if (fi, fn) == (7, 3):
            return b""
        raise AssertionError((fi, fn))

    def close(self):
        pass


def test_g560_driver_discovers_and_sets_fixed_colours_without_saving():
    d = hidpp.HidppLighting("Logitech G560", {"path": b"p"}, transport_factory=FakeG560)
    d.open()
    assert d.feature == 7 and [z.idx for z in d.zones] == [0, 1] and d.fixed == {0: 1, 1: 1}
    d.set_colors([(255, 0, 0), (0, 0, 255)])
    sets = [p for fi, fn, p in d.t.sent if fn == 3]
    assert sets[0][:5] == bytes([0, 1, 255, 0, 0]) and sets[1][:5] == bytes([1, 1, 0, 0, 255]) and sets[0][-1] == 0x01
    d.set_colors([(255, 0, 0), (0, 0, 255)])                 # unchanged: nothing sent again
    assert len([1 for _, fn, _ in d.t.sent if fn == 3]) == 2


# ------------------------------------------------------------------ USB recording analyser
def _pcapng(frames):
    def block(t, body):
        body += b"\0" * (-len(body) % 4)
        n = len(body) + 12
        return struct.pack("<II", t, n) + body + struct.pack("<I", n)
    out = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    out += block(1, struct.pack("<HHI", 249, 0, 65535))
    for payload in frames:
        hdr = struct.pack("<HQIHBHHBBI", 27, 1, 0, 9, 0, 1, 3, 0x02, 1, len(payload))
        pkt = hdr + payload
        out += block(6, struct.pack("<IIIII", 0, 0, 0, len(pkt), len(pkt)) + pkt)
    return out


def test_capture_analyser_finds_the_colour_bytes(tmp_path, capsys):
    sys.path.insert(0, str(ROOT / "tools" / "usb_capture"))
    import analyse
    f = tmp_path / "c.pcapng"
    f.write_bytes(_pcapng([bytes([0x0E, 0x00, 0x05, 255, 0, 0, 9]), bytes([0x0E, 0x00, 0x05, 0, 255, 0, 9]),
                           bytes([0x0E, 0x00, 0x05, 0, 0, 255, 9])]))
    assert len(list(analyse.packets(str(f)))) == 3
    sys.argv = ["analyse", str(f)]
    analyse.main()
    out = capsys.readouterr().out
    assert "starts with 0e 00 05: 3 messages" in out and "R,G,B at bytes 3-5" in out
