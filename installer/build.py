"""Builds RigLab-Setup-<version>.exe. Run by GitHub Actions (.github/workflows/release.yml).

Everything heavy happens in %LOCALAPPDATA%\\RigLab-build (outside Dropbox/OneDrive, reused next time):
  1. bundled tools: LibreHardwareMonitor (sensors), PresentMon (FPS), OpenRGB (RGB drivers)
  2. PyInstaller -> RigLab.exe + its files (no Python needed on the PC that installs it)
  3. Inno Setup -> one installer exe with Start-menu/desktop shortcuts and an uninstaller
A copy of the log goes to %APPDATA%\\RigLab\\build.log.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "RigLab-build"
VENDOR = WORK / "vendor"
DIST = WORK / "dist"
OUT = SRC / "Installer"
LOG = WORK / "build.log"
NOWIN = 0x08000000


def say(msg=""):
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def fail(msg):
    say("")
    say("BUILD FAILED: " + msg)
    _copy_log()
    sys.exit(1)


def _copy_log():
    try:
        dest = Path(os.environ["APPDATA"]) / "RigLab"
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copy2(LOG, dest / "build.log")
    except (OSError, KeyError):
        pass


def run(args, **kw):
    say("  > " + " ".join(str(a) for a in args)[:300])
    try:
        p = subprocess.run([str(a) for a in args], capture_output=True, text=True, errors="replace", **kw)
    except FileNotFoundError as e:       # e.g. winget missing on a build server
        p = subprocess.CompletedProcess(args, 127, "", str(e))
    with open(LOG, "a", encoding="utf-8") as f:
        f.write((p.stdout or "")[-20000:] + (p.stderr or "")[-20000:] + "\n")
    return p


def version() -> str:
    m = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', (SRC / "riglab" / "core" / "config.py").read_text(encoding="utf-8"))
    return m.group(1) if m else "0.0.0"


# ----------------------------------------------------------------------------- 1. bundled tools
def tools():
    say("[2/4] Bundled tools")
    os.environ["RIGLAB_VENDOR"] = str(VENDOR)
    sys.path.insert(0, str(SRC))
    VENDOR.mkdir(parents=True, exist_ok=True)

    from riglab.core import lhm_setup, presentmon
    if not (VENDOR / "lhm" / "LibreHardwareMonitorLib.dll").exists():
        say("  Sensor library (LibreHardwareMonitor)…")
        inst = lhm_setup.Installer()
        inst.run()
        say("  " + ("ok" if inst.state.get("ok") else "not downloaded - RigLab's Health check can fetch it later"))
    else:
        say("  Sensor library: already here")
    say("  Frame-rate capture (PresentMon): " + ("ok" if presentmon.ensure() else "not downloaded - RigLab fetches it on first use"))

    openrgb()
    pawnio()
    # never ship the old WinRing0 driver: Windows Defender flags it (LibreHardwareMonitor 0.9.5+ and OpenRGB 1.0+
    # use the signed PawnIO driver instead)
    from riglab.core.pawnio import remove_winring0
    gone = remove_winring0([VENDOR])
    if gone:
        say(f"  removed {len(gone)} WinRing0 file(s) (flagged by Windows Defender) from the bundled tools")


def _download(url: str, dest: Path, want_sha: str = "", label: str = "") -> bool:
    """Download with a pinned SHA-256 when one is set. Without one, print the hash as a GitHub notice so it can be
    pinned in riglab/core/bundled.py (trust on first use, then locked)."""
    import hashlib
    import urllib.request
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "RigLab-build"})
        with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception as e:  # noqa: BLE001
        say(f"  couldn't download {label or url}: {e}")
        return False
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if want_sha and got != want_sha:
        dest.unlink()
        fail(f"{label} download doesn't match its pinned SHA-256 (got {got}). Nothing was bundled.")
    if not want_sha:
        print(f"::notice title={label} SHA-256::{got}  (pin it in riglab/core/bundled.py)")
    say(f"  {label}: sha256 {got[:16]}…")
    return True


def authenticode(path: Path) -> str:
    """'Valid | <signer>' from Windows, or the reason it isn't valid."""
    p = run(["powershell", "-NoProfile", "-Command",
             f"$s = Get-AuthenticodeSignature -LiteralPath '{path}'; \"$($s.Status) | $($s.SignerCertificate.Subject)\""],
            creationflags=NOWIN)
    return (p.stdout or p.stderr or "").strip()


