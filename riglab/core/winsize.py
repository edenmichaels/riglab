"""RigLab's opening window size (kept apart from app.py so it can be tested without a window)."""


def window_size(screen=None) -> tuple[int, int]:
    """1380 x 880 on big screens, otherwise 90% of the screen (a 1366 x 768 laptop gets 1229 x 691), never smaller
    than the 960 x 640 minimum. The layout reflows down to that size."""
    try:
        sw, sh = int(screen.width), int(screen.height)
    except Exception:  # noqa: BLE001 - no screen info: the old default
        return 1380, 880
    return max(960, min(1380, int(sw * 0.9))), max(640, min(880, int(sh * 0.9)))
