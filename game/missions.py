"""Mission framework: a mission is an intro cutscene, a list of objective
steps and an outro. Steps are small state machines driven by game events
(enemy defeated, object used, alert raised, ...)."""
from panda3d.core import Vec3

from .interactables import Interactable


class Trigger(Interactable):
    """Generic usable thing with a callback (talk to someone, read a slip...)."""

    def __init__(self, session, pos, ident, prompt, callback=None, radius=2.0, follow=None):
        super().__init__(session, pos, ident)
        self._prompt = prompt
        self.callback = callback
        self.radius = radius
        self.follow = follow
        self.once = True

    @property
    def prompt(self):
        return self._prompt

    def use(self, player):
        if self.once:
            self.used = True
            self.enabled = False
        if self.callback:
            self.callback()
        self.s.on_interact(self.id)

    def update(self, dt):
        if self.follow is not None:
            self.pos = Vec3(self.follow.pos)


# ===================================================================== steps
class Step:
    text = ""
    marker = None

    def __init__(self, **kw):
        self.kw = kw
        self.done = False
        self.text = kw.get("text", "")

    def start(self, m):
        self.m = m
        self.s = m.s

    def update(self, dt):
        pass

    def notify(self, evt, data):
        pass

    def status(self):
        return self.text

    def cleanup(self):
        pass


class GoTo(Step):
    def start(self, m):
        super().start(m)
        self.pos = self.s.spot(*self.kw["at"])
        self.radius = self.kw.get("radius", 4.0)
        self.marker = self.pos

    def update(self, dt):
        p = self.s.player
        if p and p.dist2d(self.pos) < self.radius:
            self.done = True


class Defeat(Step):
    def start(self, m):
        super().start(m)
        if self.kw.get("existing"):
            self.group = self.kw["existing"]
            self.enemies = self.s.enemies_in_group(self.group)
        else:
            self.group = self.kw.get("group", f"g{id(self)}")
            self.enemies = [self.s.spawn_enemy(sp, self.group) for sp in self.kw["spawns"]]
        self.total = max(1, len(self.enemies))
        if self.kw.get("alert", True):
            for e in self.enemies:
                e.become_alert(silent=True, spread=False)
        c = self.kw.get("marker_on_enemies", True)
        self.marker_dynamic = c

    def remaining(self):
        return sum(1 for e in self.enemies if not e.dead)

    @property
    def marker(self):
        alive = [e for e in self.enemies if not e.dead]
        if not alive:
            return None
        p = self.s.player
        best = min(alive, key=lambda e: e.dist2d(p)) if p else alive[0]
        return best.pos

    def update(self, dt):
        if self.remaining() == 0:
            self.done = True

    def status(self):
        return f"{self.text}  ({self.total - self.remaining()}/{self.total})"


class Waves(Step):
    def start(self, m):
        super().start(m)
        self.waves = self.kw["waves"]
        self.i = -1
        self.enemies = []
        self.delay = 0.0
        self._next()

    def _next(self):
        self.i += 1
        if self.i >= len(self.waves):
            self.done = True
            return
        group = f"wave{self.i}"
        self.enemies = [self.s.spawn_enemy(sp, group) for sp in self.waves[self.i]]
        for e in self.enemies:
            e.become_alert(silent=True, spread=False)
        if self.i > 0:
            self.s.hud.toast(f"Wave {self.i + 1} incoming!", 2.0, (1, 0.6, 0.4, 1))
            self.s.audio.play("alert", 0.8)

    @property
    def marker(self):
        alive = [e for e in self.enemies if not e.dead]
        if not alive or not self.s.player:
            return None
        return min(alive, key=lambda e: e.dist2d(self.s.player)).pos

    def update(self, dt):
        if self.done:
            return
        if all(e.dead for e in self.enemies):
            self.delay += dt
            if self.delay > 1.5:
                self.delay = 0.0
                self._next()

    def status(self):
        left = sum(1 for e in self.enemies if not e.dead)
        return f"{self.text}  (wave {min(self.i + 1, len(self.waves))}/{len(self.waves)}, {left} left)"


class Boss(Step):
    def start(self, m):
        super().start(m)
        if self.kw.get("existing"):
            self.boss = self.s.enemy_named(self.kw["existing"])
        else:
            self.boss = self.s.spawn_enemy(self.kw["spawn"], "boss")
        self.boss.become_alert(silent=True, spread=False)
        self.adds = [self.s.spawn_enemy(sp, "boss_adds") for sp in self.kw.get("adds", [])]
        for e in self.adds:
            e.become_alert(silent=True, spread=False)
        self.s.hud.set_boss(self.boss, self.kw.get("name", "BOSS"))
        self.phase_spawns = self.kw.get("phase_adds", {})
        self.s.boss_listener = self

    def on_phase(self, boss, phase):
        lines = self.kw.get("phase_lines", {})
        if phase in lines:
            self.s.hud.subtitle(*lines[phase], dur=3.5)
        for sp in self.phase_spawns.get(phase, []):
            e = self.s.spawn_enemy(sp, "boss_adds")
            e.become_alert(silent=True, spread=False)
            self.adds.append(e)
        self.s.audio.play("alert", 0.9)
        self.s.camera.shake(0.4)

    @property
    def marker(self):
        return None if self.boss.dead else self.boss.pos

    def update(self, dt):
        if self.boss.dead:
            self.done = True
            for e in self.adds:
                if not e.dead:
                    e.take_hit(999, self.boss.pos, "launch", 6.0)
            self.s.hud.set_boss(None, "")
            self.s.boss_listener = None


