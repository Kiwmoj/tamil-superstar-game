"""Procedural audio: every sound effect and music loop is synthesised in pure
Python on first launch (cached as WAV in %APPDATA%/Moondru/audio).

Music uses the Mayamalavagowla raga scale with a tanpura-style drone, a
nadaswaram-like reed lead and thavil/tabla-like percussion, so the score has
a South Indian identity without using any existing recording.
"""
import array
import math
import os
import random
import wave

from panda3d.core import Filename

from .settings import cache_dir

SR = 22050
AUDIO_VERSION = 3
TAU = math.tau


# ============================================================ synth core
def silence(sec):
    return [0.0] * int(sec * SR)


def mix_into(out, buf, start, gain=1.0, wrap=False):
    n = len(out)
    if start >= n and not wrap:
        return
    s = start % n if wrap else start
    end = min(n, s + len(buf))
    seg = end - s
    if seg > 0:
        out[s:end] = [a + b * gain for a, b in zip(out[s:end], buf[:seg])]
    if wrap and seg < len(buf):
        rest = buf[seg:]
        m = min(len(rest), n)
        out[0:m] = [a + b * gain for a, b in zip(out[0:m], rest[:m])]


def envelope(n, attack=0.005, release=0.1, hold=None):
    a = max(1, int(attack * SR))
    r = max(1, int(release * SR))
    out = []
    for i in range(n):
        if i < a:
            v = i / a
        elif i > n - r:
            v = max(0.0, (n - i) / r)
        else:
            v = 1.0
        out.append(v)
    return out


def tone(freq, dur, kind="sine", decay=None, vibrato=0.0, vib_rate=5.5, harmonics=None, attack=0.005, release=0.05,
         sweep_to=None):
    n = int(dur * SR)
    out = []
    ph = 0.0
    k = 1.0 / SR
    for i in range(n):
        t = i * k
        f = freq if sweep_to is None else freq + (sweep_to - freq) * (i / n)
        if vibrato:
            f *= 1.0 + vibrato * math.sin(TAU * vib_rate * t) * min(1.0, t * 4)
        ph += f * k
        x = ph % 1.0
        if kind == "sine":
            v = math.sin(TAU * x)
        elif kind == "saw":
            v = 2.0 * x - 1.0
        elif kind == "square":
            v = 1.0 if x < 0.5 else -1.0
        elif kind == "tri":
            v = 4.0 * abs(x - 0.5) - 1.0
        elif kind == "reed":  # nasal double-reed: odd-heavy partials
            v = math.sin(TAU * x) + 0.6 * math.sin(3 * TAU * x) + 0.35 * math.sin(5 * TAU * x) + 0.2 * math.sin(2 * TAU * x)
            v *= 0.45
        elif kind == "pluck":
            v = math.sin(TAU * x) + 0.5 * math.sin(2 * TAU * x) * math.exp(-t * 6) + 0.3 * math.sin(3 * TAU * x) * math.exp(-t * 10)
            v *= 0.6
        else:
            v = math.sin(TAU * x)
        if harmonics:
            for h, a in harmonics:
                v += a * math.sin(TAU * x * h)
        if decay:
            v *= math.exp(-t * decay)
        out.append(v)
    env = envelope(n, attack, release)
    return [a * b for a, b in zip(out, env)]


def noise(dur, seed=1, color="white", decay=None, attack=0.002):
    rnd = random.Random(seed)
    n = int(dur * SR)
    out = []
    b = 0.0
    lp = 0.0
    for i in range(n):
        w = rnd.uniform(-1, 1)
        if color == "brown":
            b = (b + w * 0.06) * 0.995
            v = b * 3.0
        elif color == "pink":
            lp = lp * 0.85 + w * 0.15
            v = lp * 2.5
        else:
            v = w
        if decay:
            v *= math.exp(-(i / SR) * decay)
        out.append(v)
    return [a * b for a, b in zip(out, envelope(n, attack, 0.02))]


def lowpass(buf, k=0.2):
    out = []
    y = 0.0
    for x in buf:
        y += (x - y) * k
        out.append(y)
    return out


def highpass(buf, k=0.2):
    out = []
    y = 0.0
    for x in buf:
        y += (x - y) * k
        out.append(x - y)
    return out


def gain(buf, g):
    return [x * g for x in buf]


def add(*bufs):
    n = max(len(b) for b in bufs)
    out = [0.0] * n
    for b in bufs:
        mix_into(out, b, 0)
    return out


