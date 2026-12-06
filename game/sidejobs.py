"""Side jobs and collectibles for free roam.

Side jobs use the same mission framework as the story chapters. Each one
shows as a blue beacon once its story requirement is met, and can be played
with any unlocked hero unless it says otherwise. Hidden film reels are
scattered around Vel Nagar for collectors. All writing here is original.
"""
import math

from panda3d.core import TransparencyAttrib, Vec3

from .city import SHADOW_MASK
from .interactables import Clue, Interactable
from .meshgen import MeshBuilder
from .missions import Defeat, Do, GoTo, Step, Trigger, Use, Waves


def P(s, key, dx=0.0, dy=0.0, dz=0.0):
    v = s.spot(key, dx, dy)
    return (v.x, v.y, v.z + dz)


def E(kind, key, dx, dy, h=0.0, **kw):
    d = dict(kind=kind, at=(key, dx, dy), h=h)
    d.update(kw)
    return d


def _talk_shot(cs, dist=2.6, side=0.8):
    p = cs.s.player
    f = p.forward()
    r = Vec3(f.y, -f.x, 0)
    pos = p.pos + f * dist + r * side
    cs.shot((pos.x, pos.y, p.pos.z + 1.7), (p.pos.x, p.pos.y, p.pos.z + 1.5), 45)


def _hero_line(cs, lines):
    hid = cs.s.player.hero_id
    return cs.say(hid, lines.get(hid, lines.get("any", "")))


# ------------------------------------------------------------ s1: tanker
def build_s1(s):
    def setup(s):
        s.spawn_story_npc("driver", "driver", P(s, "depot_center", 3, 2), 200)

    def intro(cs):
        s = cs.s
        cs.anim("driver", "talk")
        _talk_shot(cs)
        yield cs.say("driver", "They've parked a Scorpion tanker at the depot again - filled from the city main, I swear it.")
        yield cs.say("driver", "Four of their fellows guard it. Nobody dares to touch it.")
        yield _hero_line(cs, {"vijay": "Then I'll touch it. Gently. Mostly.",
                              "rajini": "Nobody dared. Until now.",
                              "kamal": "Four guards for one tanker means the cargo is worth more than water to them."})

    return dict(setup=setup, intro=intro, steps=[
        GoTo(at=("depot_center", 0, -6), radius=8, text="Reach the tanker at the bus depot"),
        Defeat(spawns=[E("thug", "depot_center", 2, -9, 0), E("stick", "depot_center", -2, -10, 0),
                       E("thug", "depot_center", 4, -12, 20), E("stick", "depot_center", -4, -12, -20)],
               text="Beat the tanker guards"),
        Use(make=lambda s: Trigger(s, P(s, "depot_center", 0, -12), "tap", "Open the tanker tap for the colony"),
            text="Open the tanker's tap so the colony gets the water"),
    ])


# ----------------------------------------------------- s2: jasmine baskets
def build_s2(s):
    spots = [("market_center", 6, 4), ("market2_center", -5, 3), ("market_gate", 5, -6)]

    def setup(s):
        s.spawn_story_npc("meenakshi", "meenakshi", P(s, "market_gate", 3.0, 1.0), 200)

    def intro(cs):
        s = cs.s
        cs.anim("meenakshi", "talk")
        _talk_shot(cs)
        yield cs.say("meenakshi", "Kanna, those rascals kicked over my jasmine baskets and scattered them across the bazaar.")
        yield cs.say("meenakshi", "Three baskets. The temple order is due by evening!")
        yield _hero_line(cs, {"vijay": "Three baskets, Paati? I'll have them back before the flowers wilt.",
                              "rajini": "Evening is a long time away, Paati. Relax.",
                              "kamal": "Footprints, petals... they'll leave a trail. Give me a few minutes."})

    def baskets(s):
        out = []
        for i, (k, dx, dy) in enumerate(spots):
            out.append(Trigger(s, P(s, k, dx, dy), f"basket{i}", "Pick up the jasmine basket"))
        return out

    def outro(cs):
        s = cs.s
        cs.anim("meenakshi", "victory")
        _talk_shot(cs)
        yield cs.say("meenakshi", "All three! May you live a hundred years, kanna. Take some vadas for the road.")
        s.prog.add_item("vada", 2)

    return dict(setup=setup, intro=intro, outro=outro, steps=[
        Use(make=baskets, text="Collect the scattered jasmine baskets"),
        Use(make=lambda s: Trigger(s, s.story_actor("meenakshi").pos, "return", "Return the baskets",
                                   follow=s.story_actor("meenakshi")), text="Bring the baskets back to Meenakshi Paati"),
    ])


