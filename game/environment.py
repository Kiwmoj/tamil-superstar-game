"""Sky, sun/moon, day-night cycle, fog, weather (rain, storm, lightning),
street-lamp lighting and the temple-tank planar reflection."""
import math
import random

from panda3d.core import (
    AmbientLight, BitMask32, Camera, ColorBlendAttrib, DirectionalLight, Fog, Geom,
    GeomLines, GeomNode, GeomVertexData, GeomVertexFormat, GeomVertexWriter, Material,
    NodePath, Plane, PlaneNode, PointLight, TexGenAttrib, TextureStage, TransparencyAttrib,
    Vec3, Vec4, CardMaker, Point3, LVecBase4f, CullFaceAttrib, ClipPlaneAttrib, PerspectiveLens,
)

from . import textures as T
from .city import SHADOW_MASK
from .meshgen import MeshBuilder

# hour -> (sky top, horizon, light colour, light intensity, ambient)
KEYS = [
    (0.0, (0.01, 0.02, 0.06), (0.05, 0.07, 0.15), (0.45, 0.55, 0.85), 0.28, (0.12, 0.13, 0.22)),
    (4.8, (0.02, 0.03, 0.09), (0.08, 0.09, 0.18), (0.45, 0.55, 0.85), 0.25, (0.12, 0.13, 0.22)),
    (5.8, (0.12, 0.15, 0.32), (0.75, 0.45, 0.4), (1.0, 0.55, 0.35), 0.35, (0.22, 0.2, 0.28)),
    (6.8, (0.25, 0.42, 0.72), (1.0, 0.72, 0.48), (1.0, 0.72, 0.5), 0.8, (0.33, 0.32, 0.36)),
    (9.0, (0.22, 0.48, 0.88), (0.7, 0.83, 0.95), (1.0, 0.95, 0.86), 1.05, (0.4, 0.42, 0.47)),
    (13.0, (0.18, 0.44, 0.9), (0.74, 0.85, 0.96), (1.0, 0.98, 0.93), 1.15, (0.42, 0.44, 0.5)),
    (16.5, (0.22, 0.45, 0.85), (0.85, 0.82, 0.75), (1.0, 0.86, 0.66), 1.0, (0.4, 0.38, 0.4)),
    (18.0, (0.25, 0.3, 0.6), (1.0, 0.5, 0.28), (1.0, 0.52, 0.3), 0.75, (0.33, 0.27, 0.32)),
    (19.0, (0.08, 0.1, 0.27), (0.45, 0.25, 0.32), (0.7, 0.45, 0.5), 0.35, (0.2, 0.17, 0.25)),
    (20.0, (0.02, 0.03, 0.09), (0.08, 0.09, 0.18), (0.45, 0.55, 0.85), 0.28, (0.12, 0.13, 0.22)),
    (24.0, (0.01, 0.02, 0.06), (0.05, 0.07, 0.15), (0.45, 0.55, 0.85), 0.28, (0.12, 0.13, 0.22)),
]

WEATHERS = {
    # name: (cloud cover, rain, darkness, fog mult, wetness target)
    "clear": (0.15, 0.0, 0.0, 1.0, 0.0),
    "cloudy": (0.75, 0.0, 0.3, 1.25, 0.0),
    "rain": (0.95, 0.6, 0.5, 1.7, 1.0),
    "storm": (1.0, 1.0, 0.65, 2.1, 1.0),
}


def _lerp(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(len(a)))


def sample_keys(h):
    h %= 24.0
    for k in range(len(KEYS) - 1):
        a, b = KEYS[k], KEYS[k + 1]
        if a[0] <= h <= b[0]:
            t = (h - a[0]) / (b[0] - a[0])
            t = t * t * (3 - 2 * t)
            return (_lerp(a[1], b[1], t), _lerp(a[2], b[2], t), _lerp(a[3], b[3], t),
                    a[4] + (b[4] - a[4]) * t, _lerp(a[5], b[5], t))
    k = KEYS[0]
    return k[1], k[2], k[3], k[4], k[5]