def echo(buf, delay=0.18, fb=0.35, taps=4):
    d = int(delay * SR)
    out = buf + [0.0] * (d * taps)
    for t in range(1, taps + 1):
        mix_into(out, buf, d * t, fb ** t)
    return out


def drum(freq=90, dur=0.35, drop=2.5, noise_amt=0.3, decay=11.0, seed=3):
    n = int(dur * SR)
    out = []
    ph = 0.0
    rnd = random.Random(seed)
    for i in range(n):
        t = i / SR
        f = freq * (1 + drop * math.exp(-t * 40))
        ph += f / SR
        v = math.sin(TAU * ph) * math.exp(-t * decay)
        v += rnd.uniform(-1, 1) * noise_amt * math.exp(-t * 60)
        out.append(v)
    return out


def write_wav(path, buf, normalize=0.9):
    peak = max(1e-6, max(abs(x) for x in buf))
    g = normalize / peak if peak > normalize else 1.0
    data = array.array("h", [int(max(-1.0, min(1.0, x * g)) * 32000) for x in buf])
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


# ================================================================== SFX
def sfx_defs():
    return {
        "punch": lambda: add(gain(lowpass(noise(0.12, 2, decay=40), 0.35), 0.9), gain(drum(85, 0.18, 1.5, 0, 22), 0.9)),
        "punch_heavy": lambda: add(gain(lowpass(noise(0.2, 4, decay=25), 0.3), 0.9), drum(65, 0.32, 2.0, 0.1, 13)),
        "kick": lambda: add(gain(lowpass(noise(0.15, 5, decay=30), 0.4), 0.8), drum(100, 0.22, 1.8, 0.1, 18)),
        "smash": lambda: echo(add(drum(50, 0.6, 3.0, 0.4, 7), gain(lowpass(noise(0.35, 7, decay=12), 0.25), 0.8)), 0.09, 0.25, 3),
        "stick": lambda: add(gain(tone(620, 0.08, "tri", decay=50), 0.7), gain(highpass(noise(0.06, 8, decay=60), 0.5), 0.6),
                             gain(drum(140, 0.12, 1.0, 0.2, 30), 0.6)),
        "whoosh": lambda: _whoosh(0.28, 9),
        "whoosh_big": lambda: _whoosh(0.55, 10, 0.25),
        "block": lambda: add(gain(tone(820, 0.25, decay=18), 0.5), gain(tone(1290, 0.22, decay=22), 0.35),
                             gain(tone(1930, 0.2, decay=28), 0.25), gain(highpass(noise(0.05, 11, decay=80), 0.6), 0.5)),
        "parry": lambda: echo(add(gain(tone(1240, 0.4, decay=10), 0.5), gain(tone(1860, 0.35, decay=12), 0.35),
                                  gain(tone(2480, 0.3, decay=14), 0.2)), 0.07, 0.3, 3),
        "step": lambda: gain(lowpass(noise(0.07, 12, decay=60), 0.25), 0.5),
        "land": lambda: add(gain(lowpass(noise(0.12, 13, decay=35), 0.2), 0.7), gain(drum(70, 0.15, 0.5, 0, 25), 0.6)),
        "jump": lambda: gain(_whoosh(0.18, 14, 0.5), 0.5),
        "stomp": lambda: echo(add(drum(38, 1.4, 2.0, 0.5, 3.2), gain(lowpass(noise(1.0, 15, decay=4), 0.12), 1.2)), 0.15, 0.3, 3),
        "slowmo_in": lambda: echo(add(tone(900, 0.8, "saw", sweep_to=110, decay=2, attack=0.01, release=0.2),
                                      gain(lowpass(noise(0.8, 16, decay=3), 0.05), 1.5)), 0.12, 0.4, 4),
        "slowmo_out": lambda: tone(140, 0.45, "saw", sweep_to=900, decay=3, attack=0.01, release=0.1),
        "alert": lambda: add(tone(660, 0.12, "square", decay=8), gain(silence(0.1) + tone(990, 0.22, "square", decay=8), 1.0)),
        "clue": lambda: add(tone(880, 0.6, decay=6), silence(0.08) + tone(1109, 0.55, decay=6), silence(0.16) + tone(1319, 0.6, decay=6)),
        "heal": lambda: add(tone(523, 0.5, decay=5), silence(0.1) + tone(659, 0.5, decay=5), silence(0.2) + tone(784, 0.7, decay=4)),
        "ui_move": lambda: tone(1400, 0.04, "tri", decay=40),
        "ui_click": lambda: add(tone(900, 0.06, "square", decay=30), silence(0.03) + tone(1350, 0.08, "tri", decay=25)),
        "bell": lambda: _bell(420, 3.5),
        "horn": lambda: gain(add(tone(415, 0.42, "square", release=0.05), tone(523, 0.42, "square", release=0.05)), 0.35),
        "thunder": lambda: echo(lowpass(noise(3.2, 17, "brown", decay=1.1, attack=0.05), 0.08), 0.3, 0.35, 3),
        "break": lambda: add(gain(highpass(noise(0.3, 18, decay=14), 0.3), 0.9), drum(160, 0.2, 1.0, 0.4, 20)),
        "door": lambda: tone(180, 0.6, "saw", vibrato=0.08, vib_rate=11, sweep_to=260, decay=2.5, release=0.1),
        "finisher": lambda: echo(add(drum(45, 1.2, 3.0, 0.6, 3.5), gain(_chord([146.8, 220.0, 293.7, 349.2], 1.6), 0.5)), 0.2, 0.35, 3),
        "cheer": lambda: _crowd(2.6, 19),
        "gasp": lambda: gain(lowpass(noise(0.5, 20, "pink", decay=4), 0.3), 0.6),
        "takedown": lambda: add(gain(drum(75, 0.4, 2.0, 0.2, 9), 0.9), silence(0.25) + gain(lowpass(noise(0.3, 21, decay=12), 0.2), 0.8)),
        "valve": lambda: add(tone(90, 1.4, "saw", vibrato=0.03, vib_rate=8, decay=1.0), gain(lowpass(noise(1.5, 22, decay=1.5), 0.15), 0.8)),
        "splash": lambda: gain(highpass(noise(0.35, 23, decay=10), 0.25), 0.6),
        "mission": lambda: _sting([293.7, 370.0, 440.0, 587.3], 0.16, 1.4),
        "fail": lambda: _sting([293.7, 277.2, 220.0, 146.8], 0.22, 1.2),
        "dash": lambda: add(_whoosh(0.35, 24, 0.35), gain(tone(300, 0.35, "saw", sweep_to=700, decay=6), 0.25)),
        "glasses": lambda: echo(add(gain(tone(2200, 0.15, decay=20), 0.4), silence(0.05) + gain(tone(3300, 0.25, decay=14), 0.3)), 0.1, 0.4, 3),
        "analyze": lambda: echo(add(tone(400, 0.6, "sine", sweep_to=1200, decay=3), gain(tone(800, 0.6, sweep_to=2400, decay=3), 0.3)), 0.11, 0.35, 3),
        "coin": lambda: add(tone(1800, 0.12, decay=25), silence(0.06) + tone(2400, 0.3, decay=14)),
        # The wind-up cue: an indrawn hiss over a rising pair of tones, so a
        # blow from off-camera can be heard as well as seen. It has to rise
        # (the swing's own "whoosh" falls away) and it has to finish inside a
        # 0.32s wind-up, well before the hit it is warning about.
        "windup": lambda: add(gain(highpass(noise(0.2, 25, decay=9, attack=0.04), 0.45), 0.42),
                              gain(tone(300, 0.21, "tri", sweep_to=780, decay=7, attack=0.02), 0.4),
                              gain(tone(600, 0.17, sweep_to=1560, decay=12, attack=0.02), 0.18)),
    }


