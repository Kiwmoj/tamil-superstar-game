"""Road traffic: cars, auto-rickshaws, buses and syndicate water tankers that
drive (on the left, as in India) along looped routes, brake for pedestrians,
the player and each other, and honk when held up."""
import math
import random

from panda3d.core import NodePath, Vec3

from . import models as M
from .actors import heading_of


class Vehicle:
    def __init__(self, session, loop, kind, rnd, start_frac):
        self.s = session
        self.loop = loop
        self.kind = kind
        if kind == "auto":
            node, (W, L) = M.build_auto()
            self.vmax = rnd.uniform(7, 9)
        elif kind == "bus":
            node, (W, L) = M.build_bus(rnd.choice([(0.75, 0.15, 0.1), (0.1, 0.35, 0.65), (0.15, 0.5, 0.3)]))
            self.vmax = 8.0
        elif kind == "tanker":
            node, (W, L) = M.build_tanker()
            self.vmax = 8.5
        else:
            node, (W, L) = M.build_car(rnd=rnd, kind=rnd.choice(["sedan", "hatch"]))
            self.vmax = rnd.uniform(9, 12)
        self.W, self.L = W, L
        self.np = session.base.render.attachNewNode(node)
        self.np.flattenStrong()
        # place along loop
        self.seg_lens = []
        total = 0.0
        for i in range(len(loop)):
            a, b = loop[i], loop[(i + 1) % len(loop)]
            l = math.hypot(b[0] - a[0], b[1] - a[1])
            self.seg_lens.append(l)
            total += l
        self.total = total
        self.dist = start_frac * total
        self.speed = self.vmax
        self.hold = 0.0
        self.ghost = 0.0
        self.honk_cool = 0.0
        self.pos = Vec3(0, 0, 0)
        self.heading = 0.0
        self._place()

    def _point_at(self, dist):
        dist %= self.total
        for i, l in enumerate(self.seg_lens):
            if dist <= l:
                a, b = self.loop[i], self.loop[(i + 1) % len(self.loop)]
                t = dist / l
                return Vec3(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0), (b[0] - a[0]) / l, (b[1] - a[1]) / l
            dist -= l
        a = self.loop[0]
        return Vec3(a[0], a[1], 0), 1, 0

    def _place(self):
        p, dx, dy = self._point_at(self.dist)
        # smooth heading around corners by looking slightly ahead
        q, _, _ = self._point_at(self.dist + 3.0)
        d = q - p
        if d.length() > 0.01:
            self.heading = heading_of(d.x, d.y)
        else:
            self.heading = heading_of(dx, dy)
        self.pos = p
        self.dir = Vec3(dx, dy, 0)
        self.np.setPos(p)
        self.np.setH(self.heading)

    def forward(self):
        r = math.radians(self.heading)
        return Vec3(-math.sin(r), math.cos(r), 0)

    def blocked(self, others):
        f = self.forward()
        look = 4.0 + self.speed * 0.9 + self.L / 2
        best = None
        cands = []
        p = self.s.player
        if p is not None and not p.dead:
            cands.append((p.pos, 1.2, True))
        for e in self.s.enemies:
            if not e.dead:
                cands.append((e.pos, 1.0, True))
        for n in self.s.crowd.npcs:
            if not n.np.isHidden() and abs(n.pos.x - self.pos.x) < 20 and abs(n.pos.y - self.pos.y) < 20:
                cands.append((n.pos, 1.0, True))
        if self.ghost <= 0:
            for v in others:
                if v is not self and abs(v.pos.x - self.pos.x) < 25 and abs(v.pos.y - self.pos.y) < 25:
                    cands.append((v.pos, v.W * 0.5 + 0.4, False))
        for pos, rad, person in cands:
            d = pos - self.pos
            ahead = d.x * f.x + d.y * f.y
            if ahead <= 0 or ahead > look:
                continue
            lateral = abs(d.x * f.y - d.y * f.x)
            if lateral < self.W / 2 + rad:
                if best is None or ahead < best[0]:
                    best = (ahead, person)
        return best

    def update(self, dt, others):
        self.honk_cool = max(0.0, self.honk_cool - dt)
        self.ghost = max(0.0, self.ghost - dt)
        b = self.blocked(others)
        target = self.vmax
        if b is not None:
            ahead, person = b
            stop_d = self.L / 2 + 1.5
            target = 0.0 if ahead < stop_d + 2.0 else self.vmax * min(1.0, (ahead - stop_d) / 10.0)
            if self.speed < 0.3:
                self.hold += dt
                if person and self.hold > 1.5 and self.honk_cool <= 0:
                    self.honk_cool = 4.0
                    self.s.audio.play("horn", 0.7, pos=self.pos, max_dist=50)
                if not person and self.hold > 3.5:
                    self.ghost = 2.5
                    self.hold = 0.0
        else:
            self.hold = 0.0
        # slow for corners
        p, dx, dy = self._point_at(self.dist + 6)
        if dx * self.dir.x + dy * self.dir.y < 0.5:
            target = min(target, 5.0)
        acc = 6.0 if target > self.speed else 14.0
        if self.speed < target:
            self.speed = min(target, self.speed + acc * dt)
        else:
            self.speed = max(target, self.speed - acc * dt)
        self.dist = (self.dist + self.speed * dt) % self.total
        self._place()
        self._push_actors(dt)

    def _push_actors(self, dt):
        f = self.forward()
        right = Vec3(f.y, -f.x, 0)
        actors = [self.s.player] if self.s.player else []
        actors += [e for e in self.s.enemies if not e.dead]
        for a in actors:
            if a is None or a.dead:
                continue
            d = a.pos - self.pos
            lx = d.x * right.x + d.y * right.y
            ly = d.x * f.x + d.y * f.y
            hw, hl = self.W / 2 + a.radius, self.L / 2 + a.radius
            if abs(lx) < hw and abs(ly) < hl and a.pos.z < 2.5:
                # push out along smallest penetration axis
                px = hw - abs(lx)
                py = hl - abs(ly)
                if px < py:
                    a.pos += right * (px if lx > 0 else -px)
                else:
                    a.pos += f * (py if ly > 0 else -py)
                    if ly > 0 and self.speed > 4.0:
                        a.take_hit(12 + self.speed, self.pos - f * 2, "knockdown", self.speed * 0.8, None)
                        self.speed = 0
                        self.s.audio.play("horn", 0.9, pos=self.pos)


