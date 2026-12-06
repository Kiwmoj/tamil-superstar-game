"""GameSession: everything that lives while you are playing.

It owns the player, enemies, companions, story NPCs, interactables, the
mission runner, free-roam events, pause menu and save/load, and offers the
small API the other modules call back into (slow-mo, hit-stop, spawning ...).
"""
import math
import random

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib, Vec3

from . import models as M
from . import savegame
from .achievements import Achievements
from .actors import Actor, heading_of, resolve_melee
from .camera import ThirdPersonCamera
from .characters import ATTACKS, HERO_ORDER, HEROES, STORY_LOOKS, thug_look
from .city import HALF, SHADOW_MASK
from .humanoid import ANIMS
from .cutscene import CutActor, Director
from .enemy import Enemy
from .fx import FX
from .hud import HUD
from .interactables import Bell, Breakable, CeilingFan, CoconutCart, Door, Football, Pickup, TeaCounter
from .missions import MissionRunner, Trigger
from .npc import Crowd
from .journal import Journal
from .player import Player
from .uinav import ButtonNav
from .progression import ITEMS, ITEM_ORDER, Progression
from .sidejobs import REEL_SPOTS, SIDE_BY_ID, SIDE_JOBS, FilmReel, SideBeacon, reel_position
from .story import MISSION_BY_ID, MISSIONS
from .traffic import Traffic

DIFFICULTY = {
    # enemy hp, damage, senses, parry window in seconds, attackers at once,
    # and how long an enemy waits after swinging before it may line up again
    # (a multiplier on 0.9-1.8s: the smaller it is, the less the gang rests)
    "easy": (0.75, 0.6, 0.75, 0.26, 2, 1.15),
    "normal": (1.0, 1.0, 1.0, 0.16, 3, 0.6),
    "hard": (1.3, 1.4, 1.3, 0.11, 4, 0.38),
}

TUTORIALS = {
    "move": ["WASD move  -  Shift sprint  -  Ctrl walk  -  Space jump  -  Mouse look",
             "E interact  -  H shows all controls"],
    "combat": ["Left click: combo   Right click: heavy attack   F: dodge",
               "Q: hero ability   R: finisher when the special bar is full"],
    "rajini": ["Rajini shrugs off light hits. Q: STYLE TIME slows the world around him.",
               "R: THUNDER STOMP - a shockwave finisher"],
    "kamal": ["C: crouch - Kamal moves silently. Sneak behind enemies and press E for a takedown.",
              "Q: ANALYZE reveals enemies and evidence. Hold right click to block - time it to counter."],
    "switch": ["Press 1 / 2 / 3 to switch heroes. Your partners fight beside you."],
}


class StoryNPC(CutActor):
    """A named character who stays in the world while a mission needs them."""

    def __init__(self, session, key, look, pos, h, pose=None):
        super().__init__(session, look, pos, h)
        self.key = key
        self.pose = pose
        self.dead = False
        self.script_vel = None
        self.radius = 0.35

    def dist2d(self, other):
        p = other.pos if hasattr(other, "pos") else other
        return math.hypot(p.x - self.pos.x, p.y - self.pos.y)

    def apply(self):
        self.np.setPos(self.pos)
        self.np.setH(self.heading)

    def update(self, dt):
        if self.pose and not self.h.is_playing():
            self.h.play(self.pose, 0.5)
        super().update(dt)


class Companion(Actor):
    """AI partner hero: follows the player and fights alerted enemies."""

    def __init__(self, session, hero_id, pos, h=0.0):
        hero = HEROES[hero_id]
        super().__init__(session, hero["look"], 1.0, hero["gait"])
        self.hero_id = hero_id
        self.hero = hero
        self.max_hp = self.hp = 9999
        self.atk = None
        self.atk_t = 0.0
        self.hit_idx = 0
        self.hit_set = set()
        self.combo_i = 0
        self.cool = 0.5
        self.side = 1.0 if hero_id != "kamal" else -1.0
        self.place(pos.x, pos.y, h)

    def take_hit(self, *a, **k):
        return False

    def update(self, dt):
        s = self.s
        p = s.player
        desired = Vec3(0, 0, 0)
        if self.script_vel is not None:
            desired = self.script_vel
        elif self.atk is not None:
            self._update_attack(dt)
            desired = None
        else:
            self.cool -= dt
            target = None
            best = 16.0
            for e in s.enemies:
                if e.dead or not e.alerted:
                    continue
                d = self.dist2d(e)
                if d < best and e.dist2d(p) < 20:
                    best, target = d, e
            if target is not None:
                self.face_point(target.pos, dt, 600)
                reach = 1.5 + target.radius
                if best > reach:
                    d = target.pos - self.pos
                    d.z = 0
                    d.normalize()
                    desired = d * self.hero["run"] * 0.9
                elif self.cool <= 0:
                    combo = self.hero["combo"]
                    self._start(combo[self.combo_i % len(combo)])
                    self.combo_i += 1
                    if self.combo_i % len(combo) == 0:
                        self.cool = s.rnd.uniform(0.9, 1.6)
            else:
                self.combo_i = 0
                f = p.forward()
                goal = p.pos + Vec3(f.y, -f.x, 0) * 2.2 * self.side - f * 1.6
                d = goal - self.pos
                d.z = 0
                dist = d.length()
                if dist > 40:
                    self.place(goal.x, goal.y, p.heading)
                elif dist > 1.0:
                    d.normalize()
                    spd = self.hero["run"] * (1.2 if dist > 8 else 0.6)
                    desired = d * spd
                    self.turn_towards(heading_of(d.x, d.y), dt, 540)
        self.physics(dt, desired, 22.0)
        self.separate([p] + s.enemies)
        self.h.update(dt, self.speed2d if self.grounded else 0.0, self.grounded, False, s.combat_near)
        self.apply()

    def _start(self, name):
        atk = ATTACKS[name]
        self.atk = atk
        self.atk_t = 0.0
        self.hit_idx = 0
        self.hit_set = set()
        self.atk_dur = ANIMS[atk["anim"]]["dur"] / atk["speed"]
        self.h.play(atk["anim"], atk["speed"])

    def _update_attack(self, dt):
        atk = self.atk
        self.atk_t += dt
        self.vel *= 0.6
        hits = atk["hits"]
        while self.hit_idx < len(hits) and self.atk_t >= hits[self.hit_idx] / atk["speed"]:
            resolve_melee(self.s, self, atk, self.hit_set, self.s.enemies, 0.55)
            self.hit_idx += 1
        if self.atk_t >= self.atk_dur:
            self.atk = None


