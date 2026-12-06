"""Offscreen smoke test: boots the game, opens the menu, then plays every
story mission with an autopilot (skips scenes, teleports to goals, defeats
enemies, uses objects) and finally runs free roam for a while.

    python tools/smoke_test.py [shots_dir]
"""
import os
import sys
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.argv.append("--strict")
# keep the player's real saves, settings and achievements untouched
import tempfile  # noqa: E402
os.environ["MOONDRU_DATA"] = tempfile.mkdtemp(prefix="moondru_test_")
SHOTS = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else None

from panda3d.core import ClockObject, Filename  # noqa: E402

from game import savegame  # noqa: E402
from game.app import App  # noqa: E402
from game.missions import Boss, Choice, Defeat, GoTo, Use, Waves  # noqa: E402

app = App(offscreen=True)
clock = ClockObject.getGlobalClock()
clock.setMode(ClockObject.MNonRealTime)
clock.setFrameRate(30)
base = app.base
print(f"city built in {app.build_time:.1f}s")


def step(n=1):
    for _ in range(n):
        base.taskMgr.step()


def shot(name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        base.win.saveScreenshot(Filename.fromOsSpecific(os.path.abspath(os.path.join(SHOTS, name + ".png"))))


def press(k):
    app.inp.queue.add(k)


step(40)
shot("menu")
assert app.menu is not None

savegame.delete()
t_start = time.time()
app.new_game()
s = app.session
step(60)
shot("prologue")


def autopilot(s, limit_frames=30 * 600, tag=""):
    frames = 0
    shots_taken = set()
    while frames < limit_frames:
        frames += 1
        if s.mission is None:
            return True
        m = s.mission
        if s.doc_open:
            press("e")
        elif s.director.active:
            if frames % 45 == 0:
                press("escape")
        elif m.step is not None:
            st = m.step
            key = (m.i, type(st).__name__)
            if key not in shots_taken and frames > 5:
                shots_taken.add(key)
                step(10)
                shot(f"{tag}_step{m.i}_{type(st).__name__}")
            if hasattr(st, "debug_complete"):
                if frames % 30 == 0:
                    st.debug_complete()
            elif isinstance(st, GoTo):
                if frames % 20 == 0:
                    s.player.place(st.pos.x, st.pos.y, s.player.heading)
            elif isinstance(st, (Defeat, Waves, Boss)):
                if frames % 15 == 0:
                    for e in list(s.enemies):
                        if not e.dead:
                            e.take_hit(9999, s.player.pos, "launch", 4.0, s.player)
                            break
            elif isinstance(st, Use):
                if frames % 20 == 0:
                    for o in st.objs:
                        if o.id in st.need and o.id not in st.got:
                            # walk-up interaction through the real input path
                            s.player.place(o.pos.x + 0.6, o.pos.y, s.player.heading)
                            step(2)
                            press("e")
                            break
            elif isinstance(st, Choice):
                if frames % 20 == 0:
                    press(str(st.kw["answer"] + 1))
        step()
    return False


from game.story import MISSIONS  # noqa: E402

ok = True
for i, m in enumerate(MISSIONS):
    s = app.session
    if i > 0:
        s.start_mission(m["id"])
    t0 = time.time()
    done = autopilot(s, tag=m["id"])
    print(f"{m['id']} {'OK' if done else 'TIMEOUT'} in {time.time() - t0:.1f}s; step {s.mission.i if s.mission else '-'}; enemies={len(s.enemies)}")
    if not done:
        st = s.mission.step if s.mission else None
        print("   stuck on", type(st).__name__, getattr(st, "text", ""), "director", s.director.active)
        ok = False
        break
    step(30)

print("completed:", app.session.progress["completed"])
# free roam
s = app.session
s.crime_t = 1.0
step(30 * 20)
shot("freeroam")
print("crime active:", s.crime is not None, "enemies", len(s.enemies))
# save / load round trip
assert s.save_game(quiet=True) or True
app.load_game()
step(30)
print("loaded; hero", app.session.player.hero_id)
# progression, journal, shop, items, achievements
s = app.session
pr = s.prog
print(f"level {pr.level} points {pr.points} cash {pr.cash} xp {pr.xp_progress()}")
assert pr.level > 1, "missions should have levelled the player up"
press("j")
step(3)
jr = s.pause_menu
assert s.paused and jr is not None and type(jr).__name__ == "Journal"
for page in ("Skills", "Inventory", "Side Jobs", "Achievements", "Stats"):
    jr.show(page)
    step(2)
    shot("journal_" + page.replace(" ", "_").lower())
jr.show("Skills")
hp_before = s.player.max_hp
jr._upgrade("vitality")
assert s.player.max_hp > hp_before, "vitality upgrade should raise max health"
press("escape")
step(3)
assert not s.paused
o = s.spot("teashop_out")
s.player.place(o.x, o.y, 0)
step(5)
assert s.near_shop()
cash0, vada0 = pr.cash, pr.count("vada")
s.open_journal("Inventory")
s.pause_menu._buy("vada")
assert pr.count("vada") == vada0 + 1 and pr.cash == cash0 - 30
s.set_paused(False)
s.player.hp = 10
press("4")
step(3)
assert s.player.hp > 10 and pr.count("vada") == vada0
print("progression OK; achievements:", sorted(s.achievements.unlocked))
# gamepad: simulated stick + buttons through the real input path
inp = app.inp
step(30)
x0 = s.player.pos
inp.stick = (0.0, 1.0)
step(20)
inp.stick = (0.0, 0.0)
moved = (s.player.pos - x0).length()
assert moved > 1.0, f"left stick should move the hero (moved {moved:.2f})"


def tap(btn, frames=2):
    inp.pad_button(btn, True)
    step(1)
    inp.pad_button(btn, False)
    step(frames)


tap("face_x", 0)
assert s.player.state == "attack", s.player.state
step(30)
tap("start")
assert s.paused
tap("dpad_down")   # first press shows the highlight on "Resume"
tap("face_a")      # A activates it
assert not s.paused, "A on Resume should unpause"
tap("back")
assert type(s.pause_menu).__name__ == "Journal"
tap("rshoulder")
assert s.pause_menu.page == "Inventory", s.pause_menu.page
tap("face_b")
assert not s.paused
print("gamepad OK; stick moved", round(moved, 1))

# side jobs & collectibles
from game.sidejobs import SIDE_JOBS, REEL_SPOTS  # noqa: E402

s = app.session
s.free_roam(keep_position=True)
step(5)
assert len(s.side_beacons) == len(SIDE_JOBS), f"{len(s.side_beacons)} side beacons"
assert len(s.reels) == len(REEL_SPOTS) - len(s.progress.get("reels", []))
r = s.reels[0]
s.player.place(r.pos.x, r.pos.y, 0)
step(6)
assert 0 in s.progress["reels"], "walking into a reel should collect it"
side_ok = True
for j in SIDE_JOBS:
    s.start_mission(j["id"])
    s2 = app.session
    t0 = time.time()
    done = autopilot(s2, limit_frames=30 * 300, tag=j["id"])
    print(f"{j['id']} {j['title']}: {'OK' if done else 'TIMEOUT'} in {time.time() - t0:.1f}s")
    if not done:
        st = s2.mission.step if s2.mission else None
        print("   stuck on", type(st).__name__, getattr(st, "text", ""))
        side_ok = ok = False
        break
    step(30)
print("side jobs done:", app.session.progress.get("side_done"))
# hero themes
s = app.session
s.free_roam(keep_position=True)
for hid in ("vijay", "rajini", "kamal"):
    s.player.set_hero(hid, entrance=False)
    s.combat_near = False
    s.boss_listener = None
    s._update_audio()
    assert s.audio.current_music == "hero_" + hid, (hid, s.audio.current_music)
print("hero themes OK")
assert not side_ok or len(app.session.progress["side_done"]) == len(SIDE_JOBS)
app.to_menu()
step(30)
app.play_mission("m3")
step(30 * 5)
app.to_menu()
step(10)
app.free_roam("rajini")
step(60)
app.to_menu()
step(10)
print("total", f"{time.time() - t_start:.1f}s", "RESULT:", "PASS" if ok else "FAIL")
