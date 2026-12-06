"""Interactive objects in the world: doors, tea counter, breakables, clues,
temple bell, football, alarm panels, the pump-house gate, valves, captives."""
import math
import random

from panda3d.core import NodePath, TextNode, Vec3

from . import models as M
from .city import SHADOW_MASK, CURB
from .meshgen import MeshBuilder


class Interactable:
    prompt = "Interact"
    radius = 1.8

    def __init__(self, session, pos, ident=None):
        self.s = session
        self.pos = Vec3(*pos)
        self.id = ident
        self.enabled = True
        self.used = False
        self.np = None

    def can_use(self, player):
        return self.enabled

    def use(self, player):
        pass

    def update(self, dt):
        pass

    def destroy(self):
        if self.np is not None:
            self.np.removeNode()
            self.np = None


class Door(Interactable):
    radius = 2.0

    def __init__(self, session, hinge, width=1.6, axis="x", ident=None):
        super().__init__(session, (hinge[0] + (width / 2 if axis == "x" else 0), hinge[1], hinge[2]), ident)
        mb = MeshBuilder("door")
        mb.box(0, -0.05, 0, width, 0.05, 2.35, (0.45, 0.25, 0.12))
        mb.box(0.1, -0.07, 1.2, width - 0.1, -0.05, 2.2, (0.55, 0.32, 0.16))
        mb.box(width - 0.2, -0.1, 1.0, width - 0.12, -0.07, 1.1, (0.85, 0.75, 0.3))
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(hinge[0], hinge[1] + 0.12, hinge[2])
        self.open = False
        self.angle = 0.0
        self.box = session.world.add(hinge[0], hinge[1], hinge[0] + width, hinge[1] + 0.25, hinge[2] + 2.4, z0=-0.5, tag="door")

    @property
    def prompt(self):
        return "Close door" if self.open else "Open door"

    def use(self, player):
        self.open = not self.open
        self.box.active = not self.open
        self.s.audio.play("door", 0.7, pos=self.pos)

    def update(self, dt):
        target = 100.0 if self.open else 0.0
        self.angle += (target - self.angle) * min(1.0, dt * 6)
        self.np.setH(self.angle)


class TeaCounter(Interactable):
    prompt = "Have a tea (+health)"
    radius = 2.0

    def __init__(self, session, pos, ident="tea"):
        super().__init__(session, pos, ident)
        self.cool = 0.0

    def can_use(self, player):
        return self.cool <= 0

    def use(self, player):
        self.cool = 20.0
        player.heal(60)
        player.h.play("drink", 1.0)
        self.s.audio.play("heal", 0.8)
        self.s.fx.heal(player.pos)
        self.s.hud.toast("Annamalai's strong tea. Health restored.", 2.0)

    def update(self, dt):
        self.cool = max(0.0, self.cool - dt)


class CoconutCart(TeaCounter):
    prompt = "Drink tender coconut (+health)"

    def __init__(self, session, pos, h=0.0, ident=None):
        super().__init__(session, pos, ident)
        mb = MeshBuilder("cart")
        mb.box(-0.9, -0.6, 0.55, 0.9, 0.6, 0.75, (0.5, 0.35, 0.2))
        for k in range(14):
            x = -0.7 + (k % 7) * 0.22
            y = -0.25 + (k // 7) * 0.4
            mb.sphere(x, y, 0.92, 0.17, (0.3, 0.6, 0.2), segs=7, rings=5, scale=(1, 1, 1.2))
        mb.cylinder(-0.9, -0.62, 0.4, 0.38, 0.06, (0.2, 0.2, 0.2), segs=10, axis="x")
        mb.cylinder(0.84, -0.62, 0.4, 0.38, 0.06, (0.2, 0.2, 0.2), segs=10, axis="x")
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos)
        self.np.setH(h)
        session.world.add(self.pos.x - 0.9, self.pos.y - 0.9, self.pos.x + 0.9, self.pos.y + 0.9, self.pos.z + 1.0, tag="cart")

    def use(self, player):
        self.cool = 25.0
        player.heal(45)
        player.h.play("drink", 1.0)
        self.s.audio.play("heal", 0.8)
        self.s.fx.heal(player.pos)
        self.s.hud.toast("Fresh tender coconut. Health restored.", 2.0)


