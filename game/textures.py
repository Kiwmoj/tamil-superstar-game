"""Procedurally painted textures (no image files needed)."""
import math
import random

from panda3d.core import (
    LColorf, PNMBrush, PNMImage, PNMPainter, SamplerState, Texture,
)

_cache = {}


def _finish(img, name, mip=True, clamp=False):
    tex = Texture(name)
    tex.load(img)
    if mip:
        tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
        tex.setAnisotropicDegree(4)
    else:
        tex.setMinfilter(SamplerState.FT_linear)
    tex.setMagfilter(SamplerState.FT_linear)
    if clamp:
        tex.setWrapU(SamplerState.WM_clamp)
        tex.setWrapV(SamplerState.WM_clamp)
    return tex


class Painter:
    def __init__(self, img):
        self.img = img
        self.p = PNMPainter(img)
        self.p.setPen(PNMBrush.makeTransparent())

    def rect(self, x0, y0, x1, y1, color):
        self.p.setFill(PNMBrush.makePixel(LColorf(color[0], color[1], color[2], color[3] if len(color) > 3 else 1)))
        self.p.drawRectangle(int(x0), int(y0), int(x1), int(y1))


def _noise(img, amount, seed, scale=1.0):
    rnd = random.Random(seed)
    w, h = img.getXSize(), img.getYSize()
    for y in range(h):
        for x in range(w):
            n = (rnd.random() - 0.5) * amount
            r, g, b = img.getXel(x, y)
            img.setXel(x, y, max(0, min(1, r + n)), max(0, min(1, g + n)), max(0, min(1, b + n)))


def asphalt():
    if "asphalt" in _cache:
        return _cache["asphalt"]
    img = PNMImage(256, 256, 3)
    img.fill(0.23, 0.23, 0.24)
    _noise(img, 0.10, 1)
    rnd = random.Random(7)
    pt = Painter(img)
    for _ in range(18):  # patches
        x, y = rnd.randrange(256), rnd.randrange(256)
        w, h = rnd.randrange(8, 40), rnd.randrange(6, 30)
        k = rnd.choice([0.19, 0.27, 0.21])
        pt.rect(x, y, min(255, x + w), min(255, y + h), (k, k, k + 0.005))
    _noise(img, 0.05, 3)
    for _ in range(6):  # cracks
        x, y = rnd.randrange(256), rnd.randrange(256)
        for _i in range(rnd.randrange(20, 60)):
            x = (x + rnd.choice((-1, 0, 1))) % 256
            y = (y + 1) % 256
            img.setXel(x, y, 0.12, 0.12, 0.12)
    _cache["asphalt"] = t = _finish(img, "asphalt")
    return t


def paving():
    if "paving" in _cache:
        return _cache["paving"]
    img = PNMImage(128, 128, 3)
    img.fill(0.62, 0.6, 0.56)
    pt = Painter(img)
    rnd = random.Random(2)
    for ty in range(4):
        for tx in range(4):
            k = 0.55 + rnd.random() * 0.12
            pt.rect(tx * 32 + 1, ty * 32 + 1, tx * 32 + 30, ty * 32 + 30, (k, k * 0.97, k * 0.92))
    _noise(img, 0.07, 4)
    _cache["paving"] = t = _finish(img, "paving")
    return t


def stone():
    if "stone" in _cache:
        return _cache["stone"]
    img = PNMImage(128, 128, 3)
    img.fill(0.5, 0.47, 0.42)
    pt = Painter(img)
    rnd = random.Random(9)
    for row in range(4):
        off = 16 if row % 2 else 0
        for col in range(-1, 3):
            k = 0.6 + rnd.random() * 0.15
            x0 = col * 64 + off
            pt.rect(max(0, x0 + 1), row * 32 + 1, min(127, x0 + 62), row * 32 + 30, (k, k * 0.95, k * 0.88))
    _noise(img, 0.09, 5)
    _cache["stone"] = t = _finish(img, "stone")
    return t


