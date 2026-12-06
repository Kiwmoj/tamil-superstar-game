"""Third-person orbit camera with collision, shake, combat framing and
scripted cinematic shots (finishers, cutscenes)."""
import math

from panda3d.core import Vec3, WindowProperties

from .actors import fwd_of


class Input:
    KEYS = ["w", "a", "s", "d", "space", "shift", "control", "e", "q", "r", "f", "c", "1", "2", "3", "escape",
            "f5", "f9", "h", "tab", "enter", "mouse1", "mouse3", "arrow_up", "arrow_down", "arrow_left", "arrow_right", "m",
            "4", "5", "6", "j"]

    def __init__(self, base):
        self.base = base
        self.state = {}
        self.pressed_now = set()
        self.queue = set()
        for k in self.KEYS:
            base.accept(k, self._down, [k])
            base.accept(k + "-up", self._up, [k])
            base.accept("shift-" + k, self._down, [k])
            base.accept("control-" + k, self._down, [k])
        base.accept("lshift", self._down, ["shift"])
        base.accept("lshift-up", self._up, ["shift"])
        base.accept("lcontrol", self._down, ["control"])
        base.accept("lcontrol-up", self._up, ["control"])
        self.wheel = 0
        base.accept("wheel_up", self._wheel, [-1])
        base.accept("wheel_down", self._wheel, [1])
        self.enabled = True

    def _wheel(self, d):
        self.wheel += d

    def _down(self, k):
        if not self.state.get(k):
            self.queue.add(k)
        self.state[k] = True

    def _up(self, k):
        self.state[k] = False

    def frame(self):
        self.pressed_now = self.queue
        self.queue = set()

    def down(self, k):
        return self.enabled and self.state.get(k, False)

    def pressed(self, k):
        return self.enabled and k in self.pressed_now

    def consume(self, k):
        self.pressed_now.discard(k)

    def clear(self):
        self.state = {}
        self.queue = set()
        self.pressed_now = set()

    def destroy(self):
        self.base.ignoreAll()


class ThirdPersonCamera:
    def __init__(self, session):
        self.s = session
        self.base = session.base
        self.yaw = 0.0
        self.pitch = -12.0
        self.dist = 4.6
        self.target_dist = 4.6
        self.pos = Vec3(0, 0, 0)
        self.focus = Vec3(0, 0, 0)
        self.trauma = 0.0
        self.t = 0.0
        self.cine = None
        self.mouse_ready = False
        self.fov = 68.0
        self.override = None  # cutscene control: (pos, look, fov)

    def capture_mouse(self, on):
        props = WindowProperties()
        props.setCursorHidden(on)
        props.setMouseMode(WindowProperties.M_confined if on else WindowProperties.M_absolute)
        if hasattr(self.base.win, "requestProperties"):
            self.base.win.requestProperties(props)
        self.mouse_ready = False
        self.captured = on

    def shake(self, amount):
        self.trauma = min(1.0, self.trauma + amount)

    def cinematic(self, kind, duration, actor):
        self.cine = dict(kind=kind, t=0.0, dur=duration, actor=actor, yaw0=self.yaw)

    def _mouse(self):
        win = self.base.win
        mw = self.base.mouseWatcherNode
        if not getattr(self, "captured", False) or mw is None or not mw.hasMouse():
            return
        cx, cy = win.getXSize() // 2, win.getYSize() // 2
        md = win.getPointer(0)
        dx, dy = md.getX() - cx, md.getY() - cy
        if self.mouse_ready:
            sens = 0.14 * self.s.settings["mouse_sensitivity"]
            self.yaw -= dx * sens
            inv = -1 if self.s.settings["invert_y"] else 1
            self.pitch = max(-65.0, min(35.0, self.pitch - dy * sens * inv))
        win.movePointer(0, cx, cy)
        self.mouse_ready = True

    def update(self, dt, real_dt):
        self.t += real_dt
        base = self.base
        lens = base.camLens
        if self.override is not None:
            pos, look, fov = self.override
            base.camera.setPos(pos)
            base.camera.lookAt(look)
            lens.setFov(fov)
            self._apply_shake(real_dt)
            return
        self._mouse()
        if self.s.inp.wheel:
            self.target_dist = max(2.2, min(8.0, self.target_dist + self.s.inp.wheel * 0.5))
            self.s.inp.wheel = 0
        p = self.s.player
        if p is None:
            return
        # cinematic finisher shots
        if self.cine is not None:
            c = self.cine
            c["t"] += real_dt
            a = c["actor"]
            k = c["t"] / c["dur"]
            if k >= 1.0:
                self.cine = None
            else:
                center = a.pos + Vec3(0, 0, 1.1)
                if c["kind"] == "orbit":
                    ang = math.radians(c["yaw0"] + 200 * k)
                    r = 5.5
                    cam = center + Vec3(math.sin(ang) * r, -math.cos(ang) * r, 1.2 + 1.5 * math.sin(k * math.pi))
                elif c["kind"] == "low":
                    ang = math.radians(a.heading + 35)
                    cam = a.pos + Vec3(-math.sin(ang) * 3.8, math.cos(ang) * 3.8, 0.35)
                    center = a.pos + Vec3(0, 0, 1.7)
                else:
                    ang = math.radians(a.heading + 150)
                    cam = center + Vec3(-math.sin(ang) * 3.2, math.cos(ang) * 3.2, 0.8)
                base.camera.setPos(cam)
                base.camera.lookAt(center)
                lens.setFov(60)
                self._apply_shake(real_dt)
                return
        # follow
        head = p.pos + Vec3(0, 0, 1.55 if not p.crouch else 1.1)
        k = min(1.0, dt * 12.0) if dt > 0 else 1.0
        self.focus += (head - self.focus) * min(1.0, real_dt * 14.0)
        combat = self.s.combat_near
        want = self.target_dist + (0.8 if combat else 0.0) + (0.6 if p.state == "dash" else 0.0)
        self.dist += (want - self.dist) * min(1.0, real_dt * 4.0)
        yaw = math.radians(self.yaw)
        pitch = math.radians(self.pitch)
        back = Vec3(math.sin(yaw) * math.cos(pitch), -math.cos(yaw) * math.cos(pitch), -math.sin(pitch))
        right = Vec3(math.cos(yaw), math.sin(yaw), 0)
        pivot = self.focus + right * 0.45
        desired = pivot + back * self.dist
        frac = self.s.world.raycast((pivot.x, pivot.y, pivot.z), (desired.x, desired.y, desired.z))
        if frac < 1.0:
            desired = pivot + back * max(0.6, self.dist * frac - 0.25)
        gz = self.s.world.ground_at(desired.x, desired.y, desired.z, 0.2, step=0.0) + 0.3
        if desired.z < gz:
            desired.z = gz
        base.camera.setPos(desired)
        base.camera.lookAt(pivot + Vec3(0, 0, 0.1))
        target_fov = self.fov + (6 if (p.speed2d > 7) else 0)
        lens.setFov(lens.getFov()[0] + (target_fov - lens.getFov()[0]) * min(1.0, real_dt * 3))
        self._apply_shake(real_dt)

    def _apply_shake(self, dt):
        if self.trauma <= 0:
            return
        s = self.trauma * self.trauma
        t = self.t * 40
        cam = self.base.camera
        cam.setH(cam.getH() + math.sin(t * 1.3) * 2.2 * s)
        cam.setP(cam.getP() + math.sin(t * 1.7 + 1) * 2.2 * s)
        cam.setR(math.sin(t * 2.1 + 2) * 3.0 * s)
        self.trauma = max(0.0, self.trauma - dt * 1.8)
