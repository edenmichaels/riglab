"""3.16 Home 3D PC: seven looks, a floor you can pick, "my PC's parts", other lit devices listed beside the
picture, and the lights always copying the real lighting. Desktop or laptop is detected, never chosen.
The logic is plain JavaScript (rigmodel.js); these tests run it in Node."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "riglab" / "web" / "js"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node")

EDEN = {"board": "A520I AC", "gpus": ["AMD Radeon RX 7900 GRE"], "ram_sticks": 2,
        "fans": [{"name": "Fan #1", "rpm": 900}],
        "lights": [{"name": "Corsair Lighting Node Pro", "type": "Ledstrip", "zones": [{"name": "C1", "leds": 48}, {"name": "C2", "leds": 48}]},
                   {"name": "Logitech G560", "type": "Speaker", "zones": []},
                   {"name": "SteelSeries Apex 3", "type": "Keyboard", "zones": [{"name": "Keyboard", "leds": 10}]},
                   {"name": "Logitech G305", "type": "Mouse", "zones": []}]}
BIG = {"board": "ROG STRIX X870E-E GAMING WIFI", "gpus": ["NVIDIA GeForce RTX 4090"], "ram_sticks": 4, "pump": True,
       "fans": [{"name": f"Fan #{i}", "rpm": 900} for i in range(6)]}


def js(expr: str):
    code = (f'const R=require({json.dumps(str(JS / "rigmodel.js"))});'
            f'process.stdout.write(JSON.stringify((()=>{{return {expr};}})()));')
    p = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def custom(hw, choices):
    return js(f"R.customise(R.build({json.dumps(hw)}), {json.dumps(choices)})")


def test_python_and_javascript_list_the_same_choices():
    from riglab.api import RIG_BUILD, RIG_FLOORS, RIG_LOOKS
    assert tuple(js("R.LOOKS.map(l => l[0])")) == RIG_LOOKS and RIG_LOOKS[0] == "neon"        # neon = the 3.15 look
    assert tuple(js("R.FLOORS.map(f => f[0])")) == RIG_FLOORS and RIG_FLOORS[0] == "glass"
    jsb = js("Object.fromEntries(Object.entries(R.BUILD_OPTIONS).map(([k, [, l]]) => [k, l.map(o => o[0])]))")
    assert {k: tuple(v) for k, v in jsb.items()} == RIG_BUILD
    looks = (JS / "rig3d_looks.js").read_text(encoding="utf-8")
    for look in RIG_LOOKS:
        assert f'id: "{look}"' in looks, look                                   # every look can be drawn
    for floor in RIG_FLOORS:                                                  # every desk is drawn in rig3d_looks.js
        assert re.search(rf"\b{floor}: \{{ name:", looks), floor


def test_settings_are_cleaned_and_older_settings_still_load(tmp_path):
    from riglab.api import ui_values
    from riglab.core.config import Config
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"ui": {"theme": "dark", "rig_preview": "3d"}}), encoding="utf-8")   # a 3.15 file: none of the new keys
    ui = Config(f).data["ui"]
    assert js(f"[R.lookId({json.dumps(ui.get('rig_look'))}), R.floorId({json.dumps(ui.get('rig_floor'))}), R.cleanBuild({json.dumps(ui.get('rig_build'))})]") == \
        ["neon", "glass", {}]                                                   # older settings load; desk defaults to glass
    v = ui_values({"rig_look": "chrome", "rig_floor": "walnut", "rig_build": {"case": "open", "cooler": "nitrogen", "gpu": "none", "x": 1}})
    assert v == {"rig_look": "chrome", "rig_floor": "walnut", "rig_build": {"case": "open", "gpu": "none"}}
    assert ui_values({"rig_look": "sparkly", "rig_floor": 3, "rig_build": "atx"}) == {}
    assert ui_values({"rig_look": None, "rig_floor": None, "rig_build": None}) == {"rig_look": "neon", "rig_floor": "theme", "rig_build": {}}   # undo
    assert js('R.cleanBuild({case: "itx", fans: "loads", gpu: "mid"})') == {"case": "itx", "gpu": "mid"}
    assert js('[R.lookId("nope"), R.floorId(null)]') == ["neon", "glass"]


def test_nothing_chosen_draws_what_was_detected():
    d = js(f"R.build({json.dumps(BIG)})")
    m = custom(BIG, {})
    assert m["size"] == d["size"] == "atx" and m["fans"]["front"] == d["fans"]["front"] and m["gpu"] == d["gpu"]
    assert m["cooler"]["type"] == "aio" and m["cooler"]["radiator"] == 360 and m["ram"] == 4
    assert m["peripherals"] == {"keyboard": False, "speakers": False, "mouse": False}       # listed beside it instead


def test_parts_follow_real_limits():
    itx = custom(BIG, {"case": "itx", "cooler": "aio360"})
    assert itx["size"] == "itx" and itx["cooler"]["radiator"] == 240 and itx["ram"] == 2   # 360 mm won't fit
    bench = custom(BIG, {"case": "open", "cooler": "aio360", "fans": "max"})
    assert bench["caseKind"] == "open" and bench["size"] == "itx" and bench["cooler"] == {"type": "aio", "radiator": 240, "mount": "side"}
    assert bench["fans"] == {"front": 2, "rear": 0, "top": 0}                              # one column of up to 2 fans
    top = custom(BIG, {"cooler": "aio240"})
    assert top["cooler"]["mount"] == "top" and top["fans"]["top"] >= 2
    front = custom(BIG, {"cooler": "aio360"})
    assert front["cooler"]["mount"] == "front" and front["fans"]["front"] == 3
    air = custom(BIG, {"cooler": "air", "fanpos": "both"})
    assert air["cooler"] == {"type": "air", "fan": "both"}
    assert custom(BIG, {"cooler": "low"})["cooler"]["type"] == "low"
    assert custom(BIG, {"gpu": "none"})["gpu"] is None
    assert custom(BIG, {"gpu": "entry"})["gpu"] == {"tier": "entry", "fans": 1, "length": 0.58}
    assert custom(BIG, {"fans": "quiet"})["fans"] == {"front": 3, "rear": 1, "top": 0}   # a 360 mm radiator still needs its 3 fans
    quiet = custom({"board": "B650M"}, {"fans": "quiet", "cooler": "air"})
    assert quiet["fans"] == {"front": 0, "rear": 1, "top": 0}
    assert custom({"board": "B650M"}, {"fans": "max", "cooler": "air"})["fans"] == {"front": 3, "rear": 1, "top": 2}
    full = custom(BIG, {"case": "full"})
    assert full["caseKind"] == "full" and full["size"] == "atx"


def test_a_laptop_is_always_a_laptop():
    lap = custom({"laptop": True, "lights": [{"name": "Laptop keyboard", "type": "Keyboard", "zones": []}]}, {"case": "open", "gpu": "high"})
    assert lap["form"] == "laptop" and "caseKind" not in lap
    assert js('R.extras(R.customise(R.build({laptop: true, lights: [{name: "K", type: "Keyboard", zones: []}]}), {}))') == []


def test_other_lit_devices_are_listed_not_drawn():
    x = js(f"R.extras(R.customise(R.build({json.dumps(EDEN)}), {{}}))")
    assert [(e["name"], e["kind"]) for e in x] == [("SteelSeries Apex 3", "Keyboard"), ("Logitech G560", "Speakers"), ("Logitech G305", "Mouse")]
    assert all(e["leds"] > 0 and e["part"] in ("keyboard", "speakers", "mouse") for e in x)
    assert js("R.extras(R.customise(R.build({}), {}))") == []


def test_looks_stay_light_and_built_in_code():
    looks = (JS / "rig3d_looks.js").read_text(encoding="utf-8")
    scene = (JS / "rig3d.js").read_text(encoding="utf-8")
    assert subprocess.run(["node", "--check", str(JS / "rig3d_looks.js")]).returncode == 0
    assert "consolidate(" in looks and "mergeGeos(" in looks                       # one drawing call per material
    # 3.17.4 (Eden wanted the RGB reflected): a few coloured point lights, one per lit part group, never more
    assert "PointLight" not in looks and scene.count("new T.PointLight") == 1 and 'groups = { fans: ["fans"], gpu: ["gpu"], cooler: ["cooler"], inside:' in scene
    for heavy in ("SpotLight", "shadowMap", "MeshPhysicalMaterial", "GLTFLoader", ".glb", ".gltf", "TextureLoader", ".png", ".jpg"):
        assert heavy not in looks and heavy not in scene, heavy
    assert 'add("js/rig3d_looks.js")' in scene and 'add("js/vendor/three.js")' in scene   # only loaded for the 3D picture
    assert "Math.min(window.devicePixelRatio || 1, 1.25)" in scene
    # the lights always come from the real lighting state - there is no effect picker in the 3D picture
    # 3.19: only what RigLab really sent (light_live) - no separate simulation of the effect
    assert "FxLib.partColours" not in scene and "light_live" in scene and "light_state" in scene
    # keyboards, speakers and mice are never built into the 3D scene
    assert "per.keyboard" not in looks and '"speakers"' not in looks.replace('led("speakers"', "")


def test_settings_and_home_use_the_new_choices():
    ex = (JS / "pages_extras.js").read_text(encoding="utf-8")
    assert "rigLookSettings" in ex and "rig_look" in ex and "rig_build" in ex
    # 3.17.2 (Eden): one white studio for every look, so there's no floor to pick any more
    # 3.17.4 (Eden): the floor is back as a choice of desks
    assert "rig_floor" in ex and 'K.addStudio(sc, style, floor)' in (JS / "rig3d.js").read_text(encoding="utf-8")
    assert "Detected" in ex and "Laptops always show a laptop" in ex
    scene = (JS / "rig3d.js").read_text(encoding="utf-8")
    assert "RigModel.customise(" in scene and "RigModel.extras(" in scene and "rig-extra-bar" in scene
    css = (ROOT / "riglab" / "web" / "app.css").read_text(encoding="utf-8")
    assert ".rig-extras" in css and ".rig-look" in css


def test_live_fans_and_lights_logic():
    """3.17.2: fans turn at the real speed and the lights show the real colours."""
    import json
    import subprocess
    code = (f'const R=require({json.dumps(str(JS / "rigmodel.js"))});'
            'const S=[{type:"GpuNvidia",kind:"Fan",name:"GPU Fan 1",value:0},{type:"SuperIO",kind:"Fan",name:"CPU Fan",value:1150},'
            '{type:"SuperIO",kind:"Fan",name:"Chassis Fan #1",value:900},{type:"SuperIO",kind:"Fan",name:"Chassis Fan #2",value:0},'
            '{type:"SuperIO",kind:"Fan",name:"AIO Pump",value:2800},{type:"SuperIO",kind:"Temperature",name:"CPU",value:50}];'
            'const sp=R.fanSpeeds(S);'
            'const m={parts:{fans:["Corsair Lighting Node Pro"],strip:["Corsair Lighting Node Pro"],ram:["RAM"]},cooler:{type:"air"},gpu:{tier:"mid"}};'
            'const live=R.liveParts(m,[{name:"Corsair Lighting Node Pro",zones:[{name:"Channel 1",cols:[[1,0,0],[2,0,0]]},{name:"Channel 2",cols:[[0,0,9]]}]},'
            '{name:"RAM",zones:[{name:"Z",cols:[[5,5,5]]}]},{name:"Not in the PC",zones:[{name:"Z",cols:[[7,7,7]]}]}]);'
            'console.log(JSON.stringify({sp,none:R.fanSpeeds([]),rates:[R.spinRate(null),R.spinRate(0),R.spinRate(1500),R.spinRate(9000)],'
            'spread:R.spread([[1],[2]],4),empty:R.spread([],3),live,words:R.fanWords(sp,m)}))')
    r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert r["sp"] == {"cooler": 1150, "fans": 900, "gpu": 0}          # the empty header (0) and the pump are left out
    assert r["none"] == {"cooler": None, "fans": None, "gpu": None}
    assert r["rates"][0] == 6 and r["rates"][1] == 0 and 2 < r["rates"][2] < r["rates"][3] == 16
    assert r["spread"] == [[1], [1], [2], [2]] and r["empty"] == []
    assert r["live"] == {"fans": [[1, 0, 0], [2, 0, 0]], "strip": [[0, 0, 9]], "ram": [[5, 5, 5]]}
    assert r["words"] == [["CPU fan", "1,150 rpm"], ["Case fans", "900 rpm"], ["Graphics card fans", "resting (0 rpm)"]]


def test_live_colours_split_by_zone():
    from riglab.core.lighting import split_zones
    cols = [(i, 0, 0) for i in range(100)]
    z = split_zones(cols, [("Channel 1", 80), ("Channel 2", 20), ("Empty", 0)], 48)
    assert [x["name"] for x in z] == ["Channel 1", "Channel 2"] and len(z[0]["cols"]) == 38 and len(z[1]["cols"]) == 10
    assert z[1]["cols"][0] == [80, 0, 0]
    assert split_zones([(1, 2, 3)], [("A", 1)], 48) == [{"name": "A", "cols": [[1, 2, 3]]}]
