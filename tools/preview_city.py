"""Render the city from a few viewpoints to PNG (offscreen) for visual checks."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from panda3d.core import loadPrcFileData

out = sys.argv[1] if len(sys.argv) > 1 else "shots"
os.makedirs(out, exist_ok=True)
loadPrcFileData("", "window-type offscreen\nwin-size 1280 720\naudio-library-name null\n")

from direct.showbase.ShowBase import ShowBase
from game.settings import Settings
from game.city import City
from game.environment import Environment

base = ShowBase()
settings = Settings()
t0 = time.time()
from game.fonts import load_fonts
font, _bold = load_fonts(base.loader)
city = City(settings.q, font=font)
city.root.reparentTo(base.render)
print("city built in %.2fs, boxes=%d, lamps=%d" % (time.time() - t0, len(city.world.boxes), len(city.lamps)))
base.render.setShaderAuto()
base.camLens.setFov(65)
base.camLens.setNearFar(0.2, 600)
env = Environment(base, city, settings)

views = [
    ("temple", (-33, -80, 6), (-33, -40, 12), 10.0, "clear"),
    ("temple_sunset", (-20, -75, 3), (-33, -45, 14), 18.1, "clear"),
    ("street_night", (-140, 4, 2.2), (-100, 8, 3), 21.5, "clear"),
    ("market", (-99, 30, 4), (-99, 60, 1), 11.0, "clear"),
    ("tank", (33, -10, 4), (33, -33, -1), 12.0, "clear"),
    ("overview", (-120, -170, 90), (0, 0, 0), 15.0, "cloudy"),
    ("rain_night", (60, -66, 2.0), (100, -66, 3), 22.0, "storm"),
    ("depot", (99, 60, 5), (99, 100, 2), 17.0, "clear"),
    ("tank_night", (33, -12, 3), (33, -33, -1), 20.5, "rain"),
]
for name, pos, look, hour, weather in views:
    base.camera.setPos(*pos)
    base.camera.lookAt(*look)
    env.set_time(hour)
    env.set_weather(weather, instant=True)
    env.time_flow = False
    for _ in range(3):
        env.update(0.05, look)
        base.graphicsEngine.renderFrame()
    from panda3d.core import Filename
    base.win.saveScreenshot(Filename.fromOsSpecific(os.path.abspath(os.path.join(out, name + ".png"))))
    print("saved", name)
