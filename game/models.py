"""Reusable procedural props and vehicles (original designs)."""
import math
import random

from panda3d.core import NodePath

from .meshgen import MeshBuilder, shade

# Palettes ---------------------------------------------------------------
WALL_COLORS = [
    (0.96, 0.86, 0.62), (0.95, 0.72, 0.68), (0.62, 0.85, 0.82), (0.85, 0.9, 0.7),
    (0.98, 0.95, 0.88), (0.78, 0.82, 0.95), (0.98, 0.8, 0.45), (0.9, 0.62, 0.5),
    (0.7, 0.88, 0.95), (0.94, 0.94, 0.94), (0.86, 0.75, 0.9), (0.95, 0.9, 0.55),
]
AWNING_COLORS = [(0.85, 0.2, 0.15), (0.15, 0.45, 0.75), (0.2, 0.6, 0.3), (0.95, 0.6, 0.1), (0.6, 0.15, 0.45), (0.9, 0.85, 0.2)]
CAR_COLORS = [(0.85, 0.85, 0.87), (0.2, 0.25, 0.5), (0.6, 0.1, 0.1), (0.1, 0.1, 0.12), (0.75, 0.72, 0.65), (0.3, 0.45, 0.35), (0.95, 0.95, 0.95)]


def lamp_post(mb, glow_mb, x, y, heading_deg, height=6.0):
    """Street light: pole + arm; returns world position of the bulb."""
    pole = (0.32, 0.34, 0.36)
    mb.cylinder(x, y, 0.15, 0.09, height, pole, segs=6)
    mb.cylinder(x, y, 0.15, 0.16, 0.6, shade(pole, 0.8), segs=6)
    a = math.radians(heading_deg)
    dx, dy = math.cos(a), math.sin(a)
    ax, ay = x + dx * 1.3, y + dy * 1.3
    # arm
    mb.set_transform((x, y, 0.15 + height - 0.1), h=heading_deg - 90)
    mb.box(-0.05, 0, -0.05, 0.05, 1.4, 0.05, pole)
    mb.box(-0.18, 1.0, -0.12, 0.18, 1.6, 0.0, (0.25, 0.25, 0.27))
    mb.clear_transform()
    glow_mb.set_transform((x, y, 0.15 + height - 0.1), h=heading_deg - 90)
    glow_mb.box(-0.14, 1.04, -0.16, 0.14, 1.56, -0.11, (1.0, 0.85, 0.55))
    glow_mb.clear_transform()
    return (ax, ay, 0.15 + height - 0.35)


def neem_tree(mb, x, y, rnd, z=0.15, scale=1.0):
    trunk = (0.36, 0.27, 0.2)
    h = (2.4 + rnd.random() * 1.2) * scale
    mb.cylinder(x, y, z, 0.2 * scale, h, trunk, segs=7, radius_top=0.13 * scale)
    leaf = (0.18 + rnd.random() * 0.08, 0.38 + rnd.random() * 0.12, 0.14)
    for i in range(3):
        ox, oy = (rnd.random() - 0.5) * 1.4 * scale, (rnd.random() - 0.5) * 1.4 * scale
        r = (1.4 + rnd.random() * 0.7) * scale
        mb.sphere(x + ox, y + oy, z + h + 0.6 * scale + i * 0.45 * scale, r, shade(leaf, 0.85 + i * 0.12),
                  segs=9, rings=6, scale=(1, 1, 0.7))


def coconut_palm(mb, x, y, rnd, z=0.15):
    trunk = (0.5, 0.42, 0.32)
    segs = 6
    lean = rnd.random() * 0.25
    ang = rnd.random() * math.tau
    px, py, pz = x, y, z
    for i in range(segs):
        nx = px + math.cos(ang) * lean * (i + 1) * 0.12
        ny = py + math.sin(ang) * lean * (i + 1) * 0.12
        mb.cylinder(px, py, pz, 0.17 - i * 0.012, 1.25, shade(trunk, 0.9 + (i % 2) * 0.1), segs=6)
        px, py, pz = nx, ny, pz + 1.2
    leaf = (0.22, 0.48, 0.16)
    for k in range(8):
        h = k * 45 + rnd.random() * 20
        mb.set_transform((px, py, pz + 0.2), h=h, p=-25 - rnd.random() * 15)
        mb.quad((-0.05, 0, 0), (0.05, 0, 0), (0.45, 2.8, 0.1), (-0.45, 2.8, 0.1), leaf)
        mb.quad((0.05, 0, 0), (-0.05, 0, 0), (-0.45, 2.8, 0.1), (0.45, 2.8, 0.1), shade(leaf, 0.8))
        mb.clear_transform()
    for k in range(3):
        a = k * 2.1
        mb.sphere(px + math.cos(a) * 0.22, py + math.sin(a) * 0.22, pz - 0.1, 0.16, (0.45, 0.38, 0.15), segs=6, rings=4)