def facade():
    """One window bay: 3 m wide x 3.2 m high. Grey-scale so vertex colour tints it."""
    if "facade" in _cache:
        return _cache["facade"]
    img = PNMImage(128, 128, 3)
    img.fill(0.92, 0.92, 0.9)
    _noise(img, 0.05, 11)
    pt = Painter(img)
    # floor band (bottom of the bay)
    pt.rect(0, 118, 127, 127, (0.75, 0.75, 0.73))
    # window frame + glass
    pt.rect(30, 30, 98, 96, (0.55, 0.55, 0.55))
    pt.rect(34, 34, 94, 92, (0.18, 0.22, 0.27))
    pt.rect(63, 34, 65, 92, (0.5, 0.5, 0.5))      # mullion
    pt.rect(34, 60, 94, 62, (0.5, 0.5, 0.5))      # transom
    pt.rect(26, 96, 102, 101, (0.7, 0.7, 0.68))   # sill
    # sunshade (chajja) above window
    pt.rect(22, 22, 106, 28, (0.62, 0.62, 0.6))
    # grille bars
    for x in range(40, 92, 8):
        pt.rect(x, 64, x + 1, 92, (0.35, 0.35, 0.35))
    # stain streaks
    rnd = random.Random(12)
    for _ in range(5):
        x = rnd.randrange(128)
        for y in range(101, 118):
            r, g, b = img.getXel(x, y)
            img.setXel(x, y, r * 0.85, g * 0.85, b * 0.85)
    img.flip(False, True, False)
    _cache["facade"] = t = _finish(img, "facade")
    return t


def facade_lit():
    """Night overlay: 4x4 bays, some windows lit (additive)."""
    if "facade_lit" in _cache:
        return _cache["facade_lit"]
    img = PNMImage(128, 128, 3)
    img.fill(0, 0, 0)
    pt = Painter(img)
    rnd = random.Random(21)
    for by in range(4):
        for bx in range(4):
            if rnd.random() < 0.42:
                warm = rnd.random() < 0.75
                col = (1.0, 0.78, 0.45) if warm else (0.75, 0.9, 1.0)
                k = 0.55 + rnd.random() * 0.45
                x0, y0 = bx * 32, by * 32
                pt.rect(x0 + 9, y0 + 9, x0 + 23, y0 + 22, (col[0] * k, col[1] * k, col[2] * k))
    img.flip(False, True, False)
    _cache["facade_lit"] = t = _finish(img, "facade_lit")
    return t


def shopfront():
    """Ground-floor shop bay: shutter on top, lit stock shelves below."""
    if "shopfront" in _cache:
        return _cache["shopfront"]
    img = PNMImage(128, 128, 3)
    img.fill(0.85, 0.85, 0.83)
    pt = Painter(img)
    pt.rect(8, 8, 120, 127, (0.25, 0.22, 0.2))
    for y in range(8, 40, 4):  # rolled shutter
        pt.rect(8, y, 120, y + 2, (0.55, 0.55, 0.57))
        pt.rect(8, y + 2, 120, y + 3, (0.4, 0.4, 0.42))
    rnd = random.Random(31)
    for shelf_y in (52, 76, 100):
        pt.rect(12, shelf_y, 116, shelf_y + 3, (0.45, 0.35, 0.25))
        x = 14
        while x < 112:
            w = rnd.randrange(4, 10)
            h = rnd.randrange(8, 18)
            c = rnd.choice([(0.9, 0.3, 0.2), (0.95, 0.8, 0.2), (0.2, 0.6, 0.9), (0.3, 0.8, 0.4), (0.9, 0.9, 0.9), (0.8, 0.4, 0.7)])
            pt.rect(x, shelf_y - h, x + w, shelf_y - 1, c)
            x += w + rnd.randrange(1, 4)
    img.flip(False, True, False)
    _cache["shopfront"] = t = _finish(img, "shopfront")
    return t


def grass():
    if "grass" in _cache:
        return _cache["grass"]
    img = PNMImage(128, 128, 3)
    img.fill(0.28, 0.45, 0.18)
    rnd = random.Random(41)
    for y in range(128):
        for x in range(128):
            k = rnd.random()
            r, g, b = 0.24 + k * 0.1, 0.4 + k * 0.16, 0.14 + k * 0.06
            img.setXel(x, y, r, g, b)
    _cache["grass"] = t = _finish(img, "grass")
    return t


def dirt():
    if "dirt" in _cache:
        return _cache["dirt"]
    img = PNMImage(128, 128, 3)
    img.fill(0.55, 0.42, 0.3)
    _noise(img, 0.12, 51)
    _cache["dirt"] = t = _finish(img, "dirt")
    return t


def floor_tiles():
    if "tiles" in _cache:
        return _cache["tiles"]
    img = PNMImage(64, 64, 3)
    pt = Painter(img)
    for ty in range(2):
        for tx in range(2):
            c = (0.75, 0.3, 0.22) if (tx + ty) % 2 == 0 else (0.88, 0.84, 0.74)
            pt.rect(tx * 32, ty * 32, tx * 32 + 31, ty * 32 + 31, c)
    _noise(img, 0.05, 61)
    _cache["tiles"] = t = _finish(img, "tiles")
    return t


def wood():
    if "wood" in _cache:
        return _cache["wood"]
    img = PNMImage(64, 128, 3)
    rnd = random.Random(71)
    for x in range(64):
        base = 0.42 + 0.08 * math.sin(x * 0.7) + rnd.random() * 0.04
        for y in range(128):
            k = base + 0.03 * math.sin(y * 0.15 + x)
            img.setXel(x, y, k, k * 0.7, k * 0.45)
    _cache["wood"] = t = _finish(img, "wood")
    return t


