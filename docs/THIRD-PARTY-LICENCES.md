# Third-party licences (audit for RigLab 3.13.0)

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
| Lucide icons | ISC | bundled | Yes | Licence in `riglab/web/licences-lucide.txt` |
| Inter font | SIL Open Font Licence 1.1 | bundled | Yes | Licence in `riglab/web/fonts/Inter-LICENSE.txt` |
| Theme palettes (Dracula, Nord, Catppuccin, Gruvbox, Solarized, Tokyo Night, One Dark) | MIT | bundled (colour values) | Yes | Credit |
| OpenRGB | **GPL-2.0** | separate program (RigLab talks to it over its network port) | Yes, as a separate program | **Fixed in 3.13:** RigLab no longer imports the GPL-3 `openrgb-python` library - it has its own client (`riglab/core/orgb.py`). OpenRGB itself is a separate program; ship its licence and say where its source is (openrgb.org). |
| PawnIO | PawnIO's own licence | **not bundled** - installed by its own signed installer (winget) when you click Install | Yes | Credit |
| PresentMon | MIT | downloaded when needed | Yes | Credit |
| **liquidctl** (USB fan hubs) | **GPL-3.0-or-later** | test builds only | **No** - can't go in a closed-source build | **Fixed in 3.13:** sale builds are made with `RIGLAB_COMMERCIAL=1`, which leaves it out. RigLab then says "USB fan hub support isn't included in this build - motherboard fans still work." Later option: a separate, open-source (GPL) helper program that RigLab talks to, like OpenRGB. |
| liquidctl's own needs (pyusb, docopt, pyserial, crcmod, colorlog) | BSD / MIT | test builds only | - | Left out with liquidctl |
| PyInstaller | GPL-2.0 **with bootloader exception** | used to build the exe | Yes | The exception allows closed-source apps |
| Inno Setup | Inno Setup licence | used to build the installer | Yes | Free for commercial use |
| WinDbg, MSI Afterburner, Intel DSA, .NET runtime | Their makers' licences | installed by the user via winget, never bundled | Yes | Nothing to ship |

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

`docs/THIRD-PARTY-LICENCES.md` (this file), the Lucide and Inter licence files (already in `riglab/web`), the
LibreHardwareMonitor MPL-2.0 text and OpenRGB GPL-2.0 text (copied with those tools into `vendor/`), and the
pystray LGPL-3.0 text. *This is a practical audit, not legal advice.*
