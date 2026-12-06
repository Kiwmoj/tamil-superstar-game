"""Hands-on playtest in a real window, at real time.

Unlike tools/smoke_test.py, which proves the systems run, this one plays the
game the way a person does -- key down, key up, on the same Input object the
keyboard feeds -- and measures the things a player would complain about:

  * how long the game takes to become playable
  * how fast the hero moves and how long he takes to turn round
  * how long an attack commits you, and when in that attack the hit lands
  * how long a three-thug street fight takes and what it costs in health
  * whether Kamal's parry window is reachable at a human reaction time
  * frame times while fighting, which is when they matter

Run:  py -3.12 tools/playtest.py [shots_dir]

What it cannot measure: the lag between a real keyboard and the engine, and
whether any of it is fun. A person still has to play it.
"""
import os
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tempfile  # noqa: E402

os.environ["MOONDRU_DATA"] = tempfile.mkdtemp(prefix="moondru_play_")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "moondru_playtest")
os.makedirs(SHOTS, exist_ok=True)

from panda3d.core import Filename, Vec3  # noqa: E402

from game.app import App  # noqa: E402

frames = []          # seconds per frame, whole run
mark = [0]           # index into `frames` where the current measurement began


def tick(n=1):
    for _ in range(n):
        t0 = time.perf_counter()
        base.taskMgr.step()
        frames.append(time.perf_counter() - t0)


def wait(seconds):
    """Let the game run for this many real seconds."""
    t_end = time.perf_counter() + seconds
    while time.perf_counter() < t_end:
        tick()


def until(cond, limit=6.0):
    """Run until cond() is true; return seconds taken, or None on timeout."""
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < limit:
        tick()
        if cond():
            return time.perf_counter() - t0
    return None


def hold(*keys):
    for k in keys:
        inp._down(k)


def release(*keys):
    for k in keys:
        inp._up(k)


def tap(k, seconds=0.09):
    hold(k)
    wait(seconds)
    release(k)


def shot(name):
    base.win.saveScreenshot(Filename.fromOsSpecific(os.path.join(SHOTS, name + ".png")))


def begin():
    mark[0] = len(frames)


