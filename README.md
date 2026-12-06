# MOONDRU – Legends of Vel Nagar

A 3D third-person action-adventure built with **Panda3D (Python)**. It is a fan-made tribute inspired by Tamil cinema, with three playable heroes styled after Vijay, Rajinikanth and Kamal Haasan.

Everything is generated in code: the city, the characters, the textures, the music and the sound effects. The game needs no downloaded art or audio files.

> Fan-made, non-commercial tribute. The story, dialogue and supporting characters are original to this game. It is not affiliated with or endorsed by any actor, studio or rights holder.

## Run it

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 main.py
```

The first launch composes the soundtrack and sound effects, which takes about 15 seconds. They are cached in `%APPDATA%\Moondru\audio`. The city takes about 9 seconds to build on each launch.

Saves and settings are stored in `%APPDATA%\Moondru`.

## The story

Vel Nagar is in a drought, and the taps have run dry. Neelan Varadhan's **Karuntheal** (Black Scorpion) syndicate has secretly shut the reservoir's main valve. It sells the city's own water back to it from tankers.

| Chapter | Hero | Mission |
|---|---|---|
| 1. Pookadai Morning | Vijay | Drive the Scorpion thugs out of the flower bazaar |
| 2. Route 21 | Rajinikanth | Cinematic entrance at the bus depot; defeat Kaatu Mani; find the shipping slip |
| 3. Ink and Rain | Kamal Haasan | Stealth into Warehouse 7 at night in the rain; collect three clues; deduce where the water is |
| 4. Crossed Paths | Vijay | Rescue Arun in Vaigai Colony and meet Kamal |
| 5. Temple Storm | Rajinikanth | Defend the temple square in a storm; all three heroes unite and switching unlocks |
| 6. Night of Three | All | Kamal infiltrates the pump house and opens the gate; Vijay storms the yard; Rajini faces Neelan; then open the valve at dawn |

After the story ends, free roam continues with random street-crime events and all three heroes.

## Side jobs

Six optional jobs unlock as the story advances. They appear as blue beacons in free roam; walk up and press E. Each has its own scene and dialogue, and the dialogue changes with the hero you bring.

| Job | Unlocks after | What happens |
|---|---|---|
| Tanker Tap | Chapter 2 | Beat the guards on a full syndicate tanker and open its tap for the colony |
| Scattered Jasmine | Chapter 1 | Recover Meenakshi Paati's three baskets before the temple order |
| Penalty Practice | Chapter 1 | Score three goals at Kalai Ground to coach Arun |
| Torn Ledger | Chapter 3 | Kamal only: find three ledger pages with Analyze |
| Temple Watch | Chapter 5 | Hold the temple square against two waves |
| Mani's Rematch | Chapter 4 | Kaatu Mani is out on bail and wants another go |

Twelve golden **film reels** are hidden around the city. Walk into one to collect it; the Journal tracks how many you have found.

## The heroes

| | Vijay – *Thalapathy* | Rajinikanth – *Superstar* | Kamal Haasan – *Ulaganayagan* |
|---|---|---|---|
| Style | Fast and agile, long combos, double jump | Heavy hits, armour, cinematic slow motion | Tactical: stealth, takedowns, counters |
| Q ability | **Rush Dash**: blitz through enemies | **Style Time**: the world slows down but he doesn't | **Analyze**: x-ray enemies and reveal evidence |
| R finisher | **Whirlwind Finale** | **Thunder Stomp** | **Pressure Point Chain** |

## Controls

| Key | Action |
|---|---|
| W A S D / mouse | Move / camera |
| Shift / Ctrl | Sprint / walk |
| Space | Jump (Vijay can double jump) |
| C | Crouch (Kamal is silent while crouching) |
| Left click | Combo attack |
| Right click | Heavy attack (Kamal: hold to block; time it to counter) |
| F | Dodge / sway — also cancels the recovery of an attack that has already landed |
| Q | Hero ability |
| R | Finisher (when the special bar is full) |
| E | Interact, talk, or take down an unaware enemy from behind |
| 1 / 2 / 3 | Switch hero (once unlocked) |
| Space / Enter / click | Advance dialogue |
| Esc | Skip cutscene / pause menu |
| F5 / F9 | Quick save / quick load |
| H | Controls overlay |
| Mouse wheel | Camera distance |
| J / Tab | Hero Journal: skills, inventory and shop, side jobs, achievements, stats |
| 4 / 5 / 6 | Use a medu vada / filter coffee / first-aid kit |

### Gamepad (Xbox-style layout; any XInput or DirectInput pad)

| Button | Action |
|---|---|
| Left stick / right stick | Move (push lightly to walk) / camera |
| A / B / X / Y | Jump / dodge / combo attack / heavy attack (Kamal: hold Y to block) |
| RB / LB | Hero ability / interact or takedown |
| RT (hold) / LT | Sprint / finisher |
| L3 / R3 | Crouch / controls overlay |
| D-pad left, up, right | Switch to hero 1, 2 or 3; answer choices |
| D-pad down | Eat a medu vada |
| Start / Back | Pause / Hero Journal |
| In menus | D-pad or stick to move, A to confirm, B to go back, LB / RB to change Journal page |

## Features

- **An explorable city.** Vel Nagar is a 6 × 6 block city with:
  - a flower bazaar and a temple with a gopuram and temple tank;
  - a football ground, a bus depot, a warehouse row, a container yard and the reservoir pump house;
  - residential colonies and enterable interiors (the tea stall and Warehouse 7).
- **A living world:**
  - a day/night cycle and weather (clear, cloudy, rain, storm with lightning);
  - wet roads and water reflections;
  - street lamps that light up at night.
- **People and traffic:**
  - pedestrians who walk, talk, flee danger and cheer;
  - traffic of cars, autos, buses and tankers that brakes, honks and can knock you down.
- **Combat:**
  - combos, heavy attacks, dodges, parry counters, finishers, hit-stop, camera shake and slow motion;
  - dodge-cancelling: once a blow has landed you can roll out of its recovery instead of standing there, and the
    combo string survives the cancel — but the wind-up is still a commitment, so a swing cannot be taken back;
  - breakable crates, pots and barrels that sometimes drop a medu vada.
- **Enemy AI:**
  - sight cones, hearing and suspicion meters, and alerts that spread to nearby enemies;
  - attack tokens, so enemies don't all swing at once, and wind-ups telegraphed both ways: the man flashes red, and
    a rising cue sounds about 470 ms before the blow, so you can hear one coming from off-camera;
  - a brute with armour and a three-phase boss.
- **Stealth and investigation:** crouching, takedowns, clues, documents and a deduction question.
- **Cutscenes:** in-engine, with a letterbox, camera moves and subtitles. Every cutscene can be skipped.
- **Partners:** AI companions fight beside you in the late chapters. Switching heroes swaps places with a partner.
- **Menus:**
  - a 3D main menu with New Game, Continue, Character Selection (free roam as any hero), Story Missions (replay chapters), Settings and Exit;
  - a pause menu, autosave after each chapter, and quick save/load.
- **Progression:** XP and levels, per-hero skill trees, rupees, a tea-stall shop and usable items.
- **Achievements:** 19 of them, kept across save files.
- **Audio:** an original procedural soundtrack in the Mayamalavagowla raga, with reed, drum and plucked-string voices.
  - **A theme per hero**, playing in free roam and previewed in Character Selection: Vijay's is fast and bright over a kanjira,
    Rajini's is a slow swagger on thavil and gong, Kamal's is a restless seven-beat veena figure.

## Performance

The default settings are tuned for integrated graphics such as Intel UHD 620. In **Settings** you can change:

- graphics quality (low / medium / high);
- resolution and fullscreen;
- difficulty, which sets enemy health, damage and senses, how long the parry counters (Easy 260 ms, Normal 160 ms,
  Hard 110 ms), how many of a gang may swing at you at once (2 / 3 / 4) and how long each of them rests after
  swinging;
- mouse sensitivity and invert Y;
- volumes, day length and an FPS counter.

Measured on an Intel Core i5-8350U with UHD 620 graphics, offscreen at medium quality:

```
day       19.1 - 39.3 fps avg   1% low  9.3
night     18.4 - 42.4 fps avg   1% low  9.5
storm     22.2 - 34.4 fps avg   1% low 15.5
menu      61.2 fps avg
```

Those ranges are two passes over the same scene. A 15 W laptop throttles hard, so the same code measures 19 fps on one
pass and 42 on the next; treat the numbers as "playable but not smooth on integrated graphics", not as a benchmark. Set
quality to **Low** if it struggles.

Run it yourself:

```powershell
py -3.12 tools/perf.py
```

## How it feels to play

`tools/playtest.py` plays the game in a real window at real time, pressing keys through the same input path the
keyboard uses, and measures the things a player would complain about. On the same laptop:

```
run                       6.5 m/s, up to speed in 152 ms
sprint                    9.9 m/s
180 degree turn           627 ms
attack press -> swing      29 ms   (one frame)
attack press -> hit       143 ms
attack press -> free      354 ms
mashing the attack key    4.0 hits per second
dodge out of a punch      391 ms if you wait the recovery out, 148 ms if you cancel it
wind-up cue to the blow    471 ms of warning (range 455-482 over 5 blows)
parry, guard up at 150 ms 0 of 6 parried (all blocked)
parry, guard up at 320 ms 6 of 6 parried
free roam                 36-41 fps running the streets
in a fight                25 fps, median frame 38 ms
```

A four-strong street crime, three fights each way, Vijay with no abilities:

```
                           health lost of 140      seconds to clear