def _whoosh(dur, seed, k=0.12):
    n = noise(dur, seed)
    m = len(n)
    shaped = [x * math.sin(math.pi * i / m) ** 2 for i, x in enumerate(n)]
    return lowpass(shaped, k)


def _bell(f, dur):
    parts = [(1.0, 1.0, 1.2), (2.0, 0.55, 1.8), (2.76, 0.4, 2.4), (5.4, 0.25, 3.5), (8.9, 0.12, 5)]
    bufs = [gain(tone(f * h, dur, decay=d, attack=0.002, release=0.3), a) for h, a, d in parts]
    return add(*bufs)


def _chord(freqs, dur):
    return add(*[lowpass(tone(f, dur, "saw", vibrato=0.006, attack=0.05, release=0.4, decay=1.2), 0.15) for f in freqs])


def _sting(freqs, step, tail):
    out = silence(step * len(freqs) + tail)
    for i, f in enumerate(freqs):
        mix_into(out, tone(f, tail, "reed", vibrato=0.01, attack=0.01, release=0.3, decay=2.0), int(i * step * SR), 0.6)
        mix_into(out, tone(f / 2, tail, "pluck", decay=3), int(i * step * SR), 0.4)
    return out


def _crowd(dur, seed):
    rnd = random.Random(seed)
    out = gain(lowpass(noise(dur, seed, "pink"), 0.35), 0.5)
    n = len(out)
    out = [x * min(1.0, i / (0.3 * SR)) * min(1.0, (n - i) / (0.8 * SR)) for i, x in enumerate(out)]
    for k in range(18):
        f = rnd.uniform(250, 600)
        st = int(rnd.uniform(0, dur - 0.6) * SR)
        mix_into(out, tone(f, 0.5, "saw", vibrato=0.05, vib_rate=7, sweep_to=f * 1.3, attack=0.05, release=0.2, decay=2), st, 0.06)
    return out