class Beacon:
    """Glowing pillar marking where the next story chapter starts."""

    def __init__(self, session, mdef):
        self.s = session
        self.mdef = mdef
        st = mdef["start"]
        self.pos = session.spot(st[0], st[1], st[2])
        self.np = session.base.render.attachNewNode(M.build_marker())
        self.np.setPos(self.pos)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setLightOff(1)
        self.np.setDepthWrite(False)
        self.np.setBin("transparent", 10)
        self.np.hide(SHADOW_MASK)
        self.t = 0.0
        title = f"{mdef['chapter']}: {mdef['title']}"
        self.trigger = Trigger(session, self.pos, "beacon", f"Start {title}  ({HEROES[mdef['hero']]['name']})",
                               self._go, radius=3.0)
        self.trigger.once = False
        session.add_interactable(self.trigger)

    def _go(self):
        self.s.start_mission(self.mdef["id"])

    def update(self, dt):
        self.t += dt
        self.np.setScale(1.0 + 0.05 * math.sin(self.t * 3), 1.0 + 0.05 * math.sin(self.t * 3), 1.0)

    def destroy(self):
        self.s.remove_interactable(self.trigger)
        self.np.removeNode()


class StreetCrime:
    """Free-roam random event: a gang shaking down a street corner."""

    KINDS = [
        ("Scorpion thugs are shaking down a shopkeeper", ["thug", "thug", "stick", "thug"]),
        ("A gang is stealing water pots from a colony tap", ["thug", "stick", "thug", "thug", "stick"]),
        ("Syndicate goons are threatening an auto driver", ["stick", "thug", "stick", "thug"]),
        ("A Scorpion enforcer and his crew are blocking the road", ["brute", "thug", "stick", "thug"]),
        ("A Scorpion crew has cornered a bus conductor", ["guard", "stick", "thug", "thug", "stick"]),
    ]

    def __init__(self, session):
        s = self.s = session
        p = s.player
        text, kinds = s.rnd.choice(self.KINDS)
        center = None
        for _ in range(20):
            a = s.rnd.uniform(0, math.tau)
            r = s.rnd.uniform(28, 55)
            x, y = p.pos.x + math.cos(a) * r, p.pos.y + math.sin(a) * r
            if not (-HALF + 10 < x < HALF - 10 and -HALF + 10 < y < HALF - 10):
                continue
            if s.world.point_inside(x, y, 1.0):
                continue
            if abs(s.world.ground_at(x, y, 1.0, step=1.2)) > 0.5:
                continue
            center = Vec3(x, y, 0)
            break
        self.ok = center is not None
        if not self.ok:
            return
        self.center = center
        self.enemies = []
        for k, kind in enumerate(kinds):
            a = k / len(kinds) * math.tau
            e = s.spawn_enemy(dict(kind=kind, pos=(center.x + math.cos(a) * 2.5, center.y + math.sin(a) * 2.5),
                                   h=math.degrees(a) + 90, guard_radius=8.0), "crime")
            self.enemies.append(e)
        s.traffic.clear_area(center, 20)
        s.hud.toast("STREET CRIME: " + text, 3.5, (1, 0.6, 0.4, 1))
        s.audio.play("alert", 0.5)
        self.t = 0.0

    @property
    def marker(self):
        alive = [e for e in self.enemies if not e.dead]
        if not alive:
            return None
        return min(alive, key=lambda e: e.dist2d(self.s.player)).pos

    def update(self, dt):
        self.t += dt
        if all(e.dead for e in self.enemies):
            s = self.s
            s.stats["crimes"] = s.stats.get("crimes", 0) + 1
            mult = len(self.enemies) / 3.0      # a bigger gang is worth more
            cash, xp = s.prog.reward("crime", mult)
            s.hud.toast(f"+{cash} rupees  +{xp} XP", 2.0, (1, 0.9, 0.5, 1))
            s.hud.banner("STREET CLEARED", (0.5, 1, 0.6), 2.0)
            s.audio.play("mission", 0.6)
            s.player.heal(30)
            s.player.meter = min(100.0, s.player.meter + 25)
            s.crowd.cheer_all(self.center, 30)
            return "done"
        if self.t > 30 and all(not e.alerted for e in self.enemies) and self.s.player.dist2d(self.center) > 90:
            for e in self.enemies:
                e.remove()
            return "expired"
        return None


class PauseMenu:
    def __init__(self, session):
        s = self.s = session
        f = s.font_bold
        self.frame = DirectFrame(frameColor=(0, 0, 0, 0.72), frameSize=(-3, 3, -1, 1), sortOrder=80)
        OnscreenText(parent=self.frame, text="PAUSED", pos=(0, 0.55), scale=0.11, fg=(1, 0.8, 0.3, 1), font=f)
        tip = s.mission_title() or s.city.district_at(s.player.pos.x, s.player.pos.y)
        OnscreenText(parent=self.frame, text=tip, pos=(0, 0.44), scale=0.045, fg=(0.85, 0.85, 0.85, 1), font=s.font)
        items = [("Resume", self.resume)]
        if s.mission is not None:
            items.append(("Restart mission", self.restart))
            items.append(("Abandon mission (free roam)", self.abandon))
        items.append(("Save game", self.save))
        if savegame.has_save():
            items.append(("Load last save", self.load))
        items.append(("Hero Journal", self.journal))
        items.append(("Controls", self.controls))
        items.append(("Quit to main menu", self.quit))
        self.buttons = []
        y = 0.28
        for label, cb in items:
            b = DirectButton(parent=self.frame, text=label, text_font=f, text_scale=0.055, text_fg=(1, 1, 1, 1),
                             frameColor=((0.15, 0.15, 0.2, 0.9), (0.85, 0.55, 0.1, 0.95), (0.95, 0.65, 0.15, 1), (0.1, 0.1, 0.1, 0.5)),
                             frameSize=(-0.48, 0.48, -0.045, 0.075), relief=DGG.FLAT, pos=(0, 0, y), command=cb,
                             rolloverSound=None, clickSound=None)
            self.buttons.append(b)
            y -= 0.13
        self.nav = ButtonNav(self.frame, s.inp, s.audio)

    def resume(self):
        self.s.set_paused(False)

    def restart(self):
        self.s.set_paused(False)
        self.s.retry_mission(skip_intro=True)

    def abandon(self):
        self.s.set_paused(False)
        self.s.abandon_mission()

    def save(self):
        if self.s.save_game():
            self.s.set_paused(False)

    def load(self):
        self.s.set_paused(False)
        self.s.app.load_game()

    def journal(self):
        self.s.set_paused(False)
        self.s.open_journal()

    def controls(self):
        self.s.set_paused(False)
        self.s.hud.toggle_help()

    def quit(self):
        self.s.set_paused(False)
        self.s.app.to_menu()

    def destroy(self):
        self.frame.destroy()


