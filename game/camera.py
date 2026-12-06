"""Third-person orbit camera with collision, shake, combat framing and
scripted cinematic shots (finishers, cutscenes)."""
import math

from panda3d.core import InputDevice, Vec3, WindowProperties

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
        # ---- gamepad (XInput / DirectInput pads via Panda3D's device manager)
        self.ui_mode = True        # menus / pause: A=confirm, B=back, d-pad=navigate
        self.pad = None
        self.pad_held = {}         # pad button -> virtual keys it is holding
        self.stick = (0.0, 0.0)    # left stick, deadzoned
        self.look = (0.0, 0.0)     # right stick, deadzoned
        self._trig = {"lt": False, "rt": False}
        self._stick_nav = 0
        base.accept("connect-device", self._connect)
        base.accept("disconnect-device", self._disconnect)
        devices = getattr(base, "devices", None)
        if devices is not None:
            for dev in devices.getDevices(InputDevice.DeviceClass.gamepad):
                self._connect(dev)
                break

    # ------------------------------------------------------------ gamepad
    PAD_GAME = {
        "face_a": ["space"], "face_b": ["f"], "face_x": ["mouse1"], "face_y": ["mouse3"],
        "rshoulder": ["q"], "lshoulder": ["e"], "lstick": ["c"], "rstick": ["h"],
        "start": ["escape"], "back": ["j"],
        "dpad_left": ["1", "arrow_left"], "dpad_up": ["2", "arrow_up"], "dpad_right": ["3", "arrow_right"],
        "dpad_down": ["4", "arrow_down"],
    }
    PAD_UI = {
        "face_a": ["enter"], "face_b": ["escape"], "face_x": ["space"], "start": ["escape"], "back": ["j"],
        "dpad_left": ["arrow_left", "1"], "dpad_up": ["arrow_up", "2"], "dpad_right": ["arrow_right", "3"],
        "dpad_down": ["arrow_down"], "lshoulder": ["prev_page"], "rshoulder": ["next_page"],
    }

    def _connect(self, dev):
        if self.pad is not None or dev.device_class != InputDevice.DeviceClass.gamepad:
            return
        self.pad = dev
        self.base.attachInputDevice(dev, prefix="pad")
        for name in set(self.PAD_GAME) | set(self.PAD_UI):
            self.base.accept("pad-" + name, self.pad_button, [name, True])
            self.base.accept("pad-" + name + "-up", self.pad_button, [name, False])

    def _disconnect(self, dev):
        if dev is not self.pad:
            return
        self.base.detachInputDevice(dev)
        self.pad = None
        for keys in self.pad_held.values():
            for k in keys:
                self._up(k)
        self.pad_held = {}
        self.stick = self.look = (0.0, 0.0)

    def pad_button(self, name, down):
        if down:
            keys = (self.PAD_UI if self.ui_mode else self.PAD_GAME).get(name, [])
            self.pad_held[name] = keys
            for k in keys:
                self._down(k)
        else:
            for k in self.pad_held.pop(name, []):
                self._up(k)

    @staticmethod
    def _dead(x, y, dz=0.2):
        m = (x * x + y * y) ** 0.5
        if m < dz:
            return 0.0, 0.0
        k = min(1.0, (m - dz) / (1.0 - dz)) / m
        return x * k, y * k

    def _axis(self, axis):
        a = self.pad.findAxis(axis)
        return a.value if a is not None else 0.0

    def poll_pad(self):
        if self.pad is None:
            return
        A = InputDevice.Axis
        self.stick = self._dead(self._axis(A.left_x), self._axis(A.left_y))
        self.look = self._dead(self._axis(A.right_x), self._axis(A.right_y), 0.15)
        self.set_triggers(self._axis(A.left_trigger), self._axis(A.right_trigger))

    def set_triggers(self, lt, rt):
        """RT held = sprint, LT pull = finisher."""
        on = rt > 0.5
        if on != self._trig["rt"]:
            (self._down if on else self._up)("shift")
            self._trig["rt"] = on
        on = lt > 0.5
        if on != self._trig["lt"]:
            (self._down if on else self._up)("r")
            self._trig["lt"] = on
        # left stick also navigates menus
        if self.ui_mode:
            y = self.stick[1]
            nav = 1 if y > 0.6 else (-1 if y < -0.6 else 0)
            if nav != self._stick_nav and nav != 0:
                self.queue.add("arrow_up" if nav > 0 else "arrow_down")
            self._stick_nav = nav

    def stick_walk(self):
        m = (self.stick[0] ** 2 + self.stick[1] ** 2) ** 0.5
        return 0.05 < m < 0.55

    def _wheel(self, d):
        self.wheel += d

    def _down(self, k):
        if not self.state.get(k):
            self.queue.add(k)
        self.state[k] = True

    def _up(self, k):
        self.state[k] = False

    def frame(self):
        self.poll_pad()
        self.pressed_now = self.queue
        self.queue = set()

    def down(self, k):
        if k == "control" and self.enabled and self.stick_walk():
            return True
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
        lx, ly = self.s.inp.look
        if lx or ly:
            sens = 150.0 * self.s.settings["mouse_sensitivity"] * real_dt
            self.yaw -= lx * sens
            inv = -1 if self.s.settings["invert_y"] else 1
            self.pitch = max(-65.0, min(35.0, self.pitch + ly * sens * 0.6 * inv))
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
