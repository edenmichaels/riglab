"""3.15 Home: hardware -> 3D model logic, greeting, unlimited favourites, 3D -> 2D fallback, older settings.
The screen logic is plain JavaScript (rigmodel.js, home_logic.js); these tests run it in Node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "riglab" / "web" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")


def js(expr: str):
    """Evaluate expr with R (rigmodel) and H (home_logic) loaded; returns the JSON result."""
    code = (f'const R=require({json.dumps(str(JS / "rigmodel.js"))});const H=require({json.dumps(str(JS / "home_logic.js"))});'
            f'process.stdout.write(JSON.stringify((()=>{{return {expr};}})()));')
    p = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


EDEN = {"board": "A520I AC", "gpus": ["AMD Radeon RX 7900 GRE"], "ram_sticks": 2,
        "fans": [{"name": "Fan #1", "rpm": 900}, {"name": "CPU Fan", "rpm": 1200}],
        "lights": [{"name": "Gigabyte A520I AC", "type": "Motherboard", "zones": [{"name": "D_LED", "leds": 48}]},
                   {"name": "Gigabyte Radeon RX 7900 GRE GAMING OC", "type": "Gpu", "zones": [{"name": "Z", "leds": 1}]},
                   {"name": "Corsair Lighting Node Pro", "type": "Ledstrip",
                    "zones": [{"name": "Channel 1", "leds": 48}, {"name": "Channel 2", "leds": 48}]},
                   {"name": "Logitech G560", "type": "Speaker", "zones": []},
                   {"name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "Keyboard", "leds": 10}]}]}


def build(hw):
    return js(f"R.build({json.dumps(hw)})")


# ------------------------------------------------------------------ hardware -> model
def test_laptop_vs_desktop():
    assert build({"laptop": True, "gpus": ["NVIDIA GeForce RTX 4060 Laptop GPU"]})["form"] == "laptop"
    assert build({"laptop": False})["form"] == "tower"
    assert build({})["form"] == "tower"


def test_case_size_from_the_motherboard():
    assert js('["A520I AC","ROG STRIX B550-I GAMING","X570 I AORUS PRO WIFI","PRIME B450M-A","B650M AORUS ELITE AX",'
              '"MAG B760M MORTAR","TUF GAMING B650-PLUS WIFI",""].map(R.boardSize)') == \
        ["itx", "itx", "itx", "matx", "matx", "matx", "atx", None]


def test_gpu_tiers_and_integrated_graphics():
    names = ["NVIDIA GeForce RTX 4090", "NVIDIA GeForce RTX 4070 SUPER", "NVIDIA GeForce RTX 3060", "NVIDIA GeForce GTX 1650",
             "AMD Radeon RX 7900 GRE", "AMD Radeon RX 9070 XT", "AMD Radeon RX 7600", "AMD Radeon RX 6500 XT",
             "Intel(R) UHD Graphics 770", "AMD Radeon(TM) Graphics", "Intel Arc A770"]
    assert js(f"{json.dumps(names)}.map(R.gpuTier)") == \
        ["high", "high", "mid", "entry", "high", "high", "mid", "entry", None, None, "mid"]
    assert build({"gpus": ["NVIDIA GeForce RTX 4090"]})["gpu"] == {"tier": "high", "fans": 3, "length": 1}
    assert build({"gpus": ["NVIDIA GeForce GTX 1650"]})["gpu"]["fans"] == 1
    m = build({"gpus": ["Intel(R) UHD Graphics 770"]})
    assert m["gpu"] is None and any("built-in graphics" in n for n in m["notes"])
    assert build({"gpus": ["Intel(R) UHD Graphics", "NVIDIA GeForce RTX 3080"]})["gpu"]["tier"] == "high"   # the card wins


def test_aio_vs_air_cooler():
    assert build({"pump": True})["cooler"]["type"] == "aio"
    assert build({"fans": [{"name": "Pump", "rpm": 2400}]})["cooler"]["type"] == "aio"
    assert build(EDEN)["cooler"] == {"type": "aio", "radiator": 240}            # Lighting Node found -> liquid cooler
    assert build({"board": "TUF GAMING B650-PLUS", "pump": True})["cooler"]["radiator"] == 360
    assert build({"fans": [{"name": "Fan #1", "rpm": 900}]})["cooler"]["type"] == "air"


def test_fan_and_ram_counts():
    six = [{"name": f"Fan #{i}", "rpm": 900} for i in range(6)]
    m = build({"board": "X870E", "fans": six, "pump": True, "ram_sticks": 4})
    assert sum(m["fans"].values()) == 6 and m["fans"]["front"] == 3 and m["ram"] == 4
    assert sum(build({"board": "B650-I", "fans": six})["fans"].values()) == 3          # a small case holds fewer
    assert build({"board": "B650-I", "ram_sticks": 4})["ram"] == 2                    # ITX boards have 2 slots
    stopped = build({"fans": [{"name": "Fan #1", "rpm": 0}, {"name": "CPU Fan", "rpm": 1500}]})
    assert sum(stopped["fans"].values()) == 3 and any("couldn't be counted" in n for n in stopped["notes"])
    hub = build({"lights": [{"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "Channel 1", "leds": 64}]}]})
    assert sum(hub["fans"].values()) == 4                                            # 64 LEDs ≈ 4 fans


def test_missing_info_never_breaks_and_says_what_was_guessed():
    m = build({})
    assert m["form"] == "tower" and m["size"] == "atx" and m["ram"] == 2 and m["gpu"] is None and m["parts"] == {}
    assert len(m["notes"]) >= 4
    assert build(None)["form"] == "tower"
    assert build({"lights": "garbage", "fans": None, "ram_sticks": "?"})["ram"] == 2


def test_lighting_devices_map_to_the_right_parts():
    p = build(EDEN)["parts"]
    assert p["fans"] == ["Corsair Lighting Node Pro"] and "Corsair Lighting Node Pro" in p["strip"]
    assert p["gpu"] == ["Gigabyte Radeon RX 7900 GRE GAMING OC"] and p["board"] == ["Gigabyte A520I AC"]
    assert p["speakers"] == ["Logitech G560"] and p["keyboard"] == ["SteelSeries Apex 3"]
    per = build(EDEN)["peripherals"]
    assert per == {"keyboard": True, "speakers": True, "mouse": False}
    lap = build({"laptop": True, "lights": [{"name": "Laptop keyboard", "type": "Keyboard", "zones": []}]})
    assert lap["parts"] == {"laptop_kb": ["Laptop keyboard"]} and not lap["peripherals"]["keyboard"]


# ------------------------------------------------------------------ greeting
def test_greeting_time_of_day_and_name_fallback():
    g = lambda hr, o, w: js(f"H.greeting(new Date(2026,0,1,{hr}), {json.dumps(o)}, {json.dumps(w)})")  # noqa: E731
    assert g(8, None, "Eden Michaels") == "Good morning, Eden"
    assert g(13, None, "eden") == "Good afternoon, Eden"
    assert g(20, None, "Eden") == "Good evening, Eden"
    assert g(2, None, "Eden") == "Good evening, Eden"
    assert g(9, "Ed", "Eden Michaels") == "Good morning, Ed"                 # the Settings name wins
    for bad in [None, "", "null", "undefined", "   ", "Administrator", "12345"]:
        assert g(9, bad, bad) == "Good morning"                              # never "null" or blank
    assert g(9, "", "eden.michaels@outlook.com") == "Good morning, Eden"


# ------------------------------------------------------------------ favourites
def test_favourites_unlimited_reorder_and_clean():
    many = [f"t{i}" for i in range(12)]
    assert js(f"H.Fav.add({json.dumps(many)}, 'x').length") == 13
    assert js("H.Fav.add(['a','b'], 'a')") == ["a", "b"]
    assert js("H.Fav.move(['a','b','c','d'], 0, 2)") == ["b", "c", "a", "d"]
    assert js("H.Fav.move(['a','b','c'], 2, 0)") == ["c", "a", "b"]
    assert js("H.Fav.move(['a','b','c'], 1, 99)") == ["a", "c", "b"]
    assert js("H.Fav.remove(['a','b','c'], 'b')") == ["a", "c"]
    assert js("H.Fav.clean(['a','a',3,'zz','b'], ['a','b'])") == ["a", "b"]


def test_favourites_saved_in_order_and_older_settings_carry_over(tmp_path):
    from riglab.api import ui_values
    from riglab.core.config import Config
    f = tmp_path / "settings.json"
    # a 3.13 settings file: 4 favourites in the user's order, rig picture switched off
    f.write_text(json.dumps({"ui": {"theme": "dark", "pins": ["overlay", "fans", "netspeed", "storage"], "rig_preview": False}}), encoding="utf-8")
    c = Config(f)
    assert c.data["ui"]["pins"] == ["overlay", "fans", "netspeed", "storage"]
    assert js(f"H.migratePreview({json.dumps(c.data['ui']['rig_preview'])})") == "off"
    assert js("H.migratePreview(true)") == "3d" and js("H.migratePreview(undefined)") == "3d"
    pins = ["fans", "overlay", "netspeed", "storage", "tweaks", "benchmark", "stress", "crashes"]
    c.data["ui"].update(ui_values({"pins": pins, "rig_preview": "2d", "display_name": "  Eden   M "}))
    c.save()
    d = Config(f).data["ui"]
    assert d["pins"] == pins and d["rig_preview"] == "2d" and d["display_name"] == "Eden M"
    assert ui_values({"rig_preview": False})["rig_preview"] == "off" and ui_values({"rig_preview": True})["rig_preview"] == "3d"


# ------------------------------------------------------------------ 3D -> 2D fallback
def test_3d_falls_back_to_2d():
    cp = lambda s, env: js(f"H.choosePreview({json.dumps(s)}, {json.dumps(env)})")  # noqa: E731
    ok = {"webgl": True}
    assert cp("3d", ok)["mode"] == "3d"
    assert cp("3d", {"webgl": False})["mode"] == "2d"
    assert cp("3d", {"webgl": True, "softwareGpu": True})["mode"] == "2d"
    assert cp("3d", {"webgl": True, "reduceMotion": True})["mode"] == "2d"
    assert cp("3d", {"webgl": True, "tooSlow": True})["mode"] == "2d"
    assert cp("2d", ok)["mode"] == "2d" and cp("off", ok)["mode"] == "off" and cp(False, ok)["mode"] == "off"
    assert all(cp("3d", e)["why"] for e in ({"webgl": False}, {"webgl": True, "reduceMotion": True}))


def test_3d_preview_stops_when_not_needed_and_caps_fps():
    s = (JS / "rig3d.js").read_text(encoding="utf-8")
    assert "document.hidden" in s and "this.onScreen !== false" in s and "!this.game" in s and "isConnected" in s
    assert "now - this.last < 15" in s                                       # ≈60 fps cap (3.17.4: smoother flow)
    assert "game_fullscreen" in s and "onSlow" in s and 'powerPreference: "low-power"' in s
    assert "GLTFLoader" not in s and ".glb" not in s and ".gltf" not in s    # everything is built in code


# ------------------------------------------------------------------ three.js
def test_three_js_is_the_official_build_and_credited():
    import hashlib
    import importlib.util
    vend = ROOT / "tools" / "vendor" / "three"
    for line in (vend / "SHA256SUMS").read_text().splitlines():
        h, name = line.split()
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == h, name     # unchanged since npm
    spec = importlib.util.spec_from_file_location("mk", ROOT / "tools" / "make_three_js.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    assert (JS / "vendor" / "three.js").read_text(encoding="utf-8") == mk.build(), "run tools/make_three_js.py"
    assert "three.js" in (JS / "credits.js").read_text(encoding="utf-8")
    assert "three.js" in (ROOT / "docs" / "THIRD-PARTY.md").read_text(encoding="utf-8")


def test_three_js_loads_as_a_plain_script():
    out = subprocess.run(["node", "-e", f'global.window={{}};require({json.dumps(str(JS / "vendor" / "three.js"))});'
                          'const T=window.THREE;process.stdout.write([T.REVISION,typeof T.WebGLRenderer,typeof T.TorusGeometry].join(","))'],
                         capture_output=True, text=True, timeout=30)
    assert out.stdout == "181,function,function", out.stderr


def test_rig_hardware_facts_from_riglab_detection():
    from types import SimpleNamespace as S
    from riglab.api import rig_hardware_from
    inv = {"sections": {"Motherboard": [{"Model": "A520I AC"}], "Graphics": [{"Model": "AMD Radeon RX 7900 GRE"}],
                        "Memory": [{"Sticks": "2"}]}}
    sens = [S(kind="Fan", hardware="Board", name="Fan #1", value=900), S(kind="Fan", hardware="Board", name="Pump", value=2000),
            S(kind="Temperature", hardware="CPU", name="Core", value=50)]
    hw = rig_hardware_from(inv, sens, [{"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "C1", "leds": 48}]}], False)
    assert hw["board"] == "A520I AC" and hw["gpus"] == ["AMD Radeon RX 7900 GRE"] and hw["ram_sticks"] == 2
    assert hw["pump"] and len(hw["fans"]) == 2 and hw["lights"][0]["zones"][0]["leds"] == 48 and hw["laptop"] is False
    empty = rig_hardware_from(None, [], None, None)
    assert empty["ram_sticks"] is None and empty["gpus"] == [] and empty["lights"] == []
