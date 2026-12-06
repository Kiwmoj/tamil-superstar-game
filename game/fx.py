"""Particle effects (pooled billboards), debris, shockwave rings, screen flashes."""
import math
import random

from panda3d.core import (
    CardMaker, ColorBlendAttrib, NodePath, TransparencyAttrib, Vec3,
)

from . import textures as T
from .city import SHADOW_MASK
from .meshgen import MeshBuilder


class Particle:
    __slots__ = ("np", "vel", "life", "max_life", "size0", "size1", "grav", "color", "alive", "drag", "spin")


class FX:
    def __init__(self, base, pool=260):
        self.base = base
        self.root = base.render.attachNewNode("fx")
        self.root.setLightOff(1)
        self.root.hide(SHADOW_MASK)
        self.root.setShaderOff(1)
        self.add_root = self.root.attachNewNode("additive")
        self.add_root.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        self.add_root.setDepthWrite(False)
        self.add_root.setBin("fixed", 20)
        self.alpha_root = self.root.attachNewNode("alpha")
        self.alpha_root.setTransparency(TransparencyAttrib.MAlpha)
        self.alpha_root.setDepthWrite(False)
        self.alpha_root.setBin("fixed", 15)
        cm = CardMaker("p")
        cm.setFrame(-0.5, 0.5, -0.5, 0.5)
        self.card = cm.generate()
        self.rnd = random.Random(1)
        self.particles = []
        self.free = []
        for k in range(pool):
            p = Particle()
            p.np = NodePath(self.card.makeCopy())
            p.np.setTexture(T.glow())
            p.np.setBillboardPointEye()
            p.alive = False
            p.np.detachNode()
            self.particles.append(p)
            self.free.append(p)
        self.rings = []
        self.debris = []
        mb = MeshBuilder("chunk")
        mb.box(-0.5, -0.5, -0.5, 0.5, 0.5, 0.5, (1, 1, 1))
        self.chunk = mb.build()
        self.active = []

    # ---------------------------------------------------------- emitters
    def _spawn(self, pos, vel, life, size0, size1, color, additive=True, grav=0.0, drag=0.0):
        if not self.free:
            return None
        p = self.free.pop()
        p.np.reparentTo(self.add_root if additive else self.alpha_root)
        p.np.setPos(pos)
        p.vel = Vec3(vel)
        p.life = p.max_life = life
        p.size0, p.size1 = size0, size1
        p.color = color
        p.grav = grav
        p.drag = drag
        p.alive = True
        p.np.setScale(size0)
        p.np.setColor(*color)
        self.active.append(p)
        return p

    def sparks(self, pos, n=10, color=(1.0, 0.85, 0.4, 1), speed=6.0, size=0.18):
        r = self.rnd
        for _ in range(n):
            v = Vec3(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.2, 1)).normalized() * speed * r.uniform(0.4, 1.0)
            self._spawn(pos, v, r.uniform(0.15, 0.35), size, 0.02, color, True, grav=-9.0, drag=2.0)
        self._spawn(pos, Vec3(0, 0, 0), 0.12, 0.2, 1.1, (1, 0.95, 0.8, 1), True)

    def impact(self, pos, heavy=False, color=(1.0, 0.8, 0.45, 1)):
        self.sparks(pos, 14 if heavy else 8, color, 8.0 if heavy else 5.5)
        if heavy:
            self._spawn(pos, Vec3(0, 0, 0), 0.2, 0.4, 2.4, (1, 0.7, 0.4, 0.9), True)

    def dust(self, pos, n=6, color=(0.62, 0.55, 0.45, 0.5), spread=1.5, size=0.7):
        r = self.rnd
        for _ in range(n):
            v = Vec3(r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.1, 0.6)) * spread
            self._spawn(pos + Vec3(r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), 0.1), v, r.uniform(0.6, 1.1), size * 0.5, size * 1.6,
                        color, False, grav=0.2, drag=1.5)

    def splash(self, pos, n=8):
        r = self.rnd
        for _ in range(n):
            v = Vec3(r.uniform(-1.5, 1.5), r.uniform(-1.5, 1.5), r.uniform(2, 4.5))
            self._spawn(pos, v, r.uniform(0.35, 0.6), 0.12, 0.05, (0.75, 0.85, 1.0, 0.8), False, grav=-12.0)

    def fountain(self, pos, n=4):
        r = self.rnd
        for _ in range(n):
            v = Vec3(r.uniform(-1.2, 1.2), r.uniform(-1.2, 1.2), r.uniform(7, 10))
            self._spawn(pos, v, r.uniform(1.2, 1.6), 0.25, 0.12, (0.7, 0.85, 1.0, 0.85), False, grav=-11.0)

    def heal(self, pos):
        r = self.rnd
        for _ in range(14):
            o = Vec3(r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(0, 1.6))
            self._spawn(pos + o, Vec3(0, 0, r.uniform(0.6, 1.4)), r.uniform(0.6, 1.1), 0.16, 0.04, (0.4, 1.0, 0.5, 1), True)

    def aura(self, pos, color, n=3, radius=0.6, height=1.8):
        r = self.rnd
        for _ in range(n):
            a = r.uniform(0, math.tau)
            o = Vec3(math.cos(a) * radius, math.sin(a) * radius, r.uniform(0.1, height))
            self._spawn(pos + o, Vec3(0, 0, r.uniform(1.0, 2.2)), r.uniform(0.3, 0.6), 0.14, 0.02, color, True)

    def trail(self, pos, color=(0.5, 0.8, 1.0, 0.8), size=0.35):
        self._spawn(pos, Vec3(0, 0, 0), 0.22, size, 0.05, color, True)

    def glint(self, pos, color=(1, 1, 0.8, 1)):
        self._spawn(pos, Vec3(0, 0, 0.2), 0.5, 0.05, 0.45, color, True)

    def ring(self, pos, radius=8.0, color=(1.0, 0.85, 0.5, 1), life=0.6, height=0.15):
        cm = CardMaker("ring")
        cm.setFrame(-1, 1, -1, 1)
        n = self.add_root.attachNewNode(cm.generate())
        n.setTexture(T.ring())
        n.setP(-90)
        n.setPos(pos.x, pos.y, pos.z + height)
        n.setColor(*color)
        n.setTwoSided(True)
        self.rings.append([n, 0.0, life, radius, color])

    def break_apart(self, pos, color=(0.6, 0.45, 0.28), n=10, size=0.22):
        r = self.rnd
        for _ in range(n):
            c = NodePath(self.chunk.makeCopy())
            c.reparentTo(self.base.render)
            c.setPos(pos + Vec3(r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0.1, 0.6)))
            s = size * r.uniform(0.5, 1.3)
            c.setScale(s, s * r.uniform(0.4, 1.5), s * r.uniform(0.3, 1.0))
            c.setColor(color[0] * r.uniform(0.7, 1.1), color[1] * r.uniform(0.7, 1.1), color[2] * r.uniform(0.7, 1.1), 1)
            v = Vec3(r.uniform(-3, 3), r.uniform(-3, 3), r.uniform(2, 6))
            self.debris.append([c, v, Vec3(r.uniform(-400, 400), r.uniform(-400, 400), 0), 2.5])
        self.dust(pos, 5)

    # ------------------------------------------------------------ update
    def update(self, dt):
        keep = []
        for p in self.active:
            p.life -= dt
            if p.life <= 0:
                p.alive = False
                p.np.detachNode()
                self.free.append(p)
                continue
            t = 1.0 - p.life / p.max_life
            p.vel.z += p.grav * dt
            if p.drag:
                p.vel *= max(0.0, 1.0 - p.drag * dt)
            p.np.setPos(p.np.getPos() + p.vel * dt)
            p.np.setScale(p.size0 + (p.size1 - p.size0) * t)
            c = p.color
            p.np.setColor(c[0], c[1], c[2], c[3] * (1 - t * t))
            keep.append(p)
        self.active = keep
        rk = []
        for r in self.rings:
            n, t, life, radius, color = r
            t += dt
            r[1] = t
            k = t / life
            if k >= 1:
                n.removeNode()
                continue
            n.setScale(0.5 + radius * k)
            n.setColor(color[0], color[1], color[2], color[3] * (1 - k))
            rk.append(r)
        self.rings = rk
        dk = []
        for d in self.debris:
            c, v, spin, life = d
            life -= dt
            d[3] = life
            if life <= 0:
                c.removeNode()
                continue
            v.z -= 18 * dt
            p = c.getPos() + v * dt
            if p.z < 0.2:
                p.z = 0.2
                v.z = -v.z * 0.3
                v.x *= 0.6
                v.y *= 0.6
                spin *= 0.6
            c.setPos(p)
            c.setHpr(c.getHpr() + spin * dt)
            if life < 0.5:
                c.setAlphaScale(life * 2)
            dk.append(d)
        self.debris = dk

    def clear(self):
        for p in self.active:
            p.np.detachNode()
            self.free.append(p)
        self.active = []
        for r in self.rings:
            r[0].removeNode()
        self.rings = []
        for d in self.debris:
            d[0].removeNode()
        self.debris = []
