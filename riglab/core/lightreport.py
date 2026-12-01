"""The lighting part of 'Copy diagnostic info' (3.17.2). When a lighting controller or its fans go missing (for
example a Corsair Lightning Node Pro after OpenRGB was removed and put back), this says where it got lost:
  1. does Windows see the controller on USB at all?        (no -> cable / USB header / Device Manager)
  2. did the lighting service find it?                      (no -> another app such as iCUE is holding it)
  3. did it find it but with 0 LEDs on each fan channel?    (-> set the fans up again in Lighting)
Pure text from plain data, so it's tested without hardware."""
from __future__ import annotations

import json
import subprocess
import sys

from .lightwatch import LIGHT_VIDS

# Corsair lighting controllers people ask about by name (USB product IDs)
KNOWN = {("1B1C", "0C0B"): "Corsair Lighting Node Pro", ("1B1C", "0C1A"): "Corsair Lighting Node Core",
         ("1B1C", "0C10"): "Corsair Commander Pro", ("1B1C", "0C1C"): "Corsair Commander Core",
         ("1B1C", "0C2A"): "Corsair Commander Core XT", ("1B1C", "0C3F"): "Corsair iCUE LINK System Hub"}


def usb_lighting_devices(run=subprocess.run) -> list[dict] | None:
    """Lighting-maker USB devices Windows can see right now: [{vid, pid, name, status}]. None if it can't tell."""
    if sys.platform != "win32":
        return None
    vids = "|".join(LIGHT_VIDS)
    ps = ("Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -match "
          f"'VID_({vids})&PID_' }} | Select-Object InstanceId, FriendlyName, Status | ConvertTo-Json -Compress")
    try:
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                timeout=12, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = json.loads(r.stdout or "[]")
    except Exception:  # noqa: BLE001
        return None
    return parse_pnp(data)


def parse_pnp(data) -> list[dict]:
    import re
    rows = data if isinstance(data, list) else [data] if isinstance(data, dict) else []
    seen, out = set(), []
    for r in rows:
        m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", str(r.get("InstanceId", "")), re.I)
        if not m:
            continue
        vid, pid = m.group(1).upper(), m.group(2).upper()
        if (vid, pid) in seen:                  # one USB device shows up as several Windows entries
            continue
        seen.add((vid, pid))
        out.append({"vid": vid, "pid": pid, "status": str(r.get("Status") or ""),
                    "name": KNOWN.get((vid, pid)) or str(r.get("FriendlyName") or LIGHT_VIDS.get(vid, ""))})
    return out


def search_words(missing: list[str], usb: list[dict] | None) -> list[str]:
    """What to look for in the lighting service's log: the missing devices' names and USB IDs."""
    words = set()
    for n in missing:
        words.add(n.split(" #")[0].lower())
        low = n.lower()
        for (vid, pid), known in KNOWN.items():
            if known.lower() in low or low in known.lower():
                words |= {f"{vid}:{pid}".lower(), f"pid_{pid}".lower()}
    for u in usb or []:
        if any(u["name"].lower() in n.lower() or n.lower() in u["name"].lower() for n in missing):
            words |= {f"{u['vid']}:{u['pid']}".lower(), f"pid_{u['pid']}".lower()}
    return sorted(words)


def text(state: dict, *, missing: list[str], blocked: list[dict], usb: list[dict] | None, log_tail: list[str],
         found_lines: list[str] | None = None, stuck: list[str] | None = None) -> list[str]:
    """state = Api.light_state(). Returns the lines to add to the diagnostic text."""
    L = ["", "Lighting:"]
    who = "your own OpenRGB" if state.get("user_openrgb") else "RigLab's lighting service"
    L.append(f"  Service: {state.get('status')} ({who})" + (f" - {state['error']}" if state.get("error") else ""))
    if state.get("native_error"):
        L.append(f"  Direct devices: {state['native_error']}")
    devs = state.get("devices") or []
    L.append(f"  Found {len(devs)} device(s):" if devs else "  Found no lighting devices.")
    for d in devs:
        L.append(f"  - {d.get('name')} [{d.get('type')}] {d.get('leds', 0)} LEDs, mode {d.get('active_mode') or '-'}"
                 + ("" if (d.get("settings") or {}).get("enabled", True) else " (turned off in RigLab)"))
        for z in d.get("zones") or []:
            size = f"{z.get('leds')} LEDs" + (f" (can be {z.get('min')}-{z.get('max')})" if z.get("resizable") else "")
            flag = " <- not set up yet" if z.get("unconfirmed") else " <- 0 LEDs, so nothing lights" if z.get("resizable") and not z.get("leds") and not z.get("empty") else ""
            L.append(f"      {z.get('name')}: {size}{flag}")
    if missing:
        L.append("  Seen before but missing now: " + ", ".join(missing))
    for b in blocked:
        L.append("  " + b["say"])
    if usb is None:
        L.append("  USB check: not available")
    else:
        L.append("  Lighting hardware Windows can see on USB:" if usb else "  Windows can't see any lighting hardware on USB.")
        for u in usb:
            L.append(f"  - {u['name'] or 'Unknown'} ({u['vid']}:{u['pid']}){' - ' + u['status'] if u['status'] and u['status'] != 'OK' else ''}")
        names = " ".join((d.get("name") or "").lower() for d in devs)
        for u in usb:
            if (u["vid"], u["pid"]) not in KNOWN:
                continue
            word = "lighting node" if "Lighting Node" in u["name"] else "commander" if "Commander" in u["name"] else "link"
            if word not in names:
                L.append(f"  ! Windows sees {u['name']} but the lighting service didn't find it.")
    for n in stuck or []:
        L.append(f"  ! {n}: Windows sees it but it isn't answering - power the PC off at the wall for 30 s to reset it.")
    if found_lines is not None and missing:
        L += ["", "Lighting service log about the missing device(s):"] + (["  " + x for x in found_lines] or ["  (nothing - it was never tried)"])
    if log_tail:
        L += ["", "Lighting service log (last lines):"] + ["  " + x for x in log_tail[-25:]]
    return L
