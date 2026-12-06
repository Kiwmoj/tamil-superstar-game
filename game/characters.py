"""Hero, enemy and townsfolk definitions.

The heroes are original, stylised low-poly approximations. Their outfits are
inspired by each actor's recent film role (described from public knowledge,
no scanned likenesses or film assets are used). Each hero has its own gait, move list, stats and abilities so
the three play very differently.
"""
import random

# ------------------------------------------------------------------ attacks
# hits: times (s, in animation time) when the strike connects.
# stun: light | heavy | knockdown | launch
ATTACKS = {
    # Vijay - fast, agile chains
    "v_jab": dict(anim="jab", speed=1.25, hits=[0.08], dmg=9, reach=1.7, arc=75, kb=1.2, stun="light", lunge=1.2, meter=6, sfx="punch"),
    "v_cross": dict(anim="cross", speed=1.25, hits=[0.09], dmg=10, reach=1.7, arc=75, kb=1.5, stun="light", lunge=1.2, meter=6, sfx="punch"),
    "v_hook": dict(anim="hook", speed=1.2, hits=[0.13], dmg=13, reach=1.8, arc=110, kb=2.5, stun="heavy", lunge=1.0, meter=8, sfx="punch_heavy"),
    "v_spin": dict(anim="spin_kick", speed=1.1, hits=[0.14, 0.3], dmg=12, reach=2.2, arc=360, kb=5.0, stun="knockdown", lunge=0.8, meter=10, sfx="kick"),
    "v_heavy": dict(anim="flying_kick", speed=1.0, hits=[0.16, 0.3], dmg=16, reach=2.1, arc=80, kb=7.0, stun="launch", lunge=6.0, meter=10, sfx="kick"),
    # Rajinikanth - slow, devastating
    "r_hay": dict(anim="haymaker", speed=1.0, hits=[0.32], dmg=22, reach=2.0, arc=120, kb=5.0, stun="heavy", lunge=0.8, meter=9, sfx="punch_heavy"),
    "r_hammer": dict(anim="hammer", speed=1.0, hits=[0.36], dmg=26, reach=2.1, arc=90, kb=3.0, stun="knockdown", lunge=0.6, meter=10, sfx="smash"),
    "r_palm": dict(anim="double_palm", speed=1.0, hits=[0.28], dmg=32, reach=2.4, arc=100, kb=10.0, stun="launch", lunge=1.2, meter=12, sfx="smash"),
    "r_heavy": dict(anim="shoulder_charge", speed=1.0, hits=[0.15, 0.25, 0.35], dmg=12, reach=1.9, arc=90, kb=7.0, stun="knockdown", lunge=7.0, meter=8, sfx="punch_heavy"),
    # Kamal Haasan - precise, technical (kalari-inspired)
    "k_palm": dict(anim="palm_strike", speed=1.2, hits=[0.08], dmg=9, reach=1.7, arc=70, kb=1.5, stun="light", lunge=1.0, meter=7, sfx="punch"),
    "k_elbow": dict(anim="elbow", speed=1.2, hits=[0.1], dmg=11, reach=1.6, arc=100, kb=2.0, stun="heavy", lunge=0.8, meter=7, sfx="punch"),
    "k_knee": dict(anim="knee", speed=1.15, hits=[0.14], dmg=13, reach=1.5, arc=70, kb=2.0, stun="heavy", lunge=0.9, meter=8, sfx="kick"),
    "k_side": dict(anim="side_kick", speed=1.1, hits=[0.14], dmg=18, reach=2.3, arc=60, kb=7.0, stun="knockdown", lunge=1.0, meter=10, sfx="kick"),
    "k_counter": dict(anim="counter", speed=1.0, hits=[0.22], dmg=34, reach=2.0, arc=120, kb=8.0, stun="knockdown", lunge=0.4, meter=20, sfx="smash"),
    # enemies
    "e_punch": dict(anim="thug_punch", speed=1.0, hits=[0.42], dmg=8, reach=1.7, arc=70, kb=1.5, stun="light", lunge=1.0, windup=0.32, sfx="punch"),
    "e_swing": dict(anim="thug_swing", speed=1.0, hits=[0.52], dmg=12, reach=2.2, arc=90, kb=2.5, stun="heavy", lunge=0.8, windup=0.4, sfx="stick"),
    "e_slam": dict(anim="brute_slam", speed=1.0, hits=[0.7], dmg=20, reach=2.6, arc=120, kb=6.0, stun="knockdown", lunge=0.5, windup=0.55, sfx="smash"),
    "e_charge": dict(anim="brute_charge", speed=1.0, hits=[0.3, 0.45, 0.6], dmg=7, reach=1.8, arc=80, kb=6.0, stun="knockdown", lunge=9.0, windup=0.25, sfx="punch_heavy"),
    "b_combo": dict(anim="hook", speed=0.85, hits=[0.15], dmg=14, reach=1.9, arc=110, kb=3.0, stun="heavy", lunge=1.2, windup=0.18, sfx="punch_heavy"),
}