def openrgb():
    """The official, unmodified OpenRGB build in vendor/openrgb, with its licence and a pointer to its exact source."""
    from riglab.core import bundled as B
    dest = VENDOR / "openrgb"
    stamp = dest / "RIGLAB-BUNDLED-VERSION.txt"
    if (dest / "OpenRGB.exe").exists() and stamp.exists() and B.OPENRGB_VERSION in stamp.read_text(encoding="utf-8"):
        say(f"  Lighting service (OpenRGB {B.OPENRGB_VERSION}): already here")
        return
    say(f"  Lighting service (OpenRGB {B.OPENRGB_VERSION}, official build)…")
    import tempfile
    import zipfile
    tmp = Path(tempfile.mkdtemp(prefix="openrgb-"))
    z = tmp / "openrgb.zip"
    if not _download(B.OPENRGB_ZIP, z, B.OPENRGB_ZIP_SHA256, "OpenRGB zip"):
        fail("OpenRGB couldn't be downloaded, so the lighting service can't be bundled. Check the internet and try again.")
    with zipfile.ZipFile(z) as zf:
        zf.extractall(tmp / "x")
    exe = next((tmp / "x").rglob("OpenRGB.exe"), None)
    if not exe:
        fail("The OpenRGB download didn't contain OpenRGB.exe.")
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(exe.parent, dest)                  # copied exactly as released - no file is changed
    lic = dest / "LICENSE-OpenRGB-GPL-2.0.txt"
    if not _download(B.OPENRGB_LICENSE_URL, lic, "", "OpenRGB licence") and os.environ.get("RIGLAB_COMMERCIAL") == "1":
        fail("OpenRGB's licence text couldn't be downloaded - a sale build must include it.")
    stamp.write_text(
        f"OpenRGB {B.OPENRGB_VERSION} ({B.OPENRGB_TAG}, {B.OPENRGB_COMMIT}) - official unmodified Windows build\n"
        f"Downloaded from: {B.OPENRGB_ZIP}\nLicence: GNU GPL version 2 (LICENSE-OpenRGB-GPL-2.0.txt)\n"
        f"Exact source code: {B.OPENRGB_SOURCE_PAGE}\nSource archive: {B.OPENRGB_SOURCE}\n"
        f"A copy of that source archive is also attached to every RigLab release on GitHub "
        f"(OpenRGB-{B.OPENRGB_VERSION}-source.tar.gz). RigLab runs OpenRGB as a separate program and only talks to it "
        f"over its network protocol on 127.0.0.1.\n", encoding="utf-8")
    say("  Lighting service: ok")


def pawnio():
    """The official signed PawnIO installer, bundled only when allowed (RIGLAB_BUNDLE_PAWNIO=1). Otherwise the RigLab
    installer downloads the same official file while installing."""
    from riglab.core import bundled as B
    dest = VENDOR / "pawnio" / "PawnIO_setup.exe"
    if os.environ.get("RIGLAB_BUNDLE_PAWNIO") != "1":
        if dest.exists():
            dest.unlink()
        say("  Sensor driver (PawnIO): downloaded by the installer while installing (bundling not switched on)")
        return
    if not dest.exists():
        if not _download(B.PAWNIO_SETUP, dest, B.PAWNIO_SETUP_SHA256, "PawnIO installer"):
            fail("The PawnIO installer couldn't be downloaded.")
    sig = authenticode(dest)
    if not sig.startswith("Valid"):
        dest.unlink()
        fail(f"The PawnIO installer's digital signature isn't valid ({sig}). Not bundled.")
    print(f"::notice title=PawnIO signature::{sig}")
    say(f"  Sensor driver (PawnIO {B.PAWNIO_VERSION}): bundled, signed by {sig.split('|', 1)[-1].strip()}")


# ----------------------------------------------------------------------------- 2. RigLab.exe
def version_info(ver: str) -> str:
    """Windows "Details" tab of RigLab.exe (right-click > Properties): product name, version, publisher."""
    nums = [int(x) for x in (ver.split("-")[0].split(".") + ["0", "0", "0"])[:4]]
    t = tuple(nums)
    return f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('CompanyName', 'RigLab'),
    StringStruct('FileDescription', 'RigLab - PC health, fans, lighting and performance'),
    StringStruct('FileVersion', '{ver}'),
    StringStruct('InternalName', 'RigLab'),
    StringStruct('LegalCopyright', 'Copyright (c) RigLab. All rights reserved.'),
    StringStruct('OriginalFilename', 'RigLab.exe'),
    StringStruct('ProductName', 'RigLab'),
    StringStruct('ProductVersion', '{ver}')])]),
  VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""