# ----------------------------------------------------- s3: penalty practice
def build_s3(s):
    def setup(s):
        s.spawn_story_npc("arun", "arun", P(s, "ground_center", 2.0, 3.0), 160)

    def intro(cs):
        s = cs.s
        cs.anim("arun", "victory")
        _talk_shot(cs)
        yield cs.say("arun", "The district trials are on Sunday! Can you show me how to score - three goals, no excuses!")
        yield _hero_line(cs, {"vijay": "Watch the ball, not the keeper. Three goals coming up.",
                              "rajini": "Football? Kanna, in my day we kicked tins. Same physics.",
                              "kamal": "Angle, power, follow-through. It's geometry with sweat."})

    def setup_count(s):
        s.side_goals0 = s.ball.goals if getattr(s, "ball", None) is not None else 0

    class Goals(Step):
        def start(self, m):
            super().start(m)
            self.marker = self.s.spot("goal_b")

        def debug_complete(self):
            """Used by the automated test: roll the ball at the goal for real."""
            ball = getattr(self.s, "ball", None)
            if ball is None:
                return
            g = self.s.spot("goal_b")
            ball.pos = Vec3(g.x - 4.0, g.y, ball.pos.z)
            ball.kick(Vec3(1, 0, 0), 12.0)

        def update(self, dt):
            ball = getattr(self.s, "ball", None)
            if ball is not None and ball.goals - self.s.side_goals0 >= 3:
                self.done = True

        def status(self):
            ball = getattr(self.s, "ball", None)
            n = (ball.goals - self.s.side_goals0) if ball is not None else 0
            return f"{self.text}  ({min(3, n)}/3)"

    def outro(cs):
        cs.anim("arun", "victory")
        cs.sfx("cheer", 0.7)
        _talk_shot(cs)
        yield cs.say("arun", "Three! I get it now - see the whole field before the ball does!")

    return dict(setup=setup, intro=intro, outro=outro, steps=[
        Do(fn=setup_count),
        Goals(text="Score three goals at Kalai Ground (run or attack into the ball)"),
    ])


# ------------------------------------------------- s4: ledger fragments
def build_s4(s):
    pages = [("warehouse_side", 2.5, 1.5), ("warehouse_gate", -4, 3), ("depot_office", 1.5, -1.0)]
    texts = [
        "Torn ledger page: 'Tanker 14 - 9,000 litres - Vaigai Colony - paid in cash, no receipt.'",
        "Torn ledger page: 'Pump house night shift: N.V. says double the guards on full-moon nights.'",
        "Torn ledger page: 'Councillor's share: 15%. Burn after reading.' Someone clearly didn't.",
    ]

    def intro(cs):
        _talk_shot(cs)
        yield cs.say("kamal", "Neelan's accountant tore up his ledger before he ran. Paper burns slowly in this damp.")
        yield cs.say("kamal", "Three fragments. Analyze will show me where they fell.")

    def make(s):
        return [Clue(s, P(s, k, dx, dy, 0.05), f"page{i}", "Ledger fragment", texts[i], "Pick up the page")
                for i, (k, dx, dy) in enumerate(pages)]

    def outro(cs):
        _talk_shot(cs)
        yield cs.say("kamal", "A councillor on the syndicate's payroll. That ink will dry - and it will testify.")

    return dict(intro=intro, outro=outro, steps=[
        Do(fn=lambda s: s.tutorial("kamal")),
        Use(make=make, text="Find the three torn ledger pages (Q: Analyze reveals them)", hide_marker=True),
    ])


