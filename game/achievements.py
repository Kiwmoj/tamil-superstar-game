"""Achievements: unlocked once, kept across save files (achievements.json)."""
import json
import os
import time

from .settings import data_dir

# id, title, description, check(session) -> bool
ACHIEVEMENTS = [
    ("first_blood", "First Punch", "Defeat your first Scorpion thug", lambda s: s.stats.get("defeated", 0) >= 1),
    ("brawler", "Street Brawler", "Defeat 50 enemies", lambda s: s.stats.get("defeated", 0) >= 50),
    ("army", "One-Man Army", "Defeat 200 enemies", lambda s: s.stats.get("defeated", 0) >= 200),
    ("shadow", "Shadow Hand", "Perform 10 stealth takedowns", lambda s: s.stats.get("takedowns", 0) >= 10),
    ("parry", "Perfect Timing", "Counter 5 attacks with Kamal's parry", lambda s: s.stats.get("parries", 0) >= 5),
    ("detective", "Ink and Rain", "Examine 5 clues", lambda s: s.stats.get("clues", 0) >= 5),
    ("vigilante", "Neighbourhood Watch", "Clear 5 street crimes", lambda s: s.stats.get("crimes", 0) >= 5),
    ("ch1", "Pookadai Morning", "Complete Chapter 1", lambda s: "m1" in s.progress["completed"]),
    ("ch3", "The Investigator", "Complete Chapter 3", lambda s: "m3" in s.progress["completed"]),
    ("united", "Three as One", "Unite all three heroes", lambda s: "m5" in s.progress["completed"]),
    ("finale", "Water for Vel Nagar", "Finish the story", lambda s: "m6" in s.progress["completed"]),
    ("level5", "Rising Star", "Reach level 5", lambda s: s.prog.level >= 5),
    ("level10", "Mass Hero", "Reach level 10", lambda s: s.prog.level >= 10),
    ("upgrade", "Training Montage", "Buy your first skill upgrade",
     lambda s: any(any(v for v in sk.values()) for sk in s.prog.d["skills"].values())),
    ("shopper", "Regular Customer", "Buy something at the tea stall", lambda s: s.stats.get("bought", 0) >= 1),
    ("rich", "Lakhpati", "Hold 5,000 rupees at once", lambda s: s.prog.cash >= 5000),
    ("side3", "Helping Hand", "Complete 3 side jobs", lambda s: len(s.progress.get("side_done", [])) >= 3),
    ("side_all", "Pride of the City", "Complete every side job", lambda s: s.all_side_done()),
    ("reels", "Film Buff", "Find all hidden film reels", lambda s: s.all_reels_found()),
]
ACH_BY_ID = {a[0]: a for a in ACHIEVEMENTS}


def _path():
    return os.path.join(data_dir(), "achievements.json")


class Achievements:
    def __init__(self):
        try:
            with open(_path(), "r", encoding="utf-8") as f:
                self.unlocked = json.load(f)
        except (OSError, ValueError):
            self.unlocked = {}
        self.t = 0.0

    def is_unlocked(self, aid):
        return aid in self.unlocked

    def save(self):
        tmp = _path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.unlocked, f, indent=1)
        os.replace(tmp, _path())

    def check(self, session):
        new = []
        for aid, title, desc, fn in ACHIEVEMENTS:
            if aid in self.unlocked:
                continue
            try:
                ok = fn(session)
            except Exception:
                ok = False
            if ok:
                self.unlocked[aid] = time.strftime("%Y-%m-%d")
                new.append((title, desc))
        if new:
            self.save()
        return new

    def update(self, session, dt):
        self.t += dt
        if self.t < 1.0:
            return []
        self.t = 0.0
        return self.check(session)