class Traffic:
    def __init__(self, session, count):
        self.s = session
        rnd = random.Random(77)
        self.vehicles = []
        loops = session.city.traffic_loops
        kinds = ["car", "car", "auto", "auto", "car", "bus", "tanker", "auto", "car"]
        for k in range(count):
            loop = loops[k % len(loops)]
            self.vehicles.append(Vehicle(session, loop, kinds[k % len(kinds)], rnd, rnd.random()))
        self.enabled = True

    def update(self, dt):
        if not self.enabled:
            return
        cam = self.s.base.camera.getPos(self.s.base.render)
        for v in self.vehicles:
            far = abs(v.pos.x - cam.x) > 160 or abs(v.pos.y - cam.y) > 160
            if far:
                v.dist = (v.dist + v.vmax * dt) % v.total
                if not v.np.isHidden():
                    v.np.hide()
                continue
            if v.np.isHidden():
                v.np.show()
            v.update(dt, self.vehicles)

    def set_enabled(self, on):
        self.enabled = on
        for v in self.vehicles:
            if on:
                v.np.show()
            else:
                v.np.hide()

    def clear_area(self, center, radius):
        """Move vehicles away from a mission arena so fights aren't run over."""
        for v in self.vehicles:
            for _ in range(20):
                if math.hypot(v.pos.x - center.x, v.pos.y - center.y) > radius:
                    break
                v.dist = (v.dist + 15) % v.total
                v._place()

    def destroy(self):
        for v in self.vehicles:
            v.np.removeNode()
        self.vehicles = []
