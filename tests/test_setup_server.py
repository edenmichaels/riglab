"""tools/setup_server.py (the "Set up server" workflow) against a pretend Cloudflare: makes what's missing, keeps
what exists, writes only non-secret values into the code, and never writes the private key into the repo."""
import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for rel in ("server/wrangler.toml", "riglab/core/license.py", "riglab/core/licclient.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    spec = importlib.util.spec_from_file_location("setup_server", ROOT / "tools" / "setup_server.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "TOML", tmp_path / "server/wrangler.toml")
    monkeypatch.setattr(m, "LICENSE", tmp_path / "riglab/core/license.py")
    monkeypatch.setattr(m, "CLIENT", tmp_path / "riglab/core/licclient.py")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    return tmp_path, m


def fake(state):
    def cf(method, path, token, body=None):
        state["calls"].append((method, path))
        if path == "/accounts":
            return {"success": True, "result": [{"id": "acc123"}]}
        if "/d1/database" in path and method == "GET":
            return {"success": True, "result": [{"name": "riglab-licences", "uuid": "db-1"}] if state["db"] else []}
        if "/d1/database" in path and method == "POST":
            state["db"] = True
            return {"success": True, "result": {"name": "riglab-licences", "uuid": "db-1"}}
        if path.endswith("/workers/subdomain") and method == "GET":
            return {"success": True, "result": {"subdomain": state["sub"]}} if state["sub"] else {"success": False}
        if path.endswith("/workers/subdomain") and method == "PUT":
            state["sub"] = body["subdomain"]
            return {"success": True, "result": body}
        if path.endswith("/secrets"):
            return {"success": True, "result": [{"name": n} for n in state["secrets"]]}
        return {"success": False}
    return cf


def test_first_run_makes_everything(repo, monkeypatch):
    root, m = repo
    st = {"calls": [], "db": False, "sub": None, "secrets": []}
    monkeypatch.setattr(m, "cf", fake(st))
    m.main()
    toml = (root / "server/wrangler.toml").read_text()
    assert 'database_id = "db-1"' in toml and 'account_id = "acc123"' in toml
    assert st["sub"].startswith("riglab-")
    assert f'SERVER = "https://riglab-licences.{st["sub"]}.workers.dev"' in (root / "riglab/core/licclient.py").read_text()
    priv = (root / "license_private").read_text()
    pub = (root / "license_public").read_text()
    lic = (root / "riglab/core/license.py").read_text()
    assert f'PUBLIC_KEYS: list[str] = ["{pub}"]' in lic and priv not in lic and priv not in toml


def test_second_run_keeps_existing_keys(repo, monkeypatch):
    root, m = repo
    st = {"calls": [], "db": False, "sub": None, "secrets": []}
    monkeypatch.setattr(m, "cf", fake(st))
    m.main()
    pub = (root / "license_public").read_text()
    (root / "license_private").unlink()
    st["secrets"] = ["LICENSE_SIGNING_KEY", "LICENSE_PUBLIC_KEY"]
    m.main()
    assert not (root / "license_private").exists()                                    # no new private key
    assert f'PUBLIC_KEYS: list[str] = ["{pub}"]' in (root / "riglab/core/license.py").read_text()
    assert ("POST", "/accounts/acc123/d1/database") not in st["calls"][len(st["calls"]) // 2:]
