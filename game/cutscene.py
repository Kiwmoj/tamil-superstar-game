"""Cutscene director.

Scripts are Python generators: each `yield` waits on a camera move, a line of
dialogue or a timer, which keeps story scenes readable:

    def scene(cs):
        cs.shot((0, -10, 3), (0, 0, 1.5))
        yield cs.say("vijay", "Keep the ball warm.")
        yield cs.walk("player", (4, 2), 1.6)

Space / Enter / click advances dialogue, Esc skips the whole scene.
"""
import math

from panda3d.core import Vec3

from .actors import heading_of
from .characters import HEROES, STORY_LOOKS
from .humanoid import Humanoid

SPEAKERS = {
    "vijay": ("Vijay", (0.35, 0.65, 1.0)),
    "rajini": ("Rajinikanth", (1.0, 0.8, 0.25)),
    "kamal": ("Kamal Haasan", (0.5, 1.0, 0.6)),
    "narrator": ("", (0.9, 0.9, 0.9)),
    "meenakshi": ("Meenakshi Paati", (1.0, 0.55, 0.65)),
    "arun": ("Arun", (1.0, 0.9, 0.3)),
    "selvi": ("Selvi", (0.5, 0.85, 0.9)),
    "driver": ("Driver Murugesan", (0.85, 0.8, 0.6)),
    "thug": ("Scorpion thug", (1.0, 0.35, 0.3)),
    "mani": ("Kaatu Mani", (1.0, 0.4, 0.25)),
    "neelan": ("Neelan Varadhan", (1.0, 0.3, 0.2)),
    "priest": ("Temple priest", (1.0, 0.75, 0.4)),
    "caller": ("Unknown caller", (0.9, 0.4, 0.4)),
}


class Wait:
    __slots__ = ("t", "line", "cond")

    def __init__(self, t=0.0, line=False, cond=None):
        self.t = t
        self.line = line
        self.cond = cond


class _Walk:
    def __init__(self, actor, target, speed):
        self.actor = actor
        self.target = Vec3(target[0], target[1], 0)
        self.speed = speed


class CutActor:
    """Lightweight scripted character (story NPCs that only appear in scenes)."""

    def __init__(self, session, look, pos, h, scale=1.0, gait=None):
        self.s = session
        self.h = Humanoid(look, scale, gait)
        self.np = self.h.root
        self.np.reparentTo(session.base.render)
        z = session.world.ground_at(pos[0], pos[1], 1.0, step=1.2)
        self.pos = Vec3(pos[0], pos[1], z)
        self.heading = h
        self.speed = 0.0
        self.np.setPos(self.pos)
        self.np.setH(h)

    def update(self, dt):
        self.h.update(dt, self.speed, True)
        self.np.setPos(self.pos)
        self.np.setH(self.heading)

    def forward(self):
        r = math.radians(self.heading)
        return Vec3(-math.sin(r), math.cos(r), 0)

    def remove(self):
        self.np.removeNode()