def glow():
    """Soft radial sprite with alpha (particles, halos, sun)."""
    if "glow" in _cache:
        return _cache["glow"]
    img = PNMImage(64, 64, 4)
    for y in range(64):
        for x in range(64):
            d = math.hypot(x - 31.5, y - 31.5) / 32.0
            a = max(0.0, 1.0 - d) ** 2
            img.setXelA(x, y, 1, 1, 1, a)
    _cache["glow"] = t = _finish(img, "glow", clamp=True)
    return t


def ring():
    if "ring" in _cache:
        return _cache["ring"]
    img = PNMImage(64, 64, 4)
    for y in range(64):
        for x in range(64):
            d = math.hypot(x - 31.5, y - 31.5) / 32.0
            a = max(0.0, 1.0 - abs(d - 0.8) * 6.0)
            img.setXelA(x, y, 1, 1, 1, a)
    _cache["ring"] = t = _finish(img, "ring", clamp=True)
    return t


def clouds():
    if "clouds" in _cache:
        return _cache["clouds"]
    img = PNMImage(256, 256, 4)
    img.perlinNoiseFill(4.0, 4.0, 256, 5)
    detail = PNMImage(256, 256, 1)
    detail.perlinNoiseFill(16.0, 16.0, 256, 9)
    for y in range(256):
        for x in range(256):
            n = img.getGray(x, y) * 0.75 + detail.getGray(x, y) * 0.25
            a = max(0.0, min(1.0, (n - 0.48) * 3.2))
            img.setXelA(x, y, 1, 1, 1, a)
    _cache["clouds"] = t = _finish(img, "clouds")
    return t


def water():
    if "water" in _cache:
        return _cache["water"]
    img = PNMImage(128, 128, 3)
    for y in range(128):
        for x in range(128):
            k = 0.5 + 0.25 * math.sin(x * 0.2 + math.sin(y * 0.15) * 2) * math.cos(y * 0.18)
            img.setXel(x, y, 0.15 + k * 0.1, 0.35 + k * 0.12, 0.38 + k * 0.12)
    _cache["water"] = t = _finish(img, "water")
    return t


def white():
    if "white" in _cache:
        return _cache["white"]
    img = PNMImage(4, 4, 3)
    img.fill(1, 1, 1)
    _cache["white"] = t = _finish(img, "white", mip=False)
    return t


def side_fade():
    """Black that fades out to the right: the scrim behind the menu text, so
    it blends into the city instead of ending on a hard vertical line."""
    if "side_fade" in _cache:
        return _cache["side_fade"]
    w = 128
    img = PNMImage(w, 4, 4)
    for x in range(w):
        t = x / (w - 1.0)
        a = (1.0 - t) ** 2.2          # opaque at the left edge, gone at the right
        for y in range(4):
            img.setXelA(x, y, 0.0, 0.0, 0.0, a)
    _cache["side_fade"] = t = _finish(img, "side_fade", mip=False, clamp=True)
    return t


def kolam():
    """Rice-flour kolam pattern drawn at house doorsteps (white on transparent)."""
    if "kolam" in _cache:
        return _cache["kolam"]
    size = 128
    img = PNMImage(size, size, 4)
    img.fill(0, 0, 0)
    img.alphaFill(0)
    n = 5
    step = size / (n + 1)
    dots = [((i + 1) * step, (j + 1) * step) for i in range(n) for j in range(n)]
    c = size / 2
    for y in range(size):
        for x in range(size):
            a = 0.0
            # loops around each dot
            gx = round(x / step - 1)
            gy = round(y / step - 1)
            if 0 <= gx < n and 0 <= gy < n:
                dx, dy = x - (gx + 1) * step, y - (gy + 1) * step
                d = math.hypot(dx, dy)
                if d < 2.2:
                    a = 1.0
                elif abs(d - step * 0.42) < 1.3 and (gx + gy) % 2 == 0:
                    a = 0.9
            # diagonal lattice lines between dots
            u, v = (x - y) / step, (x + y) / step
            if min(abs(u - round(u)), abs(v - round(v))) < 0.05 and math.hypot(x - c, y - c) < c * 0.92:
                a = max(a, 0.85)
            # outer petal ring
            r = math.hypot(x - c, y - c)
            if abs(r - c * 0.93) < 1.2:
                a = max(a, 0.9)
            if a > 0:
                img.setXelA(x, y, 1, 1, 1, a)
    _cache["kolam"] = t = _finish(img, "kolam", clamp=True)
    return t
