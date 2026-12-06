"""Procedural mesh construction.

Every 3D model in the game (buildings, vehicles, characters, props) is built
from these primitives at load time, so the project ships with no external
model files. Geometry is written straight into Panda3D vertex buffers.
"""
import math

from panda3d.core import (
    Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
    GeomVertexWriter, LMatrix4f, LPoint3f, LVector3f, GeomLines,
)

FORMAT = GeomVertexFormat.getV3n3c4t2()


def _v(p):
    return LPoint3f(p[0], p[1], p[2])


class MeshBuilder:
    """Accumulates triangles, then emits a single GeomNode (one draw call)."""

    def __init__(self, name="mesh"):
        self.name = name
        self.vdata = GeomVertexData(name, FORMAT, Geom.UHStatic)
        self.vw = GeomVertexWriter(self.vdata, "vertex")
        self.nw = GeomVertexWriter(self.vdata, "normal")
        self.cw = GeomVertexWriter(self.vdata, "color")
        self.tw = GeomVertexWriter(self.vdata, "texcoord")
        self.tris = GeomTriangles(Geom.UHStatic)
        self.count = 0
        self.xform = None  # optional LMatrix4f applied to everything

    # ------------------------------------------------------------ transforms
    def set_transform(self, pos=(0, 0, 0), h=0.0, p=0.0, r=0.0, scale=1.0):
        from panda3d.core import TransformState
        sc = scale if isinstance(scale, (tuple, list)) else (scale, scale, scale)
        ts = TransformState.makePosHprScale(LPoint3f(*pos), LVector3f(h, p, r), LVector3f(*sc))
        self.xform = LMatrix4f(ts.getMat())
        return self

    def clear_transform(self):
        self.xform = None
        return self

    def _xp(self, p):
        p = _v(p)
        if self.xform is not None:
            p = self.xform.xformPoint(p)
        return p

    def _xn(self, n):
        n = LVector3f(*n)
        if self.xform is not None:
            n = self.xform.xformVec(n)
        n.normalize()
        return n

    # ------------------------------------------------------------ primitives
    def _vert(self, p, n, c, uv):
        self.vw.addData3f(p)
        self.nw.addData3f(n)
        self.cw.addData4f(c[0], c[1], c[2], c[3] if len(c) > 3 else 1.0)
        self.tw.addData2f(uv[0], uv[1])
        self.count += 1

    def tri(self, p0, p1, p2, color, uvs=((0, 0), (1, 0), (0.5, 1))):
        a, b, c = self._xp(p0), self._xp(p1), self._xp(p2)
        n = (b - a).cross(c - a)
        if n.length() < 1e-9:
            return
        n.normalize()
        base = self.count
        for p, uv in zip((a, b, c), uvs):
            self._vert(p, n, color, uv)
        self.tris.addVertices(base, base + 1, base + 2)

    def quad(self, p0, p1, p2, p3, color, uvs=((0, 0), (1, 0), (1, 1), (0, 1)),
             colors=None):
        """Counter-clockwise quad (seen from the front)."""
        a, b, c, d = self._xp(p0), self._xp(p1), self._xp(p2), self._xp(p3)
        n = (b - a).cross(c - a)
        if n.length() < 1e-9:
            n = (c - a).cross(d - a)
            if n.length() < 1e-9:
                return
        n.normalize()
        base = self.count
        cols = colors or (color, color, color, color)
        for p, uv, col in zip((a, b, c, d), uvs, cols):
            self._vert(p, n, col, uv)
        self.tris.addVertices(base, base + 1, base + 2)
        self.tris.addVertices(base, base + 2, base + 3)

    def box(self, x0, y0, z0, x1, y1, z1, color, tile=None, top_color=None,
            skip=(), uv_offset=(0.0, 0.0)):
        """Axis-aligned box. tile=(u_size, v_size) makes UVs tile in world units."""
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        ou, ov = uv_offset

        def uv(w, h):
            if tile is None:
                return ((0, 0), (1, 0), (1, 1), (0, 1))
            tu, tv = tile
            return ((ou, ov), (ou + w / tu, ov), (ou + w / tu, ov + h / tv), (ou, ov + h / tv))

        tc = top_color or color
        if "top" not in skip:
            self.quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), tc, uv(dx, dy))
        if "bottom" not in skip:
            self.quad((x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0), color, uv(dx, dy))
        if "front" not in skip:  # -Y
            self.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), color, uv(dx, dz))
        if "back" not in skip:  # +Y
            self.quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), color, uv(dx, dz))
        if "right" not in skip:  # +X
            self.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), color, uv(dy, dz))
        if "left" not in skip:  # -X
            self.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), color, uv(dy, dz))

    def cbox(self, cx, cy, cz, sx, sy, sz, color, **kw):
        """Box from centre/size (cz is the bottom)."""
        self.box(cx - sx / 2, cy - sy / 2, cz, cx + sx / 2, cy + sy / 2, cz + sz, color, **kw)

    def cylinder(self, cx, cy, z0, radius, height, color, segs=12, radius_top=None,
                 caps=True, top_color=None, axis="z"):
        rt = radius if radius_top is None else radius_top
        ring = [(math.cos(2 * math.pi * i / segs), math.sin(2 * math.pi * i / segs))
                for i in range(segs + 1)]

        def P(x, y, z):
            if axis == "z":
                return (cx + x, cy + y, z0 + z)
            if axis == "x":  # cylinder along +X starting at cx
                return (cx + z, cy + x, z0 + y)
            return (cx + y, cy + z, z0 + x)  # along +Y (cyclic, keeps winding)

        slope = (radius - rt) / max(height, 1e-6)
        base = self.count
        for i in range(segs + 1):
            ca, sa = ring[i]
            for (r, z, v) in ((radius, 0.0, 0.0), (rt, height, 1.0)):
                p = self._xp(P(ca * r, sa * r, z))
                n = self._xn(self._axis_vec(axis, ca, sa, slope))
                self._vert(p, n, color, (i / segs, v))
        for i in range(segs):
            a = base + i * 2
            self.tris.addVertices(a, a + 2, a + 3)
            self.tris.addVertices(a, a + 3, a + 1)
        if caps:
            tc = top_color or color
            for (r, z, up, col) in ((rt, height, True, tc), (radius, 0.0, False, color)):
                if r <= 0:
                    continue
                center = P(0, 0, z)
                for i in range(segs):
                    a0, b0 = ring[i], ring[i + 1]
                    p1 = P(a0[0] * r, a0[1] * r, z)
                    p2 = P(b0[0] * r, b0[1] * r, z)
                    if axis == "z":
                        order = (center, p1, p2) if up else (center, p2, p1)
                    else:
                        order = (center, p1, p2) if up else (center, p2, p1)
                    self.tri(*order, col)

    @staticmethod
    def _axis_vec(axis, ca, sa, slope):
        if axis == "z":
            return (ca, sa, slope)
        if axis == "x":
            return (slope, ca, sa)
        return (sa, slope, ca)

    def sphere(self, cx, cy, cz, radius, color, segs=12, rings=8, scale=(1, 1, 1),
               hemi=False, color_fn=None):
        sx, sy, sz = scale
        base = self.count
        rings_used = rings // 2 if hemi else rings
        for j in range(rings_used + 1):
            v = j / rings
            phi = math.pi * (0.5 - v) if not hemi else math.pi * 0.5 * (1 - j / rings_used)
            cz_ = math.sin(phi)
            r_ = math.cos(phi)
            for i in range(segs + 1):
                th = 2 * math.pi * i / segs
                nx, ny, nz = math.cos(th) * r_, math.sin(th) * r_, cz_
                p = self._xp((cx + nx * radius * sx, cy + ny * radius * sy, cz + nz * radius * sz))
                n = self._xn((nx / sx, ny / sy, nz / sz))
                col = color_fn(nx, ny, nz) if color_fn else color
                self._vert(p, n, col, (i / segs, v))
        row = segs + 1
        for j in range(rings_used):
            for i in range(segs):
                a = base + j * row + i
                b = a + row
                self.tris.addVertices(a, b, b + 1)
                self.tris.addVertices(a, b + 1, a + 1)

    def cone(self, cx, cy, z0, radius, height, color, segs=10):
        self.cylinder(cx, cy, z0, radius, height, color, segs=segs, radius_top=0.0, caps=True)

    def wedge_roof(self, x0, y0, x1, y1, z0, h, color, along_x=True):
        """Gabled roof prism."""
        if along_x:
            ym = (y0 + y1) / 2
            self.quad((x0, y0, z0), (x1, y0, z0), (x1, ym, z0 + h), (x0, ym, z0 + h), color)
            self.quad((x1, y1, z0), (x0, y1, z0), (x0, ym, z0 + h), (x1, ym, z0 + h), color)
            self.tri((x0, y1, z0), (x0, y0, z0), (x0, ym, z0 + h), color)
            self.tri((x1, y0, z0), (x1, y1, z0), (x1, ym, z0 + h), color)
        else:
            xm = (x0 + x1) / 2
            self.quad((x1, y0, z0), (x1, y1, z0), (xm, y1, z0 + h), (xm, y0, z0 + h), color)
            self.quad((x0, y1, z0), (x0, y0, z0), (xm, y0, z0 + h), (xm, y1, z0 + h), color)
            self.tri((x0, y0, z0), (x1, y0, z0), (xm, y0, z0 + h), color)
            self.tri((x1, y1, z0), (x0, y1, z0), (xm, y1, z0 + h), color)

    def is_empty(self):
        return self.count == 0

    def build(self):
        geom = Geom(self.vdata)
        geom.addPrimitive(self.tris)
        node = GeomNode(self.name)
        node.addGeom(geom)
        return node


def build_lines(name, segments, color=(1, 1, 1, 1)):
    """segments: list of ((x,y,z),(x,y,z)) or ((p0,p1),(c0,c1))."""
    vdata = GeomVertexData(name, GeomVertexFormat.getV3c4(), Geom.UHStatic)
    vw = GeomVertexWriter(vdata, "vertex")
    cw = GeomVertexWriter(vdata, "color")
    lines = GeomLines(Geom.UHStatic)
    i = 0
    for seg in segments:
        if len(seg) == 2 and len(seg[0]) == 3:
            (a, b), cols = seg, (color, color)
        else:
            (a, b), cols = seg
        vw.addData3f(*a)
        cw.addData4f(*cols[0])
        vw.addData3f(*b)
        cw.addData4f(*cols[1])
        lines.addVertices(i, i + 1)
        i += 2
    geom = Geom(vdata)
    geom.addPrimitive(lines)
    node = GeomNode(name)
    node.addGeom(geom)
    return node


def shade(color, k):
    return (min(1, color[0] * k), min(1, color[1] * k), min(1, color[2] * k), color[3] if len(color) > 3 else 1)


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(min(len(a), len(b))))
