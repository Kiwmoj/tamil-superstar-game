"""Vel Nagar: the procedurally assembled (but hand-laid-out) Tamil city.

The city is a 6x6 grid of blocks separated by two-lane roads. Each block is
given a district type (bazaar, temple, temple tank, bus depot, warehouse,
pump house, residential colony, commercial street...). Static geometry of a
block is merged into a handful of GeomNodes so the whole city renders in a
few hundred draw calls, which keeps integrated GPUs happy.
"""
import math
import random

from panda3d.core import (
    BitMask32, ColorBlendAttrib, Material, NodePath, TextNode, TransparencyAttrib,
)

from . import models as M
from . import textures as T
from .meshgen import MeshBuilder, shade
from .world import CollisionWorld

N = 6
BLOCK = 52.0
ROAD = 14.0
PITCH = BLOCK + ROAD
HALF = N * PITCH / 2.0
CURB = 0.15
WALK = 3.0
LANE = 3.5
SHADOW_MASK = BitMask32.bit(2)


def road_c(i):
    return -HALF + i * PITCH


def block_rect(i, j):
    return (road_c(i) + ROAD / 2, road_c(j) + ROAD / 2, road_c(i + 1) - ROAD / 2, road_c(j + 1) - ROAD / 2)


def block_of(x, y):
    i = int(math.floor((x + HALF) / PITCH))
    j = int(math.floor((y + HALF) / PITCH))
    if 0 <= i < N and 0 <= j < N:
        x0, y0, x1, y1 = block_rect(i, j)
        if x0 <= x <= x1 and y0 <= y <= y1:
            return (i, j)
    return None


DISTRICT = {}
for _i in range(N):
    for _j in range(N):
        DISTRICT[(_i, _j)] = "commercial"
for _j in range(N):
    DISTRICT[(0, _j)] = "residential"
for _j in (0, 1, 2):
    DISTRICT[(1, _j)] = "residential"
DISTRICT.update({
    (1, 3): "market", (1, 4): "market", (2, 4): "ground", (2, 2): "temple", (3, 2): "tank",
    (4, 4): "depot", (4, 1): "warehouse", (5, 1): "containers", (5, 0): "containers",
    (5, 5): "pumphouse",
})

DISTRICT_NAMES = {
    "residential": "Vaigai Colony", "market": "Pookadai Bazaar", "ground": "Kalai Football Ground",
    "temple": "Kandaswamy Temple Square", "tank": "Temple Tank", "depot": "Vel Nagar Bus Depot",
    "warehouse": "Warehouse Row", "containers": "Harbour Container Yard", "pumphouse": "Reservoir Pump House",
    "commercial": "Mettu Theru",
}
STREET_NAMES = ["Mettu Theru", "Kovil Street", "Gandhi Road", "Nehru Bazaar Road", "Kamarajar Salai",
                "Mount Road Extn", "Pillaiyar Koil St", "Railway Feeder Rd"]

SHOP_NAMES = [
    ("ANNAMALAI TIFFIN", "அண்ணாமலை"), ("SRI VELAN TEXTILES", "வேலன்"), ("KUMAR MOBILES", None),
    ("MEENAKSHI FLOWERS", "பூக்கடை"), ("PONNI BAKERY", "பொன்னி"), ("SELVAM MEDICALS", None),
    ("RAJA STORES", "ராஜா"), ("THANGAM JEWELLERY", "தங்கம்"), ("MURUGAN HARDWARES", None),
    ("KAVERI SWEETS", "காவேரி"), ("VETRI ELECTRICALS", None), ("AMMA MESS", "அம்மா"),
    ("SURYA OPTICALS", None), ("NILA SILKS", "நிலா"), ("PALANI XEROX", None), ("ARUL BOOK CENTRE", None),
]


class Kit:
    """A set of MeshBuilders (one per texture/material) for one city chunk."""
    TEX = {
        "facade": T.facade, "shop": T.shopfront, "paving": T.paving, "stone": T.stone,
        "grass": T.grass, "asphalt": T.asphalt, "dirt": T.dirt, "tiles": T.floor_tiles,
        "wood": T.wood,
    }

    def __init__(self, name):
        self.name = name
        self.mbs = {}
        self.signs = []
        self.held = []

    def __getitem__(self, key):
        mb = self.mbs.get(key)
        if mb is None:
            mb = self.mbs[key] = MeshBuilder(f"{self.name}_{key}")
        return mb

    def emit(self, city, font):
        np = city.root.attachNewNode(self.name)
        for key, mb in self.mbs.items():
            if mb.is_empty():
                continue
            if key == "glow":
                n = city.glow_root.attachNewNode(mb.build())
                n.setTexture(T.facade_lit())
                continue
            if key == "lampglow":
                city.lampglow_root.attachNewNode(mb.build())
                continue
            n = np.attachNewNode(mb.build())
            if key in self.TEX:
                n.setTexture(self.TEX[key]())
            if key == "metal":
                mat = Material()
                mat.setSpecular((0.9, 0.9, 0.9, 1))
                mat.setShininess(60)
                n.setMaterial(mat)
            if key == "markings":
                n.setDepthOffset(2)
            if key == "kolam":
                n.setTexture(T.kolam())
                n.setTransparency(TransparencyAttrib.MAlpha)
                n.setDepthWrite(False)
                n.setDepthOffset(3)
                n.hide(SHADOW_MASK)
        if self.held:
            hn = np.attachNewNode("props")
            for g, x, y, h in self.held:
                c = hn.attachNewNode(g)
                c.setPos(x, y, CURB)
                c.setH(h)
        if self.signs:
            sroot = np.attachNewNode("signs")
            for text, pos, heading, color, scale in self.signs:
                tn = TextNode("sign")
                if font is not None:
                    tn.setFont(font)
                tn.setText(text)
                tn.setAlign(TextNode.ACenter)
                tn.setTextColor(*color)
                t = sroot.attachNewNode(tn.generate())
                t.setPos(*pos)
                t.setH(heading)
                t.setScale(scale)
            sroot.setLightOff(1)
            sroot.hide(SHADOW_MASK)
            sroot.flattenStrong()
        np.flattenStrong()
        return np


def side_quad(mb, rect, side, za, zb, color, tile=None, off=0.0, uv_off=(0.0, 0.0)):
    x0, y0, x1, y1 = rect
    if side == "S":
        pts = ((x0, y0 - off, za), (x1, y0 - off, za), (x1, y0 - off, zb), (x0, y0 - off, zb))
        w = x1 - x0
    elif side == "N":
        pts = ((x1, y1 + off, za), (x0, y1 + off, za), (x0, y1 + off, zb), (x1, y1 + off, zb))
        w = x1 - x0
    elif side == "E":
        pts = ((x1 + off, y0, za), (x1 + off, y1, za), (x1 + off, y1, zb), (x1 + off, y0, zb))
        w = y1 - y0
    else:
        pts = ((x0 - off, y1, za), (x0 - off, y0, za), (x0 - off, y0, zb), (x0 - off, y1, zb))
        w = y1 - y0
    if tile:
        u0, v0 = uv_off
        uvs = ((u0, v0), (u0 + w / tile[0], v0), (u0 + w / tile[0], v0 + (zb - za) / tile[1]), (u0, v0 + (zb - za) / tile[1]))
    else:
        uvs = ((0, 0), (1, 0), (1, 1), (0, 1))
    mb.quad(*pts, color, uvs)


SIDE_HEADING = {"S": 0.0, "N": 180.0, "E": 90.0, "W": -90.0}
SIDE_NORMAL = {"S": (0, -1), "N": (0, 1), "E": (1, 0), "W": (-1, 0)}