# ================================================================= music
SCALE = [0, 1, 4, 5, 7, 8, 11]  # Mayamalavagowla


def note_freq(tonic, degree, octave=0):
    o, d = divmod(degree, 7)
    semis = SCALE[d] + 12 * (o + octave)
    return tonic * 2 ** (semis / 12)


class Score:
    def __init__(self, bpm, bars, beats=4):
        self.beat = 60.0 / bpm
        self.length = bars * beats * self.beat
        self.out = silence(self.length)
        self.cache = {}

    def at(self, beat):
        return int(beat * self.beat * SR)

    def put(self, key, maker, beat, g=1.0):
        buf = self.cache.get(key)
        if buf is None:
            buf = self.cache[key] = maker()
        mix_into(self.out, buf, self.at(beat), g, wrap=True)


def music_theme():
    """Main theme: heroic nadaswaram melody over drone and thavil."""
    T = 146.83
    s = Score(92, 8)
    for b in range(32):
        s.put(("tan", b % 4), lambda b=b: tone(T * (1.5 if b % 4 == 1 else (2 if b % 4 == 2 else 1)), 1.6, "pluck", decay=2.2, release=0.4),
              b, 0.22)
        s.put("bass", lambda: tone(T / 2, 0.7, "tri", decay=3), b, 0.35 if b % 2 == 0 else 0.15)
        s.put("thavil_lo", lambda: drum(70, 0.4, 1.5, 0.15, 9), b, 0.55 if b % 4 in (0, 2) else 0.3)
        s.put("thavil_hi", lambda: drum(260, 0.12, 0.6, 0.6, 28, seed=5), b + 0.5, 0.25)
        if b % 4 == 3:
            s.put("thavil_hi", lambda: drum(260, 0.12, 0.6, 0.6, 28, seed=5), b + 0.75, 0.2)
    melody = [(0, 4, 1), (1, 5, 0.5), (1.5, 6, 0.5), (2, 7, 1.5), (3.5, 6, 0.5), (4, 5, 1), (5, 4, 1), (6, 2, 1), (7, 4, 1),
              (8, 7, 1), (9, 8, 0.5), (9.5, 9, 0.5), (10, 8, 1.5), (11.5, 7, 0.5), (12, 6, 1), (13, 5, 0.5), (13.5, 4, 0.5), (14, 5, 2),
              (16, 4, 1), (17, 5, 0.5), (17.5, 6, 0.5), (18, 7, 1.5), (19.5, 9, 0.5), (20, 10, 1), (21, 9, 0.5), (21.5, 8, 0.5), (22, 7, 2),
              (24, 9, 1), (25, 8, 0.5), (25.5, 7, 0.5), (26, 6, 1), (27, 5, 1), (28, 4, 1), (29, 2, 0.5), (29.5, 1, 0.5), (30, 0, 2)]
    for beat, deg, dur in melody:
        f = note_freq(T * 2, deg)
        s.put(("mel", deg, dur), lambda f=f, dur=dur: tone(f, dur * s.beat + 0.15, "reed", vibrato=0.012, vib_rate=5.5,
                                                            attack=0.03, release=0.12), beat, 0.42)
    return s.out


