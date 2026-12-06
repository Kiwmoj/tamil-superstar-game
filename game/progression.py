"""Character progression: experience, levels, skill upgrades, cash and inventory.

All state lives in the save's progress dict under "prog" so it is saved and
loaded with everything else.
"""
from .characters import HERO_ORDER

# (key, name, description, max rank)
COMMON_SKILLS = [
    ("vitality", "Iron Body", "+15% max health per rank", 3),
    ("power", "Raw Power", "+10% damage per rank", 3),
    ("focus", "Focus", "-15% ability cooldown per rank", 3),
    ("momentum", "Momentum", "+20% special meter gain per rank", 2),
]
SIGNATURE_SKILLS = {
    "vijay": ("acrobat", "Acrobat", "A third jump in mid-air", 1),
    "rajini": ("presence", "Screen Presence", "Style Time lasts 4 seconds longer", 1),
    "kamal": ("ghost", "Ghost Protocol", "Analyze lasts longer; takedowns fill the special meter", 1),
}

ITEMS = {
    "vada": dict(name="Medu Vada", desc="Restores 40 health", price=30, key="4"),
    "coffee": dict(name="Filter Coffee", desc="Fills 50% of the special meter", price=60, key="5"),
    "kit": dict(name="First-Aid Kit", desc="Fully restores health", price=150, key="6"),
}
ITEM_ORDER = ["vada", "coffee", "kit"]

XP_REWARDS = dict(enemy=12, takedown=20, clue=25, crime=80, mission=250, side=150)
CASH_REWARDS = dict(enemy=10, crime=120, mission=400, side=250)


def xp_for_level(level):
    """XP needed to go from `level` to level + 1."""
    return 120 + 80 * (level - 1)


def skills_for(hid):
    return COMMON_SKILLS + [SIGNATURE_SKILLS[hid]]


class Progression:
    def __init__(self, progress):
        d = progress.setdefault("prog", {})
        d.setdefault("xp", 0)
        d.setdefault("level", 1)
        d.setdefault("points", 0)
        d.setdefault("cash", 100)
        d.setdefault("inventory", {"vada": 2, "coffee": 1, "kit": 0})
        sk = d.setdefault("skills", {})
        for hid in HERO_ORDER:
            sk.setdefault(hid, {})
        self.d = d
        self.on_level_up = None

    # ------------------------------------------------------------ xp
    @property
    def level(self):
        return self.d["level"]

    @property
    def points(self):
        return self.d["points"]

    @property
    def cash(self):
        return self.d["cash"]

    def xp_progress(self):
        return self.d["xp"], xp_for_level(self.d["level"])

    def add_xp(self, amount):
        d = self.d
        d["xp"] += int(amount)
        ups = 0
        while d["xp"] >= xp_for_level(d["level"]):
            d["xp"] -= xp_for_level(d["level"])
            d["level"] += 1
            d["points"] += 1
            ups += 1
        if ups and self.on_level_up:
            self.on_level_up(d["level"])
        return ups

    def add_cash(self, amount):
        self.d["cash"] = max(0, self.d["cash"] + int(amount))

    def reward(self, kind, mult=1.0):
        """Pay a reward out; returns the (rupees, xp) actually given."""
        cash = int(CASH_REWARDS.get(kind, 0) * mult)
        xp = int(XP_REWARDS.get(kind, 0) * mult)
        self.add_cash(cash)
        self.add_xp(xp)
        return cash, xp

    # --------------------------------------------------------- skills
    def rank(self, hid, key):
        return self.d["skills"].get(hid, {}).get(key, 0)

    def can_upgrade(self, hid, key):
        mx = next((s[3] for s in skills_for(hid) if s[0] == key), 0)
        return self.d["points"] > 0 and self.rank(hid, key) < mx

    def upgrade(self, hid, key):
        if not self.can_upgrade(hid, key):
            return False
        self.d["skills"][hid][key] = self.rank(hid, key) + 1
        self.d["points"] -= 1
        return True

    def max_hp(self, hid, base):
        return base * (1.0 + 0.15 * self.rank(hid, "vitality"))

    def damage_mult(self, hid):
        return 1.0 + 0.10 * self.rank(hid, "power")

    def cooldown_mult(self, hid):
        return 1.0 - 0.15 * self.rank(hid, "focus")

    def meter_mult(self, hid):
        return 1.0 + 0.20 * self.rank(hid, "momentum")

    def air_jumps(self, hid, base):
        return base + (1 if self.rank(hid, "acrobat") else 0)

    # ------------------------------------------------------ inventory
    def count(self, item):
        return self.d["inventory"].get(item, 0)

    def add_item(self, item, n=1):
        inv = self.d["inventory"]
        inv[item] = min(9, inv.get(item, 0) + n)

    def take_item(self, item):
        if self.count(item) <= 0:
            return False
        self.d["inventory"][item] -= 1
        return True

    def buy(self, item):
        price = ITEMS[item]["price"]
        if self.cash < price or self.count(item) >= 9:
            return False
        self.d["cash"] -= price
        self.add_item(item)
        return True