class City:
    def __init__(self, quality, font=None, seed=1987):
        self.q = quality
        self.font = font
        self.root = NodePath("city")
        self.world = CollisionWorld(8.0)
        lim = HALF + 5.5
        self.world.bounds = (-lim, -lim, lim, lim)
        self.glow_root = self.root.attachNewNode("night_windows")
        self.lampglow_root = self.root.attachNewNode("lamp_glow")
        self.lamps = []
        self.spawns = {}
        self.spots = {}
        self.interiors = []
        self.npc_loops = []
        self.traffic_loops = []
        self.water_np = None
        self.water_z = -0.85
        self.water_rect = None
        self.road_np = None
        self.rnd = random.Random(seed)
        self._shop_i = 0
        self._build()

    # ------------------------------------------------------------- building
    def _build(self):
        self._roads()
        self._outskirts()
        for (i, j), kind in DISTRICT.items():
            kit = Kit(f"block_{i}_{j}")
            rect = block_rect(i, j)
            self.spots[f"block_{i}_{j}"] = ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2, CURB)
            builder = getattr(self, "_blk_" + kind)
            builder(kit, rect, i, j)
            if kind not in ("tank",):
                self._slab(kit, rect, kind)
            self._street_furniture(kit, rect, kind)
            kit.emit(self, self.font)
            x0, y0, x1, y1 = rect
            self.npc_loops.append([(x0 + 1.6, y0 + 1.6), (x1 - 1.6, y0 + 1.6), (x1 - 1.6, y1 - 1.6), (x0 + 1.6, y1 - 1.6)])
        # night window glow: additive, unlit, toggled by environment
        g = self.glow_root
        g.setLightOff(1)
        g.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha, ColorBlendAttrib.OOne))
        g.setDepthWrite(False)
        g.setDepthOffset(1)
        g.hide(SHADOW_MASK)
        g.setFogOff(1)
        g.flattenStrong()
        lg = self.lampglow_root
        lg.setLightOff(1)
        lg.hide(SHADOW_MASK)
        lg.flattenStrong()
        self._traffic_loops()

    def _slab(self, kit, rect, kind):
        x0, y0, x1, y1 = rect
        tex = {"depot": "asphalt", "warehouse": "asphalt", "containers": "asphalt", "pumphouse": "dirt",
               "temple": "stone"}.get(kind, "paving")
        if kind in ("depot", "warehouse", "containers", "pumphouse", "temple", "ground"):
            # sidewalk ring in paving, interior in its own material
            m = kit["paving"]
            for r in ((x0, y0, x1, y0 + WALK), (x0, y1 - WALK, x1, y1), (x0, y0 + WALK, x0 + WALK, y1 - WALK),
                      (x1 - WALK, y0 + WALK, x1, y1 - WALK)):
                m.box(r[0], r[1], -0.2, r[2], r[3], CURB, (0.85, 0.84, 0.8), tile=(2, 2), skip=("bottom",))
            inner = kit["grass" if kind == "ground" else tex]
            inner.box(x0 + WALK, y0 + WALK, -0.2, x1 - WALK, y1 - WALK, CURB, (1, 1, 1), tile=(6, 6) if kind != "temple" else (3, 3), skip=("bottom",))
        else:
            kit["paving"].box(x0, y0, -0.2, x1, y1, CURB, (0.85, 0.84, 0.8), tile=(2, 2), skip=("bottom",))
        # curb stones
        kit["plain"].box(x0 - 0.12, y0 - 0.12, -0.1, x1 + 0.12, y0 + 0.05, CURB + 0.01, (0.55, 0.55, 0.53), skip=("bottom",))
        kit["plain"].box(x0 - 0.12, y1 - 0.05, -0.1, x1 + 0.12, y1 + 0.12, CURB + 0.01, (0.55, 0.55, 0.53), skip=("bottom",))
        kit["plain"].box(x0 - 0.12, y0, -0.1, x0 + 0.05, y1, CURB + 0.01, (0.55, 0.55, 0.53), skip=("bottom",))
        kit["plain"].box(x1 - 0.05, y0, -0.1, x1 + 0.12, y1, CURB + 0.01, (0.55, 0.55, 0.53), skip=("bottom",))
        self.world.add(x0, y0, x1, y1, CURB, z0=-0.5, tag="ground")

    # ------------------------------------------------------------------ roads
    def _roads(self):
        kit = Kit("roads")
        a = kit["asphalt"]
        mk = kit["markings"]
        ext = HALF + ROAD / 2
        for j in range(N + 1):
            c = road_c(j)
            a.box(-ext, c - ROAD / 2, -0.3, ext, c + ROAD / 2, 0.0, (1, 1, 1), tile=(8, 8), skip=("bottom",))
        for i in range(N + 1):
            c = road_c(i)
            for k in range(N):
                ya, yb = road_c(k) + ROAD / 2, road_c(k + 1) - ROAD / 2
                a.box(c - ROAD / 2, ya, -0.3, c + ROAD / 2, yb, 0.0, (1, 1, 1), tile=(8, 8), skip=("bottom",))
        white = (0.92, 0.92, 0.88)
        yellow = (0.95, 0.78, 0.15)
        for line in range(N + 1):
            c = road_c(line)
            for k in range(N):
                s0, s1 = road_c(k) + ROAD / 2 + 3.5, road_c(k + 1) - ROAD / 2 - 3.5
                s = s0
                while s < s1:
                    e = min(s + 3.0, s1)
                    mk.box(s, c - 0.08, 0.0, e, c + 0.08, 0.012, yellow, skip=("bottom",))
                    mk.box(c - 0.08, s, 0.0, c + 0.08, e, 0.012, yellow, skip=("bottom",))
                    s += 6.0
                # zebra crossings at both ends of each segment
                for zc in (road_c(k) + ROAD / 2 + 1.5, road_c(k + 1) - ROAD / 2 - 1.5):
                    for t in range(7):
                        o = -ROAD / 2 + 1.0 + t * 1.8
                        mk.box(zc - 1.1, c + o, 0.0, zc + 1.1, c + o + 0.9, 0.012, white, skip=("bottom",))
                        mk.box(c + o, zc - 1.1, 0.0, c + o + 0.9, zc + 1.1, 0.012, white, skip=("bottom",))
                # edge lines
                mk.box(s0 - 3.5, c - ROAD / 2 + 0.4, 0, s1 + 3.5, c - ROAD / 2 + 0.55, 0.012, white, skip=("bottom",))
                mk.box(s0 - 3.5, c + ROAD / 2 - 0.55, 0, s1 + 3.5, c + ROAD / 2 - 0.4, 0.012, white, skip=("bottom",))
                mk.box(c - ROAD / 2 + 0.4, s0 - 3.5, 0, c - ROAD / 2 + 0.55, s1 + 3.5, 0.012, white, skip=("bottom",))
                mk.box(c + ROAD / 2 - 0.55, s0 - 3.5, 0, c + ROAD / 2 - 0.4, s1 + 3.5, 0.012, white, skip=("bottom",))
        self.road_np = kit.emit(self, self.font)
        mat = Material()
        mat.setDiffuse((1, 1, 1, 1))
        mat.setSpecular((0.05, 0.05, 0.05, 1))
        mat.setShininess(20)
        self.road_material = mat
        self.road_np.setMaterial(mat)

    def _outskirts(self):
        kit = Kit("outskirts")
        g = kit["grass"]
        ext = HALF + ROAD / 2
        far = 900
        for r in ((-far, -far, far, -ext), (-far, ext, far, far), (-far, -ext, -ext, ext), (ext, -ext, far, ext)):
            g.box(r[0], r[1], -0.3, r[2], r[3], -0.02, (0.9, 0.9, 0.85), tile=(7, 7), skip=("bottom",))
        # perimeter compound wall with painted posters
        p = kit["plain"]
        wl = ext + 1.0
        rnd = self.rnd
        for side in range(4):
            s = -wl
            while s < wl:
                e = min(s + 6.0, wl)
                col = (0.92, 0.9, 0.82) if rnd.random() < 0.7 else rnd.choice(M.AWNING_COLORS)
                if side == 0:
                    p.box(s, -wl - 0.3, -0.1, e, -wl, 2.4, col)
                elif side == 1:
                    p.box(s, wl, -0.1, e, wl + 0.3, 2.4, col)
                elif side == 2:
                    p.box(-wl - 0.3, s, -0.1, -wl, e, 2.4, col)
                else:
                    p.box(wl, s, -0.1, wl + 0.3, e, 2.4, col)
                s = e
        # palms and fields beyond the wall
        trees = kit["trees"]
        for k in range(70):
            a = rnd.random() * math.tau
            d = wl + 6 + rnd.random() * 45
            x, y = math.cos(a) * d, math.sin(a) * d
            x = max(-far + 5, min(far - 5, x))
            if rnd.random() < 0.6:
                M.coconut_palm(trees, x, y, rnd, z=0.0)
            else:
                M.neem_tree(trees, x, y, rnd, z=0.0, scale=1.3)
        # distant skyline silhouettes (seen through haze)
        sk = kit["skyline"]
        for k in range(64):
            a = k / 64 * math.tau + rnd.random() * 0.05
            d = 270 + rnd.random() * 70
            x, y = math.cos(a) * d, math.sin(a) * d
            w = 10 + rnd.random() * 16
            h = 8 + rnd.random() * 26
            c = 0.55 + rnd.random() * 0.15
            sk.box(x - w / 2, y - w / 2, 0, x + w / 2, y + w / 2, h, (c, c * 0.97, c * 0.95), skip=("bottom",))
        np = kit.emit(self, self.font)
        np.find("**/outskirts_skyline").hide(SHADOW_MASK)

    # ----------------------------------------------------------- lots/houses
    def _lots(self, rect, depth=(12, 16), widths=(9, 12, 12, 15), alley=True, reserved=()):
        x0, y0, x1, y1 = rect
        x0 += WALK
        y0 += WALK
        x1 -= WALK
        y1 -= WALK
        rnd = self.rnd
        ds, dn, dw, de = (rnd.uniform(*depth) for _ in range(4))
        out = []

        def run(a, b, make):
            mid = (a + b) / 2
            s = a
            gap_done = not alley
            while s < b - 4:
                w = rnd.choice(widths)
                e = min(s + w, b)
                if b - e < 5:
                    e = b
                if not gap_done and e > mid - 3:
                    e2 = mid - 3
                    if e2 - s > 4:
                        out.append(make(s, e2))
                    s = mid + 3
                    gap_done = True
                    continue
                out.append(make(s, e))
                s = e

        run(x0, x1, lambda s, e: ((s, y0, e, y0 + ds), "S"))
        run(x0, x1, lambda s, e: ((s, y1 - dn, e, y1), "N"))
        run(y0 + ds + 0.01, y1 - dn - 0.01, lambda s, e: ((x0, s, x0 + dw, e), "W"))
        run(y0 + ds + 0.01, y1 - dn - 0.01, lambda s, e: ((x1 - de, s, x1, e), "E"))

        def clash(r):
            for q in reserved:
                if r[0] < q[2] and r[2] > q[0] and r[1] < q[3] and r[3] > q[1]:
                    return True
            return False
        return [(r, s) for r, s in out if not clash(r)]

    def _next_shop(self):
        name = SHOP_NAMES[self._shop_i % len(SHOP_NAMES)]
        self._shop_i += 1
        return name

    def _building(self, kit, rect, side, floors, color, shop=True, roof_tank=True):
        rnd = self.rnd
        x0, y0, x1, y1 = rect
        z0 = CURB
        gf = 4.2
        top = z0 + gf + (floors - 1) * 3.2
        plain = kit["plain"]
        # ground floor
        for s in ("S", "N", "E", "W"):
            if s == side and shop:
                side_quad(kit["shop"], rect, s, z0, z0 + 3.4, (1, 1, 1), tile=(3.0, 3.4))
                side_quad(plain, rect, s, z0 + 3.4, z0 + gf, shade(color, 0.9))
            else:
                side_quad(kit["facade"], rect, s, z0, z0 + gf, color, tile=(3.0, 3.2), uv_off=(0, 0.0))
        if floors > 1:
            kit["facade"].box(x0, y0, z0 + gf, x1, y1, top, color, tile=(3.0, 3.2), skip=("top", "bottom"))
        plain.box(x0, y0, top - 0.01, x1, y1, top + 0.05, (0.72, 0.7, 0.66), skip=("bottom",))
        pc = shade(color, 0.92)
        t = 0.18
        for r in ((x0, y0, x1, y0 + t), (x0, y1 - t, x1, y1), (x0, y0, x0 + t, y1), (x1 - t, y0, x1, y1)):
            plain.box(r[0], r[1], top, r[2], r[3], top + 0.9, pc)
        # floor band
        nx, ny = SIDE_NORMAL[side]
        band = shade(color, 0.75)
        if side in ("S", "N"):
            yb = y0 if side == "S" else y1
            plain.box(x0, yb - 0.12 if side == "S" else yb, z0 + gf - 0.08, x1, yb if side == "S" else yb + 0.12, z0 + gf + 0.1, band)
        else:
            xb = x0 if side == "W" else x1
            plain.box(xb - 0.12 if side == "W" else xb, y0, z0 + gf - 0.08, xb if side == "W" else xb + 0.12, y1, z0 + gf + 0.1, band)
        if shop:
            self._shop_dressing(kit, rect, side, z0)
        # night glow on street-facing upper floors
        if floors > 1:
            side_quad(kit["glow"], rect, side, z0 + gf, top, (1, 1, 1, 1), tile=(12.0, 12.8), off=0.04,
                      uv_off=(rnd.randrange(4) * 0.25, rnd.randrange(4) * 0.25))
        if roof_tank and rnd.random() < 0.8:
            cx = x0 + (x1 - x0) * rnd.uniform(0.25, 0.75)
            cy = y0 + (y1 - y0) * rnd.uniform(0.25, 0.75)
            plain.box(cx - 0.9, cy - 0.9, top, cx + 0.9, cy + 0.9, top + 0.5, (0.6, 0.6, 0.58))
            M.water_tank(plain, cx, cy, top + 0.5)
        if rnd.random() < 0.35:  # stair cabin
            cx = x0 + 1.5 if rnd.random() < 0.5 else x1 - 3.5
            cy = y0 + 1.5 if rnd.random() < 0.5 else y1 - 3.5
            plain.box(cx, cy, top, cx + 2.2, cy + 2.2, top + 2.6, color)
        self.world.add(x0, y0, x1, y1, top + 0.9, z0=-1.0, tag="building")

    def _shop_dressing(self, kit, rect, side, z0):
        rnd = self.rnd
        x0, y0, x1, y1 = rect
        aw = rnd.choice(M.AWNING_COLORS)
        board = rnd.choice([(0.95, 0.85, 0.15), (0.1, 0.3, 0.6), (0.85, 0.15, 0.1), (0.95, 0.95, 0.95), (0.1, 0.45, 0.2)])
        text_col = (0.08, 0.08, 0.1, 1) if sum(board) > 2.0 else (1, 1, 0.92, 1)
        name, tamil = self._next_shop()
        hd = SIDE_HEADING[side]
        nx, ny = SIDE_NORMAL[side]
        if side in ("S", "N"):
            w = x1 - x0
            cx = (x0 + x1) / 2
            face = y0 if side == "S" else y1
            mb = kit["plain"]
            mb.set_transform((cx, face, z0), h=hd)
        else:
            w = y1 - y0
            cx = (y0 + y1) / 2
            face = x0 if side == "W" else x1
            mb = kit["plain"]
            mb.set_transform((face, cx, z0), h=hd)
        # local frame: front points to -Y
        mb.box(-w / 2 + 0.2, -0.14, 3.4, w / 2 - 0.2, 0.0, 4.15, board)
        mb.quad((-w / 2 + 0.1, 0.0, 3.25), (w / 2 - 0.1, 0.0, 3.25), (w / 2 - 0.1, -1.5, 2.7), (-w / 2 + 0.1, -1.5, 2.7), shade(aw, 0.7))
        mb.quad((w / 2 - 0.1, 0.0, 3.25), (-w / 2 + 0.1, 0.0, 3.25), (-w / 2 + 0.1, -1.5, 2.7), (w / 2 - 0.1, -1.5, 2.7), aw)
        for k in range(int(w / 1.2)):
            xs = -w / 2 + 0.3 + k * 1.2
            mb.quad((xs, -1.5, 2.7), (xs + 0.6, -1.5, 2.7), (xs + 0.6, -1.5, 2.45), (xs, -1.5, 2.45), (0.95, 0.95, 0.9))
        mb.clear_transform()
        label = name if not tamil or w < 10 else f"{name}  {tamil}"
        sc = min(0.42, (w - 0.8) / max(6, len(label) * 0.62))
        fx = cx if side in ("S", "N") else face + nx * 0.16
        fy = face + ny * 0.16 if side in ("S", "N") else cx
        if side in ("S", "N"):
            pos = (fx, fy, z0 + 3.62)
        else:
            pos = (fx, fy, z0 + 3.62)
        kit.signs.append((label, pos, hd, text_col, sc))

    def _house(self, kit, rect, side, rnd):
        """Residential house: compound wall, gate, painted walls, kolam at door."""
        x0, y0, x1, y1 = rect
        nx, ny = SIDE_NORMAL[side]
        setback = 2.5
        hx0 = x0 + (setback if side == "W" else 0.4)
        hx1 = x1 - (setback if side == "E" else 0.4)
        hy0 = y0 + (setback if side == "S" else 0.4)
        hy1 = y1 - (setback if side == "N" else 0.4)
        color = rnd.choice(M.WALL_COLORS)
        floors = rnd.choice((1, 2, 2, 3))
        z0 = CURB
        top = z0 + floors * 3.2
        hr = (hx0, hy0, hx1, hy1)
        kit["facade"].box(hx0, hy0, z0, hx1, hy1, top, color, tile=(3.0, 3.2), skip=("top", "bottom"))
        if floors > 1:
            side_quad(kit["glow"], hr, side, z0, top, (1, 1, 1, 1), tile=(12.0, 12.8), off=0.04,
                      uv_off=(rnd.randrange(4) * 0.25, rnd.randrange(4) * 0.25))
        plain = kit["plain"]
        if rnd.random() < 0.4:
            roof = (0.66, 0.28, 0.18)
            along_x = side in ("S", "N")
            plain.box(hx0, hy0, top - 0.01, hx1, hy1, top + 0.05, shade(color, 0.8))
            plain.wedge_roof(hx0 - 0.3, hy0 - 0.3, hx1 + 0.3, hy1 + 0.3, top + 0.05, 1.8, roof, along_x=not along_x)
        else:
            plain.box(hx0, hy0, top - 0.01, hx1, hy1, top + 0.05, (0.72, 0.7, 0.66), skip=("bottom",))
            for r in ((hx0, hy0, hx1, hy0 + 0.15), (hx0, hy1 - 0.15, hx1, hy1), (hx0, hy0, hx0 + 0.15, hy1), (hx1 - 0.15, hy0, hx1, hy1)):
                plain.box(r[0], r[1], top, r[2], r[3], top + 0.8, shade(color, 0.9))
            if rnd.random() < 0.7:
                M.water_tank(plain, (hx0 + hx1) / 2, (hy0 + hy1) / 2, top)
        # door
        if side in ("S", "N"):
            dx = (hx0 + hx1) / 2
            fy = hy0 if side == "S" else hy1
            plain.box(dx - 0.6, fy - 0.05, z0, dx + 0.6, fy + 0.05, z0 + 2.2, (0.35, 0.2, 0.1))
            door = (dx, fy + ny * 1.2)
        else:
            dy = (hy0 + hy1) / 2
            fx = hx0 if side == "W" else hx1
            plain.box(fx - 0.05, dy - 0.6, z0, fx + 0.05, dy + 0.6, z0 + 2.2, (0.35, 0.2, 0.1))
            door = (fx + nx * 1.2, dy)
        # kolam decal in front of the door
        k = kit["kolam"]
        kx, ky = door
        k.quad((kx - 0.9, ky - 0.9, CURB + 0.012), (kx + 0.9, ky - 0.9, CURB + 0.012),
               (kx + 0.9, ky + 0.9, CURB + 0.012), (kx - 0.9, ky + 0.9, CURB + 0.012), (1, 1, 1, 0.95))
        # compound wall on the lot front with a gate gap
        wc = shade(color, 0.85)
        if side in ("S", "N"):
            wy = y0 if side == "S" else y1 - 0.2
            gx = (hx0 + hx1) / 2
            for a, b in ((x0, gx - 1.2), (gx + 1.2, x1)):
                if b - a > 0.3:
                    plain.box(a, wy, z0, b, wy + 0.2, z0 + 1.3, wc)
                    self.world.add(a, wy, b, wy + 0.2, z0 + 1.3, z0=-0.5, tag="wall")
            gate = (0.15, 0.25, 0.35)
            plain.box(gx - 1.15, wy + 0.06, z0, gx - 0.05, wy + 0.12, z0 + 1.2, gate)
        else:
            wx = x0 if side == "W" else x1 - 0.2
            gy = (hy0 + hy1) / 2
            for a, b in ((y0, gy - 1.2), (gy + 1.2, y1)):
                if b - a > 0.3:
                    plain.box(wx, a, z0, wx + 0.2, b, z0 + 1.3, wc)
                    self.world.add(wx, a, wx + 0.2, b, z0 + 1.3, z0=-0.5, tag="wall")
        self.world.add(hx0, hy0, hx1, hy1, top + 0.8, z0=-1, tag="building")
        if rnd.random() < 0.5:
            tx = x0 + 1.3 if side != "W" else x1 - 1.3
            ty = y0 + 1.3 if side != "S" else y1 - 1.3
            M.coconut_palm(kit["trees"], tx, ty, rnd)

    # ------------------------------------------------------------- districts
    def _blk_commercial(self, kit, rect, i, j):
        rnd = self.rnd
        for r, side in self._lots(rect):
            floors = rnd.choice((2, 3, 3, 4, 4, 5, 6))
            self._building(kit, r, side, floors, rnd.choice(M.WALL_COLORS))
        self._courtyard(kit, rect)

    def _blk_residential(self, kit, rect, i, j):
        rnd = self.rnd
        for r, side in self._lots(rect, depth=(11, 14), widths=(9, 10, 12)):
            self._house(kit, r, side, rnd)
        self._courtyard(kit, rect, residential=True)

    def _courtyard(self, kit, rect, residential=False):
        rnd = self.rnd
        x0, y0, x1, y1 = rect
        cx0, cy0, cx1, cy1 = x0 + WALK + 17, y0 + WALK + 17, x1 - WALK - 17, y1 - WALK - 17
        for _ in range(3):
            x, y = rnd.uniform(cx0, cx1), rnd.uniform(cy0, cy1)
            M.neem_tree(kit["trees"], x, y, rnd)
            self.world.add(x - 0.25, y - 0.25, x + 0.25, y + 0.25, 3.0, tag="tree")
        for _ in range(3):
            x, y = rnd.uniform(cx0, cx1), rnd.uniform(cy0, cy1)
            s = M.build_scooter(rnd)
            n = kit_np_hold(kit, s, x, y, rnd.uniform(0, 360))
        if residential:  # clothesline
            y = (cy0 + cy1) / 2
            p = kit["plain"]
            p.box(cx0, y - 0.03, CURB, cx0 + 0.06, y + 0.03, CURB + 1.9, (0.3, 0.3, 0.3))
            p.box(cx1 - 0.06, y - 0.03, CURB, cx1, y + 0.03, CURB + 1.9, (0.3, 0.3, 0.3))
            p.box(cx0, y - 0.01, CURB + 1.85, cx1, y + 0.01, CURB + 1.87, (0.2, 0.2, 0.2))
            x = cx0 + 1
            while x < cx1 - 1.5:
                c = rnd.choice(M.AWNING_COLORS + [(0.95, 0.95, 0.95)])
                p.quad((x, y, CURB + 1.85), (x + 1.0, y, CURB + 1.85), (x + 1.0, y, CURB + 1.0), (x, y, CURB + 1.0), c)
                p.quad((x + 1.0, y, CURB + 1.85), (x, y, CURB + 1.85), (x, y, CURB + 1.0), (x + 1.0, y, CURB + 1.0), c)
                x += 1.3

    def _blk_market(self, kit, rect, i, j):
        rnd = self.rnd
        x0, y0, x1, y1 = rect
        reserved = []
        if (i, j) == (1, 3):
            tea = (x0 + 13, y0 + WALK, x0 + 23, y0 + WALK + 9)
            reserved.append((tea[0] - 0.5, tea[1], tea[2] + 0.5, tea[3] + 0.5))
            self._tea_shop(kit, tea)
        for r, side in self._lots(rect, depth=(9, 11), widths=(6, 9, 9), reserved=reserved):
            self._building(kit, r, side, rnd.choice((2, 2, 3)), rnd.choice(M.WALL_COLORS))
        # stall rows inside
        ix0, iy0, ix1, iy1 = x0 + WALK + 13, y0 + WALK + 13, x1 - WALK - 13, y1 - WALK - 13
        y = iy0 + 2
        row = 0
        while y < iy1 - 1:
            x = ix0 + 2
            while x < ix1 - 1:
                h = 0 if row % 2 == 0 else 180
                M.market_stall(kit["plain"], x, y, h, rnd)
                if rnd.random() < 0.4:
                    M.flower_garlands(kit["plain"], x, y, h)
                self.world.add(x - 1.35, y - 0.85, x + 1.35, y + 0.65, 1.0, tag="stall")
                if rnd.random() < 0.5:
                    M.clay_pot(kit["plain"], x + 1.9, y + (1.6 if h == 0 else -1.6), CURB, 0.28)
                x += 4.2
            y += 5.5 if row % 2 == 0 else 3.5
            row += 1
        if (i, j) == (1, 3):
            self.spots["market_center"] = ((x0 + x1) / 2, (y0 + y1) / 2, CURB)
            self.spots["market_gate"] = ((x0 + x1) / 2, y0 + 1.5, CURB)
        else:
            self.spots["market2_center"] = ((x0 + x1) / 2, (y0 + y1) / 2, CURB)

    def _tea_shop(self, kit, r):
        """Enterable tea stall with an interior."""
        x0, y0, x1, y1 = r
        z0 = CURB
        H = 3.9
        t = 0.25
        wall = (0.98, 0.88, 0.55)
        p = kit["plain"]
        door_x = (x0 + x1) / 2
        dw = 0.85
        # front wall (south) with door gap and a big serving window
        for a, b in ((x0, door_x - dw), (door_x + dw, x1)):
            kit["facade"].box(a, y0, z0, b, y0 + t, z0 + 1.0, wall, tile=(3, 3.2))
            kit["facade"].box(a, y0, z0 + 2.4, b, y0 + t, z0 + H, wall, tile=(3, 3.2))
            self.world.add(a, y0, b, y0 + t, z0 + H, z0=-0.5, tag="wall")
        p.box(door_x - dw, y0, z0 + 2.4, door_x + dw, y0 + t, z0 + H, wall)
        for a, b in ((x0, door_x - dw), (door_x + dw, x1)):
            for xx in range(int(a) + 1, int(b), 1):
                p.box(xx - 0.03, y0 + 0.08, z0 + 1.0, xx + 0.03, y0 + 0.16, z0 + 2.4, (0.2, 0.25, 0.3))
        kit["facade"].box(x0, y1 - t, z0, x1, y1, z0 + H, wall, tile=(3, 3.2))
        kit["facade"].box(x0, y0, z0, x0 + t, y1, z0 + H, wall, tile=(3, 3.2))
        kit["facade"].box(x1 - t, y0, z0, x1, y1, z0 + H, wall, tile=(3, 3.2))
        for b in ((x0, y1 - t, x1, y1), (x0, y0, x0 + t, y1), (x1 - t, y0, x1, y1)):
            self.world.add(*b, z0 + H, z0=-0.5, tag="wall")
        # ceiling + upper floor
        p.box(x0, y0, z0 + H, x1, y1, z0 + H + 0.3, (0.9, 0.88, 0.82))
        kit["facade"].box(x0, y0, z0 + H + 0.3, x1, y1, z0 + H + 3.5, (0.85, 0.95, 0.85), tile=(3, 3.2), skip=("bottom",))
        self.world.add(x0, y0, x1, y1, z0 + H + 3.6, z0=z0 + H, tag="roof")
        # interior
        kit["tiles"].box(x0 + t, y0 + t, z0, x1 - t, y1 - t, z0 + 0.02, (1, 1, 1), tile=(1.2, 1.2), skip=("bottom",))
        cy = y1 - 1.6
        kit["wood"].box(x0 + 1.0, cy - 0.45, z0, x1 - 1.5, cy + 0.45, z0 + 1.05, (1, 1, 1), tile=(1, 1))
        self.world.add(x0 + 1.0, cy - 0.45, x1 - 1.5, cy + 0.45, z0 + 1.05, tag="counter")
        met = kit["metal"]
        met.cylinder(x0 + 2.0, cy, z0 + 1.05, 0.28, 0.7, (0.8, 0.7, 0.45), segs=12)  # brass tea urn
        met.cylinder(x0 + 2.0, cy, z0 + 1.75, 0.1, 0.25, (0.8, 0.7, 0.45), segs=8)
        for k in range(6):
            met.cylinder(x0 + 3.0 + k * 0.45, cy + 0.1, z0 + 1.05, 0.12, 0.3, (0.75, 0.85, 0.9), segs=8)
        for k in range(3):  # shelf of biscuit jars
            p.box(x0 + 1.0, y1 - t - 0.35, z0 + 1.6 + k * 0.55, x1 - 1.0, y1 - t, z0 + 1.65 + k * 0.55, (0.45, 0.3, 0.2))
        for tx in (x0 + 2.5, x1 - 2.5):
            kit["wood"].box(tx - 0.6, y0 + 2.0, z0, tx + 0.6, y0 + 3.0, z0 + 0.75, (1, 1, 1))
            self.world.add(tx - 0.6, y0 + 2.0, tx + 0.6, y0 + 3.0, z0 + 0.75, tag="table")
            kit["wood"].box(tx - 0.6, y0 + 1.2, z0, tx + 0.6, y0 + 1.55, z0 + 0.45, (0.8, 0.8, 0.8))
        # wall calendar & poster
        p.box(x0 + t, y0 + 4.0, z0 + 1.6, x0 + t + 0.02, y0 + 5.0, z0 + 2.6, (0.9, 0.3, 0.2))
        p.box(x1 - t - 0.02, y0 + 3.0, z0 + 1.5, x1 - t, y0 + 4.2, z0 + 2.4, (0.2, 0.4, 0.8))
        kit.signs.append(("ANNAMALAI TEA STALL", (door_x, y0 - 0.06, z0 + 2.95), 0, (1, 0.95, 0.6, 1), 0.36))
        p.box(x0 + 0.3, y0 - 0.06, z0 + 2.6, x1 - 0.3, y0, z0 + 3.4, (0.6, 0.1, 0.1))
        kit["lampglow"].box(door_x - 0.4, (y0 + y1) / 2 - 0.4, z0 + H - 0.08, door_x + 0.4, (y0 + y1) / 2 + 0.4, z0 + H - 0.02, (1, 0.95, 0.8))
        self.interiors.append(dict(name="Annamalai Tea Stall", rect=(x0, y0, x1, y1), light=(door_x, (y0 + y1) / 2, z0 + 3.2),
                                   color=(1.0, 0.85, 0.6)))
        self.spots["teashop_door"] = (door_x, y0, z0)
        self.spots["teashop_counter"] = (x0 + 4.0, cy - 0.9, z0)
        self.spots["teashop_inside"] = (door_x, y0 + 2.0, z0)
        self.spots["teashop_out"] = (door_x, y0 - 2.0, z0)
        self.spots["fan"] = (door_x, (y0 + y1) / 2 + 0.6, z0 + H - 0.35)
        self.spawns["kamal"] = (door_x + 2.0, y0 + 4.2, 200.0)

    def _blk_ground(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        fx0, fy0, fx1, fy1 = x0 + 6, y0 + 7, x1 - 6, y1 - 9
        lines = kit["markings"]
        w = (0.95, 0.95, 0.95)
        z = CURB + 0.004
        for r in ((fx0, fy0, fx1, fy0 + 0.12), (fx0, fy1 - 0.12, fx1, fy1), (fx0, fy0, fx0 + 0.12, fy1), (fx1 - 0.12, fy0, fx1, fy1),
                  ((fx0 + fx1) / 2 - 0.06, fy0, (fx0 + fx1) / 2 + 0.06, fy1)):
            lines.box(r[0], r[1], CURB, r[2], r[3], z + 0.006, w, skip=("bottom",))
        cx, cy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
        for k in range(24):
            a0, a1 = k / 24 * math.tau, (k + 1) / 24 * math.tau
            r0, r1 = 4.5, 4.65
            lines.quad((cx + math.cos(a0) * r0, cy + math.sin(a0) * r0, z + 0.006), (cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, z + 0.006),
                       (cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, z + 0.006), (cx + math.cos(a1) * r0, cy + math.sin(a1) * r0, z + 0.006), w)
        p = kit["plain"]
        for gx, d in ((fx0, 1), (fx1, -1)):
            for gy in (cy - 3.6, cy + 3.6):
                p.cylinder(gx, gy, CURB, 0.07, 2.44, w, segs=6)
                self.world.add(gx - 0.08, gy - 0.08, gx + 0.08, gy + 0.08, CURB + 2.44, tag="goal")
            p.cylinder(gx, cy - 3.6, CURB + 2.44, 0.07, 7.2, w, segs=6, axis="y")
            for gy in (cy - 3.6, cy + 3.6):
                p.box(gx - d * 1.6 - 0.03, gy - 0.03, CURB, gx - d * 1.6 + 0.03, gy + 0.03, CURB + 1.6, (0.8, 0.8, 0.8))
        # stands
        for k in range(4):
            p.box(x0 + 8, y1 - WALK - 4.5 + k * 1.0, CURB, x1 - 8, y1 - WALK, CURB + 0.5 + k * 0.5, (0.65, 0.65, 0.66))
            self.world.add(x0 + 8, y1 - WALK - 4.5 + k * 1.0, x1 - 8, y1 - WALK, CURB + 0.5 + k * 0.5, tag="stand")
        for sx in (x0 + 4.5, x1 - 4.5):
            p.cylinder(sx, y1 - 5, CURB, 0.18, 16, (0.5, 0.5, 0.52), segs=8)
            p.box(sx - 1.2, y1 - 5.4, CURB + 16, sx + 1.2, y1 - 4.8, CURB + 17.2, (0.3, 0.3, 0.3))
            kit["lampglow"].box(sx - 1.1, y1 - 5.45, CURB + 16.1, sx + 1.1, y1 - 5.38, CURB + 17.1, (1, 1, 0.95))
            self.world.add(sx - 0.2, y1 - 5.2, sx + 0.2, y1 - 4.8, CURB + 17, tag="pole")
        # boundary fence (low)
        for r in ((x0 + WALK, y0 + WALK, x1 - WALK, y0 + WALK + 0.1),):
            for s in range(int(r[0]), int(r[2]), 3):
                if abs(s - (x0 + x1) / 2) > 4:
                    p.box(s, r[1], CURB, s + 0.08, r[3], CURB + 1.2, (0.2, 0.45, 0.25))
            p.box(r[0], r[1], CURB + 1.1, (x0 + x1) / 2 - 4, r[3], CURB + 1.18, (0.2, 0.45, 0.25))
            p.box((x0 + x1) / 2 + 4, r[1], CURB + 1.1, r[2], r[3], CURB + 1.18, (0.2, 0.45, 0.25))
        kit.signs.append(("KALAI FOOTBALL GROUND", ((x0 + x1) / 2, y0 + WALK - 0.05, CURB + 2.3), 0, (1, 1, 1, 1), 0.5))
        p.box((x0 + x1) / 2 - 4, y0 + WALK, CURB, (x0 + x1) / 2 - 3.8, y0 + WALK + 0.2, CURB + 2.9, (0.2, 0.45, 0.25))
        p.box((x0 + x1) / 2 + 3.8, y0 + WALK, CURB, (x0 + x1) / 2 + 4, y0 + WALK + 0.2, CURB + 2.9, (0.2, 0.45, 0.25))
        p.box((x0 + x1) / 2 - 4, y0 + WALK, CURB + 2.0, (x0 + x1) / 2 + 4, y0 + WALK + 0.2, CURB + 2.7, (0.1, 0.35, 0.6))
        self.spots["ball"] = (cx + 2, cy, CURB)
        self.spots["ground_center"] = (cx, cy, CURB)
        self.spawns["vijay"] = (cx - 6, cy - 4, 90.0)
        self.spots["goal_a"] = (fx0, cy)
        self.spots["goal_b"] = (fx1, cy)

    def _blk_temple(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        p = kit["plain"]
        z0 = CURB
        red, white = (0.75, 0.2, 0.15), (0.97, 0.95, 0.9)
        wx0, wy0, wx1, wy1 = x0 + WALK, y0 + WALK, x1 - WALK, y1 - WALK
        gx0, gx1 = cx - 8, cx + 8
        # striped compound wall (red & white vertical bands)
        def stripes(a, b, fixed, horiz):
            s = a
            k = 0
            while s < b - 0.01:
                e = min(s + 1.2, b)
                col = red if k % 2 == 0 else white
                if horiz:
                    p.box(s, fixed, z0, e, fixed + 0.6, z0 + 3.2, col)
                else:
                    p.box(fixed, s, z0, fixed + 0.6, e, z0 + 3.2, col)
                s = e
                k += 1
        stripes(wx0, gx0, wy0, True)
        stripes(gx1, wx1, wy0, True)
        stripes(wx0, cx - 3, wy1 - 0.6, True)
        stripes(cx + 3, wx1, wy1 - 0.6, True)
        stripes(wy0, wy1, wx0, False)
        stripes(wy0, wy1, wx1 - 0.6, False)
        for b in ((wx0, wy0, gx0, wy0 + 0.6), (gx1, wy0, wx1, wy0 + 0.6), (wx0, wy1 - 0.6, cx - 3, wy1), (cx + 3, wy1 - 0.6, wx1, wy1),
                  (wx0, wy0, wx0 + 0.6, wy1), (wx1 - 0.6, wy0, wx1, wy1)):
            self.world.add(*b, z0 + 3.2, z0=-0.5, tag="wall")
        # --- Rajagopuram (gateway tower) --------------------------------
        by0, by1 = wy0 - 0.5, wy0 + 9.5
        base_col = (0.85, 0.8, 0.7)
        p.box(gx0, by0, z0, cx - 2.2, by1, z0 + 7, base_col)
        p.box(cx + 2.2, by0, z0, gx1, by1, z0 + 7, base_col)
        p.box(cx - 2.2, by0, z0 + 5.0, cx + 2.2, by1, z0 + 7, base_col)
        for b in ((gx0, by0, cx - 2.2, by1), (cx + 2.2, by0, gx1, by1)):
            self.world.add(*b, z0 + 34, z0=-0.5, tag="gopuram")
        self.world.add(cx - 2.2, by0, cx + 2.2, by1, z0 + 34, z0=z0 + 5.0, tag="gopuram")
        # door frame
        p.box(cx - 2.3, by0 - 0.05, z0, cx - 2.1, by0 + 0.1, z0 + 5.0, (0.6, 0.45, 0.2))
        p.box(cx + 2.1, by0 - 0.05, z0, cx + 2.3, by0 + 0.1, z0 + 5.0, (0.6, 0.45, 0.2))
        tier_cols = [(0.95, 0.72, 0.3), (0.85, 0.35, 0.3), (0.35, 0.62, 0.78), (0.45, 0.72, 0.42), (0.96, 0.9, 0.8),
                     (0.92, 0.55, 0.65), (0.98, 0.82, 0.3)]
        rnd = self.rnd
        z = z0 + 7
        w, d = 16.0, 10.0
        for t in range(7):
            col = tier_cols[t % len(tier_cols)]
            th = 2.7
            ax0, ax1 = cx - w / 2, cx + w / 2
            ay0, ay1 = by0 + (10 - d) / 2, by1 - (10 - d) / 2
            p.box(ax0, ay0, z, ax1, ay1, z + th, col)
            p.box(ax0 - 0.35, ay0 - 0.35, z + th - 0.3, ax1 + 0.35, ay1 + 0.35, z + th, shade(col, 0.8))
            # sculpted figures (niches) on both faces
            n = max(2, int(w / 1.5))
            for k in range(n):
                fx = ax0 + 0.6 + k * (w - 1.2) / max(1, n - 1)
                fc = rnd.choice(tier_cols)
                for fy, s in ((ay0, -1), (ay1, 1)):
                    p.box(fx - 0.28, fy + s * 0.25 - 0.2, z + 0.4, fx + 0.28, fy + s * 0.25 + 0.2, z + 1.9, fc)
                    p.sphere(fx, fy + s * 0.3, z + 2.1, 0.22, fc, segs=6, rings=4)
            z += th
            w -= 1.6
            d -= 0.9
        # barrel-vault crown + kalasams
        ax0, ax1 = cx - w / 2 - 0.4, cx + w / 2 + 0.4
        vy = (by0 + by1) / 2
        p.cylinder(ax0, vy, z + 0.3, 1.7, ax1 - ax0, (0.95, 0.65, 0.25), segs=14, axis="x")
        for k in range(5):
            kx = ax0 + 0.6 + k * (ax1 - ax0 - 1.2) / 4
            kit["metal"].cone(kx, vy, z + 1.9, 0.32, 1.2, (0.95, 0.75, 0.2))
            kit["metal"].sphere(kx, vy, z + 1.95, 0.3, (0.95, 0.75, 0.2), segs=8, rings=5)
        self.spots["gopuram_top"] = (cx, vy, z + 3)
        # --- inner shrine (vimanam) ----------------------------------------
        sx, sy = cx, wy1 - 9
        p.box(sx - 4.5, sy - 4.5, z0, sx + 4.5, sy + 4.5, z0 + 4.5, (0.9, 0.85, 0.75))
        p.box(sx - 1, sy - 4.55, z0, sx + 1, sy - 4.45, z0 + 2.6, (0.15, 0.1, 0.05))
        zz = z0 + 4.5
        for t, s in enumerate((8.0, 6.4, 4.8)):
            p.box(sx - s / 2, sy - s / 2, zz, sx + s / 2, sy + s / 2, zz + 1.6, tier_cols[(t + 2) % 7])
            zz += 1.6
        kit["metal"].sphere(sx, sy, zz, 1.8, (0.95, 0.75, 0.2), hemi=True, segs=12, rings=8)
        kit["metal"].cone(sx, sy, zz + 1.7, 0.3, 1.2, (0.95, 0.75, 0.2))
        self.world.add(sx - 4.5, sy - 4.5, sx + 4.5, sy + 4.5, zz + 3, z0=-0.5, tag="shrine")
        # --- pillared mandapam ---------------------------------------------
        mx0, mx1, my0, my1 = cx - 8, cx + 8, cy - 3, cy + 5
        for px in (mx0, mx0 + 4, mx0 + 8, mx0 + 12, mx1):
            for py in (my0, my1):
                p.box(px - 0.35, py - 0.35, z0, px + 0.35, py + 0.35, z0 + 0.5, (0.8, 0.75, 0.65))
                p.box(px - 0.25, py - 0.25, z0 + 0.5, px + 0.25, py + 0.25, z0 + 4.2, (0.88, 0.83, 0.72))
                p.box(px - 0.4, py - 0.4, z0 + 4.2, px + 0.4, py + 0.4, z0 + 4.5, (0.8, 0.75, 0.65))
                self.world.add(px - 0.35, py - 0.35, px + 0.35, py + 0.35, z0 + 4.5, tag="pillar")
        p.box(mx0 - 0.8, my0 - 0.8, z0 + 4.5, mx1 + 0.8, my1 + 0.8, z0 + 5.0, (0.85, 0.8, 0.7))
        p.box(mx0 - 0.5, my0 - 0.5, z0 + 5.0, mx1 + 0.5, my1 + 0.5, z0 + 5.6, (0.75, 0.25, 0.2))
        self.world.add(mx0 - 0.8, my0 - 0.8, mx1 + 0.8, my1 + 0.8, z0 + 5.6, z0=z0 + 4.5, tag="roof")
        # bell + flag mast
        kit["metal"].cylinder(cx, cy + 1, z0 + 3.2, 0.35, 0.8, (0.85, 0.65, 0.25), segs=10, radius_top=0.15)
        p.box(cx - 0.02, cy + 0.98, z0 + 4.0, cx + 0.02, cy + 1.02, z0 + 4.5, (0.3, 0.3, 0.3))
        self.spots["bell"] = (cx, cy + 1, z0)
        fmx, fmy = cx, wy0 + 13
        p.box(fmx - 0.9, fmy - 0.9, z0, fmx + 0.9, fmy + 0.9, z0 + 0.8, (0.85, 0.8, 0.7))
        kit["metal"].cylinder(fmx, fmy, z0 + 0.8, 0.22, 11, (0.95, 0.75, 0.2), segs=10, radius_top=0.12)
        self.world.add(fmx - 0.9, fmy - 0.9, fmx + 0.9, fmy + 0.9, z0 + 0.8, tag="plinth")
        # banana trees at the gate, oil lamps
        for bx in (gx0 - 1.0, gx1 + 1.0):
            M.neem_tree(kit["trees"], bx, wy0 - 1.6, rnd, scale=0.6)
        self.spots["temple_center"] = (cx, cy - 6, z0)
        self.spots["temple_gate"] = (cx, wy0 - 2.0, z0)
        self.spawns["temple"] = (cx, cy - 10, 0.0)

    def _blk_tank(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        st = kit["stone"]
        col = (0.95, 0.92, 0.86)
        rings = [(0.0, 6.0, CURB), (6.0, 8.5, -0.25), (8.5, 11.0, -0.65), (11.0, 13.5, -1.05)]
        for a, b, top in rings:
            for r in ((x0 + a, y0 + a, x1 - a, y0 + b), (x0 + a, y1 - b, x1 - a, y1 - a),
                      (x0 + a, y0 + b, x0 + b, y1 - b), (x1 - b, y0 + b, x1 - a, y1 - b)):
                st.box(r[0], r[1], -3.0, r[2], r[3], top, col, tile=(3, 3), skip=("bottom",))
                self.world.add(r[0], r[1], r[2], r[3], top, z0=-3.0, tag="ground")
        f = 13.5
        st.box(x0 + f, y0 + f, -3.0, x1 - f, y1 - f, -1.4, (0.55, 0.6, 0.5), tile=(3, 3), skip=("bottom",))
        self.world.add(x0 + f, y0 + f, x1 - f, y1 - f, -1.4, z0=-3.0, tag="ground")
        # island pavilion
        for s, top in ((5.0, -1.05), (4.0, -0.65), (3.0, -0.25)):
            st.box(cx - s, cy - s, -3.0, cx + s, cy + s, top, col, tile=(3, 3), skip=("bottom",))
            self.world.add(cx - s, cy - s, cx + s, cy + s, top, z0=-3.0, tag="ground")
        p = kit["plain"]
        for px in (cx - 2.4, cx + 2.4):
            for py in (cy - 2.4, cy + 2.4):
                p.box(px - 0.22, py - 0.22, -0.25, px + 0.22, py + 0.22, 3.4, (0.9, 0.85, 0.75))
                self.world.add(px - 0.22, py - 0.22, px + 0.22, py + 0.22, 3.4, z0=-1, tag="pillar")
        p.box(cx - 3.0, cy - 3.0, 3.4, cx + 3.0, cy + 3.0, 3.8, (0.85, 0.8, 0.7))
        p.box(cx - 2.0, cy - 2.0, 3.8, cx + 2.0, cy + 2.0, 4.8, (0.75, 0.25, 0.2))
        kit["metal"].sphere(cx, cy, 4.8, 1.2, (0.95, 0.75, 0.2), hemi=True, segs=10, rings=6)
        self.world.add(cx - 3.0, cy - 3.0, cx + 3.0, cy + 3.0, 4.8, z0=3.4, tag="roof")
        # water surface (gets a planar reflection on medium/high)
        wr = (x0 + 8.5, y0 + 8.5, x1 - 8.5, y1 - 8.5)
        wmb = MeshBuilder("water")
        z = self.water_z
        wmb.quad((wr[0], wr[1], z), (wr[2], wr[1], z), (wr[2], wr[3], z), (wr[0], wr[3], z), (1, 1, 1, 1),
                 uvs=((0, 0), (5, 0), (5, 5), (0, 5)))
        self.water_np = self.root.attachNewNode(wmb.build())
        self.water_np.hide(SHADOW_MASK)
        self.water_rect = wr
        # railing posts on the rim
        for k in range(int((x1 - x0) / 3)):
            for yy in (y0 + 5.7, y1 - 5.7):
                p.box(x0 + 1 + k * 3, yy - 0.06, CURB, x0 + 1.12 + k * 3, yy + 0.06, CURB + 0.9, (0.85, 0.8, 0.7))
        self.spots["tank"] = (cx, cy, CURB)
        self.spots["tank_edge"] = (cx, y0 + 3.0, CURB)

    def _blk_depot(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        p = kit["plain"]
        z0 = CURB
        rnd = self.rnd
        # office
        ox0, oy0, ox1, oy1 = x0 + 6, y1 - 14, x0 + 26, y1 - WALK - 1
        self._building(kit, (ox0, oy0, ox1, oy1), "S", 2, (0.95, 0.9, 0.7), shop=False)
        kit.signs.append(("VEL NAGAR TRANSPORT DEPOT", ((ox0 + ox1) / 2, oy0 - 0.08, z0 + 3.3), 0, (1, 1, 1, 1), 0.42))
        p.box(ox0 + 0.5, oy0 - 0.08, z0 + 2.9, ox1 - 0.5, oy0, z0 + 3.9, (0.7, 0.15, 0.1))
        # bus shelter
        sx0, sx1, sy0, sy1 = x0 + 10, x1 - 6, y0 + 22, y0 + 30
        for px in range(int(sx0), int(sx1) + 1, 7):
            for py in (sy0, sy1):
                p.box(px - 0.18, py - 0.18, z0, px + 0.18, py + 0.18, z0 + 5, (0.6, 0.6, 0.62))
                self.world.add(px - 0.18, py - 0.18, px + 0.18, py + 0.18, z0 + 5, tag="pillar")
        p.box(sx0 - 1, sy0 - 1, z0 + 5, sx1 + 1, sy1 + 1, z0 + 5.3, (0.75, 0.25, 0.15))
        self.world.add(sx0 - 1, sy0 - 1, sx1 + 1, sy1 + 1, z0 + 5.3, z0=z0 + 5.0, tag="roof")
        for k in range(4):
            kit["lampglow"].box(sx0 + 3 + k * 9, sy0 + 3, z0 + 4.9, sx0 + 4.5 + k * 9, sy0 + 3.3, z0 + 4.98, (1, 1, 0.9))
        # parked buses
        liveries = [(0.75, 0.15, 0.1), (0.1, 0.35, 0.65), (0.15, 0.5, 0.3)]
        for k in range(3):
            bx, by = sx0 + 5 + k * 9.5, (sy0 + sy1) / 2
            node, (W, L) = M.build_bus(liveries[k])
            n = kit_np_hold(kit, node, bx, by, 0.0)
            self.world.add(bx - W / 2, by - L / 2, bx + W / 2, by + L / 2, 3.1, z0=-0.5, tag="bus")
        self.spots["depot_buses"] = (sx0 + 15, sy0 - 4, z0)
        # fuel pump island
        p.box(x1 - 14, y1 - 16, z0, x1 - 10, y1 - 13, z0 + 0.25, (0.6, 0.6, 0.6))
        p.box(x1 - 12.6, y1 - 15, z0 + 0.25, x1 - 11.4, y1 - 14, z0 + 2.0, (0.95, 0.9, 0.85))
        p.box(x1 - 12.6, y1 - 15.02, z0 + 1.3, x1 - 11.4, y1 - 14.98, z0 + 1.9, (0.1, 0.3, 0.7))
        self.world.add(x1 - 14, y1 - 16, x1 - 10, y1 - 13, z0 + 2.0, tag="pump")
        self.spots["depot_center"] = ((x0 + x1) / 2, (y0 + y1) / 2 - 4, z0)
        self.spots["depot_entry"] = ((x0 + x1) / 2, y0 + 5, z0)
        self.spots["depot_office"] = ((ox0 + ox1) / 2, oy0 - 1.5, z0)
        self.spawns["rajini"] = ((x0 + x1) / 2 + 8, y0 + 12, 0.0)

    def _blk_warehouse(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        p = kit["plain"]
        z0 = CURB
        wx0, wy0, wx1, wy1 = x0 + 9, y0 + 14, x1 - 9, y1 - 8
        H = 8.0
        t = 0.3
        wall = (0.62, 0.64, 0.66)
        gate_a, gate_b = (wx0 + wx1) / 2 - 3, (wx0 + wx1) / 2 + 3
        side_a, side_b = wy0 + 7, wy0 + 8.6
        # walls
        for a, b in ((wx0, gate_a), (gate_b, wx1)):
            p.box(a, wy0, z0, b, wy0 + t, z0 + H, wall)
            self.world.add(a, wy0, b, wy0 + t, z0 + H, z0=-0.5, tag="wall")
        p.box(gate_a, wy0, z0 + 5.0, gate_b, wy0 + t, z0 + H, wall)
        self.world.add(gate_a, wy0, gate_b, wy0 + t, z0 + H, z0=z0 + 5.0, tag="wall")
        p.box(wx0, wy1 - t, z0, wx1, wy1, z0 + H, wall)
        p.box(wx0, wy0, z0, wx0 + t, wy1, z0 + H, wall)
        for a, b in ((wy0, side_a), (side_b, wy1)):
            p.box(wx1 - t, a, z0, wx1, b, z0 + H, wall)
            self.world.add(wx1 - t, a, wx1, b, z0 + H, z0=-0.5, tag="wall")
        p.box(wx1 - t, side_a, z0 + 2.3, wx1, side_b, z0 + H, wall)
        self.world.add(wx1 - t, side_a, wx1, side_b, z0 + H, z0=z0 + 2.3, tag="wall")
        for b in ((wx0, wy1 - t, wx1, wy1), (wx0, wy0, wx0 + t, wy1)):
            self.world.add(*b, z0 + H, z0=-0.5, tag="wall")
        # corrugation ribs outside
        for xx in range(int(wx0), int(wx1), 1):
            p.box(xx, wy1, z0, xx + 0.08, wy1 + 0.06, z0 + H, shade(wall, 0.85))
        p.wedge_roof(wx0 - 0.5, wy0 - 0.5, wx1 + 0.5, wy1 + 0.5, z0 + H, 2.2, (0.45, 0.48, 0.5), along_x=True)
        p.box(wx0, wy0, z0 + H - 0.05, wx1, wy1, z0 + H, (0.4, 0.4, 0.42))
        self.world.add(wx0, wy0, wx1, wy1, z0 + H + 2.2, z0=z0 + H - 0.05, tag="roof")
        kit.signs.append(("WAREHOUSE 7", ((wx0 + wx1) / 2, wy0 - 0.06, z0 + 5.8), 0, (0.95, 0.9, 0.2, 1), 0.9))
        # interior racks with crates and the stolen blue water drums
        rnd = self.rnd
        rack = (0.25, 0.3, 0.45)
        for ry in (wy0 + 6.0, wy0 + 11.0):
            rx0, rx1 = wx0 + 3, wx1 - 9
            for px in (rx0, (rx0 + rx1) / 2, rx1):
                p.box(px - 0.06, ry - 0.6, z0, px + 0.06, ry + 0.6, z0 + 3.6, rack)
            for zz in (z0 + 0.15, z0 + 1.3, z0 + 2.45):
                p.box(rx0, ry - 0.6, zz, rx1, ry + 0.6, zz + 0.08, (0.6, 0.45, 0.2))
                x = rx0 + 0.4
                while x < rx1 - 0.8:
                    if rnd.random() < 0.8:
                        M.crate(p, x + 0.4, ry, zz + 0.08, 0.85, color=rnd.choice([(0.6, 0.45, 0.28), (0.55, 0.4, 0.25), (0.65, 0.5, 0.3)]))
                    x += 1.0
            self.world.add(rx0, ry - 0.6, rx1, ry + 0.6, z0 + 3.6, tag="rack")
        for k in range(18):
            bx = wx0 + 2 + (k % 6) * 0.75
            by = wy1 - 2 - (k // 6) * 0.75
            M.barrel(p, bx, by, z0)
        self.world.add(wx0 + 1.6, wy1 - 4.0, wx0 + 6.4, wy1 - 1.6, z0 + 0.9, tag="drums")
        # office corner
        ox0, oy0 = wx1 - 7.5, wy1 - 6.5
        p.box(ox0, oy0, z0, ox0 + 0.12, wy1, z0 + 2.6, (0.85, 0.82, 0.75))
        p.box(ox0, oy0, z0, wx1 - 2.2, oy0 + 0.12, z0 + 2.6, (0.85, 0.82, 0.75))
        self.world.add(ox0, oy0, ox0 + 0.12, wy1, z0 + 2.6, tag="partition")
        self.world.add(ox0, oy0, wx1 - 2.2, oy0 + 0.12, z0 + 2.6, tag="partition")
        kit["wood"].box(wx1 - 4.5, wy1 - 2.4, z0, wx1 - 1.5, wy1 - 1.4, z0 + 0.8, (1, 1, 1))
        self.world.add(wx1 - 4.5, wy1 - 2.4, wx1 - 1.5, wy1 - 1.4, z0 + 0.8, tag="desk")
        p.box(wx1 - 3.6, wy1 - t - 0.04, z0 + 1.2, wx1 - 1.6, wy1 - t, z0 + 2.4, (0.65, 0.5, 0.3))  # pinboard
        # forklift
        fx, fy = (wx0 + wx1) / 2 + 2, wy0 + 3.2
        p.box(fx - 0.7, fy - 1.0, z0 + 0.2, fx + 0.7, fy + 1.0, z0 + 1.3, (0.95, 0.7, 0.1))
        p.box(fx - 0.6, fy - 0.6, z0 + 1.3, fx + 0.6, fy + 0.6, z0 + 2.3, (0.15, 0.15, 0.15))
        p.box(fx - 0.5, fy + 1.0, z0, fx + 0.5, fy + 1.1, z0 + 2.8, (0.3, 0.3, 0.3))
        self.world.add(fx - 0.7, fy - 1.0, fx + 0.7, fy + 1.1, z0 + 2.3, tag="forklift")
        for k in range(3):
            lx = wx0 + 6 + k * 9
            kit["lampglow"].box(lx - 0.5, (wy0 + wy1) / 2 - 0.15, z0 + H - 0.6, lx + 0.5, (wy0 + wy1) / 2 + 0.15, z0 + H - 0.5, (1, 0.95, 0.8))
        self.interiors.append(dict(name="Warehouse 7", rect=(wx0, wy0, wx1, wy1), light=((wx0 + wx1) / 2, (wy0 + wy1) / 2, z0 + H - 1.2),
                                   color=(0.75, 0.8, 0.9)))
        # yard wall with gates
        yw = (0.7, 0.68, 0.62)
        ya, yb = x0 + WALK, x1 - WALK
        ga, gb = (x0 + x1) / 2 - 4, (x0 + x1) / 2 + 4
        for a, b in ((ya, ga), (gb, yb)):
            p.box(a, y0 + WALK, z0, b, y0 + WALK + 0.3, z0 + 2.8, yw)
            self.world.add(a, y0 + WALK, b, y0 + WALK + 0.3, z0 + 2.8, z0=-0.5, tag="wall")
        ea, eb = wy0 + 5, wy0 + 7.5
        for a, b in ((y0 + WALK, ea), (eb, y1 - WALK)):
            p.box(x1 - WALK - 0.3, a, z0, x1 - WALK, b, z0 + 2.8, yw)
            self.world.add(x1 - WALK - 0.3, a, x1 - WALK, b, z0 + 2.8, z0=-0.5, tag="wall")
        # tanker trucks in the yard
        for k, (tx, ty, h) in enumerate(((x0 + 8, y0 + 9, 90), (x1 - 12, y0 + 9, 90))):
            node, (W, L) = M.build_tanker()
            kit_np_hold(kit, node, tx, ty, h)
            self.world.add(tx - L / 2, ty - W / 2, tx + L / 2, ty + W / 2, 3.0, z0=-0.5, tag="truck")
        self.spots["warehouse_gate"] = ((x0 + x1) / 2, y0 + 1.5, z0)
        self.spots["warehouse_side"] = (x1 - 1.5, (ea + eb) / 2, z0)
        self.spots["warehouse_side_door"] = (wx1 + 1.2, (side_a + side_b) / 2, z0)
        self.spots["warehouse_inside"] = ((wx0 + wx1) / 2, wy0 + 4.5, z0)
        self.spots["clue_ledger"] = (wx1 - 3.0, wy1 - 1.9, z0 + 0.8)
        self.spots["clue_key"] = (wx0 + 4.0, wy1 - 4.6, z0 + 0.0)
        self.spots["clue_photo"] = (wx1 - 2.6, wy1 - t - 0.3, z0 + 1.8)
        self.spots["warehouse_center"] = ((wx0 + wx1) / 2, (wy0 + wy1) / 2, z0)
        self.spots["warehouse_rect"] = (wx0, wy0, wx1, wy1)

    def _blk_containers(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        p = kit["plain"]
        rnd = self.rnd
        z0 = CURB
        cols = [(0.7, 0.2, 0.15), (0.15, 0.35, 0.6), (0.2, 0.5, 0.3), (0.85, 0.55, 0.1), (0.5, 0.5, 0.52), (0.55, 0.15, 0.4)]
        for row in range(4):
            for col in range(3):
                bx = x0 + 9 + col * 13
                by = y0 + 9 + row * 10
                stack = rnd.choice((1, 1, 2, 2, 3))
                for s in range(stack):
                    c = rnd.choice(cols)
                    zz = z0 + s * 2.6
                    p.box(bx - 3, by - 1.2, zz, bx + 3, by + 1.2, zz + 2.6, c)
                    for k in range(12):
                        xx = bx - 2.9 + k * 0.5
                        p.box(xx, by - 1.25, zz + 0.1, xx + 0.12, by + 1.25, zz + 2.5, shade(c, 0.8))
                self.world.add(bx - 3, by - 1.2, bx + 3, by + 1.2, z0 + stack * 2.6, tag="container")
        self.spots[f"yard_{i}_{j}"] = ((x0 + x1) / 2, (y0 + y1) / 2, z0)

    def _blk_pumphouse(self, kit, rect, i, j):
        x0, y0, x1, y1 = rect
        p = kit["plain"]
        z0 = CURB
        wx0, wy0, wx1, wy1 = x0 + WALK, y0 + WALK, x1 - WALK, y1 - WALK
        cy = (wy0 + wy1) / 2
        ga, gb = cy - 4, cy + 4
        wall = (0.78, 0.74, 0.66)
        H = 3.6
        bx0, bx1 = wx1 - 9.0, wx1 - 7.4  # storm-drain breach in the south wall
        for b in ((wx0, wy0, bx0, wy0 + 0.4), (bx1, wy0, wx1, wy0 + 0.4), (wx0, wy1 - 0.4, wx1, wy1), (wx1 - 0.4, wy0, wx1, wy1),
                  (wx0, wy0, wx0 + 0.4, ga), (wx0, gb, wx0 + 0.4, wy1)):
            p.box(b[0], b[1], z0, b[2], b[3], z0 + H, wall)
            p.box(b[0] - 0.05, b[1] - 0.05, z0 + H, b[2] + 0.05, b[3] + 0.05, z0 + H + 0.15, (0.6, 0.55, 0.5))
            self.world.add(*b, z0 + H, z0=-0.5, tag="wall")
        for gy in (ga - 0.6, gb):
            p.box(wx0 - 0.3, gy, z0, wx0 + 0.7, gy + 0.6, z0 + 4.4, (0.6, 0.55, 0.5))
        kit.signs.append(("VEL NAGAR RESERVOIR PUMP HOUSE - NO ENTRY", (wx0 - 0.06, cy, z0 + 4.8), -90, (1, 1, 1, 1), 0.36))
        p.box(wx0 - 0.06, ga - 0.4, z0 + 4.4, wx0, gb + 0.4, z0 + 5.4, (0.1, 0.25, 0.55))
        # tanks
        for ty in (wy0 + 10, wy1 - 10):
            tx = wx1 - 11
            p.cylinder(tx, ty, z0, 6.5, 9, (0.85, 0.85, 0.82), segs=24)
            p.cylinder(tx, ty, z0 + 9, 6.6, 0.4, (0.4, 0.55, 0.7), segs=24, radius_top=1.0)
            for k in range(4):
                p.cylinder(tx, ty, z0 + 1.5 + k * 2.0, 6.55, 0.12, (0.55, 0.55, 0.55), segs=24, caps=False)
            self.world.add(tx - 6.0, ty - 6.0, tx + 6.0, ty + 6.0, z0 + 9.4, tag="tank")
            p.cylinder(wx1 - 28, ty, z0 + 1.2, 0.45, 11, (0.35, 0.5, 0.6), segs=10, axis="x")
        # pump hall: roof on pillars with machinery
        hx0, hx1, hy0, hy1 = wx0 + 16, wx0 + 30, cy - 7, cy + 7
        for px in (hx0, (hx0 + hx1) / 2, hx1):
            for py in (hy0, hy1):
                p.box(px - 0.3, py - 0.3, z0, px + 0.3, py + 0.3, z0 + 6, (0.7, 0.7, 0.7))
                self.world.add(px - 0.3, py - 0.3, px + 0.3, py + 0.3, z0 + 6, tag="pillar")
        p.box(hx0 - 1, hy0 - 1, z0 + 6, hx1 + 1, hy1 + 1, z0 + 6.4, (0.5, 0.52, 0.55))
        self.world.add(hx0 - 1, hy0 - 1, hx1 + 1, hy1 + 1, z0 + 6.4, z0=z0 + 6, tag="roof")
        for k in range(3):
            my = hy0 + 3 + k * 4
            p.cylinder(hx0 + 4, my, z0 + 0.9, 0.9, 5.0, (0.15, 0.45, 0.35), segs=14, axis="x")
            p.box(hx0 + 3.5, my - 0.8, z0, hx0 + 9.5, my + 0.8, z0 + 0.4, (0.3, 0.3, 0.3))
            self.world.add(hx0 + 3.5, my - 1.0, hx0 + 9.5, my + 1.0, z0 + 1.8, tag="pump")
        kit["lampglow"].box(hx0 + 2, cy - 0.2, z0 + 5.8, hx1 - 2, cy + 0.2, z0 + 5.9, (0.9, 1, 1))
        # big valve wheel (finale)
        vx, vy = hx1 - 1.5, cy
        p.box(vx - 0.4, vy - 0.4, z0, vx + 0.4, vy + 0.4, z0 + 1.0, (0.3, 0.3, 0.32))
        kit["metal"].cylinder(vx - 0.05, vy, z0 + 1.6, 0.6, 0.1, (0.8, 0.15, 0.1), segs=14, axis="x")
        self.world.add(vx - 0.4, vy - 0.4, vx + 0.4, vy + 0.4, z0 + 1.0, tag="valve")
        # watchtower
        tx, ty = wx0 + 4, wy0 + 4
        for ox in (-1.2, 1.2):
            for oy in (-1.2, 1.2):
                p.box(tx + ox - 0.1, ty + oy - 0.1, z0, tx + ox + 0.1, ty + oy + 0.1, z0 + 5.5, (0.35, 0.3, 0.25))
        p.box(tx - 1.6, ty - 1.6, z0 + 5.5, tx + 1.6, ty + 1.6, z0 + 5.7, (0.45, 0.35, 0.25))
        p.box(tx - 1.7, ty - 1.7, z0 + 7.6, tx + 1.7, ty + 1.7, z0 + 7.8, (0.6, 0.2, 0.15))
        kit["lampglow"].box(tx + 1.5, ty - 0.3, z0 + 6.2, tx + 1.8, ty + 0.3, z0 + 6.6, (1, 1, 0.9))
        self.world.add(tx - 1.4, ty - 1.4, tx + 1.4, ty + 1.4, z0 + 5.7, tag="tower")
        # alarm panels
        self.spots["panel_1"] = ((hx0 + hx1) / 2, wy1 - 0.4 - 0.35, z0)
        p.box((hx0 + hx1) / 2 - 0.4, wy1 - 0.55, z0 + 1.0, (hx0 + hx1) / 2 + 0.4, wy1 - 0.4, z0 + 2.0, (0.25, 0.25, 0.28))
        self.spots["panel_2"] = (wx1 - 0.4 - 0.35, cy, z0)
        p.box(wx1 - 0.55, cy - 0.4, z0 + 1.0, wx1 - 0.4, cy + 0.4, z0 + 2.0, (0.25, 0.25, 0.28))
        p.box(bx0, wy0, z0 + 2.2, bx1, wy0 + 0.4, z0 + H, wall)
        self.world.add(bx0, wy0, bx1, wy0 + 0.4, z0 + H, z0=z0 + 2.2, tag="wall")
        for k in range(5):
            p.box(bx0 + 0.1 + k * 0.3, wy0 - 0.02, z0 + 2.0, bx0 + 0.16 + k * 0.3, wy0 + 0.42, z0 + 2.2, (0.3, 0.3, 0.32))
        self.spots["pump_breach"] = ((bx0 + bx1) / 2, wy0 - 2.5, z0)
        self.spots["pump_breach_in"] = ((bx0 + bx1) / 2, wy0 + 2.0, z0)
        self.spots["pump_gate"] = (wx0, cy, z0)
        self.spots["pump_gate_out"] = (wx0 - 4, cy, z0)
        self.spots["pump_yard"] = (wx0 + 9, cy, z0)
        self.spots["pump_hall"] = ((hx0 + hx1) / 2, cy, z0)
        self.spots["valve"] = (vx - 1.0, vy, z0)
        self.spots["pump_rect"] = (wx0, wy0, wx1, wy1)
        self.spots["gate_span"] = (wx0, ga, wx0 + 0.4, gb)

    # ------------------------------------------------------ street furniture
    def _street_furniture(self, kit, rect, kind):
        rnd = self.rnd
        x0, y0, x1, y1 = rect
        for side in ("S", "N", "W", "E"):
            if side in ("S", "N"):
                a, b = x0 + 6, x1 - 6
                fixed = y0 + 0.7 if side == "S" else y1 - 0.7
            else:
                a, b = y0 + 6, y1 - 6
                fixed = x0 + 0.7 if side == "W" else x1 - 0.7
            n = int((b - a) / 17) + 1
            for k in range(n):
                s = a + k * (b - a) / max(1, n - 1)
                nx, ny = SIDE_NORMAL[side]
                heading = math.degrees(math.atan2(ny, nx))
                if side in ("S", "N"):
                    x, y = s, fixed
                else:
                    x, y = fixed, s
                bulb = M.lamp_post(kit["plain"], kit["lampglow"], x, y, heading)
                self.lamps.append(bulb)
                self.world.add(x - 0.15, y - 0.15, x + 0.15, y + 0.15, 6.5, tag="lamp")
                if k < n - 1 and rnd.random() < 0.55 and kind not in ("depot", "containers"):
                    s2 = s + (b - a) / max(1, n - 1) / 2
                    tx, ty = (s2, fixed + (ny * -0.2)) if side in ("S", "N") else (fixed + nx * -0.2, s2)
                    if rnd.random() < 0.5:
                        M.neem_tree(kit["trees"], tx, ty, rnd, scale=0.9)
                    else:
                        M.coconut_palm(kit["trees"], tx, ty, rnd)
                    self.world.add(tx - 0.22, ty - 0.22, tx + 0.22, ty + 0.22, 3.5, tag="tree")

    # ---------------------------------------------------------------- traffic
    def _traffic_loops(self):
        defs = [(0, 0, 6, 6, 1), (0, 0, 6, 6, -1), (0, 0, 3, 3, 1), (3, 3, 6, 6, -1), (0, 3, 3, 6, -1),
                (3, 0, 6, 3, 1), (1, 1, 5, 5, -1), (2, 0, 4, 6, 1), (0, 2, 6, 4, -1), (1, 2, 4, 5, 1)]
        for i0, j0, i1, j1, d in defs:
            corners = [(road_c(i0), road_c(j0)), (road_c(i1), road_c(j0)), (road_c(i1), road_c(j1)), (road_c(i0), road_c(j1))]
            if d < 0:
                corners.reverse()
            pts = []
            n = len(corners)
            for k in range(n):
                p_prev, p, p_next = corners[k - 1], corners[k], corners[(k + 1) % n]
                d_in = _norm((p[0] - p_prev[0], p[1] - p_prev[1]))
                d_out = _norm((p_next[0] - p[0], p_next[1] - p[1]))
                l_in = (-d_in[1], d_in[0])
                l_out = (-d_out[1], d_out[0])
                pts.append((p[0] + (l_in[0] + l_out[0]) * LANE, p[1] + (l_in[1] + l_out[1]) * LANE))
            self.traffic_loops.append(pts)

    def district_at(self, x, y):
        b = block_of(x, y)
        if b is None:
            return STREET_NAMES[int(abs(x * 0.01) + abs(y * 0.013)) % len(STREET_NAMES)]
        kind = DISTRICT[b]
        if kind == "commercial":
            return STREET_NAMES[(b[0] * 3 + b[1]) % len(STREET_NAMES)]
        return DISTRICT_NAMES[kind]

    def interior_at(self, x, y):
        for it in self.interiors:
            x0, y0, x1, y1 = it["rect"]
            if x0 < x < x1 and y0 < y < y1:
                return it
        return None


def _norm(v):
    l = math.hypot(v[0], v[1]) or 1.0
    return (v[0] / l, v[1] / l)


def kit_np_hold(kit, geomnode, x, y, h):
    """Attach a pre-built model so it is flattened together with the block."""
    kit.held.append((geomnode, x, y, h))
