"""Shared actor physics (movement, gravity, collisions, hits) and melee resolution."""
import math

from panda3d.core import Vec3

from .characters import ATTACKS
from .humanoid import Humanoid

GRAVITY = 18.0


def heading_of(dx, dy):
    return math.degrees(math.atan2(-dx, dy))


def fwd_of(h):
    r = math.radians(h)
    return Vec3(-math.sin(r), math.cos(r), 0)


def angle_diff(a, b):
    return (b - a + 180.0) % 360.0 - 180.0


class Actor:
    def __init__(self, session, look, scale=1.0, gait=None, radius=0.36):
        self.s = session
        self.h = Humanoid(look, scale, gait)
        self.np = self.h.root
        self.np.reparentTo(session.base.render)
        self.scale = scale
        self.pos = Vec3(0, 0, 0)
        self.vel = Vec3(0, 0, 0)
        self.push = Vec3(0, 0, 0)
        self.vz = 0.0
        self.heading = 0.0
        self.grounded = True
        self.radius = radius * scale
        self.height = 1.8 * scale
        self.max_hp = 100
        self.hp = 100
        self.dead = False
        self.in_water = False
        self.invuln = 0.0
        self.speed2d = 0.0
        self.step_timer = 0.0
        self.collide_actors = True
        self.script_vel = None

    # ---------------------------------------------------------------- utils
    def place(self, x, y, h=0.0, z=None):
        if z is None:
            z = self.s.world.ground_at(x, y, 1.0, step=1.2)
        self.pos = Vec3(x, y, z)
        self.heading = h
        self.vel = Vec3(0, 0, 0)
        self.push = Vec3(0, 0, 0)
        self.vz = 0.0
        self.apply()

    def forward(self):
        return fwd_of(self.heading)

    def chest(self):
        return self.pos + Vec3(0, 0, 1.25 * self.scale)

    def head_pos(self):
        return self.pos + Vec3(0, 0, 1.7 * self.scale)

    def dist2d(self, other):
        p = other.pos if hasattr(other, "pos") else other
        return math.hypot(p.x - self.pos.x, p.y - self.pos.y)

    def turn_towards(self, target_h, dt, rate=720.0):
        d = angle_diff(self.heading, target_h)
        step = rate * dt
        if abs(d) <= step:
            self.heading = target_h
        else:
            self.heading += step if d > 0 else -step

    def face_point(self, p, dt=None, rate=720.0):
        h = heading_of(p.x - self.pos.x, p.y - self.pos.y)
        if dt is None:
            self.heading = h
        else:
            self.turn_towards(h, dt, rate)

    def apply(self):
        self.np.setPos(self.pos)
        self.np.setH(self.heading)

    # -------------------------------------------------------------- physics
    def physics(self, dt, desired=None, accel=20.0):
        if desired is not None:
            dv = desired - Vec3(self.vel.x, self.vel.y, 0)
            a = accel if self.grounded else accel * 0.35
            m = dv.length()
            if m > a * dt:
                dv *= a * dt / m
            self.vel.x += dv.x
            self.vel.y += dv.y
        world = self.s.world
        step_v = self.vel + self.push
        x = self.pos.x + step_v.x * dt
        y = self.pos.y + step_v.y * dt
        x, y, hit = world.resolve(x, y, self.pos.z, self.radius, self.height)
        if hit and self.push.length() > 2.0:
            self.on_wall_hit()
        self.push *= max(0.0, 1.0 - 6.0 * dt)
        self.vz -= GRAVITY * dt
        z = self.pos.z + self.vz * dt
        ground = world.ground_at(x, y, max(z, self.pos.z), radius=self.radius * 0.6)
        was = self.grounded
        if z <= ground:
            if not was and self.vz < -4:
                self.on_land(-self.vz)
            z = ground
            self.vz = 0.0
            self.grounded = True
        elif was and self.vz <= 0 and z - ground < 0.45:
            z = ground  # follow steps/curbs down
            self.vz = 0.0
            self.grounded = True
        else:
            self.grounded = False
        self.speed2d = math.hypot(x - self.pos.x, y - self.pos.y) / max(dt, 1e-5)
        self.pos = Vec3(x, y, z)
        wr = self.s.city.water_rect
        self.in_water = bool(wr and wr[0] < x < wr[2] and wr[1] < y < wr[3] and z < self.s.city.water_z)

    def on_land(self, speed):
        pass

    def on_wall_hit(self):
        pass

    def separate(self, others):
        if not self.collide_actors:
            return
        for o in others:
            if o is self or o.dead or not o.collide_actors:
                continue
            dx, dy = self.pos.x - o.pos.x, self.pos.y - o.pos.y
            r = self.radius + o.radius
            d2 = dx * dx + dy * dy
            if 1e-6 < d2 < r * r and abs(self.pos.z - o.pos.z) < 1.5:
                d = math.sqrt(d2)
                push = (r - d) * 0.5
                self.pos.x += dx / d * push
                self.pos.y += dy / d * push

    # --------------------------------------------------------------- damage
    def take_hit(self, dmg, from_pos, stun="light", kb=2.0, attacker=None):
        raise NotImplementedError


def resolve_melee(session, attacker, atk, hit_set, targets, dmg_mult=1.0, reach_bonus=0.0):
    """Apply one strike of an attack. Returns number of targets hit."""
    origin = attacker.pos
    fwd = attacker.forward()
    reach = atk["reach"] + reach_bonus
    half_arc = atk["arc"] / 2.0
    hits = 0
    for t in targets:
        if t is attacker or t.dead or t in hit_set:
            continue
        dx, dy = t.pos.x - origin.x, t.pos.y - origin.y
        dist = math.hypot(dx, dy) - t.radius
        if dist > reach or abs(t.pos.z - origin.z) > 1.7:
            continue
        if half_arc < 180 and dist > 0.5:
            ang = math.degrees(math.acos(max(-1.0, min(1.0, (dx * fwd.x + dy * fwd.y) / max(1e-5, math.hypot(dx, dy))))))
            if ang > half_arc:
                continue
        hit_set.add(t)
        if t.take_hit(atk["dmg"] * dmg_mult, origin, atk["stun"], atk["kb"], attacker):
            hits += 1
            heavy = atk["stun"] in ("knockdown", "launch", "heavy")
            session.fx.impact(t.chest(), heavy)
            session.audio.play(atk.get("sfx", "punch"), 0.9, rate=0.9 + session.rnd.random() * 0.2, pos=t.pos)
    # breakables
    for b in session.breakables:
        if b.broken or b in hit_set:
            continue
        d = math.hypot(b.pos.x - origin.x, b.pos.y - origin.y)
        if d < reach + 0.5:
            hit_set.add(b)
            b.smash(session)
    return hits


def attack_data(name):
    return ATTACKS[name]