def crate(mb, x, y, z, s=1.0, h=0.0, color=(0.6, 0.45, 0.28)):
    mb.set_transform((x, y, z), h=h)
    mb.box(-s / 2, -s / 2, 0, s / 2, s / 2, s, color)
    dark = shade(color, 0.7)
    for zz in (0.0, s - 0.08):
        mb.box(-s / 2 - 0.01, -s / 2 - 0.01, zz, s / 2 + 0.01, s / 2 + 0.01, zz + 0.08, dark)
    mb.clear_transform()


def barrel(mb, x, y, z, color=(0.15, 0.35, 0.75), r=0.32, h=0.9):
    mb.cylinder(x, y, z, r, h, color, segs=10)
    mb.cylinder(x, y, z + h * 0.25, r + 0.02, 0.05, shade(color, 0.7), segs=10, caps=False)
    mb.cylinder(x, y, z + h * 0.7, r + 0.02, 0.05, shade(color, 0.7), segs=10, caps=False)


def clay_pot(mb, x, y, z, r=0.3):
    c = (0.7, 0.36, 0.2)
    mb.sphere(x, y, z + r, r, c, segs=10, rings=6, scale=(1, 1, 0.9))
    mb.cylinder(x, y, z + r * 1.6, r * 0.45, r * 0.4, shade(c, 0.85), segs=8)


def water_tank(mb, x, y, z, r=0.6, h=1.1):
    """The black rooftop water tank seen on every Indian terrace."""
    c = (0.08, 0.08, 0.09)
    mb.cylinder(x, y, z, r, h, c, segs=10)
    for k in range(3):
        mb.cylinder(x, y, z + 0.2 + k * 0.32, r + 0.02, 0.04, (0.14, 0.14, 0.15), segs=10, caps=False)
    mb.cylinder(x, y, z + h, r * 0.35, 0.12, c, segs=8)


def market_stall(mb, x, y, h_deg, rnd, cloth=None):
    cloth = cloth or rnd.choice(AWNING_COLORS)
    mb.set_transform((x, y, 0.15), h=h_deg)
    pole = (0.45, 0.33, 0.2)
    for px, py in ((-1.4, -1.0), (1.4, -1.0), (-1.4, 1.0), (1.4, 1.0)):
        mb.box(px - 0.05, py - 0.05, 0, px + 0.05, py + 0.05, 2.3 if py < 0 else 2.7, pole)
    mb.quad((-1.6, -1.3, 2.3), (1.6, -1.3, 2.3), (1.6, 1.2, 2.75), (-1.6, 1.2, 2.75), cloth)
    mb.quad((1.6, -1.3, 2.3), (-1.6, -1.3, 2.3), (-1.6, 1.2, 2.75), (1.6, 1.2, 2.75), shade(cloth, 0.6))
    mb.box(-1.3, -0.8, 0, 1.3, 0.6, 0.8, (0.55, 0.4, 0.25))
    kinds = [(0.95, 0.75, 0.1), (0.95, 0.95, 0.9), (0.9, 0.2, 0.2), (0.3, 0.7, 0.25), (0.95, 0.5, 0.1), (0.6, 0.2, 0.5)]
    for k in range(5):
        c = rnd.choice(kinds)
        cx = -1.0 + k * 0.5
        mb.sphere(cx, -0.1, 0.85, 0.22, c, segs=7, rings=5, scale=(1, 1.4, 0.6))
    mb.clear_transform()


def flower_garlands(mb, x, y, h_deg):
    """Strings of jasmine/marigold hanging from a stall frame."""
    mb.set_transform((x, y, 0.15), h=h_deg)
    for k in range(7):
        c = (0.98, 0.98, 0.92) if k % 2 == 0 else (0.98, 0.6, 0.08)
        mb.box(-1.2 + k * 0.4 - 0.04, -1.2, 1.2, -1.2 + k * 0.4 + 0.04, -1.12, 2.25, c)
    mb.clear_transform()