# ------------------------------------------------------ s5: temple watch
def build_s5(s):
    def setup(s):
        s.spawn_story_npc("priest", "priest", P(s, "temple_center", 0, 4), 180)

    def intro(cs):
        s = cs.s
        cs.anim("priest", "talk")
        _talk_shot(cs)
        yield cs.say("priest", "Some of Neelan's leftover men swore revenge on the temple. They come after the last puja.")
        yield _hero_line(cs, {"vijay": "Then they'll meet a coach who doesn't believe in revenge. Only in defence.",
                              "rajini": "Let them come. The bell will ring for them too.",
                              "kamal": "Leftovers without a leader. Loud, angry, and badly organised."})

    return dict(setup=setup, intro=intro, steps=[
        GoTo(at=("temple_center", 0, -4), radius=7, text="Stand watch in the temple square"),
        Waves(waves=[[E("thug", "temple_gate", 2, -4, 0), E("stick", "temple_gate", -2, -4, 0), E("thug", "temple_gate", 0, -7, 0)],
                     [E("brute", "temple_gate", 0, -6, 0), E("stick", "temple_gate", 3, -8, 0), E("guard", "temple_gate", -3, -8, 0)]],
              text="Defend the temple"),
    ])


# ------------------------------------------------------- s6: Mani's return
def build_s6(s):
    def setup(s):
        s.spawn_story_npc("selvi", "selvi", P(s, "teashop_out", 1.5, 1.5), 180)

    def intro(cs):
        s = cs.s
        cs.anim("selvi", "talk")
        _talk_shot(cs)
        yield cs.say("selvi", "Kaatu Mani walked out on bail this morning. He's gathering a crew in the second bazaar.")
        yield cs.say("selvi", "He's telling everyone the heroes were lucky.")
        yield _hero_line(cs, {"vijay": "Lucky? Let's play the rematch, then.",
                              "rajini": "Luck is for those who need it.",
                              "kamal": "A man that loud is trying to convince himself."})

    return dict(setup=setup, intro=intro, steps=[
        GoTo(at=("market2_center", 0, -4), radius=8, text="Find Kaatu Mani in the second bazaar"),
        Defeat(spawns=[E("brute", "market2_center", 0, 3, 180, name="mani2"), E("stick", "market2_center", 3, 2, 180),
                       E("stick", "market2_center", -3, 2, 180), E("thug", "market2_center", 4, 5, 180),
                       E("thug", "market2_center", -4, 5, 180)],
               text="Put Kaatu Mani's crew down for good"),
    ])


def _job(id, title, requires, start, build, desc, hero=None, music="action"):
    return dict(id=id, chapter="Side Job", title=title, requires=requires, start=start, build=build, desc=desc,
                hero=hero, time=None, weather=None, music=music, side=True)


SIDE_JOBS = [
    _job("s1", "Tanker Tap", "m2", ("depot_entry", -3, 10, 180), build_s1,
         "A syndicate tanker sits full at the depot. Open its tap for the people."),
    _job("s2", "Scattered Jasmine", "m1", ("market_gate", 0, -6, 0), build_s2,
         "Help Meenakshi Paati recover her jasmine baskets before the temple order.", music="explore"),
    _job("s3", "Penalty Practice", "m1", ("ground_center", -1.5, -2.5, 20), build_s3,
         "Teach Arun how to score before the district trials.", music="explore"),
    _job("s4", "Torn Ledger", "m3", ("warehouse_gate", 0, -5, 0), build_s4,
         "Kamal only: find the pages Neelan's accountant tried to destroy.", hero="kamal", music="stealth"),
    _job("s5", "Temple Watch", "m5", ("temple_center", 0, -8, 0), build_s5,
         "Neelan's leftovers plan revenge on the temple after the last puja."),
    _job("s6", "Mani's Rematch", "m4", ("teashop_out", 0, 0, 180), build_s6,
         "Kaatu Mani is out on bail and wants a rematch in the second bazaar."),
]
SIDE_BY_ID = {j["id"]: j for j in SIDE_JOBS}


