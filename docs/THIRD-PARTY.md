# Third-party software in RigLab (licences, and how RigLab uses each part)

Checked for selling RigLab as closed-source software. "Bundled" = inside the installer. The same list shows in
the app under **Settings → General → About → Credits and licences** (`riglab/web/js/credits.js`).

| Part | Licence | How RigLab uses it | OK to sell? | What we do |
|---|---|---|---|---|
| Python | PSF-2.0 | bundled | Yes | Credit |
| pywebview | BSD-3-Clause | bundled | Yes | Credit |
| bottle (used by pywebview) | MIT | bundled | Yes | Credit |
| proxy_tools (used by pywebview) | MIT | bundled | Yes | Credit |
| pystray | **LGPL-3.0** | bundled | Yes, with care | Shipped as plain, replaceable `.py` files next to RigLab.exe (`installer/hooks/hook-pystray.py`), not packed into the exe. Licence text included. |
| Pillow | MIT-CMU (HPND) | bundled | Yes | Credit |
| psutil | BSD-3-Clause | bundled | Yes | Credit |
| NumPy | BSD-3-Clause (+ bundled BSD/MIT/zlib parts) | bundled | Yes | Credit |
| pythonnet / clr_loader | MIT | bundled | Yes | Credit |
| nvidia-ml-py | BSD-3-Clause | bundled | Yes | Credit |
| hidapi (cython-hidapi) | GPL-3.0 **or** BSD-3-Clause **or** HIDAPI licence | bundled | Yes | We use it under BSD-3-Clause |
| cryptography | Apache-2.0 OR BSD-3-Clause | bundled | Yes | Credit |
| LibreHardwareMonitor | MPL-2.0 | bundled (unchanged DLLs) | Yes | Credit + link to source. If we ever change its files, publish those changed files. |
| three.js 0.181.2 | MIT | bundled (`riglab/web/js/vendor/three.js`, loaded only when the 3D preview is shown) | Yes | Credit + MIT text in `tools/vendor/three/LICENSE`. The official npm build, unchanged; `tools/make_three_js.py` only rewrites its import/export lines so it loads from local files. All 3D models are RigLab's own, built in code |
| Lucide icons | ISC | bundled | Yes | Licence in `riglab/web/licences-lucide.txt` |
| Inter font | SIL Open Font Licence 1.1 | bundled | Yes | Licence in `riglab/web/fonts/Inter-LICENSE.txt` |
| Theme palettes (Dracula, Nord, Catppuccin, Gruvbox, Solarized, Tokyo Night, One Dark) | MIT | bundled (colour values) | Yes | Credit |
| OpenRGB 1.1 | **GPL-2.0** | bundled **as a separate program** in `vendor\openrgb` (official build, unmodified) | Yes, as a separate program, with source - see below | Licence text, exact source link and a copy of the source archive with every release |
| PawnIO 2.2.0 | GPL-2.0 driver, LGPL-2.1 modules, **installer: no licence stated** | installed by its own official signed installer while RigLab installs (if ticked) | **Not clearly allowed to bundle yet** - see below | Downloaded from the author's GitHub at install time until he says yes |
| PresentMon | MIT | downloaded when needed | Yes | Credit |
| **liquidctl** (USB fan hubs) | **GPL-3.0-or-later** | test builds only | **No** - can't go in a closed-source build | **Fixed in 3.13:** sale builds are made with `RIGLAB_COMMERCIAL=1`, which leaves it out. RigLab then says "USB fan hub support isn't included in this build - motherboard fans still work." Later option: a separate, open-source (GPL) helper program that RigLab talks to, like OpenRGB. |
| liquidctl's own needs (pyusb, docopt, pyserial, crcmod, colorlog) | BSD / MIT | test builds only | - | Left out with liquidctl |
| PyInstaller | GPL-2.0 **with bootloader exception** | used to build the exe | Yes | The exception allows closed-source apps |
| Inno Setup | Inno Setup licence | used to build the installer | Yes | Free for commercial use |
| WinDbg, MSI Afterburner, Intel DSA, .NET runtime | Their makers' licences | installed by the user via winget, never bundled | Yes | Nothing to ship |

## OpenRGB: how RigLab complies with the GPL

* **Separate program.** RigLab ships OpenRGB's official Windows build (version 1.1, tag `release_1.1`, build
  `8e16de2`) unchanged in its own folder, `C:\Program Files\RigLab\vendor\openrgb`. RigLab starts it hidden as a
  local server and talks to it only through the OpenRGB SDK network protocol on 127.0.0.1. No OpenRGB source code
  is copied, linked or translated into RigLab. (RigLab's SDK client, `riglab/core/orgb.py`, is written from the
  public SDK protocol description.) Under the GPL FAQ's "mere aggregation" rule, two programs that communicate
  at arm's length over a socket stay separate works, so RigLab's own code isn't covered by OpenRGB's GPL.