def exe():
    say("[3/4] Building RigLab.exe (a few minutes the first time)…")
    shutil.rmtree(DIST, ignore_errors=True)
    ico = SRC / "riglab" / "web" / "riglab.ico"
    from riglab.core.config import APP_VERSION
    vfile = WORK / "version_info.txt"
    vfile.parent.mkdir(parents=True, exist_ok=True)
    vfile.write_text(version_info(APP_VERSION), encoding="utf-8")
    # liquidctl (Corsair Commander / NZXT fan hubs) is GPL-3.0: it can't go into the closed-source build you sell.
    # RIGLAB_COMMERCIAL=1 leaves it out (RigLab then says "fan hub support isn't included" instead of erroring).
    commercial = os.environ.get("RIGLAB_COMMERCIAL") == "1"
    gpl = [] if commercial else ["--collect-all", "liquidctl"]
    # Tester build (Release workflow run by hand with "Test build" ticked): unlocks everything + unlimited AI chats
    test = []
    if os.environ.get("RIGLAB_TEST_KEY"):
        tb = WORK / "testbuild.json"
        tb.write_text(json.dumps({"key": os.environ["RIGLAB_TEST_KEY"]}), encoding="utf-8")
        test = ["--add-data", f"{tb};riglab"]
        say("  TESTER build: everything unlocked, unlimited RigLab Assistant")
    say("  sale build: GPL fan-hub library left out" if commercial else "  test build: includes the GPL fan-hub library (not for sale builds)")
    p = run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
             "--windowed", "--uac-admin", "--name", "RigLab", "--icon", ico, "--version-file", vfile,
             "--additional-hooks-dir", SRC / "installer" / "hooks",
             *(["--exclude-module", "liquidctl"] if commercial else []),
             "--distpath", DIST, "--workpath", WORK / "pyi", "--specpath", WORK,
             "--add-data", f"{SRC / 'riglab' / 'web'};riglab/web",
             "--add-data", f"{SRC / 'riglab' / 'tiers.json'};riglab",       # the Free / Pro split
             *test,
             "--add-data", f"{SRC / 'riglab' / 'health' / 'rules.yaml'};riglab/health",       # offline Health Check rules
             "--add-data", f"{SRC / 'riglab' / 'assistant' / 'system_prompt.md'};riglab/assistant",   # RigLab Assistant's instructions
             "--hidden-import", "yaml",
             "--collect-submodules", "riglab",
             "--collect-all", "pythonnet", "--collect-all", "clr_loader", "--collect-all", "webview", *gpl,
             "--hidden-import", "hid", "--hidden-import", "pynvml", "--hidden-import", "pystray._win32",
             SRC / "main.py"], cwd=SRC)
    app = DIST / "RigLab" / "RigLab.exe"
    if p.returncode != 0 or not app.exists():
        tail = "\n".join(((p.stderr or "") + (p.stdout or "")).strip().splitlines()[-15:])
        fail("PyInstaller couldn't build RigLab.exe:\n" + tail)
    if VENDOR.exists():
        shutil.copytree(VENDOR, DIST / "RigLab" / "vendor", dirs_exist_ok=True)
    lic = SRC / "docs" / "THIRD-PARTY.md"       # the licence audit ships next to RigLab.exe
    if lic.exists():
        shutil.copy2(lic, DIST / "RigLab" / lic.name)
    if signing():
        sign(app)                                  # RigLab.exe signed before it goes into the installer
    size = sum(f.stat().st_size for f in (DIST / "RigLab").rglob("*") if f.is_file()) / 2**20
    say(f"  RigLab.exe built ({size:.0f} MB with its files)")


# ----------------------------------------------------------------------------- code signing
# Switched on by environment variables, so the same build works signed or unsigned (see docs/CODE-SIGNING.md):
#   SIGN_PFX + SIGN_PFX_PASSWORD   a .pfx certificate file (older style certificates)
#   SIGN_COMMAND                   a command with {file} in it, for cloud signing tools (e.g. SSL.com eSigner
#                                  CodeSignTool, DigiCert KeyLocker, Certum SimplySign): the certificate stays in
#                                  the provider's cloud HSM, which is how new certificates are issued since 2023
TIMESTAMP = "http://timestamp.digicert.com"


def signing() -> bool:
    return bool(os.environ.get("SIGN_COMMAND") or os.environ.get("SIGN_PFX"))


def signtool() -> str:
    kits = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    found = sorted(kits.glob("*/x64/signtool.exe"))
    return str(found[-1]) if found else "signtool.exe"