def music_action():
    T = 146.83
    s = Score(138, 8)
    for b in range(32):
        s.put("kick", lambda: drum(60, 0.3, 2.5, 0.1, 12), b, 0.8)
        s.put("tabla", lambda: drum(330, 0.14, 0.4, 0.5, 26, seed=9), b + 0.5, 0.35)
        s.put("tabla2", lambda: drum(220, 0.12, 0.5, 0.6, 30, seed=10), b + 0.75, 0.25)
        if b % 2 == 1:
            s.put("snare", lambda: add(gain(highpass(noise(0.18, 31, decay=22), 0.4), 0.8), drum(180, 0.15, 0.5, 0.2, 25)), b, 0.5)
        riff = [0, 0, 7, 0, 5, 4, 1, 0]
        deg = riff[b % 8]
        f = note_freq(T / 2, deg)
        s.put(("bass", deg), lambda f=f: lowpass(tone(f, 0.38, "saw", decay=4), 0.25), b, 0.5)
        s.put(("bass", deg), lambda f=f: lowpass(tone(f, 0.38, "saw", decay=4), 0.25), b + 0.5, 0.35)
    stabs = [(0, [7, 9, 11]), (4, [5, 7, 9]), (8, [4, 6, 8]), (12, [1, 3, 5]), (16, [7, 9, 11]), (20, [8, 10, 12]), (24, [7, 9, 11]), (28, [4, 7, 9])]
    for beat, degs in stabs:
        for d in degs:
            f = note_freq(T, d)
            s.put(("stab", d), lambda f=f: tone(f, 0.5, "reed", decay=4, attack=0.01), beat, 0.25)
            s.put(("stab", d), lambda f=f: tone(f, 0.5, "reed", decay=4, attack=0.01), beat + 1.5, 0.18)
    return s.out


def music_stealth():
    T = 146.83
    s = Score(72, 8)
    for b in range(32):
        s.put("drone", lambda: lowpass(tone(T / 2, 2.2, "saw", attack=0.4, release=0.8), 0.06), b, 0.25 if b % 2 == 0 else 0.0)
        s.put("tick", lambda: highpass(noise(0.05, 41, decay=90), 0.5), b, 0.18)
        s.put("tick", lambda: highpass(noise(0.05, 41, decay=90), 0.5), b + 0.5, 0.08)
        if b % 4 == 0:
            s.put("pulse", lambda: drum(55, 0.6, 1.0, 0.0, 5), b, 0.5)
    for beat, deg in [(0, 4), (3, 5), (6, 1), (8, 0), (12, 4), (15, 5), (18, 8), (20, 7), (24, 4), (26, 5), (28, 1), (30, 0)]:
        f = note_freq(T * 2, deg)
        s.put(("veena", deg), lambda f=f: echo(tone(f, 1.4, "pluck", decay=3, vibrato=0.004), 0.42, 0.35, 3), beat, 0.32)
    return s.out


def music_explore():
    T = 146.83
    s = Score(100, 8)
    for b in range(32):
        s.put(("tan", b % 4), lambda b=b: tone(T * (1.5 if b % 4 == 1 else (2 if b % 4 == 2 else 1)), 1.8, "pluck", decay=2.0, release=0.4),
              b, 0.2)
        if b % 2 == 0:
            s.put("mridangam", lambda: drum(110, 0.3, 1.2, 0.2, 12, seed=7), b, 0.3)
        s.put("mrid_hi", lambda: drum(300, 0.1, 0.5, 0.5, 30, seed=8), b + 0.5, 0.15)
    flute = [(0, 7, 2), (2, 8, 1), (3, 7, 1), (4, 9, 2), (6, 7, 2), (8, 5, 2), (10, 4, 1), (11, 5, 1), (12, 7, 4),
             (16, 9, 2), (18, 10, 1), (19, 9, 1), (20, 8, 2), (22, 7, 2), (24, 5, 2), (26, 4, 1), (27, 2, 1), (28, 4, 4)]
    for beat, deg, dur in flute:
        f = note_freq(T * 2, deg)
        s.put(("fl", deg, dur), lambda f=f, dur=dur: tone(f, dur * s.beat + 0.2, "sine", vibrato=0.01, vib_rate=5,
                                                           harmonics=[(2, 0.15), (3, 0.05)], attack=0.08, release=0.3), beat, 0.32)
    return s.out


