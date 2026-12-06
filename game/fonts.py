"""Font loading. Uses Windows' Nirmala UI (has Tamil glyphs) when present."""
import os

from panda3d.core import Filename, loadPrcFileData

_CANDIDATES = [
    r"C:\Windows\Fonts\Nirmala.ttc",
    r"C:\Windows\Fonts\NirmalaUI.ttf",
    r"C:\Windows\Fonts\Nirmala.ttf",
    r"C:\Windows\Fonts\latha.ttf",
]
_BOLD = [r"C:\Windows\Fonts\NirmalaB.ttf", r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\arialbd.ttf"]


def configure():
    # HarfBuzz shaping lets Tamil vowel signs combine correctly where supported.
    loadPrcFileData("", "text-use-harfbuzz true\ntext-pixels-per-unit 48\n")


def _load(loader, paths):
    for p in paths:
        if os.path.exists(p):
            try:
                f = loader.loadFont(Filename.fromOsSpecific(p).getFullpath())
                if f is not None and f.isValid():
                    f.setPixelsPerUnit(48)
                    return f
            except (OSError, IOError):
                continue
    return None


def load_fonts(loader):
    regular = _load(loader, _CANDIDATES)
    bold = _load(loader, _BOLD) or regular
    return regular, bold