# ------------------------------------------------------------------- heroes
HEROES = {
    "vijay": dict(
        id="vijay", name="Vijay", title="THALAPATHY", color=(0.25, 0.6, 1.0),
        role="Coach of Kalai Football Ground. Never walks past someone in trouble.",
        style="Fast & agile - long combos, double jump, dash strikes",
        film="Leo (2023)",
        look=dict(skin=(0.56, 0.38, 0.27), shirt=(0.16, 0.16, 0.17), jacket=(0.3, 0.21, 0.14), coat_tail=(0.3, 0.21, 0.14),
                  scarf=(0.42, 0.4, 0.36), pants=(0.1, 0.11, 0.14), shoes=(0.2, 0.13, 0.08), boots=True,
                  hair=(0.04, 0.03, 0.03), hair_style="swept", beard="full", beard_color=(0.06, 0.05, 0.04),
                  sleeves="long", watch=True, build=0.97, belt=(0.18, 0.11, 0.06)),
        gait=dict(stride=1.12, arm=1.25, bob=1.3, lean=3.0, swagger=0.15, run_lean=18.0, elbow=20.0, step_len=0.8, run_step=1.3),
        hp=140, walk=2.6, run=7.6, jump=6.4, air_jumps=1, accel=28.0,
        combo=["v_jab", "v_cross", "v_hook", "v_spin"], heavy="v_heavy",
        ability=dict(name="Rush Dash", cooldown=5.0, desc="Blitz forward through enemies"),
        finisher=dict(name="Whirlwind Finale", desc="Leaping spin-kick storm around you"),
        dodge="dodge",
    ),
    "rajini": dict(
        id="rajini", name="Rajinikanth", title="SUPERSTAR", color=(1.0, 0.78, 0.2),
        role="Retired conductor of Route 21. The whole city still calls him Thalaivar.",
        style="Overwhelming power - super armour, Style Time slow-motion, shockwaves",
        film="Jailer (2023)",
        look=dict(skin=(0.42, 0.28, 0.2), shirt=(0.9, 0.88, 0.82), pants=(0.22, 0.22, 0.24), shoes=(0.08, 0.06, 0.05),
                  hair=(0.86, 0.86, 0.84), hair_style="slick", beard="goatee", beard_color=(0.8, 0.8, 0.78),
                  mustache_color=(0.85, 0.85, 0.83), glasses="frames", sleeves="long", build=1.02,
                  watch=True, belt=(0.1, 0.08, 0.06)),
        gait=dict(stride=0.92, arm=1.35, bob=0.55, lean=-4.0, swagger=1.0, run_lean=8.0, elbow=10.0, step_len=0.7, run_step=1.1,
                  idle_sway=0.6),
        hp=210, walk=2.1, run=6.0, jump=5.0, air_jumps=0, accel=18.0, armor=True,
        combo=["r_hay", "r_hammer", "r_palm"], heavy="r_heavy",
        ability=dict(name="Style Time", cooldown=16.0, desc="Bend time - the world slows, you don't"),
        finisher=dict(name="Thunder Stomp", desc="A stomp that knocks down everyone nearby"),
        dodge="sway",
    ),
    "kamal": dict(
        id="kamal", name="Kamal Haasan", title="ULAGANAYAGAN", color=(0.45, 0.95, 0.55),
        role="Retired forensic investigator. Sees what everyone else misses.",
        style="Tactical - parry & counter, stealth takedowns, Analyze vision",
        film="Vikram (2022)",
        look=dict(skin=(0.63, 0.46, 0.34), shirt=(0.07, 0.07, 0.08), jacket=(0.1, 0.1, 0.11), pants=(0.08, 0.08, 0.09),
                  shoes=(0.06, 0.05, 0.05), boots=True, hair=(0.5, 0.49, 0.47), hair_style="slick", beard="full",
                  beard_color=(0.56, 0.55, 0.53), mustache="thick", mustache_color=(0.4, 0.39, 0.38),
                  sleeves="long", build=0.98, watch=True, belt=(0.05, 0.05, 0.05)),
        gait=dict(stride=0.95, arm=0.8, bob=0.7, lean=2.0, swagger=0.05, run_lean=14.0, elbow=25.0, step_len=0.72, run_step=1.18),
        hp=130, walk=2.3, run=6.7, jump=5.6, air_jumps=0, accel=24.0, stealthy=True,
        combo=["k_palm", "k_elbow", "k_knee", "k_side"], heavy="block",
        ability=dict(name="Analyze", cooldown=10.0, desc="Reveal clues and enemies through walls"),
        finisher=dict(name="Pressure Point Chain", desc="Strike the nerve points of up to four foes"),
        dodge="dodge",
    ),
}
HERO_ORDER = ["vijay", "rajini", "kamal"]