def fps_since():
    sl = frames[mark[0]:]
    if len(sl) < 5:
        return "(too few frames)"
    sl_sorted = sorted(sl)
    p50 = sl_sorted[len(sl) // 2]
    p95 = sl_sorted[int(len(sl) * 0.95)]
    return f"{1 / statistics.fmean(sl):4.1f} fps avg, median frame {p50 * 1000:4.0f} ms, worst 5% {p95 * 1000:4.0f} ms"


def spawn_fight(kinds, radius=3.0):
    """Put enemies round the player, already alerted, and face the first one."""
    import math
    out = []
    p = s.player.pos
    for i, kind in enumerate(kinds):
        a = i / max(1, len(kinds)) * math.tau
        e = s.spawn_enemy(dict(kind=kind, pos=(p.x + math.cos(a) * radius, p.y + math.sin(a) * radius),
                               h=math.degrees(a) + 90, alert=True), "playtest")
        e.alerted = True
        out.append(e)
    s.player.face_point(out[0].pos)
    s.camera.yaw = s.player.heading
    return out


print("=" * 72)
t_boot = time.perf_counter()
app = App()
base = app.base
print(f"city built in {app.build_time:.1f}s; window open after {time.perf_counter() - t_boot:.1f}s")
tick(30)
shot("01_menu")

# ---------------------------------------------------------------- boot
t0 = time.perf_counter()
app.free_roam("vijay")
s = app.session
inp = s.inp
tick(45)
print(f"menu -> standing in the city and in control: {time.perf_counter() - t0:.1f}s")
shot("02_free_roam")

# ------------------------------------------------------------- movement
print("\n--- MOVEMENT (Vijay) ---")
begin()
hero = s.player.hero


def top_speed(seconds):
    """Peak speed over a stretch -- the hero may run into a shopfront."""
    best = 0.0
    t_end = time.perf_counter() + seconds
    while time.perf_counter() < t_end:
        tick()
        best = max(best, s.player.speed2d)
    return best


hold("w")
t_run = until(lambda: s.player.speed2d > 0.9 * hero["run"] * 0.85, 3.0)
run_speed = top_speed(2.0)
hold("shift")
sprint = top_speed(4.0)
release("w", "shift")
print(f"run {run_speed:.1f} m/s (design {hero['run'] * 0.85:.1f}), up to speed in "
      f"{t_run * 1000:.0f} ms" if t_run else f"run peaked at {run_speed:.1f} m/s")
print(f"sprint {sprint:.1f} m/s (design {hero['run'] * 1.3:.1f})")
print(f"ended up {'against something solid' if s.player.speed2d < 0.5 else 'still moving'} "
      f"-- the city is dense, you hit walls")
print(f"running through the streets: {fps_since()}")
shot("03_sprinting")

h0 = s.player.heading
s.camera.yaw = h0 + 180
hold("w")
t_turn = until(lambda: abs((s.player.heading - h0 + 540) % 360 - 180) > 170, 3.0)
release("w")
print(f"180 degree turn: {t_turn * 1000:.0f} ms" if t_turn else "180 degree turn: never completed")

tap("space")
t_air = until(lambda: s.player.grounded, 4.0)
print(f"jump to landing: {t_air * 1000:.0f} ms" if t_air else "jump: never landed")

# -------------------------------------------------------------- attacks
print("\n--- A SINGLE PUNCH (Vijay, against a target that stands still) ---")
e = spawn_fight(["thug"], radius=1.3)[0]
e.hp = e.max_hp = 9999
e.alerted = False
e.state = "idle"
e.update = lambda dt: None          # a punch bag, so it cannot drift out of reach
tick(10)
s.player.face_point(e.pos)
hp_before = e.hp
hold("mouse1")
t_swing = until(lambda: s.player.state == "attack", 1.0)
t_hit = until(lambda: e.hp < hp_before, 2.0)
release("mouse1")
t_free = until(lambda: s.player.state == "free", 3.0)
print(f"press to the swing starting: {t_swing * 1000:.0f} ms" if t_swing else "the swing never started")
print(f"press to the hit landing:    {((t_swing or 0) + (t_hit or 0)) * 1000:.0f} ms"
      if t_hit else "the punch never connected")
print(f"press to free to act again:  {((t_swing or 0) + (t_hit or 0) + (t_free or 0)) * 1000:.0f} ms")
shot("04_punch")

print("\n--- COMBO (mashing attack, as a player does) ---")
e.hp = e.max_hp = 9999
hits = [0]
_orig = e.take_hit


def counting(*a, **kw):
    hits[0] += 1
    return _orig(*a, **kw)


e.take_hit = counting
t0 = time.perf_counter()
for _ in range(14):
    tap("mouse1", 0.06)
    wait(0.16)
dur = time.perf_counter() - t0
print(f"14 attack presses over {dur:.1f}s landed {hits[0]} hits "
      f"({hits[0] / dur:.1f} hits/second); combo index reached {s.player.combo_i}")
e.take_hit = _orig

print("\n--- DODGE-CANCEL (F out of the recovery, after the blow has landed) ---")
e.hp = e.max_hp = 9999
p = s.player


def escape(cancel):
    """Punch, then get out. Returns ms from the press to being untouchable."""
    until(lambda: p.state == "free", 3.0)
    p.invuln = 0.0
    p.combo_i = 0
    p.combo_timer = 0.0        # always the same opening jab, so the two compare
    p.face_point(e.pos)
    hp0 = e.hp
    hold("mouse1")
    t_press = time.perf_counter()
    until(lambda: p.state == "attack", 1.0)
    release("mouse1")
    if cancel:
        until(lambda: e.hp < hp0, 2.0)          # wait for the blow to land
    else:
        until(lambda: p.state == "free", 3.0)   # sit through the whole recovery
    hold("f")
    got = until(lambda: p.invuln > 0, 2.0)
    release("f")
    out = (time.perf_counter() - t_press) * 1000 if got is not None else None
    until(lambda: p.state == "free", 3.0)
    return out


a = escape(False)
b = escape(True)
print(f"punch, then wait it out before dodging: {a:.0f} ms to untouchable" if a else "never dodged")
print(f"punch, then cancel into the dodge:      {b:.0f} ms to untouchable" if b else "the cancel did not work")

# The wind-up must NOT be cancellable, or an attack costs nothing to throw.
# Driven frame by frame: at 30 fps a wall-clock press is far too coarse to land
# inside an 80 ms wind-up.
until(lambda: p.state == "free", 3.0)
p.invuln = 0.0
p.combo_i = 0
p.combo_timer = 0.0
p.face_point(e.pos)
hp0 = e.hp
hold("mouse1")
until(lambda: p.state == "attack", 1.0)
release("mouse1")
# Hammer F every single frame from the moment the swing starts. If the hero can
# get out without the blow ever landing, the attack cost nothing to throw.
for _ in range(60):
    if p.state != "attack":
        break
    hold("f")
    tick()
    release("f")
dealt = e.hp < hp0
until(lambda: p.state == "free", 3.0)
print(f"F held down from the first frame of the swing: "
      f"{'the punch still landed -- the swing is a commitment' if dealt else 'ESCAPED WITHOUT SWINGING (bad)'}")
shot("04b_dodge_cancel")

e.take_hit(99999, s.player.pos, "launch", 4.0, s.player)
wait(1.0)

# ----------------------------------------------------------- real fight
print("\n--- STREET CRIME (Vijay against four, no abilities) ---")
print(f"difficulty {s.settings['difficulty']}: {s.attackers} of them may swing at once")


def incoming(gang, dist=3.4):
    """Is one of them close and winding up? This is what the red flash shows."""
    for x in gang:
        if x.dead or x.atk is None or x.state != "attack":
            continue
        if x.state_t < x.atk.get("windup", 0.3) and x.dist2d(s.player) < dist:
            return True
    return False


def street_crime(dodge):
    """Fight four men. With dodge=True, cancel out when a blow is coming."""
    for x in list(s.enemies):
        if not x.dead:
            x.take_hit(99999, s.player.pos, "launch", 4.0, s.player)
    wait(0.8)
    s.player.full_heal()
    hp_start = s.player.hp
    gang = spawn_fight(["thug", "stick", "thug", "stick"], radius=3.2)
    swings = [0]
    for x in gang:
        _sa = x._start_attack

        def counted(name, _sa=_sa):
            swings[0] += 1
            return _sa(name)
        x._start_attack = counted
    begin()
    t0 = time.perf_counter()
    staggered = [0]
    while any(not x.dead for x in gang) and time.perf_counter() - t0 < 90:
        alive = [x for x in gang if not x.dead]
        tgt = min(alive, key=lambda x: x.dist2d(s.player))
        s.camera.yaw = s.player.heading
        if tgt.dist2d(s.player) > 2.2:
            hold("w")
            wait(0.12)
            release("w")
            s.player.face_point(tgt.pos)
        else:
            tap("mouse1", 0.06)
            wait(0.14)
            # A player who knows the cancel uses it when a blow is actually
            # coming, not after every punch.
            if dodge and incoming(gang):
                tap("f", 0.05)
                wait(0.22)
        if s.player.state in ("stun", "down"):
            staggered[0] += 1
            wait(0.4)
        if s.player.dead:
            break
    fight = time.perf_counter() - t0
    release("w")
    return dict(secs=fight, lost=hp_start - s.player.hp, swings=swings[0],
                staggers=staggered[0], cleared=all(x.dead for x in gang), fps=fps_since())


def crime_runs(label, dodge, n=3):
    """One fight is noise -- a 15 W laptop and a random AI see to that."""
    runs = [street_crime(dodge) for _ in range(n)]
    lost = sorted(r["lost"] for r in runs)
    secs = sorted(r["secs"] for r in runs)
    sw = sorted(r["swings"] for r in runs)
    print(f"  {label} ({n} fights)")
    print(f"    cleared {sum(r['cleared'] for r in runs)} of {n}")
    print(f"    health lost of 140:  median {lost[n // 2]:.0f}   range {lost[0]:.0f}-{lost[-1]:.0f}")
    print(f"    seconds to clear:    median {secs[n // 2]:.1f}   range {secs[0]:.1f}-{secs[-1]:.1f}")
    print(f"    swings they landed a chance at: median {sw[n // 2]}   range {sw[0]}-{sw[-1]}")
    print(f"    last fight: {runs[-1]['fps']}")


crime_runs("mashing attack, never dodging", dodge=False)
shot("05_fight")
crime_runs("dodge-cancelling when a blow comes", dodge=True)
shot("05b_fight_dodging")

# ------------------------------------------------------- the audible tell
print("\n--- THE WIND-UP CUE (can you hear a blow coming?) ---")
for x in list(s.enemies):
    if not x.dead:
        x.take_hit(99999, s.player.pos, "launch", 4.0, s.player)
wait(0.8)
cues = []            # (time, how far away the camera was)
_play = s.audio.play


def logging_play(name, *a, **kw):
    if name == "windup":
        cam = base.camera.getPos(base.render)
        pos = kw.get("pos")
        cues.append((time.perf_counter(), (cam - pos).length() if pos is not None else -1))
    return _play(name, *a, **kw)


s.audio.play = logging_play
s.player.full_heal()
foe2 = spawn_fight(["thug"], radius=2.0)[0]
swung = []
_sa2 = foe2._start_attack


def counted2(name, _sa2=_sa2):
    swung.append(time.perf_counter())
    return _sa2(name)


foe2._start_attack = counted2
leads = []
hp_was = [s.player.hp]
t0 = time.perf_counter()
while time.perf_counter() - t0 < 14 and len(swung) < 6:
    s.camera.yaw = s.player.heading
    s.player.face_point(foe2.pos)
    s.player.full_heal() if s.player.hp < 40 else None
    if s.player.hp < hp_was[0] - 0.01 and cues:
        leads.append((time.perf_counter() - cues[-1][0]) * 1000)
    hp_was[0] = s.player.hp
    tick()
s.audio.play = _play
print(f"{len(swung)} swings produced {len(cues)} cues")
if leads:
    leads.sort()
    print(f"the cue lands {leads[len(leads) // 2]:.0f} ms before the blow it warns about "
          f"(range {leads[0]:.0f}-{leads[-1]:.0f} ms over {len(leads)} blows)")
else:
    print("no blow connected, so the lead time could not be measured")
print(f"the cue is 210 ms long and audible within {20.0:.0f} m; it carries distance, not direction")
foe2.take_hit(99999, s.player.pos, "launch", 4.0, s.player)
wait(0.8)

# ----------------------------------------------------------- the parry
print("\n--- PARRY (Kamal; press block when the thug flashes red) ---")
for x in list(s.enemies):
    if not x.dead:
        x.take_hit(99999, s.player.pos, "launch", 4.0, s.player)
wait(1.0)
tap("3")                 # the real hero-switch key
wait(1.5)
if s.player.hero_id != "kamal":
    print("key 3 did not switch to Kamal; switching directly")
    s.player.set_hero("kamal", entrance=False)
    wait(1.0)
s.player.full_heal()
foe = spawn_fight(["thug"], radius=2.0)[0]
foe.hp = foe.max_hp = 100000
print(f"the guard counters for {s.parry_window * 1000:.0f} ms after it goes up "
      f"(difficulty {s.settings['difficulty']})")


def parry_run(reaction, attempts=6, budget=45):
    """Raise the guard this long after the thug starts winding up."""
    tries = parried = blocked = hurt = 0
    t_end = time.perf_counter() + budget
    while tries < attempts and time.perf_counter() < t_end:
        s.camera.yaw = s.player.heading
        s.player.face_point(foe.pos)
        # the telegraph: the thug enters its attack and flashes red
        if not (foe.state == "attack" and foe.atk is not None
                and foe.state_t < foe.atk.get("windup", 0.3)):
            tick()
            continue
        tries += 1
        before_hp = s.player.hp
        before = s.stats.get("parries", 0)
        wait(reaction)
        hold("mouse3")
        wait(0.6)
        release("mouse3")
        if s.stats.get("parries", 0) > before:
            parried += 1
        elif s.player.hp < before_hp - 0.01:
            hurt += 1
        else:
            blocked += 1
        s.player.full_heal()
        wait(0.5)
    print(f"  react in {reaction * 1000:3.0f} ms -> {tries} attacks: {parried} parried, "
          f"{blocked} blocked, {hurt} got through")


for r in (0.15, 0.22, 0.32):
    parry_run(r)
shot("06_parry")

# ---------------------------------------------------------------- menus
print("\n--- JOURNAL AND PAUSE ---")
begin()
tap("j")
t_j = until(lambda: s.paused and s.pause_menu is not None, 3.0)
tick(20)
shot("07_journal")
print(f"J to the journal on screen: {t_j * 1000:.0f} ms" if t_j else "J did not open the journal")
tap("escape")
wait(0.4)
tap("escape")
t_p = until(lambda: s.paused, 3.0)
tick(15)
shot("08_pause")
print(f"Esc to pause: {t_p * 1000:.0f} ms" if t_p else "Esc did not pause")
tap("escape")
wait(0.5)

print("\n--- WHOLE RUN ---")
mark[0] = 0
print(f"{len(frames)} frames, {fps_since()}")
print(f"screenshots in {SHOTS}")
print("=" * 72)
app.base.destroy() if hasattr(app.base, "destroy") else None
os._exit(0)
