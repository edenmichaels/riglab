"""The two separate programs that ship inside the RigLab installer, pinned to exact official versions.

Both are used unmodified and stay separate programs:
  * OpenRGB (GPL-2.0) runs hidden as a local lighting server; RigLab only talks to it over its network
    protocol (the OpenRGB SDK protocol) on 127.0.0.1. See docs/THIRD-PARTY.md for the licence and source links.
  * PawnIO is the signed sensor driver. Its official installer runs with -install -silent.

To update one: change the version and URLs below, set the SHA-256 to "" for one build (the build prints the new
value as a GitHub notice), then paste that value here. tests/test_bundle.py keeps the docs in step.
"""

OPENRGB_VERSION = "1.1"
OPENRGB_TAG = "release_1.1"
OPENRGB_COMMIT = "8e16de2"           # in the official file names; it identifies the exact source
OPENRGB_ZIP = "https://codeberg.org/OpenRGB/OpenRGB/releases/download/release_1.1/OpenRGB_1.1_Windows_64_8e16de2.zip"
OPENRGB_ZIP_SHA256 = "63291726c6fc84eb479ef2ee752e97e1187f6ce9c49fd27eee40ded588a8172a"   # pinned 30 Nov 2026
OPENRGB_SOURCE = "https://codeberg.org/OpenRGB/OpenRGB/archive/release_1.1.tar.gz"
OPENRGB_SOURCE_PAGE = "https://codeberg.org/OpenRGB/OpenRGB/src/tag/release_1.1"
OPENRGB_LICENSE_URL = "https://codeberg.org/OpenRGB/OpenRGB/raw/tag/release_1.1/LICENSE"
# RigLab's own copy listens here (OpenRGB's default is 6742, so a copy the user runs themselves never clashes)
OPENRGB_PORT = 6743
OPENRGB_USER_PORT = 6742

PAWNIO_VERSION = "2.2.0"
PAWNIO_SETUP = "https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe"
PAWNIO_SETUP_LATEST = "https://github.com/namazso/PawnIO.Setup/releases/latest/download/PawnIO_setup.exe"
PAWNIO_SETUP_SHA256 = ""             # filled in after the first build prints it
# PawnIO's terms don't clearly allow bundling its installer yet (see docs/THIRD-PARTY.md). Until its author says
# yes, the RigLab installer downloads the official installer from the author's GitHub while installing (the user
# still installs RigLab only). Set the GitHub variable RIGLAB_BUNDLE_PAWNIO=1 once permission is given.
