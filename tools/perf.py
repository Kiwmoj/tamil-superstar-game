"""Measure frame rate in free roam, offscreen, at the current quality setting.

    py -3.12 tools/perf.py [seconds]

Each condition is measured twice from the same spot and the range is printed,
because a thin laptop throttles: on this machine the same scene can measure
25 fps on one pass and 40 on the next. Offscreen numbers are close to, but not
the same as, a real window.
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0

import tempfile  # noqa: E402

os.environ["MOONDRU_DATA"] = tempfile.mkdtemp(prefix="moondru_perf_")

from game.app import App  # noqa: E402

app = App(offscreen=True)
base = app.base
print(f"quality={app.settings['quality']}  city built in {app.build_time:.1f}s")
app.free_roam("vijay")
s = app.session
for _ in range(60):
    base.taskMgr.step()


HOME = None


def measure(hour, weather):
    s.player.place(*HOME)
    s.env.set_time(hour)
    s.env.set_weather(weather, instant=True)
    for _ in range(30):
        base.taskMgr.step()
    s.inp.stick = (0.3, 1.0)        # keep running so streaming and LOD stay busy
    times = []
    t_end = time.time() + SECONDS
    while time.time() < t_end:
        t0 = time.perf_counter()
        base.taskMgr.step()
        times.append(time.perf_counter() - t0)
    s.inp.stick = (0.0, 0.0)
    times.sort()
    return len(times) / sum(times), 1.0 / times[int(len(times) * 0.99) - 1]


def run(label, hour, weather):
    a = measure(hour, weather)
    b = measure(hour, weather)
    lo, hi = sorted((a[0], b[0]))
    print(f"{label:<8} {lo:5.1f} - {hi:4.1f} fps avg   1% low {min(a[1], b[1]):4.1f}")


HOME = (s.player.pos.x, s.player.pos.y, s.player.heading)
run("day", 12.0, "clear")
run("night", 22.0, "clear")
run("storm", 20.0, "storm")
app.to_menu()
for _ in range(30):
    base.taskMgr.step()
times = []
t_end = time.time() + SECONDS / 2
while time.time() < t_end:
    t0 = time.perf_counter()
    base.taskMgr.step()
    times.append(time.perf_counter() - t0)
print(f"{'menu':<8} {len(times) / sum(times):5.1f} fps avg")
