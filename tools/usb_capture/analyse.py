"""Summarise a USBPcap recording (.pcapng) of a device's lighting traffic.

    python tools/usb_capture/analyse.py capture.pcapng [--vid 1038] [--all]

Prints the host->device messages (HID output reports / control SET_REPORTs), grouped by their first bytes, and for
each group which byte positions change - and whether they look like R,G,B triples (e.g. ff 00 00 -> 00 ff 00).
Pure Python, no extra packages.
"""
import struct
import sys
from collections import defaultdict


def blocks(data: bytes):
    """Yield (block_type, body) from a pcapng file, handling both byte orders."""
    off, endian = 0, "<"
    while off + 12 <= len(data):
        btype = struct.unpack_from(endian + "I", data, off)[0]
        if btype == 0x0A0D0D0A:                              # section header: work out the byte order
            bom = data[off + 8:off + 12]
            endian = "<" if bom == b"\x4d\x3c\x2b\x1a" else ">"
        blen = struct.unpack_from(endian + "I", data, off + 4)[0]
        if blen < 12:
            break
        yield btype, data[off + 8:off + blen - 4], endian
        off += blen


def packets(path: str):
    """USBPcap packets: (timestamp_index, endpoint, is_out, transfer_type, payload)."""
    data = open(path, "rb").read()
    n = 0
    for btype, body, e in blocks(data):
        if btype != 6:                                       # Enhanced Packet Block
            continue
        cap_len = struct.unpack_from(e + "I", body, 12)[0]
        pkt = body[20:20 + cap_len]
        if len(pkt) < 27:
            continue
        hdr_len = struct.unpack_from("<H", pkt, 0)[0]        # USBPcap header is always little-endian
        info = pkt[16]
        endpoint = pkt[21]
        transfer = pkt[22]
        payload = pkt[hdr_len:]
        is_out = not (info & 0x01)                           # bit 0 = PDO->FDO (device to host)
        n += 1
        yield n, endpoint, is_out, transfer, payload


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    groups = defaultdict(list)
    for n, ep, out, transfer, payload in packets(sys.argv[1]):
        if not out or not payload:
            continue
        if transfer == 2 and len(payload) > 8:               # control transfer: skip the 8-byte setup packet
            setup, payload = payload[:8], payload[8:]
            if setup[1] != 0x09:                             # only HID SET_REPORT carries lighting data
                continue
        elif transfer not in (1, 2):                         # 1 = interrupt (most HID devices)
            continue
        key = payload[:3].hex(" ")
        groups[key].append((n, payload))
    for key, msgs in sorted(groups.items(), key=lambda kv: kv[1][0][0]):
        print(f"\n== starts with {key}: {len(msgs)} messages, {len(msgs[0][1])} bytes")
        uniq = []
        for n, p in msgs:
            if not uniq or uniq[-1][1] != p:
                uniq.append((n, p))
        for n, p in uniq[:12 if "--all" not in sys.argv else None]:
            print(f"   #{n:<6} {p[:48].hex(' ')}")
        if len(uniq) > 1:
            changing = [i for i in range(min(len(p) for _, p in uniq)) if len({p[i] for _, p in uniq}) > 1]
            print(f"   bytes that change: {changing[:40]}")
            for i in changing:
                if i + 2 < len(uniq[0][1]) and i + 1 in changing and i + 2 in changing:
                    trip = {tuple(p[i:i + 3]) for _, p in uniq}
                    if {(255, 0, 0), (0, 255, 0), (0, 0, 255)} <= trip:
                        print(f"   colour looks like R,G,B at bytes {i}-{i + 2}")


if __name__ == "__main__":
    main()