class Use(Step):
    """Wait for one or several interactables (created by `make`) to be used."""

    def start(self, m):
        super().start(m)
        made = self.kw["make"](self.s)
        self.objs = made if isinstance(made, list) else [made]
        for o in self.objs:
            self.s.add_interactable(o)
        self.need = set(self.kw.get("ids") or [o.id for o in self.objs])
        self.got = set()
        self.alerted = False

    @property
    def marker(self):
        if self.kw.get("hide_marker") and self.s.analyze_t <= 0:
            return None
        for o in self.objs:
            if o.id in self.need and o.id not in self.got:
                return o.pos
        return None

    def notify(self, evt, data):
        if evt == "interact" and data in self.need:
            self.got.add(data)
            if self.got >= self.need:
                self.done = True
        elif evt == "alert" and not self.alerted and self.kw.get("on_alert"):
            self.alerted = True
            self.kw["on_alert"](self.s)

    def status(self):
        if len(self.need) > 1:
            return f"{self.text}  ({len(self.got)}/{len(self.need)})"
        return self.text

    def cleanup(self):
        if self.kw.get("remove", True):
            for o in self.objs:
                self.s.remove_interactable(o)


class Choice(Step):
    def start(self, m):
        super().start(m)
        self.s.hud.show_choice(self.kw["question"], self.kw["options"])
        self.s.choice_active = True
        self.cool = 0.4

    def update(self, dt):
        self.cool -= dt
        if self.cool > 0:
            return
        inp = self.s.inp
        for i, k in enumerate(("1", "2", "3")):
            if inp.pressed(k):
                inp.consume(k)
                if i == self.kw["answer"]:
                    self.s.audio.play("clue", 0.9)
                    self.s.hud.hide_choice()
                    self.s.choice_active = False
                    self.s.hud.subtitle(*self.kw["right"], dur=4.0)
                    self.done = True
                else:
                    self.s.audio.play("fail", 0.5)
                    self.s.hud.subtitle(*self.kw["wrong"], dur=3.0)
                    self.cool = 1.0

    def cleanup(self):
        self.s.hud.hide_choice()
        self.s.choice_active = False


class Scene(Step):
    def start(self, m):
        super().start(m)
        self.s.director.play(self.kw["script"], self._finished)

    def _finished(self):
        self.done = True


class Do(Step):
    def start(self, m):
        super().start(m)
        self.kw["fn"](self.s)
        self.done = True


class Pause(Step):
    def start(self, m):
        super().start(m)
        self.t = self.kw.get("t", 1.0)

    def update(self, dt):
        self.t -= dt
        if self.t <= 0:
            self.done = True


# =================================================================== runner
class MissionRunner:
    def __init__(self, session, mdef, skip_intro=False):
        self.s = session
        self.d = mdef
        built = mdef["build"](session)
        self.setup = built.get("setup")
        self.intro = None if skip_intro else built.get("intro")
        self.steps = built["steps"]
        self.outro = built.get("outro")
        self.i = -1
        self.step = None
        self.finished = False
        self.failed = False
        self.time = 0.0

    def start(self):
        s = self.s
        d = self.d
        if d.get("time") is not None:
            s.env.set_time(d["time"])
        if d.get("weather") is not None:
            s.env.set_weather(d["weather"], instant=True)
        s.env.time_flow = d.get("time_flow", d.get("side", False))
        s.switch_allowed = d.get("switch", d.get("side", False) and len(s.unlocked_heroes()) > 1)
        if d.get("hero") and s.player.hero_id != d["hero"]:
            s.player.set_hero(d["hero"], entrance=False)
        s.player.full_heal()
        st = d["start"]
        pos = s.spot(st[0], st[1], st[2])
        s.player.place(pos.x, pos.y, st[3])
        s.camera.yaw = st[3]
        s.camera.focus = s.player.pos + Vec3(0, 0, 1.5)
        s.traffic.clear_area(pos, 60)
        s.audio.play_music(d.get("music", "explore"))
        s.hud.set_objective(d["title"], "")
        if self.setup:
            self.setup(s)
        if self.intro:
            s.director.play(self.intro, self._next)
        else:
            self._next()

    def _next(self):
        if self.step is not None:
            self.step.cleanup()
        self.i += 1
        if self.i >= len(self.steps):
            self._complete()
            return
        self.step = self.steps[self.i]
        self.step.start(self)
        if self.step.text:
            self.s.hud.toast("New objective: " + self.step.text, 2.5, (1, 0.85, 0.4, 1))
            self.s.audio.play("ui_click", 0.5)

    def update(self, dt):
        if self.finished or self.failed or self.step is None:
            return
        self.time += dt
        if self.s.director.active and not isinstance(self.step, Scene):
            return
        self.step.update(dt)
        self.s.hud.set_objective(f"{self.d['chapter']}: {self.d['title']}", self.step.status())
        self.s.marker_pos = getattr(self.step, "marker", None)
        if self.step.done:
            self.s.marker_pos = None
            self._next()

    def notify(self, evt, data):
        if self.step is not None and not self.finished:
            self.step.notify(evt, data)

    def _complete(self):
        self.finished = True
        self.s.marker_pos = None
        if self.outro:
            self.s.director.play(self.outro, lambda: self.s.mission_complete(self))
        else:
            self.s.mission_complete(self)

    def cleanup(self):
        if self.step is not None:
            self.step.cleanup()
