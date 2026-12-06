"""Save / load of story progress (JSON in %APPDATA%/Moondru)."""
import json
import os
import time

from .settings import data_dir

SAVE_VERSION = 1


def save_path(slot="save"):
    return os.path.join(data_dir(), f"{slot}.json")


def new_progress():
    return {
        "version": SAVE_VERSION,
        "completed": [],          # mission ids finished
        "hero": "vijay",
        "mission": None,          # mission in progress (restarts from its start)
        "pos": None,              # free-roam position
        "heading": 0.0,
        "time": 9.0,
        "weather": "clear",
        "playtime": 0.0,
        "stats": {"defeated": 0, "takedowns": 0, "clues": 0},
        "saved_at": None,
    }


def has_save(slot="save"):
    return os.path.exists(save_path(slot))


def load(slot="save"):
    try:
        with open(save_path(slot), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    base = new_progress()
    base.update(data)
    return base


def save(progress, slot="save"):
    progress = dict(progress)
    progress["saved_at"] = time.strftime("%Y-%m-%d %H:%M")
    tmp = save_path(slot) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(progress, f, indent=2)
    os.replace(tmp, save_path(slot))
    return progress["saved_at"]


def delete(slot="save"):
    try:
        os.remove(save_path(slot))
    except OSError:
        pass