* **Licence text** ships next to it: `vendor\openrgb\LICENSE-OpenRGB-GPL-2.0.txt`.
* **Source code.** Because RigLab is sold, a link to OpenRGB's site alone isn't enough (GPL-2 section 3c only
  covers non-commercial copies). So every RigLab release on GitHub also carries `OpenRGB-1.1-source.tar.gz`: the
  exact source of the version shipped (GPL-2 section 3a), and `vendor\openrgb\RIGLAB-BUNDLED-VERSION.txt` says
  where it is. Upstream copy: https://codeberg.org/OpenRGB/OpenRGB/src/tag/release_1.1
* **Credit** in RigLab: Settings > General > About > Credits and licences.
* **Settings and network.** RigLab's copy uses its own settings folder (`%APPDATA%\RigLab\openrgb`) and port 6743,
  so it never touches a user's own OpenRGB (which uses 6742). The installer adds a firewall rule that blocks other
  computers from reaching it.

## PawnIO: what its terms say (checked 30 Nov 2026)

* **The driver code** (github.com/namazso/PawnIO) is GPL-2.0, with a special exception that lets it be combined
  with free software. The exception says it **does not cover programs that talk to PawnIO over its Pawn
  interface**, that loaded modules must be compatible with its licence, and that other licensing is available by
  contacting admin@namazso.eu. It doesn't mention commercial use.
* **The modules** (github.com/namazso/PawnIO.Modules) are LGPL-2.1.
* **The installer** RigLab would bundle (github.com/namazso/PawnIO.Setup, `PawnIO_setup.exe`) has **no licence
  stated** - the repository only says it hosts the official releases.
* **The website** (pawnio.eu) says the official edition is identical to the open-source version but digitally
  signed, offers custom licensing on request, and ends with "All rights reserved". It says nothing about
  redistribution or bundling.

**What that means:** the GPL would allow passing on the driver itself with its source, but the signed installer
has no licence at all, and the site says "All rights reserved". Bundling it isn't clearly allowed, so RigLab
doesn't, for now: the RigLab installer downloads the official installer from the author's GitHub while it
installs, checks its Windows signature, and runs it. The user still only installs RigLab. Once the author says
yes, set the GitHub variable `RIGLAB_BUNDLE_PAWNIO=1` and the next build includes it. The email to send is in
`docs/PAWNIO-PERMISSION-EMAIL.md`.

RigLab itself doesn't talk to PawnIO (LibreHardwareMonitor and OpenRGB do), so its exception wording about
"programs that communicate with PawnIO over the Pawn interface" doesn't apply to RigLab's own code.

## Removed in 3.14

* **RigLab's old Corsair Lighting Node driver** (`native.py`) and the 2.2-era `corsair_direct.py`: the first was
  based on how OpenRGB's code does it, which breaks the clean-room rule, and the second used liquidctl (GPL-3) and
  edited users' own OpenRGB settings. The Lighting Node Pro now goes through the bundled OpenRGB until a
  clean-room driver is written from a USB recording (docs/DEVICES.md).

## Removed in 3.13

* **openrgb-python** (GPL-3.0): replaced by RigLab's own OpenRGB client.
* **WinRing0** driver: Windows Defender flags it as vulnerable (CVE-2020-14979). RigLab's bundled LibreHardwareMonitor
  and OpenRGB versions use the signed **PawnIO** driver instead, the build deletes any WinRing0 file it finds, and RigLab
  deletes old ones from its own folder at start-up.

## Anti-cheat

RigLab doesn't inject into games. The overlay is a separate see-through window, and sensors come through PawnIO
(a signed driver many anti-cheats accept). Still: never adjust fans/lighting/overclocks *while* a competitive game with
kernel anti-cheat (Vanguard, FACEIT, EAC/BattlEye) is starting up, and tell users "if a game's anti-cheat complains,
close RigLab before starting that game" in the FAQ.

## What to ship with the installer

`docs/THIRD-PARTY.md` (this file), the Lucide and Inter licence files (already in `riglab/web`), the
LibreHardwareMonitor MPL-2.0 text and OpenRGB GPL-2.0 text (copied with those tools into `vendor/`), and the
pystray LGPL-3.0 text. *This is a practical audit, not legal advice.* OpenRGB's licence and source pointer are added by the build.