class Director:
    def __init__(self, session):
        self.s = session
        self.gen = None
        self.cur_wait = None
        self.actors = {}
        self.walks = []
        self.cam_move = None
        self.active = False
        self.on_done = None
        self.keep = set()
        self.slowmo_scale = 1.0

    # ------------------------------------------------------------- control
    def play(self, script, on_done=None):
        self.gen = script(self)
        self.on_done = on_done
        self.active = True
        self.cur_wait = None
        self.s.enter_cutscene()
        self._advance()

    def update(self, dt):
        if not self.active:
            return
        inp = self.s.inp
        if inp.pressed("escape"):
            inp.consume("escape")
            self.skip()
            return
        adv = inp.pressed("space") or inp.pressed("enter") or inp.pressed("mouse1")
        # camera move
        if self.cam_move is not None:
            m = self.cam_move
            m["t"] += dt
            k = min(1.0, m["t"] / m["dur"]) if m["dur"] > 0 else 1.0
            k = k * k * (3 - 2 * k)
            pos = m["p0"] + (m["p1"] - m["p0"]) * k
            look = m["l0"] + (m["l1"] - m["l0"]) * k
            self.s.camera.override = (pos, look, m["fov"])
            if k >= 1.0:
                self.cam_move = None
        # walks
        keep = []
        for w in self.walks:
            a = w.actor
            d = w.target - Vec3(a.pos.x, a.pos.y, 0)
            dist = d.length()
            if dist < 0.15:
                self._set_vel(a, Vec3(0, 0, 0))
                continue
            d /= dist
            a.heading = heading_of(d.x, d.y)
            if isinstance(a, CutActor):
                step = min(dist, w.speed * dt)
                a.pos = Vec3(a.pos.x + d.x * step, a.pos.y + d.y * step, self.s.world.ground_at(a.pos.x, a.pos.y, a.pos.z + 0.3))
                a.speed = w.speed
            else:
                self._set_vel(a, d * w.speed)
            keep.append(w)
        for w in self.walks:
            if w not in keep and isinstance(w.actor, CutActor):
                w.actor.speed = 0.0
        self.walks = keep
        for a in self.actors.values():
            if isinstance(a, CutActor):
                a.update(dt)
        # waiting
        if self.cur_wait is not None:
            w = self.cur_wait
            w.t -= dt
            done = w.t <= 0
            if w.line and adv:
                done = True
            if w.cond is not None:
                done = w.cond()
            if done:
                self.cur_wait = None
                self._advance()

    def _set_vel(self, a, v):
        a.script_vel = Vec3(v)

    def _advance(self):
        while self.active:
            try:
                w = next(self.gen)
            except StopIteration:
                self.finish()
                return
            if w is None:
                continue
            if isinstance(w, (int, float)):
                w = Wait(float(w))
            self.cur_wait = w
            if w.t > 0 or w.cond is not None:
                return

    def skip(self):
        guard = 0
        self.s.audio.play("ui_click", 0.4)
        while self.active and guard < 400:
            guard += 1
            self._finish_walks()
            self.cam_move = None
            try:
                next(self.gen)
            except StopIteration:
                break
        self._finish_walks()
        if self.active:
            self.finish()

    def _finish_walks(self):
        for wk in self.walks:
            a = wk.actor
            a.pos = Vec3(wk.target.x, wk.target.y, self.s.world.ground_at(wk.target.x, wk.target.y, 1.0, step=1.2))
            self._set_vel(a, Vec3(0, 0, 0))
            if isinstance(a, CutActor):
                a.speed = 0.0
                a.update(0)
            else:
                a.apply()
        self.walks = []

    def finish(self):
        self.active = False
        for k, a in list(self.actors.items()):
            if isinstance(a, CutActor) and k not in self.keep:
                a.remove()
                del self.actors[k]
            elif not isinstance(a, CutActor):
                a.script_vel = None
        self.walks = []
        self.cam_move = None
        self.s.hud.clear_subtitle()
        self.s.exit_cutscene()
        if self.slowmo_scale != 1.0:
            self.s.slowmo_t = 0
            self.slowmo_scale = 1.0
        cb = self.on_done
        self.on_done = None
        if cb:
            cb()

    # ------------------------------------------------------------ commands
    def actor(self, key):
        if key == "player":
            return self.s.player
        a = self.actors.get(key)
        if a is None:
            a = self.s.story_actor(key)
        return a

    def spawn(self, key, look, pos, h=0.0, scale=1.0, keep=False):
        if isinstance(look, str):
            if look in HEROES:
                hero = HEROES[look]
                a = CutActor(self.s, hero["look"], pos, h, scale, hero["gait"])
            else:
                a = CutActor(self.s, STORY_LOOKS[look], pos, h, scale)
        else:
            a = CutActor(self.s, look, pos, h, scale)
        if key in self.actors and isinstance(self.actors[key], CutActor):
            self.actors[key].remove()
        self.actors[key] = a
        if keep:
            self.keep.add(key)
        return a

    def place(self, key, pos, h=None):
        a = self.actor(key)
        if a is None:
            return
        if isinstance(a, CutActor):
            a.pos = Vec3(pos[0], pos[1], self.s.world.ground_at(pos[0], pos[1], 1.0, step=1.2))
            if h is not None:
                a.heading = h
            a.update(0)
        else:
            a.place(pos[0], pos[1], a.heading if h is None else h)

    def face(self, key, target):
        a = self.actor(key)
        if a is None:
            return
        if isinstance(target, str):
            t = self.actor(target)
            tp = t.pos
        else:
            tp = Vec3(target[0], target[1], 0)
        a.heading = heading_of(tp.x - a.pos.x, tp.y - a.pos.y)
        if not isinstance(a, CutActor):
            a.apply()

    def anim(self, key, name, speed=1.0):
        a = self.actor(key)
        if a is not None:
            a.h.play(name, speed)

    def walk(self, key, to, speed=1.5, wait=True):
        a = self.actor(key)
        if a is None:
            return Wait(0)
        self.walks.append(_Walk(a, to, speed))
        dist = math.hypot(to[0] - a.pos.x, to[1] - a.pos.y)
        return Wait(dist / speed if wait else 0.0)

    def shot(self, pos, look, fov=55.0, to_pos=None, to_look=None, dur=0.0):
        p0, l0 = Vec3(*pos), Vec3(*look)
        p1 = Vec3(*to_pos) if to_pos else p0
        l1 = Vec3(*to_look) if to_look else l0
        self.cam_move = dict(p0=p0, p1=p1, l0=l0, l1=l1, t=0.0, dur=dur, fov=fov)
        self.s.camera.override = (p0, l0, fov)
        return Wait(dur)

    def say(self, who, text, dur=None):
        name, color = SPEAKERS.get(who, (who, (1, 1, 1)))
        if dur is None:
            dur = 1.6 + len(text) * 0.055
        self.s.hud.subtitle(name, text, color, dur + 0.3)
        return Wait(dur, line=True)

    def wait(self, t):
        return Wait(t)

    def until(self, cond):
        return Wait(0.0, cond=cond)

    def title(self, main, sub, color=(1, 1, 1), dur=3.2):
        self.s.hud.banner(main, color, dur)
        self.s.hud.toast(sub, dur, (1, 1, 1, 1))
        return Wait(dur, line=True)

    def fade(self, target, speed=1.5):
        self.s.hud.fade(target, speed)
        return Wait(1.0 / speed)

    def sfx(self, name, vol=1.0):
        self.s.audio.play(name, vol)

    def music(self, name):
        self.s.audio.play_music(name)

    def shake(self, a):
        self.s.camera.shake(a)

    def slowmo(self, scale, dur):
        self.slowmo_scale = scale
        self.s.slowmo(scale, dur)

    def time(self, hour):
        self.s.env.set_time(hour)

    def weather(self, w, instant=True):
        self.s.env.set_weather(w, instant)

    def remove(self, key):
        a = self.actors.pop(key, None)
        if isinstance(a, CutActor):
            a.remove()
        self.keep.discard(key)

    def cleanup_kept(self):
        for k in list(self.keep):
            self.remove(k)
