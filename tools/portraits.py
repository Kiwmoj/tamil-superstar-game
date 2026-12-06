"""Render front / three-quarter portraits of the three heroes to PNGs.

    py -3.12 tools/portraits.py out_dir
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = sys.argv[1] if len(sys.argv) > 1 else "shots"

from panda3d.core import Filename, loadPrcFileData, AmbientLight, DirectionalLight  # noqa: E402

loadPrcFileData("", "window-type offscreen\nwin-size 900 600\naudio-library-name null")
from direct.showbase.ShowBase import ShowBase  # noqa: E402

from game.characters import HEROES, HERO_ORDER  # noqa: E402
from game.humanoid import build_rig  # noqa: E402

base = ShowBase()
base.setBackgroundColor(0.35, 0.38, 0.42, 1)
base.render.setShaderAuto()
amb = AmbientLight("a")
amb.setColor((0.45, 0.45, 0.5, 1))
base.render.setLight(base.render.attachNewNode(amb))
sun = DirectionalLight("s")
sun.setColor((0.9, 0.85, 0.8, 1))
sn = base.render.attachNewNode(sun)
sn.setHpr(30, -35, 0)
base.render.setLight(sn)
for i, hid in enumerate(HERO_ORDER):
    rig, _ = build_rig(HEROES[hid]["look"])
    rig.reparentTo(base.render)
    rig.setPos((i - 1) * 1.0, 0, 0)
os.makedirs(OUT, exist_ok=True)
for name, pos, look in (("full", (0.6, 4.4, 1.3), (0, 0, 1.0)), ("faces", (0.2, 1.9, 1.75), (0, 0, 1.65))):
    base.camera.setPos(*pos)
    base.camera.lookAt(*look)
    for _ in range(3):
        base.graphicsEngine.renderFrame()
    base.win.saveScreenshot(Filename.fromOsSpecific(os.path.abspath(os.path.join(OUT, f"heroes_{name}.png"))))
print("saved to", OUT)
