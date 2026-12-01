"""'Copy diagnostic info' says where a lighting controller got lost (3.17.2)."""
from riglab.core import lightreport


def state(devs, **kw):
    return {"status": "running", "devices": devs, **kw}


NODE = {"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "leds": 0, "active_mode": "Direct", "settings": {"enabled": True},
        "zones": [{"name": "Channel 1", "leds": 0, "min": 0, "max": 204, "resizable": True, "empty": False, "unconfirmed": False},
                  {"name": "Channel 2", "leds": 32, "min": 0, "max": 204, "resizable": True, "empty": False, "unconfirmed": False}]}


def test_pnp_parsing_dedupes_and_names_corsair_controllers():
    rows = [{"InstanceId": r"USB\VID_1B1C&PID_0C0B\5&1", "FriendlyName": "USB Input Device", "Status": "OK"},
            {"InstanceId": r"HID\VID_1B1C&PID_0C0B&MI_00\7&2", "FriendlyName": "HID-compliant device", "Status": "OK"},
            {"InstanceId": r"USB\VID_046D&PID_0A87\x", "FriendlyName": "Logitech G560", "Status": "Error"},
            {"InstanceId": "nothing useful"}]
    out = lightreport.parse_pnp(rows)
    assert out == [{"vid": "1B1C", "pid": "0C0B", "status": "OK", "name": "Corsair Lighting Node Pro"},
                   {"vid": "046D", "pid": "0A87", "status": "Error", "name": "Logitech G560"}]
    assert lightreport.parse_pnp({"InstanceId": r"USB\VID_1B1C&PID_0C1A\1", "Status": "OK"})[0]["name"] == "Corsair Lighting Node Core"
    assert lightreport.parse_pnp(None) == []


def test_found_but_channels_empty_is_pointed_out():
    t = "\n".join(lightreport.text(state([NODE]), missing=[], blocked=[], usb=[], log_tail=[]))
    assert "Corsair Lighting Node Pro" in t and "Channel 1: 0 LEDs (can be 0-204) <- 0 LEDs, so nothing lights" in t
    assert "Channel 2: 32 LEDs" in t and "Channel 2: 32 LEDs (can be 0-204) <-" not in t


def test_on_usb_but_not_found_and_icue_named():
    usb = [{"vid": "1B1C", "pid": "0C0B", "status": "OK", "name": "Corsair Lighting Node Pro"}]
    blocked = [{"app": "Corsair iCUE", "devices": ["Corsair Lighting Node Pro"], "say": "Corsair iCUE is running and may be holding it."}]
    t = "\n".join(lightreport.text(state([]), missing=["Corsair Lighting Node Pro"], blocked=blocked, usb=usb, log_tail=["a", "b"]))
    assert "Seen before but missing now: Corsair Lighting Node Pro" in t
    assert "! Windows sees Corsair Lighting Node Pro but the lighting service didn't find it." in t
    assert "Corsair iCUE is running" in t and "Lighting service log" in t
    found = "\n".join(lightreport.text(state([NODE]), missing=[], blocked=[], usb=usb, log_tail=[]))
    assert "didn't find it" not in found


def test_no_usb_hardware_and_no_windows():
    t = lightreport.text(state([]), missing=[], blocked=[], usb=[], log_tail=[])
    assert "  Windows can't see any lighting hardware on USB." in t
    assert "  USB check: not available" in lightreport.text(state([]), missing=[], blocked=[], usb=None, log_tail=[])