def hero_theme_vijay():
    """Thalapathy: fast, bright, driving - kanjira, plucked ostinato, reed hook."""
    T = 164.81
    s = Score(128, 8)
    for b in range(32):
        s.put("kick", lambda: drum(62, 0.26, 2.6, 0.08, 14), b, 0.7)
        s.put("kanjira", lambda: drum(380, 0.1, 0.5, 0.65, 32, seed=12), b + 0.5, 0.3)
        if b % 4 == 2:
            s.put("clap", lambda: gain(highpass(noise(0.12, 33, decay=28), 0.5), 0.9), b, 0.4)
        ost = [0, 4, 7, 4, 5, 4, 2, 4]
        d = ost[b % 8]
        f = note_freq(T, d)
        for off in (0.0, 0.5):
            s.put(("ost", d), lambda f=f: tone(f, 0.34, "pluck", decay=5, release=0.06), b + off, 0.3)
        s.put("bass", lambda b=b: lowpass(tone(note_freq(T / 2, [0, 0, 5, 4][b % 4 // 1 % 4]), 0.45, "saw", decay=4), 0.22),
              b, 0.42)
    hook = [(0, 7, 1), (1, 9, 0.5), (1.5, 7, 0.5), (2, 11, 1), (3, 9, 1), (4, 7, 0.5), (4.5, 5, 0.5), (5, 4, 2),
            (8, 7, 1), (9, 11, 0.5), (9.5, 12, 0.5), (10, 11, 1.5), (11.5, 9, 0.5), (12, 7, 2), (14, 9, 2),
            (16, 4, 1), (17, 5, 0.5), (17.5, 7, 0.5), (18, 9, 2), (20, 11, 1), (21, 9, 1), (22, 7, 2),
            (24, 12, 1), (25, 11, 0.5), (25.5, 9, 0.5), (26, 7, 1), (27, 5, 1), (28, 4, 4)]
    for beat, deg, dur in hook:
        f = note_freq(T * 2, deg)
        s.put(("hk", deg, dur), lambda f=f, dur=dur: tone(f, dur * s.beat + 0.12, "reed", vibrato=0.012, vib_rate=6.5,
                                                          attack=0.015, release=0.1), beat, 0.36)
    return s.out


def hero_theme_rajini():
    """Superstar: slow swagger, huge thavil, low brass-like stabs, a gong."""
    T = 130.81
    s = Score(84, 8)
    for b in range(32):
        s.put("thavil", lambda: drum(58, 0.55, 1.4, 0.18, 7), b, 0.75 if b % 4 == 0 else 0.4)
        if b % 4 in (1, 3):
            s.put("thavil_hi", lambda: drum(240, 0.16, 0.6, 0.55, 22, seed=15), b + 0.5, 0.35)
        s.put("drone", lambda: lowpass(tone(T / 2, 2.6, "saw", attack=0.5, release=1.0), 0.07), b, 0.3 if b % 4 == 0 else 0.0)
    for beat, degs in [(0, [0, 4, 7]), (6, [0, 4, 7]), (8, [5, 8, 11]), (14, [5, 8, 11]),
                       (16, [4, 7, 11]), (22, [4, 7, 11]), (24, [1, 4, 7]), (28, [0, 4, 7])]:
        for d in degs:
            f = note_freq(T, d)
            s.put(("stab", d), lambda f=f: tone(f, 1.1, "reed", decay=2.2, attack=0.02, release=0.3,
                                                harmonics=[(2, 0.3), (3, 0.12)]), beat, 0.26)
    for beat, deg, dur in [(2, 7, 2), (4, 8, 1.5), (10, 11, 2), (12, 8, 2), (18, 7, 2), (20, 11, 1.5),
                           (26, 8, 1), (27, 7, 1), (30, 4, 2)]:
        f = note_freq(T * 2, deg)
        s.put(("lead", deg, dur), lambda f=f, dur=dur: echo(tone(f, dur * s.beat + 0.2, "reed", vibrato=0.016, vib_rate=4.5,
                                                                 attack=0.05, release=0.3), 0.3, 0.25, 2), beat, 0.4)
    for beat in (0, 16):
        s.put("gong", lambda: echo(_bell(196.0, 2.8), 0.5, 0.3, 3), beat, 0.3)
    return s.out


def hero_theme_kamal():
    """Ulaganayagan: restless 7-beat cycle, veena figure, low pulse, no drums on the beat."""
    T = 138.59
    s = Score(96, 8, beats=7)
    for b in range(56):
        c = b % 7
        if c in (0, 3, 5):
            s.put(("mrid", c), lambda c=c: drum(92 if c == 0 else 150, 0.26, 1.4, 0.3, 16, seed=17 + c), b, 0.42)
        if c in (2, 6):
            s.put("ghatam", lambda: drum(300, 0.09, 0.6, 0.7, 34, seed=19), b + 0.5, 0.22)
        if c == 0:
            s.put("pulse", lambda: lowpass(tone(T / 2, 1.6, "tri", attack=0.2, decay=2.5), 0.12), b, 0.3)
    fig = [(0, 4), (1.5, 5), (3, 8), (4, 7), (5.5, 4), (7, 1), (8.5, 4), (10, 5), (11, 7), (12.5, 8), (14, 7),
           (15.5, 5), (17, 4), (18.5, 1), (20, 0), (21, 4), (22.5, 7), (24, 8), (25.5, 11), (27, 8), (28.5, 7),
           (30, 5), (31.5, 4), (33, 1), (35, 4), (36.5, 5), (38, 7), (39.5, 5), (41, 4), (42.5, 1), (44, 0),
           (46, 4), (47.5, 7), (49, 8), (50.5, 7), (52, 5), (53.5, 4), (55, 0)]
    for beat, deg in fig:
        f = note_freq(T * 2, deg)
        s.put(("veena", deg), lambda f=f: echo(tone(f, 1.1, "pluck", decay=3.4, vibrato=0.006), 0.37, 0.3, 3), beat, 0.34)
    return s.out


def music_victory():
    T = 146.83
    out = silence(5.0)
    seq = [(0, 0), (0.18, 4), (0.36, 7), (0.54, 9), (0.9, 7), (1.1, 11), (1.4, 14)]
    for t, d in seq:
        mix_into(out, tone(note_freq(T * 2, d), 2.5 if t > 1.3 else 0.6, "reed", vibrato=0.012, attack=0.02, release=0.4, decay=1.0),
                 int(t * SR), 0.45)
    for t in (0, 0.36, 0.9, 1.4):
        mix_into(out, drum(70, 0.6, 1.5, 0.3, 6), int(t * SR), 0.6)
    mix_into(out, _crowd(3.0, 77), int(1.4 * SR), 0.6)
    return out


def ambience_rain():
    n = noise(4.0, 51, "pink")
    n = add(gain(highpass(n, 0.3), 0.6), gain(lowpass(noise(4.0, 52), 0.5), 0.3))
    return _loopify(n)


def ambience_city():
    rnd = random.Random(61)
    out = gain(lowpass(noise(10.0, 62, "brown"), 0.2), 0.5)
    for k in range(7):
        st = int(rnd.uniform(0, 9.0) * SR)
        f = rnd.choice([415, 466, 523, 380])
        mix_into(out, gain(tone(f, rnd.uniform(0.2, 0.5), "square", release=0.05), 0.04), st)
    for k in range(5):
        st = int(rnd.uniform(0, 9.0) * SR)
        mix_into(out, gain(tone(rnd.uniform(1800, 2600), 0.15, decay=8, vibrato=0.05, vib_rate=20), 0.05), st)  # birds
    return _loopify(out)


def ambience_water():
    return _loopify(add(gain(lowpass(noise(3.0, 71), 0.12), 0.8), gain(highpass(noise(3.0, 72, "pink"), 0.4), 0.3)))


def _loopify(buf, fade=0.5):
    f = int(fade * SR)
    out = buf[:-f]
    for i in range(f):
        a = i / f
        out[i] = out[i] * a + buf[len(buf) - f + i] * (1 - a)
    return out


MUSIC = {"theme": music_theme, "action": music_action, "stealth": music_stealth, "explore": music_explore,
         "victory": music_victory, "hero_vijay": hero_theme_vijay, "hero_rajini": hero_theme_rajini,
         "hero_kamal": hero_theme_kamal}
AMBIENCE = {"rain": ambience_rain, "city": ambience_city, "water": ambience_water}


# =============================================================== manager
class AudioManager:
    POOL = 3

    def __init__(self, base, settings):
        self.base = base
        self.settings = settings
        self.dir = os.path.join(cache_dir(), "audio")
        os.makedirs(self.dir, exist_ok=True)
        self.sfx = {}
        self.music = {}
        self.amb = {}
        self.current_music = None
        self.fading = []
        self.amb_targets = {}
        self.music_rate = 1.0
        self.listener = None

    def missing(self):
        names = list(sfx_defs().keys()) + ["m_" + k for k in MUSIC] + ["a_" + k for k in AMBIENCE]
        return [n for n in names if not os.path.exists(self._path(n))]

    def _path(self, name):
        return os.path.join(self.dir, f"{name}_v{AUDIO_VERSION}.wav")

    def generate(self, progress=None):
        """Synthesise any missing files. progress(i, total, name) is called between files."""
        todo = self.missing()
        defs = sfx_defs()
        for i, name in enumerate(todo):
            if progress:
                progress(i, len(todo), name)
            if name.startswith("m_"):
                buf = MUSIC[name[2:]]()
            elif name.startswith("a_"):
                buf = AMBIENCE[name[2:]]()
            else:
                buf = defs[name]()
            write_wav(self._path(name), buf)
        return len(todo)

    def load(self):
        loader = self.base.loader
        for name in sfx_defs().keys():
            fn = Filename.fromOsSpecific(self._path(name)).getFullpath()
            self.sfx[name] = [loader.loadSfx(fn) for _ in range(self.POOL)]
        for name in MUSIC:
            m = loader.loadMusic(Filename.fromOsSpecific(self._path("m_" + name)).getFullpath())
            m.setLoop(name != "victory")
            self.music[name] = m
        for name in AMBIENCE:
            a = loader.loadSfx(Filename.fromOsSpecific(self._path("a_" + name)).getFullpath())
            a.setLoop(True)
            a.setVolume(0)
            self.amb[name] = a
        self.base.taskMgr.add(self._task, "audio_task", sort=60)

    # ---------------------------------------------------------- playback
    def _vol(self, kind):
        s = self.settings
        return s["master_volume"] * (s["music_volume"] if kind == "music" else s["sfx_volume"])

    def play(self, name, volume=1.0, rate=1.0, pos=None, max_dist=45.0):
        pool = self.sfx.get(name)
        if not pool:
            return
        v = volume * self._vol("sfx")
        if pos is not None:
            cam = self.base.camera.getPos(self.base.render)
            d = (cam - pos).length() if hasattr(pos, "x") else math.dist((cam.x, cam.y, cam.z), pos)
            if d > max_dist:
                return
            v *= max(0.0, 1.0 - d / max_dist) ** 1.5
        if v <= 0.01:
            return
        snd = None
        for s in pool:
            if s.status() != s.PLAYING:
                snd = s
                break
        if snd is None:
            snd = pool[0]
            snd.stop()
        snd.setVolume(v)
        snd.setPlayRate(rate)
        snd.play()

    def play_music(self, name, fade=1.5):
        m = self.music.get(name)
        if m is None or name == self.current_music:
            return
        if self.current_music:
            old = self.music[self.current_music]
            self.fading.append([old, old.getVolume(), fade, fade])
        self.current_music = name
        m.setVolume(0.0)
        m.setPlayRate(self.music_rate)
        m.play()
        self.fading.append([m, -1.0, fade, fade])

    def stop_music(self, fade=1.5):
        if self.current_music:
            old = self.music[self.current_music]
            self.fading.append([old, old.getVolume(), fade, fade])
        self.current_music = None

    def set_ambience(self, name, volume):
        self.amb_targets[name] = volume

    def set_music_rate(self, rate):
        self.music_rate = rate
        if self.current_music:
            self.music[self.current_music].setPlayRate(rate)

    def _task(self, task):
        dt = self.base.clock.getDt()
        keep = []
        target = self._vol("music")
        for f in self.fading:
            snd, start, total, left = f
            left -= dt
            f[3] = left
            k = max(0.0, left / total)
            if start < 0:  # fade in
                snd.setVolume(target * (1 - k))
            else:
                snd.setVolume(start * k)
                if left <= 0:
                    snd.stop()
            if left > 0:
                keep.append(f)
        self.fading = keep
        if self.current_music and not any(f[0] is self.music[self.current_music] for f in self.fading):
            self.music[self.current_music].setVolume(target)
        sv = self._vol("sfx")
        for name, snd in self.amb.items():
            tv = self.amb_targets.get(name, 0.0) * sv
            cv = snd.getVolume()
            nv = cv + (tv - cv) * min(1.0, dt * 1.5)
            if nv > 0.005:
                if snd.status() != snd.PLAYING:
                    snd.play()
                snd.setVolume(nv)
            elif snd.status() == snd.PLAYING:
                snd.stop()
        return task.cont