# ------------------------------------------------------------------ enemies
ENEMY_TYPES = {
    "thug": dict(hp=40, speed=4.4, scale=1.0, attacks=["e_punch"], armor=False, reward=1),
    "stick": dict(hp=48, speed=4.2, scale=1.0, attacks=["e_swing", "e_punch"], armor=False, weapon="stick", reward=1),
    "guard": dict(hp=55, speed=4.6, scale=1.02, attacks=["e_swing", "e_punch"], armor=False, weapon="stick", reward=1),
    "brute": dict(hp=150, speed=3.6, scale=1.2, attacks=["e_slam", "e_charge"], armor=True, reward=3),
    "boss": dict(hp=640, speed=4.4, scale=1.16, attacks=["b_combo", "e_slam", "e_charge"], armor=True, reward=10),
}


def thug_look(rnd, kind="thug"):
    shirts = [(0.55, 0.08, 0.08), (0.12, 0.12, 0.12), (0.35, 0.1, 0.35), (0.1, 0.25, 0.15), (0.45, 0.25, 0.1)]
    skins = [(0.45, 0.3, 0.2), (0.55, 0.38, 0.27), (0.38, 0.25, 0.17), (0.5, 0.34, 0.23)]
    lungis = [(0.15, 0.25, 0.55), (0.6, 0.15, 0.12), (0.12, 0.35, 0.2), (0.25, 0.22, 0.2)]
    look = dict(skin=rnd.choice(skins), shirt=rnd.choice(shirts), pants=(0.15, 0.15, 0.18),
                hair=(0.05, 0.04, 0.04), hair_style=rnd.choice(["short", "swept", "wavy"]),
                beard=rnd.choice(["stubble", "full", None]), mustache=rnd.choice(["thick", None]),
                sleeves=rnd.choice(["half", "half", "none"]), build=rnd.uniform(1.0, 1.12),
                headband=(0.8, 0.1, 0.1) if rnd.random() < 0.35 else None)
    if rnd.random() < 0.6:
        look["skirt"] = (rnd.choice(lungis), 0.5)
        look["skirt_stripes"] = (0.95, 0.9, 0.85) if rnd.random() < 0.5 else None
        look["bare_legs"] = True
    if kind == "brute":
        look.update(build=1.3, belly=1.0, sleeves="none", shirt=(0.15, 0.12, 0.1), headband=(0.1, 0.1, 0.1), beard="full")
    if kind == "guard":
        look.update(shirt=(0.15, 0.17, 0.2), pants=(0.12, 0.12, 0.14), sleeves="half", headband=None)
        look.pop("skirt", None)
        look.pop("bare_legs", None)
    look["chain"] = rnd.random() < 0.3
    # the syndicate's mark: black scorpion = black shirt with red band? keep red headband/towel for many
    if rnd.random() < 0.4:
        look["towel"] = (0.75, 0.1, 0.1)
    return look


NEELAN_LOOK = dict(skin=(0.48, 0.33, 0.24), shirt=(0.97, 0.97, 0.95), pants=(0.97, 0.97, 0.95),
                   hair=(0.05, 0.05, 0.05), hair_style="swept", mustache="thick", beard=None, sleeves="long",
                   build=1.2, belly=1.0, chain=True, bangle=(0.95, 0.78, 0.2), watch=True,
                   skirt=((0.97, 0.97, 0.95), 0.85), skirt_stripes=(0.85, 0.7, 0.15), towel=(0.95, 0.78, 0.2),
                   tilak=False, glasses="specs")