class Environment:
    def __init__(self, base, city, settings):
        self.base = base
        self.city = city
        self.settings = settings
        q = settings.q
        self.q = q
        self.hour = 9.0
        self.time_flow = True
        self.weather = "clear"
        self.w_cur = list(WEATHERS["clear"])
        self.w_target = list(WEATHERS["clear"])
        self.wetness = 0.0
        self.night = 0.0
        self.flash = 0.0
        self.next_lightning = 8.0
        self.on_thunder = None   # callback(delay)
        self.rnd = random.Random(5)
        render = base.render

        # ---------------- lights
        self.sun = DirectionalLight("sun")
        self.sun_np = render.attachNewNode(self.sun)
        if q["shadows"]:
            self.sun.setShadowCaster(True, q["shadow_size"], q["shadow_size"])
            lens = self.sun.getLens()
            lens.setFilmSize(90, 90)
            lens.setNearFar(1, 260)
            self.sun.setCameraMask(SHADOW_MASK)
        render.setLight(self.sun_np)
        self.amb = AmbientLight("ambient")
        self.amb_np = render.attachNewNode(self.amb)
        render.setLight(self.amb_np)

        # pool of point lights handed to the nearest street lamps at night
        self.lamp_lights = []
        for k in range(q["lamp_lights"]):
            pl = PointLight(f"lamp{k}")
            pl.setAttenuation((1.0, 0.04, 0.035))
            np = render.attachNewNode(pl)
            self.lamp_lights.append((pl, np))
        self.lamp_timer = 0.0
        self.interior_light = PointLight("interior")
        self.interior_light.setAttenuation((1.0, 0.08, 0.03))
        self.interior_np = render.attachNewNode(self.interior_light)
        self.interior_on = False

        # ---------------- fog
        self.fog = Fog("haze")
        render.setFog(self.fog)

        # ---------------- sky dome
        self._make_sky()
        self._make_clouds()
        self._make_stars()
        self._make_sun_moon()
        self._make_rain()
        self._make_water()
        self._update_sky(force=True)

    # ======================================================= construction
    def _make_sky(self):
        mb = MeshBuilder("sky")
        mb.sphere(0, 0, 0, 1.0, (1, 1, 1, 1), segs=24, rings=12)
        node = mb.build()
        self.sky = self.base.render.attachNewNode(node)
        self.sky.setScale(-900, 900, 600)  # negative x flips winding -> visible from inside
        self.sky.setLightOff(1)
        self.sky.setFogOff(1)
        self.sky.setBin("background", 0)
        self.sky.setDepthWrite(False)
        self.sky.setDepthTest(False)
        self.sky.hide(SHADOW_MASK)
        self.sky.setShaderOff(1)
        self.sky.setTwoSided(True)
        # cache vertex z for recolouring
        geom = node.modifyGeom(0)
        self._sky_vdata = geom.modifyVertexData()
        from panda3d.core import GeomVertexReader
        r = GeomVertexReader(self._sky_vdata, "vertex")
        self._sky_z = []
        while not r.isAtEnd():
            self._sky_z.append(r.getData3f().z)
        self._sky_last = None

    def _make_clouds(self):
        cm = CardMaker("clouds")
        cm.setFrame(-1500, 1500, -1500, 1500)
        cm.setUvRange((0, 0), (5, 5))
        self.clouds = self.base.render.attachNewNode(cm.generate())
        self.clouds.setP(90)  # face down
        self.clouds.setZ(220)
        self.clouds.setTexture(T.clouds())
        self.clouds.setTransparency(TransparencyAttrib.MAlpha)
        self.clouds.setLightOff(1)
        self.clouds.setFogOff(1)
        self.clouds.setBin("background", 2)
        self.clouds.setDepthWrite(False)
        self.clouds.hide(SHADOW_MASK)
        self.clouds.setShaderOff(1)
        self.clouds.setTwoSided(True)
        self.cloud_ts = TextureStage.getDefault()
        self.cloud_off = 0.0

    def _make_stars(self):
        rnd = random.Random(3)
        from panda3d.core import GeomPoints
        vdata = GeomVertexData("stars", GeomVertexFormat.getV3c4(), Geom.UHStatic)
        vw = GeomVertexWriter(vdata, "vertex")
        cw = GeomVertexWriter(vdata, "color")
        pts = GeomPoints(Geom.UHStatic)
        for k in range(700):
            z = rnd.uniform(0.08, 1.0)
            a = rnd.uniform(0, math.tau)
            r = math.sqrt(1 - z * z)
            vw.addData3f(math.cos(a) * r * 800, math.sin(a) * r * 800, z * 500)
            b = rnd.uniform(0.4, 1.0)
            cw.addData4f(b, b, b * rnd.uniform(0.9, 1.0), 1)
            pts.addVertex(k)
        g = Geom(vdata)
        g.addPrimitive(pts)
        gn = GeomNode("stars")
        gn.addGeom(g)
        self.stars = self.base.render.attachNewNode(gn)
        self.stars.setRenderModeThickness(2)
        self.stars.setLightOff(1)
        self.stars.setFogOff(1)
        self.stars.setBin("background", 1)
        self.stars.setDepthWrite(False)
        self.stars.setDepthTest(False)
        self.stars.setTransparency(TransparencyAttrib.MAlpha)
        self.stars.hide(SHADOW_MASK)
        self.stars.setShaderOff(1)

    def _make_sun_moon(self):
        def disc(name, size, color):
            cm = CardMaker(name)
            cm.setFrame(-size, size, -size, size)
            n = self.base.render.attachNewNode(cm.generate())
            n.setTexture(T.glow())
            n.setTransparency(TransparencyAttrib.MAlpha)
            n.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
            n.setLightOff(1)
            n.setFogOff(1)
            n.setBillboardPointEye()
            n.setBin("background", 3)
            n.setDepthWrite(False)
            n.setDepthTest(False)
            n.setColor(*color)
            n.hide(SHADOW_MASK)
            n.setShaderOff(1)
            return n
        self.sun_disc = disc("sundisc", 90, (1, 0.9, 0.7, 1))
        self.moon_disc = disc("moondisc", 40, (0.8, 0.85, 1.0, 1))

    def _make_rain(self):
        n = self.q["rain"]
        rnd = random.Random(11)
        vdata = GeomVertexData("rain", GeomVertexFormat.getV3c4(), Geom.UHStatic)
        vw = GeomVertexWriter(vdata, "vertex")
        cw = GeomVertexWriter(vdata, "color")
        lines = GeomLines(Geom.UHStatic)
        self.rain_h = 24.0
        for k in range(n):
            x, y = rnd.uniform(-22, 22), rnd.uniform(-22, 22)
            z = rnd.uniform(0, self.rain_h)
            L = rnd.uniform(0.5, 0.9)
            vw.addData3f(x, y, z)
            cw.addData4f(0.75, 0.8, 0.9, 0.0)
            vw.addData3f(x + 0.08, y + 0.04, z + L)
            cw.addData4f(0.75, 0.8, 0.9, 0.45)
            lines.addVertices(k * 2, k * 2 + 1)
        g = Geom(vdata)
        g.addPrimitive(lines)
        gn = GeomNode("rain")
        gn.addGeom(g)
        self.rain_root = self.base.render.attachNewNode("rain_root")
        self.rain_layers = []
        for k in range(2):
            l = self.rain_root.attachNewNode(gn if k == 0 else gn.makeCopy())
            self.rain_layers.append(l)
        self.rain_root.setLightOff(1)
        self.rain_root.setTransparency(TransparencyAttrib.MAlpha)
        self.rain_root.setDepthWrite(False)
        self.rain_root.setBin("fixed", 10)
        self.rain_root.hide(SHADOW_MASK)
        self.rain_root.setShaderOff(1)
        self.rain_root.hide()
        self.rain_phase = 0.0

    def _make_water(self):
        """Planar reflection for the temple tank (render-to-texture mirror camera)."""
        w = self.city.water_np
        self.refl_cam = None
        if w is None:
            return
        mat = Material()
        mat.setDiffuse((0.35, 0.5, 0.5, 1))
        mat.setSpecular((1, 1, 1, 1))
        mat.setShininess(90)
        w.setMaterial(mat)
        w.setTexture(T.water())
        w.setTransparency(TransparencyAttrib.MAlpha)
        w.setColor(0.6, 0.75, 0.75, 0.88)
        self.water_ts = None
        if not self.q["reflections"]:
            return
        base = self.base
        buf = base.win.makeTextureBuffer("reflection", 512, 512)
        if buf is None:
            return
        buf.setClearColor(Vec4(0.3, 0.4, 0.5, 1))
        buf.setSort(-50)
        self.refl_buf = buf
        cam_node = Camera("refl_cam")
        lens = PerspectiveLens()
        cam_node.setLens(lens)
        cam_node.setCameraMask(BitMask32.bit(5))
        self.refl_cam = base.render.attachNewNode(cam_node)
        dr = buf.makeDisplayRegion()
        dr.setCamera(self.refl_cam)
        self.refl_lens = lens
        # clip everything below the water when rendering the mirror image
        z = self.city.water_z
        clip = PlaneNode("waterclip", Plane(Vec3(0, 0, 1), Point3(0, 0, z - 0.05)))
        clip_np = base.render.attachNewNode(clip)
        state = NodePath("reflstate")
        state.setClipPlane(clip_np)
        state.setAttrib(CullFaceAttrib.makeReverse())
        cam_node.setInitialState(state.getState())
        w.hide(BitMask32.bit(5))
        self.sky.show(BitMask32.bit(5))
        tex = buf.getTexture()
        ts = TextureStage("reflection")
        ts.setMode(TextureStage.MAdd)
        self.water_ts = ts
        w.setTexGen(ts, TexGenAttrib.MWorldPosition)
        w.setTexProjector(ts, base.render, self.refl_cam)
        w.setTexture(ts, tex)
        self.refl_tex = tex

    # ========================================================== controls
    def set_time(self, hour):
        self.hour = hour % 24.0
        self._update_sky(force=True)

    def set_weather(self, name, instant=False):
        if name not in WEATHERS:
            name = "clear"
        self.weather = name
        self.w_target = list(WEATHERS[name])
        if instant:
            self.w_cur = list(self.w_target)
            self.wetness = self.w_target[4]

    # ============================================================ update
    def update(self, dt, focus, interior=None):
        day_minutes = max(2, self.settings["day_minutes"])
        if self.time_flow:
            self.hour = (self.hour + dt * 24.0 / (day_minutes * 60.0)) % 24.0
        for k in range(5):
            self.w_cur[k] += (self.w_target[k] - self.w_cur[k]) * min(1.0, dt * 0.25)
        target_wet = self.w_target[4]
        rate = 0.08 if target_wet > self.wetness else 0.02
        self.wetness += (target_wet - self.wetness) * min(1.0, dt * rate * 5)
        self.flash = max(0.0, self.flash - dt * 4.0)
        if self.w_cur[1] > 0.8 and self.weather == "storm":
            self.next_lightning -= dt
            if self.next_lightning <= 0:
                self.flash = 1.0
                self.next_lightning = self.rnd.uniform(6, 14)
                if self.on_thunder:
                    self.on_thunder(self.rnd.uniform(0.3, 1.6))
        self._update_sky()
        self._update_lights(focus)
        self._update_rain(dt)
        self._update_lamps(dt, focus, interior)
        cam = self.base.camera.getPos(self.base.render)
        self.sky.setPos(cam)
        self.stars.setPos(cam)
        self.clouds.setPos(cam.x, cam.y, 220)
        self.cloud_off = (self.cloud_off + dt * 0.002 * (1 + self.w_cur[1] * 2)) % 1.0
        self.clouds.setTexOffset(TextureStage.getDefault(), self.cloud_off, self.cloud_off * 0.4)
        if self.refl_cam is not None:
            self._update_reflection()

    def _sun_vector(self):
        a = (self.hour - 6.0) / 12.0 * math.pi  # 0 at sunrise, pi at sunset
        return Vec3(math.cos(a) * 0.9, 0.35, math.sin(a)).normalized()

    def _update_sky(self, force=False):
        top, hor, lcol, lint, amb = sample_keys(self.hour)
        cover, rain, dark, fogm, _ = self.w_cur
        grey_top = (0.42, 0.45, 0.5)
        grey_hor = (0.6, 0.62, 0.65)
        dk = 1.0 - dark * 0.55
        top = tuple((top[i] * (1 - cover * 0.8) + grey_top[i] * top_l(top) * cover * 0.8) * dk for i in range(3))
        hor = tuple((hor[i] * (1 - cover * 0.7) + grey_hor[i] * top_l(hor) * cover * 0.7) * dk for i in range(3))
        f = self.flash
        if f > 0:
            top = tuple(min(1, c + f * 0.6) for c in top)
            hor = tuple(min(1, c + f * 0.6) for c in hor)
        self.sky_top, self.sky_hor = top, hor
        key = (round(top[0], 3), round(top[1], 3), round(top[2], 3), round(hor[0], 3), round(hor[2], 3))
        if force or key != self._sky_last:
            self._sky_last = key
            from panda3d.core import GeomVertexWriter as W
            cw = W(self._sky_vdata, "color")
            for z in self._sky_z:
                t = max(0.0, min(1.0, z * 2.2))
                c = _lerp(hor, top, t) if z >= 0 else _lerp(hor, tuple(x * 0.6 for x in hor), min(1, -z * 3))
                cw.setData4f(c[0], c[1], c[2], 1)
        self.base.setBackgroundColor(hor[0], hor[1], hor[2], 1)
        sun_up = math.sin((self.hour - 6.0) / 12.0 * math.pi)
        self.night = max(0.0, min(1.0, (0.12 - sun_up) / 0.25))
        self.stars.setAlphaScale(max(0.0, self.night * (1 - cover)))
        # fog
        far = self.q["far"]
        fogm = max(0.5, self.w_cur[3])
        start = 60.0 / fogm
        self.fog.setColor(hor[0] * 0.95, hor[1] * 0.95, hor[2] * 0.95)
        self.fog.setLinearRange(start, far / fogm)
        self.clouds.setColorScale(min(1, lint * 0.9 + 0.15) * (1 - dark * 0.5), min(1, lint * 0.85 + 0.15) * (1 - dark * 0.5),
                                  min(1, lint * 0.8 + 0.2) * (1 - dark * 0.45), 0.35 + cover * 0.65)
        self.light_info = (lcol, lint, amb)

    def _update_lights(self, focus):
        lcol, lint, amb = self.light_info
        cover, rain, dark = self.w_cur[0], self.w_cur[1], self.w_cur[2]
        sunv = self._sun_vector()
        is_day = sunv.z > -0.05
        dirv = sunv if is_day else Vec3(-sunv.x, -sunv.y * 0.5, -sunv.z).normalized()
        k = lint * (1.0 - cover * 0.45) * (1 - dark * 0.5)
        if not is_day:
            k = lint * (1 - cover * 0.6)
        k += self.flash * 1.5
        self.sun.setColor(Vec4(lcol[0] * k, lcol[1] * k, lcol[2] * k, 1))
        ak = 1.0 - dark * 0.35 + self.flash * 0.8
        self.amb.setColor(Vec4(amb[0] * ak, amb[1] * ak, amb[2] * ak, 1))
        fx, fy, fz = focus
        el = max(dirv.z, 0.25)
        d = Vec3(dirv.x, dirv.y, el).normalized()
        self.sun_np.setPos(fx + d.x * 120, fy + d.y * 120, fz + d.z * 120)
        self.sun_np.lookAt(fx, fy, fz)
        cam = self.base.camera.getPos(self.base.render)
        self.sun_disc.setPos(cam + sunv * 700)
        self.sun_disc.setAlphaScale(max(0.0, min(1.0, (sunv.z + 0.1) * 5)) * (1 - cover * 0.85))
        moonv = Vec3(-sunv.x, -sunv.y, -sunv.z)
        self.moon_disc.setPos(cam + moonv * 700)
        self.moon_disc.setAlphaScale(max(0.0, min(1.0, moonv.z * 5)) * (1 - cover * 0.8))
        # wet surfaces get glossy
        wet = self.wetness
        self.city.road_material.setSpecular((0.05 + wet * 0.6, 0.05 + wet * 0.6, 0.05 + wet * 0.65, 1))
        self.city.road_material.setShininess(20 + wet * 60)
        self.city.road_np.setColorScale(1 - wet * 0.35, 1 - wet * 0.35, 1 - wet * 0.3, 1)
        n = self.night
        self.city.glow_root.setColorScale(n, n, n, 1)
        self.city.lampglow_root.setColorScale(0.35 + n * 0.9, 0.35 + n * 0.9, 0.35 + n * 0.85, 1)

    def _update_rain(self, dt):
        r = self.w_cur[1]
        if r < 0.03:
            if not self.rain_root.isHidden():
                self.rain_root.hide()
            return
        if self.rain_root.isHidden():
            self.rain_root.show()
        cam = self.base.camera.getPos(self.base.render)
        self.rain_phase = (self.rain_phase + dt * 22.0) % self.rain_h
        self.rain_root.setPos(cam.x, cam.y, cam.z - 8)
        self.rain_layers[0].setZ(-self.rain_phase)
        self.rain_layers[1].setZ(self.rain_h - self.rain_phase)
        self.rain_root.setAlphaScale(min(1.0, r * 1.3))

    def _update_lamps(self, dt, focus, interior):
        self.lamp_timer -= dt
        n = self.night
        if self.lamp_timer <= 0:
            self.lamp_timer = 0.5
            fx, fy, _ = focus
            if n > 0.05 and self.lamp_lights:
                near = sorted(self.city.lamps, key=lambda p: (p[0] - fx) ** 2 + (p[1] - fy) ** 2)[:len(self.lamp_lights)]
                for (pl, np), p in zip(self.lamp_lights, near):
                    np.setPos(p[0], p[1], p[2] - 0.3)
                    self.base.render.setLight(np)
            else:
                for pl, np in self.lamp_lights:
                    self.base.render.clearLight(np)
        for pl, np in self.lamp_lights:
            pl.setColor(Vec4(1.0 * n * 2.2, 0.82 * n * 2.2, 0.55 * n * 2.2, 1))
        if interior is not None:
            if not self.interior_on:
                self.base.render.setLight(self.interior_np)
                self.interior_on = True
            self.interior_np.setPos(*interior["light"])
            c = interior["color"]
            self.interior_light.setColor(Vec4(c[0] * 1.6, c[1] * 1.6, c[2] * 1.6, 1))
        elif self.interior_on:
            self.base.render.clearLight(self.interior_np)
            self.interior_on = False

    def _update_reflection(self):
        base = self.base
        z = self.city.water_z
        cam = base.camera
        # mirror the main camera about the plane z = water_z
        m = cam.getMat(base.render)
        from panda3d.core import LMatrix4f
        mirror = LMatrix4f.scaleMat(1, 1, -1) * LMatrix4f.translateMat(0, 0, 2 * z)
        self.refl_cam.setMat(m * mirror)
        lens = base.camLens
        self.refl_lens.setFov(lens.getFov())
        self.refl_lens.setNearFar(lens.getNear(), lens.getFar())
        self.refl_lens.setAspectRatio(lens.getAspectRatio())
        wx0, wy0, wx1, wy1 = self.city.water_rect
        p = cam.getPos(base.render)
        near = (wx0 - 60 < p.x < wx1 + 60) and (wy0 - 60 < p.y < wy1 + 60)
        self.refl_buf.setActive(near)

    # ---------------------------------------------------------------- misc
    def describe_time(self):
        h = int(self.hour)
        m = int((self.hour - h) * 60)
        suffix = "AM" if h < 12 else "PM"
        hh = h % 12 or 12
        return f"{hh}:{m:02d} {suffix}"

    def destroy_reflection(self):
        if self.refl_cam is not None:
            self.base.graphicsEngine.removeWindow(self.refl_buf)
            self.refl_cam.removeNode()
            self.refl_cam = None


def top_l(c):
    return 0.3 + (c[0] + c[1] + c[2]) / 3 * 1.2