class SideBeacon:
    """A blue pillar marking where a side job starts."""

    def __init__(self, session, job):
        self.s = session
        self.job = job
        st = job["start"]
        self.pos = session.spot(st[0], st[1], st[2])
        mb = MeshBuilder("side_marker")
        mb.cylinder(0, 0, 0, 0.45, 30, (0.3, 0.7, 1.0, 0.3), segs=14, caps=False)
        mb.cylinder(0, 0, 0, 1.1, 0.08, (0.4, 0.8, 1.0, 0.8), segs=18, caps=False, radius_top=1.2)
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setLightOff(1)
        self.np.setDepthWrite(False)
        self.np.setBin("transparent", 10)
        self.np.hide(SHADOW_MASK)
        self.t = 0.0
        self.trigger = Trigger(session, self.pos, "side_" + job["id"], f"Side job: {job['title']}", self._go, radius=2.6)
        self.trigger.once = False
        session.add_interactable(self.trigger)

    def _go(self):
        s = self.s
        hero = self.job.get("hero")
        if hero and s.player.hero_id != hero:
            if hero in s.unlocked_heroes():
                s.player.set_hero(hero, entrance=True)
            else:
                s.hud.toast("This job needs a hero you haven't unlocked yet.", 2.0)
                return
        s.start_mission(self.job["id"])

    def update(self, dt):
        self.t += dt
        k = 1.0 + 0.06 * math.sin(self.t * 2.5)
        self.np.setScale(k, k, 1.0)

    def destroy(self):
        self.s.remove_interactable(self.trigger)
        self.np.removeNode()


# ----------------------------------------------------------- film reels
REEL_SPOTS = [
    ("ground_center", 14, 9), ("goal_a", 3, 4), ("market_center", -6, -3), ("market2_center", 5, -5),
    ("depot_buses", 2, 3), ("depot_entry", -6, 4), ("temple_gate", 6, -2), ("tank_edge", -3, 2),
    ("warehouse_gate", 5, -3), ("teashop_out", -6, -2), ("pump_gate_out", 4, -4), ("temple_center", -7, 5),
]


class FilmReel(Interactable):
    """Collectible: a spinning golden film reel. Walk into it to collect."""
    prompt = None
    radius = 0.0

    def __init__(self, session, idx, pos):
        super().__init__(session, pos, f"reel{idx}")
        self.idx = idx
        mb = MeshBuilder("reel")
        gold = (0.95, 0.75, 0.2)
        mb.cylinder(0, 0, -0.03, 0.26, 0.06, gold, segs=16, top_color=(1.0, 0.85, 0.35))
        mb.cylinder(0, 0, -0.035, 0.07, 0.07, (0.15, 0.12, 0.1), segs=10)
        for k in range(5):
            a = k / 5 * math.tau
            mb.cylinder(math.cos(a) * 0.15, math.sin(a) * 0.15, -0.036, 0.04, 0.072, (0.2, 0.15, 0.1), segs=8)
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setP(90)
        self.np.setPos(self.pos + Vec3(0, 0, 0.8))
        self.np.hide(SHADOW_MASK)
        self.t = idx * 0.7

    def update(self, dt):
        if self.np is None:
            return
        self.t += dt
        self.np.setH(self.t * 90)
        self.np.setZ(self.pos.z + 0.8 + math.sin(self.t * 2.4) * 0.1)
        p = self.s.player
        if p is not None and not self.used and p.dist2d(self.pos) < 1.1 and abs(p.pos.z - self.pos.z) < 2.0:
            self.used = True
            self.s.collect_reel(self.idx)
            self.np.removeNode()
            self.np = None


def reel_position(s, idx):
    key, dx, dy = REEL_SPOTS[idx]
    base = s.spot(key, 0, 0)
    world = s.world
    for k in range(12):
        f = 1.0 - k * 0.08
        x, y = base.x + dx * f, base.y + dy * f
        if not world.point_inside(x, y, 0.6):
            return (x, y, world.ground_at(x, y, base.z + 1.0, step=1.2))
    return (base.x, base.y, base.z)