# ============================================================================
class GameSession:
    def __init__(self, app, mode="new", progress=None, mission_id=None, hero=None):
        self.app = app
        self.base = app.base
        self.settings = app.settings
        self.city = app.city
        self.world = app.city.world
        self.env = app.env
        self.audio = app.audio
        self.inp = app.inp
        self.font = app.font
        self.font_bold = app.font_bold
        self.rnd = random.Random()
        self.mode = mode
        self.progress = progress or savegame.new_progress()
        self.progress.setdefault("tutorials", [])
        self.stats = self.progress.setdefault("stats", {})
        self.prog = Progression(self.progress)
        self.prog.on_level_up = self._level_up
        self.achievements = Achievements()
        hp, dmg, sense, parry, attackers, cool = DIFFICULTY.get(self.settings["difficulty"],
                                                                DIFFICULTY["normal"])
        self.difficulty_hp, self.difficulty_dmg, self.difficulty_sense = hp, dmg, sense
        self.parry_window = parry        # how long after raising the guard a blow still counters
        self.attackers = attackers       # how many of a gang may swing at once
        self.enemy_cooldown = cool       # how long they rest between swings
        # timers & flags
        self.time = 0.0
        self.slowmo_t = 0.0
        self.slowmo_scale = 1.0
        self.hitstop_t = 0.0
        self.style_time = 0.0
        self.analyze_t = 0.0
        self.ceasefire = False
        self.remove_corpses = True
        self.combat_near = False
        self.marker_pos = None
        self.focus_interactable = None
        self.choice_active = False
        self.switch_allowed = False
        self.boss_listener = None
        self.water_flowing = False
        self.new_game = mode == "new"
        self.doc_open = False
        self.paused = False
        self.pause_menu = None
        self.down_t = None
        self.music_base = "explore"
        # collections
        self.enemies = []
        self.tokens = set()
        self.interactables = []
        self.breakables = []
        self.story_npcs = {}
        self.companions = []
        self.fx = FX(self.base)
        self.player = None
        self.camera = ThirdPersonCamera(self)
        self.director = Director(self)
        start_hero = hero or self.progress.get("hero") or "vijay"
        self.player = Player(self, start_hero)
        self.hud = HUD(self)
        q = self.settings.q
        self.crowd = Crowd(self, q["npcs"])
        self.traffic = Traffic(self, q["traffic"])
        self.destroyed = False
        self._tasks = set()
        self.mission = None
        self.beacon = None
        self.side_beacons = []
        self.reels = []
        self.ball = None
        self.crime = None
        self.crime_t = 75.0
        self._world_props()
        self.env.on_thunder = self._thunder
        self.camera.capture_mouse(True)
        self._start(mode, mission_id)

    # ================================================================ setup
    def spot(self, key, dx=0.0, dy=0.0):
        p = self.city.spots[key]
        z = p[2] if len(p) > 2 else 0.0
        return Vec3(p[0] + dx, p[1] + dy, z)

    def _world_props(self):
        c = self.city
        sp = c.spots
        rnd = random.Random(99)
        if "teashop_door" in sp:
            d = sp["teashop_door"]
            self.add_interactable(Door(self, (d[0] - 0.8, d[1], d[2]), 1.6, ident="teashop_door"))
        if "teashop_counter" in sp:
            self.add_interactable(TeaCounter(self, sp["teashop_counter"]))
        if "fan" in sp:
            self.add_interactable(CeilingFan(self, sp["fan"]))
        if "ball" in sp:
            self.ball = Football(self, sp["ball"])
            self.add_interactable(self.ball)
        if "bell" in sp:
            self.add_interactable(Bell(self, sp["bell"], "bell"))
        for key, dx, dy, h in (("market_center", 4.0, -6.0, 0), ("ground_center", -22.0, 14.0, 90), ("tank_edge", 3.0, -3.0, 180),
                               ("block_2_0", 0.0, -27.5, 0), ("block_3_4", -27.5, 6.0, 90)):
            if key in sp:
                p = self.spot(key, dx, dy)
                if not self.world.point_inside(p.x, p.y, 0.5):
                    self.add_interactable(CoconutCart(self, (p.x, p.y, p.z), h))
        # breakables near markets, depot and warehouses
        for key, n in (("market_center", 8), ("market2_center", 6), ("depot_center", 6), ("warehouse_center", 8),
                       ("yard_5_1", 6), ("yard_5_0", 6), ("pump_yard", 5), ("temple_center", 3)):
            if key not in sp:
                continue
            base = self.spot(key)
            placed = 0
            for _ in range(n * 6):
                if placed >= n:
                    break
                x = base.x + rnd.uniform(-12, 12)
                y = base.y + rnd.uniform(-12, 12)
                if self.world.point_inside(x, y, 0.7):
                    continue
                z = self.world.ground_at(x, y, 1.0, step=1.2)
                kind = rnd.choice(("crate", "crate", "pot", "barrel")) if key != "temple_center" else "pot"
                b = Breakable(self, (x, y, z), kind, rnd)
                self.breakables.append(b)
                self.add_interactable(b)
                placed += 1

    def _start(self, mode, mission_id):
        p = self.progress
        if mode == "new":
            self.start_mission("m1")
        elif mode == "mission":
            self.start_mission(mission_id)
        elif mode == "continue" and p.get("mission"):
            self.start_mission(p["mission"], skip_intro=True)
        else:
            self.free_roam(restore=(mode == "continue"))
        self.crowd.populate(self.player.pos)
        self.tutorial("move")

    # ============================================================= heroes
    def unlocked_heroes(self):
        if self.mode == "free" or "m5" in self.progress["completed"]:
            return list(HERO_ORDER)
        done = self.progress["completed"]
        out = ["vijay"]
        if "m1" in done or "m2" in done:
            out.append("rajini")
        if "m3" in done:
            out.append("kamal")
        return out

    def set_switch(self, on):
        self.switch_allowed = on

    def switch_hero(self, hid):
        p = self.player
        if hid == p.hero_id or p.state not in ("free", "block") or p.dead:
            return
        if hid not in self.unlocked_heroes() and self.mission is None:
            self.hud.toast(f"{HEROES[hid]['name']} hasn't joined the story yet.", 1.6)
            return
        comp = next((c for c in self.companions if c.hero_id == hid), None)
        old = p.hero_id
        if comp is not None:
            # swap places with the partner
            cpos, ch = Vec3(comp.pos), comp.heading
            comp.np.removeNode()
            self.companions.remove(comp)
            newc = Companion(self, old, p.pos, p.heading)
            self.companions.append(newc)
            p.set_hero(hid, entrance=True)
            p.place(cpos.x, cpos.y, ch)
        else:
            p.set_hero(hid, entrance=True)
        self.fx.ring(p.pos, 2.0, HEROES[hid]["color"] + (1,), 0.4)
        self.audio.play("dash", 0.5)
        self.hud.toast(HEROES[hid]["name"] + "  -  " + HEROES[hid]["title"], 1.5, HEROES[hid]["color"] + (1,))

    def spawn_companions(self):
        self.remove_companions()
        p = self.player
        f = p.forward()
        for k, hid in enumerate(h for h in HERO_ORDER if h != p.hero_id):
            side = -1 if k == 0 else 1
            pos = p.pos + Vec3(f.y, -f.x, 0) * 2.0 * side - f * 1.5
            self.companions.append(Companion(self, hid, pos, p.heading))

    def remove_companions(self):
        for c in self.companions:
            c.np.removeNode()
        self.companions = []

    # ============================================================ enemies
    def spawn_enemy(self, spec, group=None):
        if "at" in spec:
            key, dx, dy = spec["at"]
            pos = self.spot(key, dx, dy)
            x, y = pos.x, pos.y
        else:
            x, y = spec["pos"][0], spec["pos"][1]
        patrol = None
        if spec.get("patrol"):
            patrol = []
            for pt in spec["patrol"]:
                v = self.spot(*pt) if isinstance(pt[0], str) else Vec3(pt[0], pt[1], 0)
                patrol.append((v.x, v.y))
        look = spec.get("look")
        if look is None and spec.get("name") == "mani":
            look = thug_look(random.Random(5), "brute")
            look["shirt"] = (0.5, 0.1, 0.08)
        e = Enemy(self, spec["kind"], x, y, spec.get("h", 0.0), group=group, look=look, name=spec.get("name"),
                  patrol=patrol, alert=spec.get("alert", False), guard_radius=spec.get("guard_radius"))
        self.enemies.append(e)
        return e

    def enemies_in_group(self, group):
        return [e for e in self.enemies if e.group == group]

    def enemy_named(self, name):
        for e in reversed(self.enemies):
            if e.name == name:
                return e
        return None

    def release_boss(self, name):
        e = self.enemy_named(name)
        if e is not None:
            e.become_alert(silent=True, spread=False)

    def request_token(self, enemy):
        limit = self.attackers
        self.tokens = {t for t in self.tokens if not t.dead}
        if enemy in self.tokens:
            return True
        if len(self.tokens) < limit or enemy.kind == "boss":
            self.tokens.add(enemy)
            return True
        return False

    def release_token(self, enemy):
        self.tokens.discard(enemy)

    def on_enemy_alert(self, enemy):
        if self.mission is not None:
            self.mission.notify("alert", enemy)
        if self.hud is not None:
            self.hud.toast("You've been spotted!", 1.4, (1, 0.4, 0.3, 1))

    def on_enemy_defeated(self, enemy):
        self.stats["defeated"] = self.stats.get("defeated", 0) + 1
        self.prog.reward("enemy", enemy.t.get("reward", 1))
        if self.mission is not None:
            self.mission.notify("defeat", enemy)
        if self.rnd.random() < 0.18:
            self.spawn_pickup(enemy.pos)

    def on_boss_phase(self, boss, phase):
        if self.boss_listener is not None:
            self.boss_listener.on_phase(boss, phase)

    def _clear_enemies(self):
        for e in self.enemies:
            if not e.removed:
                e.remove()
        self.enemies = []
        self.tokens = set()

    # ======================================================= story actors
    def spawn_story_npc(self, key, look_key, pos, h=0.0, pose=None):
        old = self.story_npcs.pop(key, None)
        if old is not None:
            old.remove()
        look = STORY_LOOKS[look_key] if isinstance(look_key, str) else look_key
        n = StoryNPC(self, key, look, pos, h, pose)
        self.story_npcs[key] = n
        if pose:
            n.h.play(pose, 0.5)
        return n

    def story_actor(self, key):
        if key in self.story_npcs:
            return self.story_npcs[key]
        for c in self.companions:
            if c.hero_id == key:
                return c
        return self.enemy_named(key)

    def _clear_story_npcs(self):
        for n in self.story_npcs.values():
            n.remove()
        self.story_npcs = {}

    # ======================================================= interactables
    def add_interactable(self, obj):
        self.interactables.append(obj)
        return obj

    def remove_interactable(self, obj):
        if obj in self.interactables:
            self.interactables.remove(obj)
        if obj in self.breakables:
            self.breakables.remove(obj)
        obj.destroy()
        if self.focus_interactable is obj:
            self.focus_interactable = None

    def spawn_pickup(self, pos):
        self.add_interactable(Pickup(self, (pos.x, pos.y, pos.z)))

    def try_interact(self):
        it = self.focus_interactable
        if it is None:
            # chat with a passer-by
            n = self.crowd.near(self.player.pos, 2.4)
            if n is not None and self.mission is None:
                line = n.talk()
                if line:
                    self.hud.subtitle("Passer-by", line, (0.85, 0.85, 0.85), 3.0)
                    return True
            return False
        if it.can_use(self.player):
            it.use(self.player)
            return True
        return False

    def on_interact(self, ident):
        if self.mission is not None:
            self.mission.notify("interact", ident)

    def show_document(self, title, text):
        self.hud.show_document(title, text)
        self.doc_open = True
        self.audio.play("clue", 0.8)
        self.stats["clues"] = self.stats.get("clues", 0) + 1
        self.prog.reward("clue")

    def _update_focus(self):
        p = self.player
        best, bd = None, 99.0
        if not self.director.active and not p.dead:
            for it in self.interactables:
                if it.prompt is None or it.radius <= 0 or not it.enabled:
                    continue
                d = p.dist2d(it.pos)
                if d < it.radius and d < bd and abs(it.pos.z - p.pos.z) < 2.5:
                    best, bd = it, d
        self.focus_interactable = best

    # ============================================================ effects
    def slowmo(self, scale, dur):
        self.slowmo_scale = scale
        self.slowmo_t = max(self.slowmo_t, dur) if scale < 1 else dur
        if scale < 1:
            self.audio.set_music_rate(0.8)
        else:
            self.audio.set_music_rate(1.0)

    def hitstop(self, t):
        self.hitstop_t = max(self.hitstop_t, t)

    def shake(self, a):
        self.camera.shake(a)

    def start_style_time(self, dur):
        self.style_time = dur
        self.audio.play("slowmo_in", 0.9)
        self.audio.set_music_rate(0.85)
        self.hud.banner("STYLE TIME", (1, 0.8, 0.25), 1.2)
        self.fx.aura(self.player.pos, (1, 0.8, 0.3, 1))

    def start_analyze(self, dur):
        self.analyze_t = dur
        self.audio.play("analyze", 0.9)
        self.hud.banner("ANALYZE", (0.5, 1, 0.6), 1.0)

    def _thunder(self, delay):
        self._later(delay, "thunder", lambda: self.audio.play("thunder", 0.9, rate=self.rnd.uniform(0.8, 1.1)))

    def tutorial(self, name):
        done = self.progress.setdefault("tutorials", [])
        if name in done or name not in TUTORIALS:
            return
        done.append(name)
        for k, line in enumerate(TUTORIALS[name]):
            self._later(0.6 + k * 4.2, f"tut_{name}_{k}", lambda line=line: self.hud.toast(line, 4.0, (0.8, 0.95, 1, 1)))

    # ========================================================== cutscenes
    def enter_cutscene(self):
        self.player.locked = True
        self.player.crouch = False
        if self.player.state in ("block", "attack", "dodge", "dash"):
            self.player.state = "free"
            self.player.h.stop_action()
        self.hud.letterbox(True)
        self.hud.set_visible(False)
        self.crowd.hide_all(True)

    def exit_cutscene(self):
        self.player.locked = False
        self.player.script_vel = None
        self.camera.override = None
        self.camera.yaw = self.player.heading
        self.hud.letterbox(False)
        self.hud.set_visible(True)
        self.crowd.hide_all(False)
        for e in self.enemies:
            e.script_vel = None

    # ============================================================ missions
    def _later(self, delay, name, fn):
        """Run fn after `delay`, unless this session has been destroyed."""
        self._tasks.add(name)

        def run(task):
            self._tasks.discard(name)
            if not self.destroyed:
                fn()
        self.base.taskMgr.doMethodLater(delay, run, name)

    def mission_title(self):
        if self.mission is None:
            return None
        d = self.mission.d
        return f"{d['chapter']}: {d['title']}"

    def _cleanup_mission(self):
        if self.mission is not None:
            self.mission.cleanup()
        self.mission = None
        if self.director.active:
            self.director.on_done = None
            self.director.skip()
        self.director.cleanup_kept()
        self._clear_enemies()
        self._clear_story_npcs()
        self.remove_companions()
        self.hud.set_boss(None, "")
        self.hud.hide_choice()
        self.choice_active = False
        self.boss_listener = None
        self.marker_pos = None
        gate = getattr(self, "gate", None)
        if gate is not None:
            self.remove_interactable(gate)
            gate.box.active = False
            self.gate = None

    def start_mission(self, mid, skip_intro=False):
        mdef = MISSION_BY_ID.get(mid) or SIDE_BY_ID[mid]
        self._cleanup_mission()
        if self.beacon is not None:
            self.beacon.destroy()
            self.beacon = None
        self._end_crime()
        self._clear_side_content()
        self.water_flowing = False
        self.player.dead = False
        self.player.state = "free"
        self.player.h.stop_action()
        self.progress["mission"] = mid
        self.mission = MissionRunner(self, mdef, skip_intro=skip_intro)
        self.music_base = mdef.get("music", "explore")
        self.mission.start()
        if not skip_intro:
            self.new_game = False

    def retry_mission(self, skip_intro=True):
        if self.mission is None:
            return
        mid = self.mission.d["id"]
        self.hud.set_fade(1.0)
        self.hud.fade(0.0, 1.0)
        self.start_mission(mid, skip_intro=skip_intro)

    def abandon_mission(self):
        self.progress["mission"] = None
        self._cleanup_mission()
        self.free_roam()

    def mission_complete(self, runner):
        mid = runner.d["id"]
        side = runner.d.get("side")
        done = self.progress.setdefault("side_done", []) if side else self.progress["completed"]
        first = mid not in done
        if first:
            done.append(mid)
            self.prog.reward("side" if side else "mission")
            reward = "Job reward: +250 rupees  +150 XP" if side else "Chapter reward: +400 rupees  +250 XP"
            self._later(3.6, "chapter_reward", lambda: self.hud.toast(reward, 2.5, (1, 0.9, 0.5, 1)))
        self.stats["missions"] = len(self.progress["completed"])
        mins = int(runner.time // 60)
        secs = int(runner.time % 60)
        self.progress["mission"] = None
        self.mission = None
        self.hud.banner("JOB COMPLETE" if side else "MISSION COMPLETE", (1, 0.85, 0.3), 3.5)
        self.hud.toast(f"{runner.d['chapter']}: {runner.d['title']}  -  time {mins}:{secs:02d}", 3.5)
        self.audio.play("mission", 0.9)
        self.director.cleanup_kept()
        self._clear_story_npcs()
        self.remove_companions()
        self.hud.set_boss(None, "")
        for e in self.enemies:
            if not e.dead:
                e.remove()
        self.enemies = [e for e in self.enemies if e.dead and not e.removed]
        if side:
            pass
        elif mid == "m6":
            self.progress["finished"] = True
            self._later(4.0, "endnote", lambda: self.hud.toast(
                "Story complete! Vel Nagar is yours to roam - all three heroes unlocked.", 5.0, (0.6, 1, 0.7, 1)))
        self.free_roam(keep_position=True)
        self.save_game(quiet=True)

    def free_roam(self, restore=False, keep_position=False):
        p = self.progress
        self.mission = None
        self.env.time_flow = True
        self.music_base = "explore"
        if restore:
            self.env.set_time(p.get("time", 9.0))
            self.env.set_weather(p.get("weather", "clear"), instant=True)
            pos = p.get("pos")
            if pos:
                self.player.place(pos[0], pos[1], p.get("heading", 0.0))
            else:
                self.player.place(*self.safe_spot())
        elif not keep_position:
            hid = self.player.hero_id
            sp = self.city.spawns.get(hid) or self.city.spawns.get("vijay")
            self.player.place(sp[0], sp[1], sp[2] if len(sp) > 2 else 0.0)
            self.env.set_time(9.0)
            self.env.set_weather("clear", instant=True)
        else:
            if self.env.weather == "storm":
                self.env.set_weather("rain")
        self.camera.yaw = self.player.heading
        self.switch_allowed = len(self.unlocked_heroes()) > 1
        self.audio.play_music(self.hero_music())
        self.hud.set_objective("Vel Nagar - free roam", "")
        self._place_beacon()

    def _place_beacon(self):
        if self.beacon is not None:
            self.beacon.destroy()
            self.beacon = None
        if self.mode == "free":
            self._place_side_content()
            return
        self._place_side_content()
        nxt = next((m for m in MISSIONS if m["id"] not in self.progress["completed"]), None)
        if nxt is not None:
            self.beacon = Beacon(self, nxt)
            self.hud.set_objective("Next: " + nxt["chapter"] + " - " + nxt["title"],
                                   "Go to the golden beacon and press E  (" + HEROES[nxt["hero"]]["name"] + ")")

    def _end_crime(self):
        if self.crime is not None:
            for e in getattr(self.crime, "enemies", []):
                if not e.dead:
                    e.remove()
        self.crime = None
        self.crime_t = self.rnd.uniform(60, 110)

    # ============================================================== player
    def on_player_hurt(self, dmg):
        self.hud.hurt(dmg)
        self.stats["damage_taken"] = self.stats.get("damage_taken", 0) + dmg

    def on_player_down(self):
        self.down_t = 0.0
        self.audio.play("fail", 0.7)
        self.slowmo(0.4, 1.2)
        others = [h for h in self.unlocked_heroes() if h != self.player.hero_id and self.player.hp_by[h] > 20]
        if self.switch_allowed and others and self.mission is not None:
            self.hud.banner(HEROES[self.player.hero_id]["name"].upper() + " IS DOWN", (1, 0.4, 0.3), 2.0)
            self.down_switch = others[0]
        else:
            self.hud.banner("KNOCKED OUT", (1, 0.3, 0.25), 2.5)
            self.down_switch = None

    def _update_down(self, real_dt):
        if self.down_t is None:
            return
        self.down_t += real_dt
        p = self.player
        if self.down_switch and self.down_t > 1.6:
            dead = p.hero_id
            p.dead = False
            p.hp_by[dead] = 1
            p.set_hero(self.down_switch, entrance=True)
            p.state = "free"
            self.down_t = None
            self.hud.toast(f"{HEROES[dead]['name']} needs a breather - {HEROES[p.hero_id]['name']} steps in!", 2.5)
            return
        if self.down_t > 1.4 and self.down_t - real_dt <= 1.4:
            self.hud.fade(1.0, 1.2)
        if self.down_t > 2.6:
            self.down_t = None
            p.dead = False
            p.full_heal()
            p.state = "free"
            p.h.stop_action()
            self.stats["knockouts"] = self.stats.get("knockouts", 0) + 1
            if self.mission is not None:
                self.hud.toast("Try again - the mission restarts from its beginning.", 3.0)
                self.retry_mission(skip_intro=True)
            else:
                self._clear_enemies()
                self._end_crime()
                p.place(*self.safe_spot())
                self.hud.toast("You wake up at the tea stall. Selvi kept your tea warm.", 3.0)
            self.hud.fade(0.0, 1.0)

    def safe_spot(self):
        if self.mission is not None:
            st = self.mission.d["start"]
            v = self.spot(st[0], st[1], st[2])
            return (v.x, v.y, st[3])
        o = self.spot("teashop_out")
        return (o.x, o.y, 180.0)

    # ============================================================ save/load
    def snapshot(self):
        p = self.progress
        pl = self.player
        p["hero"] = pl.hero_id
        p["pos"] = [pl.pos.x, pl.pos.y, pl.pos.z]
        p["heading"] = pl.heading
        p["time"] = self.env.hour
        p["weather"] = self.env.weather
        p["mode"] = self.mode
        return p

    def save_game(self, quiet=False):
        if self.director.active or self.player.dead:
            if not quiet:
                self.hud.toast("Can't save right now.", 1.5)
            return False
        if self.combat_near and not quiet:
            self.hud.toast("Can't save during a fight.", 1.5)
            return False
        savegame.save(self.snapshot())
        if not quiet:
            self.hud.toast("Game saved." + ("  (mission checkpoint)" if self.mission else ""), 1.8, (0.6, 1, 0.6, 1))
        else:
            self.hud.toast("Autosaved.", 1.4, (0.6, 1, 0.6, 1))
        return True

    # ======================================================== progression
    def _level_up(self, level):
        self.hud.banner(f"LEVEL {level}", (1, 0.85, 0.3), 2.5)
        self.hud.toast("Skill point earned - press J to open the Hero Journal", 3.0, (1, 0.9, 0.5, 1))
        self.audio.play("mission", 0.7)
        self.player.full_heal()

    def _announce_achievement(self, title, desc):
        self.hud.toast(f"ACHIEVEMENT UNLOCKED: {title}  -  {desc}", 3.5, (1, 0.85, 0.3, 1))
        self.audio.play("clue", 0.7)

    def check_achievements(self):
        for title, desc in self.achievements.check(self):
            self._announce_achievement(title, desc)

    def use_item(self, item):
        p = self.player
        if p.dead or p.locked:
            return False
        if item in ("vada", "kit") and p.hp >= p.max_hp - 0.5:
            self.hud.toast("Health is already full.", 1.2)
            return False
        if item == "coffee" and p.meter >= 100:
            self.hud.toast("Special meter is already full.", 1.2)
            return False
        if not self.prog.take_item(item):
            self.hud.toast(f"No {ITEMS[item]['name']} left - buy more at the tea stall (J).", 1.6)
            return False
        if item == "vada":
            p.heal(40)
        elif item == "kit":
            p.heal(p.max_hp)
        elif item == "coffee":
            p.meter = min(100.0, p.meter + 50)
        self.audio.play("heal", 0.6)
        self.fx.heal(p.pos)
        self.hud.toast(f"{ITEMS[item]['name']}: {ITEMS[item]['desc'].lower()}", 1.4, (0.6, 1, 0.6, 1))
        self.stats["items_used"] = self.stats.get("items_used", 0) + 1
        return True

    def near_shop(self):
        try:
            return self.player.dist2d(self.spot("teashop_out")) < 14.0 and not self.combat_near
        except KeyError:
            return False

    def open_journal(self, page="Skills"):
        if self.paused:
            return
        self.paused = True
        self.pause_menu = Journal(self, page)
        self.camera.capture_mouse(False)
        self.audio.play("ui_click", 0.5)

    # ===================================================== side jobs & reels
    def side_available(self, job):
        return job["requires"] in self.progress["completed"]

    def side_jobs_status(self):
        done = self.progress.setdefault("side_done", [])
        out = []
        for j in SIDE_JOBS:
            if j["id"] in done:
                state = "done"
            elif self.mission is not None and self.mission.d["id"] == j["id"]:
                state = "active"
            elif self.side_available(j):
                state = "open"
            else:
                state = "locked"
            desc = j["desc"] if state != "locked" else f"Unlocks after {MISSION_BY_ID[j['requires']]['chapter']}."
            out.append((j["title"], desc, state))
        return out

    def all_side_done(self):
        return len(self.progress.get("side_done", [])) >= len(SIDE_JOBS)

    def total_reels(self):
        return len(REEL_SPOTS)

    def all_reels_found(self):
        return len(self.progress.get("reels", [])) >= len(REEL_SPOTS)

    def collect_reel(self, idx):
        found = self.progress.setdefault("reels", [])
        if idx in found:
            return
        found.append(idx)
        self.prog.add_cash(75)
        self.prog.add_xp(60)
        self.audio.play("clue", 0.8)
        self.fx.aura(self.player.pos, (1, 0.85, 0.3, 1), 10, 0.8)
        self.hud.toast(f"Film reel {len(found)}/{len(REEL_SPOTS)} found  (+75 rupees, +60 XP)", 2.5, (1, 0.9, 0.5, 1))
        if len(found) >= len(REEL_SPOTS):
            self.hud.banner("ALL REELS FOUND", (1, 0.85, 0.3), 3.0)
        self.check_achievements()

    def _place_side_content(self):
        """Blue beacons for open side jobs, and the reels not yet collected."""
        self._clear_side_content()
        done = self.progress.setdefault("side_done", [])
        for j in SIDE_JOBS:
            if j["id"] not in done and self.side_available(j):
                self.side_beacons.append(SideBeacon(self, j))
        found = set(self.progress.setdefault("reels", []))
        for i in range(len(REEL_SPOTS)):
            if i not in found:
                r = FilmReel(self, i, reel_position(self, i))
                self.reels.append(r)
                self.add_interactable(r)

    def _clear_side_content(self):
        for b in self.side_beacons:
            b.destroy()
        self.side_beacons = []
        for r in self.reels:
            self.remove_interactable(r)
            r.destroy()
        self.reels = []

    # ============================================================== pause
    def set_paused(self, on):
        if on == self.paused:
            return
        self.paused = on
        if on:
            self.pause_menu = PauseMenu(self)
            self.camera.capture_mouse(False)
            self.audio.play("ui_click", 0.5)
        else:
            if self.pause_menu is not None:
                self.pause_menu.destroy()
                self.pause_menu = None
            self.camera.capture_mouse(True)
            self.inp.clear()

    # ============================================================= update
    def update(self, real_dt):
        real_dt = min(real_dt, 0.1)
        inp = self.inp
        if self.paused:
            nav = getattr(self.pause_menu, "nav", None)
            if nav is not None:
                nav.update()
            if hasattr(self.pause_menu, "page_step"):
                if inp.pressed("prev_page"):
                    self.pause_menu.page_step(-1)
                elif inp.pressed("next_page"):
                    self.pause_menu.page_step(1)
            if inp.pressed("escape") or (isinstance(self.pause_menu, Journal) and (inp.pressed("j") or inp.pressed("tab"))):
                inp.consume("escape")
                self.set_paused(False)
            return
        # documents
        if self.doc_open:
            if inp.pressed("escape") or inp.pressed("e") or inp.pressed("space") or inp.pressed("enter") or inp.pressed("mouse1"):
                for k in ("escape", "e", "space", "enter", "mouse1"):
                    inp.consume(k)
                self.hud.hide_document()
                self.doc_open = False
            self.camera.update(0.0, real_dt)
            self.hud.update(real_dt)
            return
        if inp.pressed("escape") and not self.director.active and not self.choice_active:
            inp.consume("escape")
            self.set_paused(True)
            return
        if (inp.pressed("j") or inp.pressed("tab")) and not self.director.active and not self.choice_active:
            self.open_journal()
            return
        # time scale
        scale = 1.0
        if self.hitstop_t > 0:
            self.hitstop_t -= real_dt
            scale = 0.03
        elif self.slowmo_t > 0:
            self.slowmo_t -= real_dt
            scale = self.slowmo_scale
            if self.slowmo_t <= 0:
                self.slowmo_scale = 1.0
                self.audio.set_music_rate(0.85 if self.style_time > 0 else 1.0)
        dt = real_dt * scale
        self.time += dt
        if self.style_time > 0:
            self.style_time -= real_dt
            if self.style_time <= 0:
                self.audio.play("slowmo_out", 0.7)
                self.audio.set_music_rate(1.0)
        self.analyze_t = max(0.0, self.analyze_t - real_dt)
        self.progress["playtime"] = self.progress.get("playtime", 0.0) + real_dt

        self.director.update(real_dt)
        self.player.locked = self.director.active
        # hero switching, saves
        if not self.director.active and not self.choice_active:
            for k, hid in zip(("1", "2", "3"), HERO_ORDER):
                if inp.pressed(k):
                    if self.switch_allowed:
                        self.switch_hero(hid)
                    elif self.mission is not None:
                        self.hud.toast("Hero switching unlocks later in the story.", 1.4)
                    else:
                        self.switch_hero(hid)
            if inp.pressed("f5"):
                self.save_game()
            if inp.pressed("f9"):
                self.app.load_game()
                return
            if inp.pressed("h"):
                self.hud.toggle_help()
            for item in ITEM_ORDER:
                if inp.pressed(ITEMS[item]["key"]):
                    self.use_item(item)

        # actors
        self.player.update(dt)
        edt = dt * (0.35 if self.style_time > 0 else 1.0)
        for e in self.enemies:
            if not e.removed:
                e.update(edt)
        if any(e.removed for e in self.enemies):
            self.enemies = [e for e in self.enemies if not e.removed]
        for c in self.companions:
            c.update(dt)
        for n in self.story_npcs.values():
            n.update(dt)
        for it in list(self.interactables):
            it.update(dt)
        dead = [it for it in self.interactables if isinstance(it, Pickup) and it.used]
        for it in dead:
            self.remove_interactable(it)
        self._update_focus()
        danger = None
        for e in self.enemies:
            if not e.dead and e.alerted and e.dist2d(self.player) < 25:
                danger = self.player.pos
                break
        self.combat_near = danger is not None
        self.crowd.update(dt, danger)
        self.traffic.update(dt)
        self.fx.update(dt)

        # missions / free roam
        if self.mission is not None:
            self.mission.update(dt)
        else:
            if self.beacon is not None:
                self.beacon.update(dt)
            for b in self.side_beacons:
                b.update(dt)
            if self.crime is not None:
                r = self.crime.update(dt)
                self.marker_pos = self.crime.marker
                if r:
                    self.crime = None
                    self.crime_t = self.rnd.uniform(70, 130)
                    self.marker_pos = None
            elif not self.director.active:
                self.marker_pos = self.beacon.pos if self.beacon is not None else None
                self.crime_t -= dt
                if self.crime_t <= 0:
                    c = StreetCrime(self)
                    self.crime = c if c.ok else None
                    self.crime_t = self.rnd.uniform(60, 110)
        self._update_down(real_dt)
        if not self.director.active:
            for title, desc in self.achievements.update(self, real_dt):
                self._announce_achievement(title, desc)
        self._update_audio()
        interior = self.city.interior_at(self.player.pos.x, self.player.pos.y)
        self.env.update(dt, self.player.pos, interior)
        self.camera.update(dt, real_dt)
        self.hud.update(real_dt)

    def hero_music(self):
        """Each hero has his own free-roam theme."""
        return "hero_" + self.player.hero_id

    def _update_audio(self):
        a = self.audio
        if not self.director.active:
            boss = self.boss_listener is not None
            if boss:
                want = "theme"
            elif self.combat_near:
                want = "action"
            elif self.music_base == "explore":
                want = self.hero_music()
            else:
                want = self.music_base
            a.play_music(want)
        env = self.env
        rain = env.w_cur[1]
        interior = self.city.interior_at(self.player.pos.x, self.player.pos.y) is not None
        a.set_ambience("rain", rain * (0.35 if interior else 0.8))
        day = 0.0 if env.night > 0.5 else 1.0
        a.set_ambience("city", (0.15 if interior else 0.45) * (0.4 + 0.6 * day))
        near_water = False
        if "tank" in self.city.spots:
            near_water = self.player.dist2d(self.spot("tank")) < 25
        a.set_ambience("water", 0.5 if near_water else 0.0)

    # ============================================================= cleanup
    def destroy(self):
        self.base.taskMgr.remove("thunder")
        self.base.taskMgr.remove("endnote")
        for name in TUTORIALS:
            for k in range(4):
                self.base.taskMgr.remove(f"tut_{name}_{k}")
        if self.pause_menu is not None:
            self.pause_menu.destroy()
        self.director.on_done = None
        if self.director.active:
            self.director.active = False
        for a in list(self.director.actors.values()):
            if isinstance(a, CutActor):
                a.remove()
        self.destroyed = True
        for name in list(self._tasks):
            self.base.taskMgr.remove(name)
        self._tasks.clear()
        self.director.actors = {}
        if self.mission is not None:
            self.mission.cleanup()
        self._clear_enemies()
        self._clear_story_npcs()
        self.remove_companions()
        self._clear_side_content()
        if self.beacon is not None:
            self.beacon.destroy()
        for it in list(self.interactables):
            it.destroy()
            box = getattr(it, "box", None)
            if box is not None:
                self.world.remove(box)
        self.interactables = []
        self.breakables = []
        self.crowd.destroy()
        self.traffic.destroy()
        self.fx.clear()
        for rig in self.player.rigs.values():
            rig.root.removeNode()
        self.hud.destroy()
        self.hud = None
        self.env.on_thunder = None
        self.camera.capture_mouse(False)
        self.camera.override = None
        for name in ("rain", "city", "water"):
            self.audio.set_ambience(name, 0.0)