def civilian_look(rnd):
    skins = [(0.45, 0.3, 0.2), (0.56, 0.39, 0.28), (0.38, 0.25, 0.17), (0.62, 0.45, 0.33), (0.5, 0.34, 0.23)]
    female = rnd.random() < 0.45
    if female:
        saree = rnd.choice([(0.85, 0.15, 0.35), (0.95, 0.6, 0.1), (0.2, 0.5, 0.3), (0.3, 0.2, 0.6), (0.9, 0.3, 0.1),
                            (0.1, 0.45, 0.55), (0.75, 0.1, 0.15)])
        border = rnd.choice([(0.95, 0.78, 0.2), (0.9, 0.9, 0.85), (0.7, 0.1, 0.1)])
        return dict(skin=rnd.choice(skins), shirt=tuple(c * 0.8 for c in saree), pants=saree, hair=(0.04, 0.03, 0.03),
                    hair_style=rnd.choice(["long", "bun"]), sleeves="none", build=0.86, skirt=(saree, 0.92),
                    skirt_stripes=border, bindi=(0.75, 0.05, 0.1), flowers=rnd.random() < 0.6, towel=saree,
                    shoes=(0.3, 0.2, 0.1), bangle=(0.95, 0.75, 0.2))
    shirt = rnd.choice([(0.95, 0.95, 0.95), (0.6, 0.75, 0.9), (0.9, 0.85, 0.6), (0.5, 0.6, 0.45), (0.85, 0.55, 0.5),
                        (0.35, 0.4, 0.6), (0.9, 0.9, 0.8)])
    look = dict(skin=rnd.choice(skins), shirt=shirt, pants=rnd.choice([(0.2, 0.2, 0.25), (0.4, 0.35, 0.3), (0.15, 0.2, 0.35)]),
                hair=rnd.choice([(0.04, 0.03, 0.03), (0.04, 0.03, 0.03), (0.6, 0.6, 0.6)]),
                hair_style=rnd.choice(["short", "swept", "wavy", "bald"]), mustache=rnd.choice(["thick", None, None]),
                beard=rnd.choice([None, "stubble", None]), sleeves=rnd.choice(["half", "long"]), build=rnd.uniform(0.9, 1.08),
                pattern="check" if rnd.random() < 0.2 else None, glasses="specs" if rnd.random() < 0.15 else None)
    if rnd.random() < 0.4:  # veshti
        look["skirt"] = ((0.96, 0.95, 0.9), 0.85)
        look["skirt_stripes"] = rnd.choice([(0.85, 0.7, 0.2), (0.2, 0.5, 0.3), None])
    if rnd.random() < 0.2:
        look["towel"] = (0.95, 0.95, 0.9)
    return look


STORY_LOOKS = {
    "meenakshi": dict(skin=(0.45, 0.3, 0.2), shirt=(0.6, 0.1, 0.15), pants=(0.75, 0.1, 0.2), hair=(0.55, 0.55, 0.55), hair_style="bun",
                      sleeves="none", build=0.88, skirt=((0.75, 0.1, 0.2), 0.92), skirt_stripes=(0.95, 0.78, 0.2), bindi=(0.8, 0.05, 0.1),
                      flowers=True, towel=(0.75, 0.1, 0.2), bangle=(0.95, 0.75, 0.2)),
    "arun": dict(skin=(0.5, 0.34, 0.23), shirt=(0.95, 0.85, 0.1), pants=(0.1, 0.1, 0.12), hair=(0.04, 0.03, 0.03), hair_style="swept",
                 sleeves="half", build=0.85, shoes=(0.9, 0.2, 0.2)),
    "selvi": dict(skin=(0.52, 0.36, 0.25), shirt=(0.1, 0.45, 0.55), pants=(0.1, 0.45, 0.55), hair=(0.04, 0.03, 0.03), hair_style="long",
                  sleeves="none", build=0.86, skirt=((0.1, 0.45, 0.55), 0.92), skirt_stripes=(0.95, 0.78, 0.2), bindi=(0.8, 0.05, 0.1),
                  flowers=True, towel=(0.1, 0.45, 0.55)),
    "driver": dict(skin=(0.45, 0.3, 0.2), shirt=(0.65, 0.6, 0.45), pants=(0.65, 0.6, 0.45), hair=(0.15, 0.15, 0.15), hair_style="short",
                   mustache="thick", sleeves="half", build=1.05),
    "mani": None,  # Kaatu Mani uses brute look
    "priest": dict(skin=(0.5, 0.34, 0.23), shirt=(0.5, 0.34, 0.23), pants=(0.98, 0.85, 0.5), hair=(0.1, 0.1, 0.1), hair_style="bald",
                   sleeves="none", build=1.0, skirt=((0.98, 0.85, 0.5), 0.9), tilak=True, towel=(0.95, 0.95, 0.9)),
}


def make_rng(seed=None):
    return random.Random(seed)
