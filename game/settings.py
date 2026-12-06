"""Persistent player settings and graphics quality presets."""
import json
import os

APP_NAME = "Moondru"
GAME_TITLE = "MOONDRU"
GAME_SUBTITLE = "Legends of Vel Nagar"


def cache_dir():
    """Shared cache (generated audio) - always the real per-user folder."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def data_dir():
    """Saves, settings and achievements. MOONDRU_DATA redirects it (used by tests)."""
    path = os.environ.get("MOONDRU_DATA") or cache_dir()
    os.makedirs(path, exist_ok=True)
    return path


DEFAULTS = {
    "quality": "medium",
    "resolution": [1280, 720],
    "fullscreen": False,
    "mouse_sensitivity": 1.0,
    "invert_y": False,
    "master_volume": 0.8,
    "music_volume": 0.55,
    "sfx_volume": 0.9,
    "show_fps": False,
    "day_minutes": 16,
    "difficulty": "normal",
}

# Tuned for integrated graphics (Intel UHD 620 class) at "medium".
QUALITY = {
    "low": dict(shaders=False, shadows=False, shadow_size=0, msaa=0, bloom=False,
                reflections=False, far=230.0, npcs=10, traffic=7, rain=500, lamp_lights=0),
    "medium": dict(shaders=True, shadows=True, shadow_size=1024, msaa=0, bloom=False,
                   reflections=True, far=320.0, npcs=13, traffic=9, rain=1000, lamp_lights=3),
    "high": dict(shaders=True, shadows=True, shadow_size=2048, msaa=2, bloom=True,
                 reflections=True, far=450.0, npcs=24, traffic=15, rain=1800, lamp_lights=6),
}

RESOLUTIONS = [[1024, 576], [1280, 720], [1366, 768], [1600, 900], [1920, 1080]]


class Settings:
    def __init__(self):
        self.path = os.path.join(data_dir(), "settings.json")
        self.values = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in data.items():
                if k in DEFAULTS:
                    self.values[k] = v
        except (OSError, ValueError):
            pass
        if self.values["quality"] not in QUALITY:
            self.values["quality"] = "medium"

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.values, f, indent=2)
        except OSError:
            pass

    def __getitem__(self, key):
        return self.values[key]

    def __setitem__(self, key, value):
        self.values[key] = value

    @property
    def q(self):
        return QUALITY[self.values["quality"]]
