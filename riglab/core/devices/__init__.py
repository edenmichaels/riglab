"""RigLab's own USB lighting drivers - written clean-room.

Rules (see docs/DEVICES.md): each driver is written only from public documentation and from recordings of the
device's own USB traffic made on Eden's PC with the maker's software. Never from OpenRGB's (or any GPL project's)
source code. OpenRGB is used, as a separate program, for every device that isn't listed here, and for these too
unless "Use RigLab's own drivers (experimental)" is switched on.

States:  "experimental"           written from public documentation; needs a check on the real device
         "needs a USB recording"  no public documentation - waiting for a recording (tools/usb_capture)
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)

# name, USB vendor id, how it's recognised, state, where the protocol knowledge comes from (docs/DEVICES.md)
SUPPORTED = [
    {"name": "Logitech G560", "vid": 0x046D, "product": "G560", "state": "experimental", "driver": "hidpp"},
    {"name": "SteelSeries Apex 3", "vid": 0x1038, "pid": 0x161A, "state": "needs a USB recording", "driver": None},
    {"name": "Corsair Lighting Node Pro", "vid": 0x1B1C, "pid": 0x0C0B, "state": "needs a USB recording", "driver": None},
]


def supported_list() -> list[dict]:
    return [{"name": s["name"], "state": s["state"]} for s in SUPPORTED]


def _enumerate():
    try:
        import hid
    except ImportError:
        return []
    try:
        return hid.enumerate()
    except Exception:  # noqa: BLE001
        log.exception("hid enumerate")
        return []


def match(entry: dict, info: dict) -> bool:
    if info.get("vendor_id") != entry["vid"]:
        return False
    if "pid" in entry:
        return info.get("product_id") == entry["pid"]
    return entry["product"].lower() in (info.get("product_string") or "").lower()


def find_devices(enabled: bool = False, infos: list[dict] | None = None) -> list:
    """Devices RigLab's own drivers will run. Empty unless the user switched own drivers on."""
    if not enabled:
        return []
    infos = _enumerate() if infos is None else infos
    out, seen = [], set()
    for entry in SUPPORTED:
        if entry["driver"] != "hidpp":
            continue                                     # not written yet - OpenRGB keeps handling it
        from .hidpp import HidppLighting, pick_interface
        cands = [i for i in infos if match(entry, i)]
        info = pick_interface(cands)
        if info and info.get("path") not in seen:
            seen.add(info.get("path"))
            out.append(HidppLighting(entry["name"], info))
    return out