# ------------------------------------------------------------------ vehicles
def build_car(color=None, rnd=None, kind="sedan"):
    rnd = rnd or random.Random()
    color = color or rnd.choice(CAR_COLORS)
    mb = MeshBuilder("car")
    glass = (0.12, 0.16, 0.2)
    dark = (0.06, 0.06, 0.07)
    L, W = (4.3, 1.75) if kind == "sedan" else (3.7, 1.65)
    mb.box(-W / 2, -L / 2, 0.35, W / 2, L / 2, 0.95, color)
    cab0, cab1 = (-L * 0.2, L * 0.22) if kind == "sedan" else (-L * 0.35, L * 0.2)
    mb.box(-W / 2 + 0.08, cab0, 0.95, W / 2 - 0.08, cab1, 1.45, glass)
    mb.box(-W / 2 + 0.1, cab0 + 0.1, 1.45, W / 2 - 0.1, cab1 - 0.1, 1.5, color)
    mb.box(-W / 2 - 0.02, -L / 2 - 0.02, 0.35, W / 2 + 0.02, -L / 2 + 0.15, 0.55, dark)
    mb.box(-W / 2 - 0.02, L / 2 - 0.15, 0.35, W / 2 + 0.02, L / 2 + 0.02, 0.55, dark)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cylinder(-W / 2 - 0.02 if sx < 0 else W / 2 - 0.22, sy * L * 0.32, 0.33, 0.33, 0.24, dark, segs=10, axis="x")
    for sx in (-0.6, 0.6):  # lamps
        mb.box(sx - 0.18, L / 2, 0.7, sx + 0.18, L / 2 + 0.04, 0.82, (1, 1, 0.85))
        mb.box(sx - 0.18, -L / 2 - 0.04, 0.7, sx + 0.18, -L / 2, 0.82, (0.8, 0.05, 0.05))
    return mb.build(), (W, L)


def build_auto():
    """Three-wheeler auto-rickshaw (yellow/green livery)."""
    mb = MeshBuilder("auto")
    green, yellow, black = (0.15, 0.5, 0.2), (0.98, 0.82, 0.1), (0.06, 0.06, 0.06)
    mb.box(-0.7, -1.3, 0.3, 0.7, 0.9, 0.85, green)
    mb.box(-0.4, 0.9, 0.3, 0.4, 1.4, 0.95, green)
    mb.box(-0.72, -1.35, 1.65, 0.72, 1.0, 1.75, yellow)
    mb.box(-0.72, -1.35, 0.85, -0.66, 1.0, 1.65, yellow)
    mb.box(0.66, -1.35, 0.85, 0.72, 1.0, 1.65, yellow)
    mb.box(-0.72, -1.35, 0.85, 0.72, -1.25, 1.65, yellow)
    mb.box(-0.6, 0.95, 0.95, 0.6, 1.0, 1.6, (0.3, 0.38, 0.45))
    mb.box(-0.55, -1.1, 0.85, 0.55, -0.5, 1.1, black)  # seat
    mb.cylinder(0, 1.2, 0.25, 0.25, 0.14, black, segs=10, axis="x")
    mb.cylinder(-0.75, -0.9, 0.25, 0.25, 0.14, black, segs=10, axis="x")
    mb.cylinder(0.61, -0.9, 0.25, 0.25, 0.14, black, segs=10, axis="x")
    mb.box(-0.12, 1.4, 0.75, 0.12, 1.44, 0.9, (1, 1, 0.85))
    return mb.build(), (1.45, 2.8)


def build_bus(livery=(0.75, 0.15, 0.1)):
    mb = MeshBuilder("bus")
    L, W = 10.5, 2.5
    cream = (0.95, 0.9, 0.75)
    glass = (0.15, 0.2, 0.25)
    dark = (0.06, 0.06, 0.07)
    mb.box(-W / 2, -L / 2, 0.45, W / 2, L / 2, 1.5, livery)
    mb.box(-W / 2, -L / 2, 1.5, W / 2, L / 2, 2.4, glass)
    for k in range(9):
        y = -L / 2 + 0.6 + k * 1.15
        mb.box(-W / 2 - 0.01, y, 1.5, W / 2 + 0.01, y + 0.12, 2.4, cream)
    mb.box(-W / 2, -L / 2, 2.4, W / 2, L / 2, 3.0, cream)
    mb.box(-W / 2 + 0.1, -L / 2 + 0.2, 3.0, W / 2 - 0.1, L / 2 - 0.2, 3.08, shade(cream, 0.85))
    mb.box(-W / 2 - 0.02, L / 2 - 0.05, 0.45, W / 2 + 0.02, L / 2 + 0.02, 1.0, dark)
    mb.box(W / 2 - 0.02, L / 2 - 2.0, 0.5, W / 2 + 0.01, L / 2 - 1.1, 2.35, (0.25, 0.2, 0.15))  # door
    for sy in (-L * 0.32, L * 0.32):
        for sx in (-W / 2 - 0.02, W / 2 - 0.28):
            mb.cylinder(sx, sy, 0.48, 0.48, 0.3, dark, segs=12, axis="x")
    mb.box(-0.9, L / 2 + 0.02, 2.45, 0.9, L / 2 + 0.06, 2.85, (0.1, 0.1, 0.1))
    for sx in (-0.85, 0.85):
        mb.box(sx - 0.2, L / 2, 0.75, sx + 0.2, L / 2 + 0.05, 0.95, (1, 1, 0.85))
    return mb.build(), (W, L)


