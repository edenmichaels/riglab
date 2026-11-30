"""Check RigLab's own device drivers on a real PC (run on Windows, with RigLab and the maker's apps CLOSED):

    python tools/device_probe.py              list the supported devices it can see (read-only)
    python tools/device_probe.py --g560       read-only HID++ check of the Logitech G560 (features, zones)
    python tools/device_probe.py --g560 --colour   also turn each G560 zone red, then green, then blue (asks you
                                                   what you see; nothing is saved to the speaker)

Paste the whole output into the RigLab chat/PR - it tells us whether the G560 driver can leave "experimental".
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from riglab.core import devices  # noqa: E402
from riglab.core.devices import hidpp  # noqa: E402


def main():
    import hid
    infos = hid.enumerate()
    print("RigLab device probe\n")
    for entry in devices.SUPPORTED:
        found = [i for i in infos if devices.match(entry, i)]
        print(f"{entry['name']}: {'FOUND' if found else 'not plugged in / not seen'}  ({entry['state']})")
        for i in found:
            print(f"   interface {i.get('interface_number')}  usage page {i.get('usage_page', 0):#06x}  usage {i.get('usage', 0):#06x}"
                  f"  pid {i.get('product_id', 0):#06x}  '{i.get('product_string')}'")
    if "--g560" not in sys.argv:
        return
    entry = devices.SUPPORTED[0]
    info = hidpp.pick_interface([i for i in infos if devices.match(entry, i)])
    if not info:
        print("\nG560: no HID++ interface found.")
        return
    dev = hidpp.HidppLighting("Logitech G560", info)
    print("\nG560 HID++ check (read-only)…")
    try:
        dev.open()
    except Exception as e:  # noqa: BLE001
        print(f"  FAILED: {e}")
        return
    print(f"  Color LED Effects feature index: {dev.feature}")
    print(f"  zones with a fixed-colour effect: {[(z.idx, dev.fixed[z.idx]) for z in dev.zones]}")
    if "--colour" in sys.argv:
        for name, rgb in (("RED", (255, 0, 0)), ("GREEN", (0, 255, 0)), ("BLUE", (0, 0, 255))):
            try:
                dev.set_colors([rgb] * len(dev.zones))
            except Exception as e:  # noqa: BLE001
                print(f"  setting {name} FAILED: {e}")
                break
            seen = input(f"  Should be {name} now. What colour do you see on the speakers? ")
            print(f"  -> asked {name}, you saw: {seen}")
        print("  Unplug and replug the speakers (or restart G HUB) - they should go back to their own lighting.")
    dev.close()


if __name__ == "__main__":
    main()
