/* Every third-party part of RigLab and its licence (Settings → About → Credits). Single source for the screen;
   docs/THIRD-PARTY.md has the full audit and tests/test_launch.py checks the two lists match.
   how: "bundled" = inside the installer, "separate" = its own program RigLab starts, "download" = only fetched
   when you click Install, "build" = only used to make the installer. */
window.CREDITS = [
  { name: "pywebview", licence: "BSD-3-Clause", how: "bundled", url: "https://pywebview.flowrl.com" },
  { name: "bottle (used by pywebview)", licence: "MIT", how: "bundled", url: "https://bottlepy.org" },
  { name: "proxy_tools (used by pywebview)", licence: "MIT", how: "bundled", url: "https://pypi.org/project/proxy_tools/" },
  { name: "pystray", licence: "LGPL-3.0", how: "bundled", url: "https://github.com/moses-palmer/pystray", note: "shipped as replaceable .py files" },
  { name: "Pillow", licence: "MIT-CMU (HPND)", how: "bundled", url: "https://python-pillow.org" },
  { name: "psutil", licence: "BSD-3-Clause", how: "bundled", url: "https://github.com/giampaolo/psutil" },
  { name: "NumPy", licence: "BSD-3-Clause", how: "bundled", url: "https://numpy.org", note: "array maths for the lighting effects and music analysis (the effects and noise themselves are RigLab's own code)" },
  { name: "pythonnet / clr_loader", licence: "MIT", how: "bundled", url: "https://pythonnet.github.io" },
  { name: "nvidia-ml-py", licence: "BSD-3-Clause", how: "bundled", url: "https://pypi.org/project/nvidia-ml-py/" },
  { name: "hidapi (cython-hidapi)", licence: "BSD-3-Clause (chosen from its triple licence)", how: "bundled", url: "https://github.com/trezor/cython-hidapi" },
  { name: "cryptography", licence: "Apache-2.0 OR BSD-3-Clause", how: "bundled", url: "https://cryptography.io" },
  { name: "Python", licence: "PSF-2.0", how: "bundled", url: "https://www.python.org" },
  { name: "LibreHardwareMonitor", licence: "MPL-2.0", how: "bundled", url: "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor", note: "unchanged files; source at the link" },
  { name: "OpenRGB 1.1", licence: "GPL-2.0", how: "separate", url: "https://codeberg.org/OpenRGB/OpenRGB/src/tag/release_1.1",
    note: "the official unmodified build, included in its own folder and run as a separate program that RigLab talks to over 127.0.0.1. Its exact source code is at the link and attached to every RigLab release" },
  { name: "PawnIO (sensor driver)", licence: "GPL-2.0 (driver) / LGPL-2.1 (modules); installer terms not stated", how: "download", url: "https://pawnio.eu",
    note: "installed by its own official signed installer while RigLab installs, if you tick it" },
  { name: "PresentMon", licence: "MIT", how: "download", url: "https://github.com/GameTechDev/PresentMon" },
  { name: "three.js 0.181.2", licence: "MIT", how: "bundled", url: "https://threejs.org", note: "draws the 3D lighting preview on Home; every model is RigLab's own, built in code" },
  { name: "Lucide icons", licence: "ISC", how: "bundled", url: "https://lucide.dev" },
  { name: "Inter font", licence: "SIL Open Font Licence 1.1", how: "bundled", url: "https://rsms.me/inter/" },
  { name: "Theme palettes (Dracula, Nord, Catppuccin, Gruvbox, Solarized, Tokyo Night, One Dark)", licence: "MIT", how: "bundled", url: "" },
  { name: "liquidctl (USB fan hubs)", licence: "GPL-3.0-or-later", how: "test builds only", url: "https://github.com/liquidctl/liquidctl", note: "left out of the builds you sell (RIGLAB_COMMERCIAL=1)" },
  { name: "PyInstaller", licence: "GPL-2.0 with bootloader exception", how: "build", url: "https://pyinstaller.org", note: "the exception allows closed-source apps" },
  { name: "Inno Setup", licence: "Inno Setup licence (free for commercial use)", how: "build", url: "https://jrsoftware.org/isinfo.php" },
];
