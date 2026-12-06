"""Townsfolk: pedestrians who stroll the sidewalks, chat, react to fights
(flee / cower / cheer), talk to the player, and are recycled around the
player so the streets always feel alive without costing much CPU."""
import math
import random

from panda3d.core import Vec3

from .city import SHADOW_MASK
from .actors import Actor, heading_of
from .characters import civilian_look

LINES = [
    "Vanakkam! Hot day, no? Even the crows are looking for shade.",
    "Water tanker came twice this week and asked double. Double!",
    "My son wants to be a footballer like the boys at Kalai Ground.",
    "The temple festival is next week - you'll come for the procession?",
    "Annamalai's tea is the only honest thing left on this street.",
    "Those black-scorpion fellows were here again, scaring the vendors.",
    "Careful near Warehouse Row after dark, sir.",
    "Ayyo, the bus is late again. Route 21 never used to be late.",
    "If the rain comes, at least we won't have to buy water.",
    "Jasmine, two rupees a muzham! Fresh from the morning market!",
    "You look like someone from the cinema posters...",
    "My grandmother says the reservoir never runs dry. So where is the water?",
]


class NPC(Actor):
    def __init__(self, session, loop, rnd, look=None):
        super().__init__(session, look or civilian_look(rnd), rnd.uniform(0.92, 1.02),
                         dict(stride=rnd.uniform(0.85, 1.05), arm=rnd.uniform(0.6, 1.0), swagger=rnd.uniform(0, 0.3)))
        self.rnd = rnd
        self.loop = loop
        self.collide_actors = True
        self.radius = 0.3
        self.set_loop(loop)
        self.mode = "walk"
        self.mode_t = 0.0
        self.speed = rnd.uniform(1.1, 1.6)
        self.flee_from = None
        self.talk_cool = 0.0
        self.hp = self.max_hp = 50
        self.cheer_t = 0.0
        self.lod = 1
        self.anim_n = 0
        self.anim_acc = 0.0
        self.np.hide(SHADOW_MASK)  # crowd doesn't cast shadows: big saving on integrated GPUs

    def set_loop(self, loop, start=None):
        self.loop = loop
        self.dir = self.rnd.choice((1, -1))
        k = start if start is not None else self.rnd.randrange(len(loop))
        a, b = loop[k], loop[(k + 1) % len(loop)]
        t = self.rnd.random()
        self.place(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        self.target_i = (k + 1) % len(loop) if self.dir > 0 else k

    def take_hit(self, dmg, from_pos, stun="light", kb=2.0, attacker=None):
        return False

    def talk(self):
        if self.talk_cool > 0:
            return None
        self.talk_cool = 6.0
        self.mode = "talk"
        self.mode_t = 0.0
        self.face_point(self.s.player.pos)
        self.h.play("talk", 1.0)
        return self.rnd.choice(LINES)

    def update(self, dt, danger):
        self.mode_t += dt
        self.talk_cool = max(0.0, self.talk_cool - dt)
        desired = Vec3(0, 0, 0)
        if danger is not None and self.mode not in ("flee", "cower"):
            d = self.dist2d(danger)
            if d < 14:
                self.mode = "cower" if (d < 5 and self.rnd.random() < 0.5) else "flee"
                self.mode_t = 0.0
                self.flee_from = Vec3(danger)
                if self.mode == "cower":
                    self.h.play("cower", 0.6)
                elif self.rnd.random() < 0.3:
                    self.s.audio.play("gasp", 0.5, pos=self.pos)
        if self.mode == "walk":
            tgt = self.loop[self.target_i]
            d = Vec3(tgt[0] - self.pos.x, tgt[1] - self.pos.y, 0)
            if d.length() < 0.6:
                self.target_i = (self.target_i + self.dir) % len(self.loop)
                if self.rnd.random() < 0.25:
                    self.mode = "idle"
                    self.mode_t = 0.0
                    self.idle_len = self.rnd.uniform(2, 6)
                    if self.rnd.random() < 0.5:
                        self.h.play("talk", 0.7)
            else:
                d.normalize()
                desired = d * self.speed
                self.turn_towards(heading_of(d.x, d.y), dt, 220)
        elif self.mode == "idle":
            if self.mode_t > self.idle_len:
                self.mode = "walk"
        elif self.mode == "talk":
            if self.mode_t > 3.0:
                self.mode = "walk"
        elif self.mode == "flee":
            d = self.pos - self.flee_from
            d.z = 0
            if d.length() > 0.01:
                d.normalize()
            desired = d * 4.2
            self.turn_towards(heading_of(d.x, d.y), dt, 500)
            if self.mode_t > 5.0 and (danger is None or self.dist2d(danger) > 18):
                self.mode = "walk"
                self._retarget()
        elif self.mode == "cower":
            if self.mode_t > 1.0:
                self.h.play("cower", 0.6) if self.mode_t < 4 else None
            if self.mode_t > 4.5 and (danger is None or self.dist2d(danger) > 8):
                self.mode = "walk"
                self._retarget()
        elif self.mode == "cheer":
            self.face_point(self.s.player.pos, dt, 200)
            if self.mode_t > self.cheer_t:
                self.mode = "walk"
        self.physics(dt, desired, 10.0)
        # animation LOD: distant pedestrians update their rig less often
        self.anim_acc += dt
        self.anim_n += 1
        if self.anim_n >= self.lod:
            self.h.update(self.anim_acc, self.speed2d, self.grounded)
            self.anim_acc = 0.0
            self.anim_n = 0
        self.apply()

    def cheer(self, length=3.0):
        self.mode = "cheer"
        self.mode_t = 0.0
        self.cheer_t = length
        self.h.play("cheer", 1.0)

    def _retarget(self):
        best, bd = 0, 1e9
        for i, p in enumerate(self.loop):
            d = (p[0] - self.pos.x) ** 2 + (p[1] - self.pos.y) ** 2
            if d < bd:
                best, bd = i, d
        self.target_i = best


class Crowd:
    """Owns and recycles pedestrians around the player."""

    def __init__(self, session, count):
        self.s = session
        self.rnd = random.Random(2024)
        self.npcs = []
        self.count = count
        self.recycle_t = 0.0
        self.enabled = True

    def populate(self, center):
        loops = self._near_loops(center, 90)
        for k in range(self.count):
            loop = self.rnd.choice(loops) if loops else self.s.city.npc_loops[0]
            self.npcs.append(NPC(self.s, loop, self.rnd))

    def _near_loops(self, c, r):
        out = []
        for loop in self.s.city.npc_loops:
            cx = sum(p[0] for p in loop) / 4
            cy = sum(p[1] for p in loop) / 4
            if math.hypot(cx - c.x, cy - c.y) < r:
                out.append(loop)
        return out

    def update(self, dt, danger):
        if not self.enabled:
            return
        cam = self.s.base.camera.getPos(self.s.base.render)
        p = self.s.player.pos if self.s.player else cam
        self.recycle_t -= dt
        for n in self.npcs:
            d = math.hypot(n.pos.x - p.x, n.pos.y - p.y)
            if d > 70:
                n.np.hide()
                if self.recycle_t <= 0:
                    loops = self._near_loops(p, 75)
                    if loops:
                        cand = self.rnd.choice(loops)
                        n.set_loop(cand)
                        if math.hypot(n.pos.x - p.x, n.pos.y - p.y) < 25:
                            n.set_loop(cand)
                    self.recycle_t = 0.15
                continue
            n.np.show()
            n.lod = 1 if d < 22 else (2 if d < 40 else 4)
            if d > 45:
                # cheap mode: move along loop without full physics/animation every frame
                n.update(dt, None)
            else:
                n.update(dt, danger)

    def near(self, pos, r=2.2):
        best, bd = None, r
        for n in self.npcs:
            if n.np.isHidden():
                continue
            d = n.dist2d(pos)
            if d < bd:
                best, bd = n, d
        return best

    def cheer_all(self, pos, r=30):
        for n in self.npcs:
            if n.dist2d(pos) < r:
                n.cheer(self.rnd.uniform(2.5, 5.0))

    def hide_all(self, hidden=True):
        self.enabled = not hidden
        for n in self.npcs:
            if hidden:
                n.np.hide()
            else:
                n.np.show()

    def destroy(self):
        for n in self.npcs:
            for rig in [n.h]:
                rig.root.removeNode()
        self.npcs = []