def build_tanker(scorpion=True):
    """Water tanker truck - the syndicate's tool."""
    mb = MeshBuilder("tanker")
    cab = (0.2, 0.35, 0.65)
    tank = (0.85, 0.85, 0.82)
    dark = (0.06, 0.06, 0.07)
    mb.box(-1.1, 2.0, 0.6, 1.1, 3.6, 2.6, cab)
    mb.box(-1.05, 3.0, 1.6, 1.05, 3.62, 2.4, (0.15, 0.2, 0.25))
    mb.box(-1.0, -3.6, 0.6, 1.0, 2.0, 0.95, (0.2, 0.2, 0.22))
    mb.cylinder(0, -3.5, 1.9, 1.05, 5.3, tank, segs=14, axis="y")
    mb.cylinder(0, -3.5, 1.9, 1.07, 0.1, (0.15, 0.4, 0.75), segs=14, axis="y", caps=False)
    mb.cylinder(0, 1.7, 1.9, 1.07, 0.1, (0.15, 0.4, 0.75), segs=14, axis="y", caps=False)
    if scorpion:  # black scorpion emblem plate on the tank
        mb.box(1.04, -1.6, 1.4, 1.1, 0.0, 2.4, (0.05, 0.05, 0.05))
        mb.box(1.1, -1.2, 1.7, 1.12, -0.4, 2.1, (0.85, 0.1, 0.1))
        mb.box(-1.1, -1.6, 1.4, -1.04, 0.0, 2.4, (0.05, 0.05, 0.05))
        mb.box(-1.12, -1.2, 1.7, -1.1, -0.4, 2.1, (0.85, 0.1, 0.1))
    for sy in (-2.7, -1.6, 2.7):
        for sx in (-1.0, 0.75):
            mb.cylinder(sx, sy, 0.5, 0.5, 0.26, dark, segs=12, axis="x")
    return mb.build(), (2.2, 7.4)


def build_scooter(rnd):
    mb = MeshBuilder("scooter")
    c = rnd.choice([(0.8, 0.1, 0.1), (0.1, 0.2, 0.6), (0.1, 0.1, 0.1), (0.9, 0.9, 0.9)])
    dark = (0.05, 0.05, 0.05)
    mb.box(-0.2, -0.7, 0.3, 0.2, 0.5, 0.7, c)
    mb.box(-0.15, -0.6, 0.7, 0.15, 0.1, 0.85, dark)
    mb.box(-0.06, 0.55, 0.3, 0.06, 0.65, 1.05, c)
    mb.box(-0.35, 0.6, 1.0, 0.35, 0.66, 1.05, dark)
    mb.cylinder(-0.05, -0.65, 0.26, 0.26, 0.1, dark, segs=10, axis="x")
    mb.cylinder(-0.05, 0.65, 0.26, 0.26, 0.1, dark, segs=10, axis="x")
    return mb.build()


def build_ball():
    mb = MeshBuilder("ball")

    def col(nx, ny, nz):
        # panels: dark patches on a white ball
        v = math.sin(nx * 6) * math.sin(ny * 6) * math.sin(nz * 6)
        return (0.08, 0.08, 0.08, 1) if v > 0.25 else (0.97, 0.97, 0.97, 1)
    mb.sphere(0, 0, 0, 0.22, (1, 1, 1), segs=14, rings=10, color_fn=col)
    return mb.build()


def build_marker():
    """Objective beacon: a tall translucent beam with a ring."""
    mb = MeshBuilder("marker")
    mb.cylinder(0, 0, 0, 0.6, 60, (1.0, 0.75, 0.2, 0.35), segs=16, caps=False)
    mb.cylinder(0, 0, 0, 1.4, 0.08, (1.0, 0.8, 0.3, 0.8), segs=20, caps=False, radius_top=1.5)
    return mb.build()


def node(builder_or_node):
    return NodePath(builder_or_node)
