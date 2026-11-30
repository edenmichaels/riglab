# RigLab's own device drivers (clean-room)

RigLab controls almost all RGB hardware through the bundled OpenRGB, which runs as a **separate program**. For a few
devices RigLab is getting its **own** USB drivers. They are written **clean-room**:

* only from **public documentation** (maker documents, protocol write-ups) and from **our own recordings** of the
  device's USB traffic, made on Eden's PC with the maker's own app (`tools/usb_capture`)
* **never** from OpenRGB's source code, its merge requests or its code comments, and not from any other GPL
  program's source code either
* every fact a driver uses is listed below with where it came from

They are **off by default** (Lighting → "Use RigLab's own drivers (experimental)"). When off, or for any device not
listed, the bundled OpenRGB handles the device. When on, RigLab's driver handles that device and RigLab ignores
OpenRGB's copy of it, so the two never fight.

No custom kernel driver is ever written: anything that needs one uses PawnIO.

## Status

| Device | USB ID | State | What's needed next |
|---|---|---|---|
| Logitech G560 speakers | 046D, product name contains "G560" | **Experimental**: written from public HID++ 2.0 documents; not yet checked on the speakers | Eden runs `python tools/device_probe.py --g560 --colour` and sends the output |
| SteelSeries Apex 3 | 1038:161A | **Needs a USB recording**: no public protocol documentation exists | Record with SteelSeries GG (`tools/usb_capture/README.md`), run `analyse.py`, send both |
| Corsair Lighting Node Pro | 1B1C:0C0B | **Needs a USB recording**: public notes cover the hardware-effect commands but not where colours go or per-LED control | Record with iCUE, run `analyse.py`, send both |

Until a device leaves "needs a USB recording", OpenRGB keeps handling it, which works today.

## Sources used, per device

### Logitech G560 (HID++ 2.0, feature 0x8070 "Color LED Effects") - `riglab/core/devices/hidpp.py`

| Fact | Source |
|---|---|
| HID++ 2.0 message layout: report 0x10 = 7 bytes, 0x11 = 20 bytes; byte 1 device index (0xFF = this USB device), byte 2 feature index, byte 3 = function × 16 + software id; feature index 0 = IRoot; IRoot function 0 = getFeature(feature id) → index; error replies use feature index 0xFF | Logitech's HID++ 2.0 protocol notes as published in the public "cpg-docs" HID++ 2.0 description |
| Feature ID 0x8070 = COLOR_LED_EFFECTS | Solaar's public feature table (`docs/features.md`) |
| 0x8070 function 0 = getInfo (zone count); function 3 = set a zone's effect | Public descriptions of the Linux kernel's 0x8070 support (LKML patch discussion, 2022) and OpenLogi's public documentation |
| "Fixed colour" effect takes R, G, B first, with the rest zero, and can be applied without saving to the device | OpenLogi's public documentation of its ColorLedEffects support |
| HID++ sits on a vendor-defined HID usage page (0xFF43 / 0xFF00) | General HID++ documentation; confirmed per device by `tools/device_probe.py` |

**Not yet confirmed on real hardware:** that the G560 offers 0x8070, its zone count, the fixed-colour effect's index,
and that the last byte (0x01) means "don't save". The probe checks all four before "experimental" is removed.

### SteelSeries Apex 3 - not written yet

Public information found: its USB ID (1038:161A) and that it has 10 RGB zones (SteelSeries' product page and manual).
No public protocol documentation exists. The only detailed descriptions are inside OpenRGB merge requests and
source files, which the clean-room rule excludes. The driver will be written from Eden's own USB recording.

### Corsair Lighting Node Pro - not written yet

Public documentation used so far: liquidctl's protocol notes (`docs/developer/protocol/lighting_node_rgb.md`,
read as documentation only, not its source code): 16-byte commands and 64-byte replies; 0x02 firmware version;
0x37 reset channel; 0x34 start LED effect; 0x38 channel state (0x01 hardware, 0x02 software); 0x35 set LED effect
(channel, start LED, LED count, mode, speed, direction, random, 0xFF); 0x33 commit (0xFF). Effect mode numbers
(rainbow 0x00 … rainbow2 0x0A) come from the same notes.

Not documented there: where the colours go in 0x35, and how per-LED ("software") colours are sent. These will come
from Eden's iCUE recording. RigLab's previous Lighting Node driver was removed in 3.14 because it was based on
OpenRGB's code.

## How a recording becomes a driver

1. Eden records the maker's app changing colours (`tools/usb_capture/README.md`).
2. `python tools/usb_capture/analyse.py file.pcapng` lists every message and shows which bytes change with colour.
3. The driver is written from those notes. Each fact gets a row in the table above saying "own recording, <date>".
4. `tools/device_probe.py` checks it on the real device. It stays "experimental" until Eden confirms it works.