class Breakable(Interactable):
    prompt = None
    radius = 0.0

    def __init__(self, session, pos, kind="crate", rnd=None):
        super().__init__(session, pos)
        rnd = rnd or random.Random()
        mb = MeshBuilder(kind)
        if kind == "crate":
            M.crate(mb, 0, 0, 0, 0.9, rnd.uniform(0, 90))
            self.color = (0.6, 0.45, 0.28)
            r, h = 0.5, 0.9
        elif kind == "pot":
            M.clay_pot(mb, 0, 0, 0, 0.32)
            self.color = (0.7, 0.36, 0.2)
            r, h = 0.35, 0.75
        else:
            M.barrel(mb, 0, 0, 0, (0.15, 0.35, 0.75))
            self.color = (0.15, 0.35, 0.75)
            r, h = 0.35, 0.9
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos)
        self.box = session.world.add(self.pos.x - r, self.pos.y - r, self.pos.x + r, self.pos.y + r, self.pos.z + h, tag="breakable")
        self.broken = False
        self.kind = kind

    def can_use(self, player):
        return False

    def smash(self, session):
        if self.broken:
            return
        self.broken = True
        self.box.active = False
        session.fx.break_apart(self.pos + Vec3(0, 0, 0.4), self.color, 10)
        session.audio.play("break", 0.8, pos=self.pos)
        if self.kind == "barrel":
            session.fx.splash(self.pos + Vec3(0, 0, 0.5), 16)
        self.np.removeNode()
        self.np = None
        # occasional snack pickup
        if session.rnd.random() < 0.35:
            session.spawn_pickup(self.pos)


class Pickup(Interactable):
    radius = 1.2
    prompt = None

    def __init__(self, session, pos):
        super().__init__(session, pos)
        mb = MeshBuilder("vada")
        mb.cylinder(0, 0, 0, 0.16, 0.06, (0.85, 0.55, 0.2), segs=12, top_color=(0.75, 0.45, 0.15))
        mb.cylinder(0, 0, 0, 0.04, 0.07, (0.3, 0.15, 0.05), segs=8)
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos + Vec3(0, 0, 0.35))
        self.t = 0.0

    def update(self, dt):
        self.t += dt
        if self.np is None:
            return
        self.np.setH(self.t * 120)
        self.np.setZ(self.pos.z + 0.35 + math.sin(self.t * 3) * 0.08)
        p = self.s.player
        if p is not None and not self.used and p.dist2d(self.pos) < 1.0:
            self.used = True
            p.heal(25)
            self.s.audio.play("heal", 0.6)
            self.s.hud.toast("Hot medu vada! +25 health", 1.5)
            self.np.removeNode()
            self.np = None
        if self.t > 30 and self.np is not None:
            self.np.removeNode()
            self.np = None
            self.used = True


class Clue(Interactable):
    radius = 1.9

    def __init__(self, session, pos, ident, title, text, prompt="Examine"):
        super().__init__(session, pos, ident)
        self.title = title
        self.text = text
        self._prompt = prompt
        self.t = 0.0
        mb = MeshBuilder("clue")
        if ident == "clue_ledger":
            mb.box(-0.18, -0.13, 0, 0.18, 0.13, 0.05, (0.45, 0.1, 0.1))
            mb.box(-0.17, -0.12, 0.05, 0.17, 0.12, 0.06, (0.95, 0.93, 0.85))
        elif ident == "clue_key":
            mb.cylinder(0, 0, 0.0, 0.12, 0.03, (0.8, 0.65, 0.2), segs=10)
            mb.box(-0.02, 0.1, 0.0, 0.02, 0.4, 0.03, (0.8, 0.65, 0.2))
        elif ident == "clue_photo":
            mb.box(-0.15, -0.01, -0.1, 0.15, 0.01, 0.12, (0.95, 0.95, 0.92))
            mb.box(-0.13, -0.015, -0.08, 0.13, 0.0, 0.1, (0.3, 0.45, 0.55))
        else:
            mb.box(-0.12, -0.1, 0, 0.12, 0.1, 0.04, (0.9, 0.9, 0.85))
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos)

    @property
    def prompt(self):
        return self._prompt

    def use(self, player):
        self.used = True
        self.enabled = False
        player.h.play("think", 1.2)
        self.s.audio.play("clue", 0.9)
        self.s.show_document(self.title, self.text)
        self.s.on_interact(self.id)

    def update(self, dt):
        self.t += dt
        if not self.used and self.enabled and self.np is not None:
            if int(self.t * 2.5) % 3 == 0:
                self.s.fx.glint(self.pos + Vec3(0, 0, 0.15))
            if self.s.analyze_t > 0:
                self.s.fx.aura(self.pos, (1.0, 0.85, 0.3, 1), 1, 0.3, 1.2)


