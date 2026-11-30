"""3.13 launch readiness: licence server <-> app compatibility, updates, crash scrubbing, privacy list, credits,
the monthly summary, capabilities, window size, tiers, and the Tools groups."""
import base64
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from riglab.core import crashreport, license as lic, summary, updates

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "riglab" / "web" / "js"


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
def test_app_accepts_tokens_signed_by_the_licence_server():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    r = subprocess.run(["node", "--test", "server/test/lib.test.mjs"], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "PRINT_TOKEN": "1"}, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    tok = re.search(r"TOKEN=(\S+)", r.stdout).group(1)
    pub = Ed25519PrivateKey.from_private_bytes(bytes([7] * 32)).public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    p = lic.verify_token(tok, [base64.b64encode(pub).decode()])
    assert p["plan"] == "lifetime" and p["license_id"] == "RIGL-TEST"
    e = lic.evaluate(tok, now=1_800_000_100, this_machine="abc", public_keys=[base64.b64encode(pub).decode()])
    assert e.plan == "lifetime" and e.has("gpu_tune")


def test_server_grace_matches_the_app():
    src = (ROOT / "server" / "src" / "lib.js").read_text(encoding="utf-8")
    assert f"GRACE_DAYS = {lic.GRACE_DAYS};" in src
    t = json.loads((ROOT / "riglab" / "tiers.json").read_text(encoding="utf-8"))
    js = (JS / "tiers.js").read_text(encoding="utf-8")
    assert json.loads(js.split("window.DEMO_TIERS = ", 1)[1].rstrip().rstrip(";")) == t, "run tools/make_tiers_js.py"


def test_no_secret_keys_in_the_app_or_server_source():
    for p in list((ROOT / "riglab").rglob("*.py")) + list((ROOT / "server" / "src").rglob("*.js")) + list(JS.glob("*.js")):
        s = p.read_text(encoding="utf-8", errors="ignore")
        assert not re.search(r"sk_(live|test)_[0-9A-Za-z]{10,}|whsec_[0-9A-Za-z]{10,}|rk_live_", s), p


