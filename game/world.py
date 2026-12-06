"""Lightweight collision world: axis-aligned boxes in a spatial hash.

Characters are vertical capsules approximated as circles in XY plus a height
range; this is fast enough in pure Python for dozens of agents.
"""
import math
from collections import defaultdict


class Box:
    __slots__ = ("x0", "y0", "x1", "y1", "z0", "z1", "tag", "active", "cells", "walkable")

    def __init__(self, x0, y0, x1, y1, z0, z1, tag=None, walkable=True):
        self.x0, self.x1 = min(x0, x1), max(x0, x1)
        self.y0, self.y1 = min(y0, y1), max(y0, y1)
        self.z0, self.z1 = z0, z1
        self.tag = tag
        self.active = True
        self.cells = ()
        self.walkable = walkable


class CollisionWorld:
    def __init__(self, cell=8.0):
        self.cell = cell
        self.grid = defaultdict(list)
        self.boxes = []
        self.bounds = (-1e9, -1e9, 1e9, 1e9)

    def _cells(self, x0, y0, x1, y1):
        c = self.cell
        for cx in range(int(math.floor(x0 / c)), int(math.floor(x1 / c)) + 1):
            for cy in range(int(math.floor(y0 / c)), int(math.floor(y1 / c)) + 1):
                yield (cx, cy)

    def add(self, x0, y0, x1, y1, z1, z0=0.0, tag=None, walkable=True):
        b = Box(x0, y0, x1, y1, z0, z1, tag, walkable)
        cells = list(self._cells(b.x0, b.y0, b.x1, b.y1))
        b.cells = cells
        for k in cells:
            self.grid[k].append(b)
        self.boxes.append(b)
        return b

    def remove(self, b):
        for k in b.cells:
            lst = self.grid.get(k)
            if lst and b in lst:
                lst.remove(b)
        if b in self.boxes:
            self.boxes.remove(b)

    def query(self, x0, y0, x1, y1):
        seen = set()
        out = []
        for k in self._cells(x0, y0, x1, y1):
            for b in self.grid.get(k, ()):
                if b.active and id(b) not in seen:
                    seen.add(id(b))
                    out.append(b)
        return out

    # ------------------------------------------------------------------ ground
    def ground_at(self, x, y, z, radius=0.25, step=0.5):
        """Highest walkable surface under (x,y) that is not above z+step."""
        best = None
        for b in self.query(x - radius, y - radius, x + radius, y + radius):
            if not b.walkable:
                continue
            if b.x0 - radius * 0.5 <= x <= b.x1 + radius * 0.5 and b.y0 - radius * 0.5 <= y <= b.y1 + radius * 0.5:
                if b.z1 <= z + step and (best is None or b.z1 > best):
                    best = b.z1
        return 0.0 if best is None else best

    # -------------------------------------------------------------- collision
    def resolve(self, x, y, z, radius, height=1.8, step=0.45):
        """Push a vertical capsule (circle) out of boxes. Returns (x, y, hit)."""
        hit = False
        for _ in range(2):
            moved = False
            for b in self.query(x - radius, y - radius, x + radius, y + radius):
                if b.z1 <= z + step or b.z0 >= z + height:
                    continue
                cx = min(max(x, b.x0), b.x1)
                cy = min(max(y, b.y0), b.y1)
                dx, dy = x - cx, y - cy
                d2 = dx * dx + dy * dy
                if d2 >= radius * radius:
                    continue
                hit = moved = True
                if d2 > 1e-10:
                    d = math.sqrt(d2)
                    push = radius - d
                    x += dx / d * push
                    y += dy / d * push
                else:  # centre inside: exit through nearest face
                    opts = ((x - b.x0, -1, 0), (b.x1 - x, 1, 0), (y - b.y0, 0, -1), (b.y1 - y, 0, 1))
                    dist, sx, sy = min(opts)
                    x += sx * (dist + radius)
                    y += sy * (dist + radius)
            if not moved:
                break
        bx0, by0, bx1, by1 = self.bounds
        nx, ny = min(max(x, bx0), bx1), min(max(y, by0), by1)
        if nx != x or ny != y:
            hit = True
        return nx, ny, hit

    # --------------------------------------------------------------- raycast
    def raycast(self, p0, p1, ignore_tag=None):
        """First hit fraction in [0,1] along segment p0->p1 (1.0 = clear)."""
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        best = 1.0
        for b in self.query(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)):
            if ignore_tag is not None and b.tag == ignore_tag:
                continue
            tmin, tmax = 0.0, best
            ok = True
            for o, d, lo, hi in ((x0, dx, b.x0, b.x1), (y0, dy, b.y0, b.y1), (z0, dz, b.z0, b.z1)):
                if abs(d) < 1e-9:
                    if o < lo or o > hi:
                        ok = False
                        break
                else:
                    t1, t2 = (lo - o) / d, (hi - o) / d
                    if t1 > t2:
                        t1, t2 = t2, t1
                    tmin = max(tmin, t1)
                    tmax = min(tmax, t2)
                    if tmin > tmax:
                        ok = False
                        break
            if ok and tmin < best:
                best = tmin
        return best

    def line_of_sight(self, p0, p1):
        return self.raycast(p0, p1) >= 0.999

    def point_inside(self, x, y, z, tag=None):
        for b in self.query(x, y, x, y):
            if (tag is None or b.tag == tag) and b.x0 <= x <= b.x1 and b.y0 <= y <= b.y1 and b.z0 <= z <= b.z1:
                return b
        return None