mashing attack only        median 28  (0-36)       median 6.3
dodge-cancelling           median  0  (0-12)       median 6.3
```

One fight is noise — a 15 W laptop and a random AI see to that, which is why those are medians of three with the
range beside them. An earlier version of this table quoted a single fight at 64 health lost; that was one unlucky
sample, not a typical one.

The two rows are the point of the dodge-cancel: it does not make the fight faster, it makes it cheaper. The driver
in the second row swings, and when a nearby thug flashes red it cancels the recovery and rolls clear.

The wind-up cue is a rising hiss, 210 ms long, deliberately the opposite contour to the falling *whoosh* of the
swing itself, and pitched down for the heavy blows. It attenuates with distance but does **not** pan, so it tells
you a blow is coming and roughly how close it is, not which side it is on.

The parry rewards timing the guard to the **blow**, not to the wind-up: raise it too early and you block (and take
a sixth of the damage) instead of countering. On Normal the counter window is 160 ms, which on this hardware is
about five frames.

Run it yourself:

```powershell
py -3.12 tools/playtest.py
```

What it cannot measure: the lag between a real keyboard and the engine, and whether any of it is fun. A person still
has to play it.

## Project layout

```
main.py              entry point
game/app.py          window, loading, menu <-> game
game/menu.py         3D main menu
game/gameplay.py     game session hub (player, enemies, missions, free roam, save/load, pause)
game/story.py        the six chapters: scenes, dialogue, objectives
game/sidejobs.py     six side jobs and the hidden film reels
game/progression.py  XP, levels, skills, cash and inventory
game/achievements.py achievements
game/journal.py      the Hero Journal screen
game/uinav.py        keyboard / gamepad navigation for menus
game/missions.py     mission framework (objective steps, runner)
game/cutscene.py     generator-based cutscene director
game/player.py       hero controller and combat
game/enemy.py        enemy AI
game/city.py         procedural city
game/environment.py  sky, sun, weather, lamps, reflections
game/humanoid.py     procedural character rig and animation library
game/audio.py        synthesised music and sound effects
tools/smoke_test.py  offscreen autopilot: every chapter, side job and system
tools/perf.py        frame-rate measurement
tools/playtest.py    plays it in a real window and measures how it handles
tools/portraits.py   renders the heroes to PNG
```

To run the automated play-through:

```powershell
py -3.12 tools/smoke_test.py shots
```