class Bell(Interactable):
    prompt = "Ring the temple bell"
    radius = 2.2

    def use(self, player):
        self.s.audio.play("bell", 1.0, pos=self.pos)
        self.s.hud.toast("The bell's note rolls across the square.", 2.0)


class Switch(Interactable):
    radius = 1.6

    def __init__(self, session, pos, ident, prompt="Disable alarm panel"):
        super().__init__(session, pos, ident)
        self._prompt = prompt
        self.t = 0.0

    @property
    def prompt(self):
        return self._prompt

    def use(self, player):
        self.used = True
        self.enabled = False
        player.h.play("interact", 1.0)
        self.s.audio.play("coin", 0.8)
        self.s.on_interact(self.id)

    def update(self, dt):
        self.t += dt
        if not self.used and int(self.t * 3) % 2 == 0:
            self.s.fx.glint(self.pos + Vec3(0, 0, 1.5), (1, 0.2, 0.15, 1))


class Gate(Interactable):
    prompt = None
    radius = 0.0

    def __init__(self, session, span):
        x0, y0, x1, y1 = span
        super().__init__(session, ((x0 + x1) / 2, (y0 + y1) / 2, CURB), "gate")
        self.span = span
        mb = MeshBuilder("gate")
        for k in range(int((y1 - y0) / 0.25)):
            y = y0 + k * 0.25
            mb.box(-0.04, y - y0, 0, 0.04, y - y0 + 0.06, 3.2, (0.22, 0.24, 0.28))
        mb.box(-0.06, 0, 0.2, 0.06, y1 - y0, 0.35, (0.22, 0.24, 0.28))
        mb.box(-0.06, 0, 2.9, 0.06, y1 - y0, 3.05, (0.22, 0.24, 0.28))
        mb.box(-0.06, (y1 - y0) / 2 - 0.4, 1.4, 0.07, (y1 - y0) / 2 + 0.4, 2.0, (0.75, 0.1, 0.1))
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(x0 + 0.2, y0, CURB)
        self.box = session.world.add(x0, y0, x1, y1, 3.5, z0=-0.5, tag="gate")
        self.opening = False
        self.offset = 0.0

    def open(self):
        if not self.opening:
            self.opening = True
            self.box.active = False
            self.s.audio.play("door", 1.0, rate=0.6, pos=self.pos)

    def update(self, dt):
        if self.opening and self.offset < self.span[3] - self.span[1]:
            self.offset = min(self.span[3] - self.span[1] - 0.3, self.offset + dt * 3.0)
            self.np.setY(self.span[1] + self.offset)


class Captive(Interactable):
    radius = 2.0

    def __init__(self, session, actor, ident, prompt="Untie"):
        super().__init__(session, actor.pos, ident)
        self.actor = actor
        self._prompt = prompt

    @property
    def prompt(self):
        return self._prompt

    def can_use(self, player):
        return self.enabled and not any((not e.dead and e.alerted and e.dist2d(player) < 6) for e in self.s.enemies)

    def use(self, player):
        self.used = True
        self.enabled = False
        player.h.play("interact", 1.0)
        self.actor.h.play("victory", 1.0)
        self.s.audio.play("heal", 0.7)
        self.s.on_interact(self.id)

    def update(self, dt):
        self.pos = Vec3(self.actor.pos)


class Valve(Switch):
    pass


