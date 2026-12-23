import os
import sys


def is_wayland() -> bool:
    return bool(os.getenv("WAYLAND_DISPLAY", default=False))


def is_windows() -> bool:
    return sys.platform == "win32"