def sign_cmd(file) -> list[str] | str:
    if os.environ.get("SIGN_COMMAND"):
        return os.environ["SIGN_COMMAND"].replace("{file}", f'"{file}"')
    return [signtool(), "sign", "/f", os.environ["SIGN_PFX"], "/p", os.environ.get("SIGN_PFX_PASSWORD", ""),
            "/fd", "SHA256", "/tr", TIMESTAMP, "/td", "SHA256", "/d", "RigLab", str(file)]


def sign(file):
    cmd = sign_cmd(file)
    p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True)
    if p.returncode != 0:
        fail(f"Signing {Path(file).name} failed:\n" + ((p.stdout or "") + (p.stderr or "")).strip()[-800:])
    say(f"  signed {Path(file).name}")


# ----------------------------------------------------------------------------- 3. installer
def find_iscc() -> Path | None:
    roots = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    for r in filter(None, roots):
        for base in (Path(r), Path(r) / "Programs"):
            for d in sorted(base.glob("Inno Setup*"), reverse=True):
                if (d / "ISCC.exe").exists():
                    return d / "ISCC.exe"
    return None


def installer(ver):
    say("[4/4] Making the installer…")
    iscc = find_iscc()
    if not iscc:
        say("  Inno Setup (free installer maker) not found - installing it once with winget…")
        run(["winget", "install", "-e", "--id", "JRSoftware.InnoSetup", "--silent",
             "--accept-source-agreements", "--accept-package-agreements"], creationflags=NOWIN)
        iscc = find_iscc()
    if not iscc:
        fail("Inno Setup isn't installed and winget couldn't install it. Install it from https://jrsoftware.org/isdl.php "
             "and run this again.")
    # Inno writes the exe in place and edits it afterwards; Dropbox/OneDrive/antivirus grabbing the half-written file
    # makes that fail ("EndUpdateResource failed"). So compile in the build folder and copy the finished file over.
    tmp_out = WORK / "output"
    shutil.rmtree(tmp_out, ignore_errors=True)
    tmp_out.mkdir(parents=True)
    built = tmp_out / f"RigLab-Setup-{ver}.exe"
    for attempt in (1, 2):
        # with signing on, Inno signs the installer AND the uninstaller it writes (SignTool=riglab in riglab.iss)
        signarg = []
        if signing():
            c = sign_cmd("$f")
            c = c if isinstance(c, str) else " ".join(f'"{x}"' if " " in x else x for x in c)
            signarg = [f"/Sriglab={c.replace(chr(34), '$q')}", "/DSign=1"]      # Inno: $f = the file, $q = a quote
        from riglab.core import bundled as B
        pawn = [f"/DPawnUrl={B.PAWNIO_SETUP}", f"/DPawnSha={B.PAWNIO_SETUP_SHA256}"]
        p = run([iscc, "/Qp", *signarg, *pawn, f"/DAppVer={ver}", f"/DDistDir={DIST / 'RigLab'}", f"/DSrcDir={SRC}", f"/O{tmp_out}",
                 SRC / "installer" / "riglab.iss"])
        if p.returncode == 0 and built.exists():
            break
        if attempt == 1 and "EndUpdateResource" in (p.stdout or "") + (p.stderr or ""):
            say("  Windows Defender was scanning the new file - trying again in 5 s…")
            time.sleep(5)
            continue
        fail("Inno Setup couldn't make the installer:\n" + "\n".join(((p.stdout or "") + (p.stderr or "")).strip().splitlines()[-15:]))
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("RigLab-Setup-*.exe"):
        try:
            old.unlink()
        except OSError:
            pass
    setup = OUT / built.name
    try:
        shutil.copy2(built, setup)
    except OSError:
        setup = built                    # couldn't copy into the source folder - leave it in the build folder
    say(f"  {setup.name} ({setup.stat().st_size / 2**20:.0f} MB)")
    return setup


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    LOG.write_text(f"RigLab installer build {time.ctime()}\nsource: {SRC}\npython: {sys.version}\n", encoding="utf-8")
    ver = version()
    say(f"Building RigLab {ver}")
    tools()
    exe()
    setup = installer(ver)
    _copy_log()
    say("")
    say("=" * 70)
    say(f" Done!  {setup}")
    say(" Double-click it to install RigLab (it updates any older RigLab in place).")
    say("=" * 70)
    if sys.platform == "win32" and not os.environ.get("CI"):
        subprocess.Popen(["explorer", "/select,", str(setup)])


if __name__ == "__main__":
    main()