class Football(Interactable):
    """A kickable ball with simple physics on the football ground."""
    prompt = None
    radius = 0.0

    def __init__(self, session, pos):
        super().__init__(session, pos, "ball")
        self.np = session.base.render.attachNewNode(M.build_ball())
        self.vel = Vec3(0, 0, 0)
        self.home = Vec3(*pos)
        self.pos = Vec3(pos[0], pos[1], pos[2] + 0.22)
        self.goals = 0

    def kick(self, direction, power):
        self.vel = Vec3(direction.x * power, direction.y * power, power * 0.35)
        self.s.audio.play("kick", 0.6, rate=1.3, pos=self.pos)

    def update(self, dt):
        p = self.s.player
        if p is not None and not p.dead:
            d = self.pos - p.pos
            d.z = 0
            dist = d.length()
            if dist < 0.65 and abs(self.pos.z - p.pos.z) < 1.0:
                d.normalize()
                strong = p.state in ("attack", "dash")
                self.kick(d, 16.0 if strong else max(3.0, p.speed2d * 1.4))
                if p.hero_id == "vijay" and strong:
                    self.vel.z = 4.5
        self.vel.z -= 18 * dt
        np_ = self.pos + self.vel * dt
        g = self.s.world.ground_at(np_.x, np_.y, np_.z, 0.2, step=0.3) + 0.22
        if np_.z < g:
            np_.z = g
            if self.vel.z < -1.5:
                self.vel.z = -self.vel.z * 0.55
            else:
                self.vel.z = 0
            self.vel.x *= max(0.0, 1 - 1.2 * dt)
            self.vel.y *= max(0.0, 1 - 1.2 * dt)
        x, y, hit = self.s.world.resolve(np_.x, np_.y, np_.z - 0.22, 0.22, 0.44, step=0.1)
        if hit:
            if abs(x - np_.x) > 1e-4:
                self.vel.x = -self.vel.x * 0.6
            if abs(y - np_.y) > 1e-4:
                self.vel.y = -self.vel.y * 0.6
        roll = Vec3(self.vel.x, self.vel.y, 0).length()
        self.np.setP(self.np.getP() - roll * dt * 250)
        self.pos = Vec3(x, y, np_.z)
        self.np.setPos(self.pos)
        # goal detection
        for key in ("goal_a", "goal_b"):
            gx, gy = self.s.city.spots[key]
            inside = (x < gx and key == "goal_a") or (x > gx and key == "goal_b")
            if inside and abs(y - gy) < 3.5 and self.pos.z < 2.5:
                self.goals += 1
                self.s.hud.banner("GOAL!", (0.3, 0.7, 1.0))
                self.s.audio.play("cheer", 0.8)
                self.s.crowd.cheer_all(self.pos, 40)
                self.pos = Vec3(self.home)
                self.vel = Vec3(0, 0, 0)
                break
        if math.hypot(self.pos.x - self.home.x, self.pos.y - self.home.y) > 60:
            self.pos = Vec3(self.home)
            self.vel = Vec3(0, 0, 0)


class CeilingFan(Interactable):
    prompt = "Toggle ceiling fan"
    radius = 2.4

    def __init__(self, session, pos):
        super().__init__(session, pos, "fan")
        mb = MeshBuilder("fan")
        mb.cylinder(0, 0, 0.0, 0.12, 0.12, (0.9, 0.9, 0.9), segs=10)
        mb.cylinder(0, 0, 0.12, 0.02, 0.3, (0.9, 0.9, 0.9), segs=6)
        for k in range(3):
            mb.set_transform((0, 0, 0.03), h=k * 120)
            mb.box(-0.06, 0.08, 0, 0.06, 0.65, 0.015, (0.85, 0.85, 0.82))
            mb.clear_transform()
        self.np = session.base.render.attachNewNode(mb.build())
        self.np.setPos(self.pos)
        self.on = True
        self.speed = 600.0

    def use(self, player):
        self.on = not self.on
        self.s.audio.play("ui_click", 0.6)

    def update(self, dt):
        target = 600.0 if self.on else 0.0
        self.speed += (target - self.speed) * min(1.0, dt * 0.8)
        self.np.setH(self.np.getH() + self.speed * dt)