# ------------------------------------------------------------------ updates
def _signed(manifest):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.generate()
    pub = base64.b64encode(k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()
    m = dict(manifest)
    m["sig"] = base64.b64encode(k.sign(updates.canonical(m))).decode()
    return m, pub


def test_update_manifest_must_be_signed_and_newer(monkeypatch):
    m, pub = _signed({"version": "99.0.0", "notes": "Faster fans", "url": "https://x/y.exe", "sha256": "ab", "size": 1})
    monkeypatch.setattr(updates, "UPDATE_KEYS", [pub])
    u = updates.Updater({}, fetch=lambda url: m)
    r = u.check(manual=True)
    assert r["available"] and r["version"] == "99.0.0" and r["notes"] == "Faster fans"
    bad = dict(m, url="https://evil/y.exe")
    assert not updates.Updater({}, fetch=lambda url: bad).check()["available"]
    old, pub2 = _signed({"version": "0.1.0", "url": "u", "sha256": "x"})
    monkeypatch.setattr(updates, "UPDATE_KEYS", [pub2])
    assert "latest" in updates.Updater({}, fetch=lambda url: old).check()["msg"]


def test_update_later_snoozes_and_offline_is_quiet(monkeypatch):
    m, pub = _signed({"version": "99.0.0", "url": "u", "sha256": "x"})
    monkeypatch.setattr(updates, "UPDATE_KEYS", [pub])
    st = {}
    u = updates.Updater(st, fetch=lambda url: m)
    assert u.check()["available"]
    u.later()
    assert not u.check(manual=False)["available"] and u.check(manual=True)["available"]

    def offline(url):
        raise OSError("no internet")
    assert "offline" in updates.Updater({}, fetch=offline).check()["msg"]


def test_update_checks_are_off_by_default():
    from riglab.api import ui_values
    assert ui_values({"check_updates": True, "crash_reports": True}) == {"check_updates": True, "crash_reports": True}
    from riglab.core.config import DEFAULTS
    assert not DEFAULTS.get("ui", {}).get("check_updates") and not DEFAULTS.get("ui", {}).get("crash_reports")


# ------------------------------------------------------------------ privacy
def test_crash_reports_remove_names_paths_and_emails(monkeypatch):
    monkeypatch.setenv("USERNAME", "EdenM")
    monkeypatch.setenv("COMPUTERNAME", "EDEN-RIG")
    s = crashreport.scrub(r'File "C:\Users\EdenM\AppData\x.py" on EDEN-RIG, mail eden@example.com, /home/eden/x')
    assert "EdenM" not in s and "EDEN-RIG" not in s and "eden@example.com" not in s and "/home/eden" not in s
    try:
        raise ValueError("boom")
    except ValueError as e:
        r = crashreport.build(type(e), e, e.__traceback__, "test")
    assert r["error"] == "ValueError" and "boom" in r["trace"] and set(r) == {"app", "time", "os", "python", "frozen", "where", "error", "trace"}


def test_every_web_address_in_the_code_is_on_the_internet_list():
    from riglab.core.privacy import INTERNET_USES
    listed = " ".join(" ".join(x) for x in INTERNET_USES).lower()
    hosts = set()
    for p in (ROOT / "riglab" / "core").glob("*.py"):
        for host in re.findall(r"https?://([a-z0-9.-]+)", p.read_text(encoding="utf-8")):
            hosts.add(host)
    # codeberg.org: only used when building the installer (OpenRGB download, licence and source links)
    allowed_unlisted = {"github.com", "www.python.org", "timestamp.digicert.com", "codeberg.org"}
    missing = [h for h in hosts if h not in allowed_unlisted and not any(part in listed for part in (h, h.removeprefix("www."),
               ".".join(h.split(".")[-2:])))]
    assert not missing, missing


def test_credits_list_matches_the_licence_audit():
    credits = re.findall(r'name: "([^"]+)"', (JS / "credits.js").read_text(encoding="utf-8"))
    doc = (ROOT / "docs" / "THIRD-PARTY.md").read_text(encoding="utf-8")
    for n in credits:
        assert n.split(" (")[0] in doc, n
    assert "liquidctl" in doc and "RIGLAB_COMMERCIAL" in doc and "pystray" in doc


# ------------------------------------------------------------------ monthly summary, capabilities, window
def test_monthly_summary_needs_a_few_days_then_summarises():
    now = 1_800_000_000
    assert not summary.monthly([], [], now=now)["enough"]
    hist = [{"time": now - 20 * 86400, "score": 70}, {"time": now - 86400, "score": 85}]
    ch = [{"time": now - 5 * 86400, "kind": "tweak", "source": "you"}, {"time": now - 4 * 86400, "kind": "tweak", "source": "undo"},
          {"time": now - 3 * 86400, "kind": "junk", "source": "you", "after": {"bytes": 2.5e9}}]
    m = summary.monthly(hist, ch, now=now)
    assert m["enough"] and m["score"] == 85 and m["score_change"] == 15 and m["changes"] == 1 and m["undone"] == 1
    assert m["freed"] == "2.5 GB" and "up 15" in m["lines"][0] and m["state"] == "good"


def test_not_supported_messages():
    from types import SimpleNamespace as S
    from riglab.api import capabilities_for
    c = capabilities_for([S(hw_type="Cpu", controllable=False)], True, {}, [])
    assert not c["gputune"]["ok"] and "graphics card" in c["gputune"]["why"]
    assert not c["fans"]["ok"] and not c["lighting"]["ok"]
    c = capabilities_for([S(hw_type="GpuNvidia", controllable=True)], True, {})
    assert c["gputune"]["ok"] and c["fans"]["ok"] and "lighting" not in c


def test_window_fits_small_laptops():
    from types import SimpleNamespace as S
    from riglab.core.winsize import window_size
    assert window_size(S(width=1366, height=768)) == (1229, 691)
    assert window_size(S(width=2560, height=1440)) == (1380, 880)
    assert window_size(S(width=800, height=600)) == (960, 640)


def test_tools_are_all_in_a_group():
    s = (JS / "features.js").read_text(encoding="utf-8")
    groups = json.loads(re.search(r"window.TOOL_GROUPS = (\[.*?\n\]);", s, re.S).group(1))
    feats = json.loads(re.search(r"window.FEATURES = (\[.*?\n\]);", s, re.S).group(1))
    ids = {g["id"] for g in groups}
    assert {"performance", "health", "cooling", "network", "display", "sysinfo"} == ids
    for f in feats:
        if "tile" in f:
            assert f.get("group") in ids, f["id"]


def test_every_screen_call_has_a_demo_fake():
    import inspect
    from riglab.api import Api
    demo = (JS / "demo.js").read_text(encoding="utf-8")
    names = [n for n, f in inspect.getmembers(Api, inspect.isfunction) if not n.startswith("_")]
    missing = [n for n in names if not re.search(r"\b(async\s+)?" + n + r"\s*\(", demo)]
    used = set()
    for p in JS.glob("*.js"):
        used |= set(re.findall(r"App\.api\.([a-z_0-9]+)\(", p.read_text(encoding="utf-8")))
    assert not [n for n in missing if n in used], [n for n in missing if n in used]


def test_icon_only_buttons_have_a_tooltip():
    bad = []
    for p in JS.glob("*.js"):
        for line in p.read_text(encoding="utf-8").splitlines():
            if re.search(r'h\("button[^"]*", \{[^}]*\}, icon\("[a-z_]+"\)\)', line) and "title" not in line and "aria-label" not in line:
                bad.append(f"{p.name}: {line.strip()[:100]}")
    assert not bad, bad


def test_safety_stays_free_even_when_licence_expired():
    t0 = time.time()
    e = lic.evaluate("garbage.token", now=t0, public_keys=["AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="])
    assert e.plan == "free" and all(e.has(k) for k in lic.SAFETY) and not e.has("gpu_tune")


def test_installer_packs_every_non_code_file_riglab_reads():
    """3.13.0 crashed on start because tiers.json wasn't packed into the installer."""
    build = (ROOT / "installer" / "build.py").read_text(encoding="utf-8")
    for f in (ROOT / "riglab").rglob("*"):
        if f.is_file() and f.suffix not in (".py", ".pyc") and "web" not in f.relative_to(ROOT / "riglab").parts:
            assert f"'{f.name}'" in build, f"{f.name} must be added with --add-data in installer/build.py"


def test_missing_tiers_file_still_starts(monkeypatch, tmp_path):
    monkeypatch.setattr(lic, "_tiers_path", lambda: tmp_path / "nope.json")
    t = lic._load_tiers()
    assert set(t["pro"]) == lic.PRO and set(t["always_free"]) == lic.ALWAYS_FREE   # fallback matches the real file
