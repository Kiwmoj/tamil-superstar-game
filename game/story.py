"""MOONDRU - original story: six missions, three heroes, one city.

Vel Nagar is in the grip of a drought. Neelan Varadhan's Karuntheal
("Black Scorpion") syndicate has secretly shut the reservoir's main valve and
sells the city's own water back to it from tankers. A football coach, a
retired bus conductor and a retired forensic investigator each find one
thread of the scheme - and finally pull it together.

All dialogue and events here are written for this game.
"""
from panda3d.core import Vec3

from .interactables import Captive, Clue, Gate, Switch, Valve
from .missions import Boss, Choice, Defeat, Do, GoTo, Pause, Scene, Trigger, Use, Waves


def P(s, key, dx=0.0, dy=0.0, dz=0.0):
    v = s.spot(key, dx, dy)
    return (v.x, v.y, v.z + dz)


def E(kind, key, dx, dy, h=0.0, **kw):
    d = dict(kind=kind, at=(key, dx, dy), h=h)
    d.update(kw)
    return d


def front_of(actor, dist=2.4, height=1.7, side=0.0):
    f = actor.forward()
    r = Vec3(f.y, -f.x, 0)
    p = actor.pos + f * dist + r * side
    return (p.x, p.y, actor.pos.z + height), (actor.pos.x, actor.pos.y, actor.pos.z + 1.5)


# =========================================================== Mission 1
def build_m1(s):
    def intro(cs):
        s = cs.s
        if s.new_game:
            s.hud.set_fade(1.0)
            cs.time(6.6)
            cs.music("theme")
            cs.fade(0.0, 0.5)
            cs.shot(P(s, "block_2_2", -70, -120, 70), P(s, "block_2_2", 0, 0, 15), 50,
                    to_pos=P(s, "block_2_2", -25, -85, 30), to_look=P(s, "block_2_2", 0, 0, 22), dur=16)
            yield cs.say("narrator", "Vel Nagar. Temple bells at dawn, jasmine in the bazaar, filter coffee on every corner.")
            yield cs.say("narrator", "This summer, the taps ran dry. The reservoir is empty - or so the city is told.")
            cs.shot(P(s, "block_3_2", -2, -40, 4), P(s, "block_3_2", 0, 0, -1), 55, to_pos=P(s, "block_3_2", 2, -30, 6), dur=10)
            yield cs.say("narrator", "Yet every night, the tankers of the Karuntheal - the Black Scorpion syndicate - roll out full...")
            yield cs.say("narrator", "...and sell Vel Nagar's own water back to it, one pot at a time.")
            yield cs.say("narrator", "Three people are about to notice.")
            yield cs.title("MOONDRU", "Legends of Vel Nagar", (1, 0.8, 0.3), 3.5)
            yield cs.fade(1.0, 1.5)
            cs.time(8.4)
            cs.fade(0.0, 1.0)
        cs.music("explore")
        cs.spawn("arun", "arun", P(s, "ground_center", 2.0, 3.0), 160)
        cs.place("player", P(s, "ground_center", -1.5, -2.5), 20)
        cs.shot(P(s, "ground_center", 7, -9, 2.4), P(s, "ground_center", 0, 0, 1.2), 50,
                to_pos=P(s, "ground_center", 4, -6, 1.8), dur=8)
        cs.anim("arun", "victory")
        yield cs.say("arun", "Anna, watch! This time I'll curve it into the top corner - just like you!")
        cs.anim("player", "talk")
        yield cs.say("vijay", "Curve comes later, Arun. First - eyes up. See the whole field before the ball does.")
        cs.anim("arun", "point")
        cs.face("arun", P(s, "market_gate"))
        yield cs.say("arun", "Anna... the Scorpion-band fellows are at the flower bazaar again. Meenakshi Paati's stall!")
        pos, look = front_of(s.player, 2.3, 1.7)
        cs.shot(pos, look, 40)
        cs.face("player", P(s, "market_gate"))
        yield cs.say("vijay", "Keep the ball warm. I'll be back before you finish your water.")
        yield cs.title("VIJAY", "THALAPATHY  -  Coach of Kalai Ground", (0.35, 0.65, 1.0))

    def spawn_market(s):
        s.spawn_story_npc("meenakshi", "meenakshi", P(s, "market_gate", 3.0, 1.0), 200)
        for i, (dx, dy, h) in enumerate([(1.5, -1.5, 20), (4.5, -2.0, 60), (-1.0, -3.0, 0), (6.0, 0.5, 100), (-2.5, -0.5, -40)]):
            s.spawn_enemy(E("thug", "market_gate", dx, dy, h, name="leader" if i == 0 else None), "m1")
        s.traffic.clear_area(s.spot("market_gate"), 40)

    def scene_market(cs):
        s = cs.s
        cs.anim("meenakshi", "cower", 0.5)
        cs.shot(P(s, "market_gate", 9, -6, 2.2), P(s, "market_gate", 2.5, 0, 1.2), 50, to_pos=P(s, "market_gate", 7, -4, 2.0), dur=6)
        cs.anim("leader", "taunt")
        yield cs.say("thug", "Paati, protection fee went up. Water is expensive these days, no?")
        yield cs.say("meenakshi", "I sell jasmine, not water! Where will I find five hundred rupees?")
        cs.place("player", P(s, "market_gate", -3, -9), 0)
        cs.shot(P(s, "market_gate", -6, -4, 1.6), P(s, "market_gate", -3, -8, 1.4), 45)
        yield cs.walk("player", P(s, "market_gate", -2.5, -5.5), 2.4)
        yield cs.say("vijay", "Put the garlands down, machan. Nobody on this street owes you anything.")
        cs.face("leader", "player")
        cs.shot(P(s, "market_gate", 0, -5, 1.5), P(s, "market_gate", 1.5, -1.5, 1.6), 45)
        yield cs.say("thug", "Oho, the football coach! Boys - let's teach him a new game.")
        yield cs.say("vijay", "Good. I love teaching.")

    def scene_paati(cs):
        s = cs.s
        m = s.story_actor("meenakshi")
        pos, look = front_of(m, 3.0, 1.6, 1.0)
        cs.shot(pos, look, 45)
        cs.face("player", "meenakshi")
        cs.face("meenakshi", "player")
        cs.anim("meenakshi", "talk")
        yield cs.say("meenakshi", "Bless you, kanna. They took Selvi's tea-stall money too, the brutes.")
        yield cs.say("meenakshi", "And they keep boasting it all goes to 'the depot'. Something is rotten at the bus depot.")
        cs.anim("player", "think")
        yield cs.say("vijay", "The bus depot... Then somebody should go and take a look.")

    def outro(cs):
        s = cs.s
        p = s.player
        pos, look = front_of(p, 3.2, 1.9, -1.2)
        cs.shot(pos, look, 50, to_pos=(pos[0], pos[1], pos[2] + 3), dur=4)
        cs.anim("player", "victory")
        cs.sfx("cheer", 0.6)
        s.crowd.cheer_all(p.pos, 30)
        yield cs.wait(2.5)

    return dict(intro=intro, outro=outro, steps=[
        GoTo(at=("market_gate", -1, -6), radius=7, text="Get to Pookadai Bazaar - the flower market"),
        Do(fn=spawn_market),
        Scene(script=scene_market),
        Do(fn=lambda s: s.tutorial("combat")),
        Defeat(existing="m1", text="Drive the Scorpion thugs out of the bazaar"),
        Use(make=lambda s: Trigger(s, s.story_actor("meenakshi").pos, "talk_paati", "Talk to Meenakshi Paati",
                                   follow=s.story_actor("meenakshi")), text="Check on Meenakshi Paati"),
        Scene(script=scene_paati),
    ])


# =========================================================== Mission 2
def build_m2(s):
    def intro(cs):
        s = cs.s
        cs.music("stealth")
        cs.spawn("driver", "driver", P(s, "depot_entry", 0, 7), 180)
        cs.anim("driver", "cower", 0.4)
        cs.place("player", P(s, "depot_entry", 2, 17), 180)
        cs.shot(P(s, "depot_entry", 8, -2, 2.0), P(s, "depot_entry", 0, 6, 1.2), 50, to_pos=P(s, "depot_entry", 6, 0, 2.5), dur=7)
        cs.anim("thugA", "taunt")
        yield cs.say("thug", "Forty drums from the city mains by midnight, Murugesan. Or your bus 'catches fire'.")
        yield cs.say("driver", "Those pipes feed the whole colony! The children have nothing to drink!")
        cs.anim("thugA", "thug_punch")
        yield cs.wait(0.8)
        # entrance: boots, slow walk, sunglasses
        cs.music("theme")
        cs.slowmo(0.45, 6.0)
        cs.sfx("slowmo_in", 0.8)
        p = s.player
        cs.shot(P(s, "depot_entry", 2.6, 11, 0.35), P(s, "depot_entry", 2, 17, 0.6), 45,
                to_look=P(s, "depot_entry", 2, 15, 1.6), dur=4)
        cs.walk("player", P(s, "depot_entry", 2, 12), 1.5, wait=False)
        yield cs.wait(3.0)
        cs.anim("player", "glasses", 1.0)
        cs.sfx("glasses", 0.9)
        pos, look = front_of(p, 2.0, 1.75)
        cs.shot(pos, look, 35)
        yield cs.wait(2.2)
        yield cs.title("RAJINIKANTH", "SUPERSTAR  -  Retired conductor, Route 21", (1.0, 0.8, 0.25))
        cs.slowmo(1.0, 0.0)
        cs.shot(P(s, "depot_entry", -3, 8, 1.8), P(s, "depot_entry", 2, 12, 1.6), 45)
        yield cs.say("driver", "Thalaivare! They're filling drums from the city mains - and forcing us to drive the tankers!")
        yield cs.say("rajini", "Twenty-eight years I punched tickets on Route 21. Nobody ever rode without paying.")
        yield cs.say("rajini", "Today... all of you pay.")

    def spawn_wave(s):
        for i, (dx, dy, h) in enumerate([(-2, 5, 0), (2, 4, 30), (4.5, 7, 90), (-4, 8, -60), (0, 2, 0), (6, 3, 120)]):
            kind = "stick" if i % 2 else "thug"
            s.spawn_enemy(E(kind, "depot_entry", dx, dy, h, name="thugA" if i == 0 else None), "m2a")

    def scene_mani(cs):
        s = cs.s
        mani = s.story_actor("mani")
        cs.shot(P(s, "depot_entry", -8, 4, 1.6), P(s, "depot_entry", 10, 12, 1.8), 45)
        cs.walk("mani", P(s, "depot_entry", 6, 9), 1.8, wait=False)
        yield cs.say("mani", "Old man, you're from another era. Your style expired with the ticket machines.")
        p = s.player
        pos, look = front_of(p, 2.2, 1.7, 0.6)
        cs.shot(pos, look, 40)
        cs.anim("player", "hair_flick")
        yield cs.say("rajini", "Style doesn't retire, thambi. Only bad habits do.")
        yield cs.say("rajini", "(Q) - Let me show you how time stops.")

    def outro(cs):
        s = cs.s
        p = s.player
        pos, look = front_of(p, 2.6, 1.7, 0.8)
        cs.shot(pos, look, 40)
        cs.anim("player", "think")
        yield cs.say("rajini", "Warehouse Seven... signed 'N.V.'")
        cs.anim("player", "glasses")
        cs.sfx("glasses", 0.8)
        yield cs.say("rajini", "Someone in this city thinks the water belongs to him. Interesting.")

    return dict(setup=spawn_wave, intro=intro, outro=outro, steps=[
        Do(fn=lambda s: s.tutorial("rajini")),
        Defeat(existing="m2a", text="Clear the Scorpion gang out of the depot"),
        Do(fn=lambda s: s.spawn_enemy(E("brute", "depot_entry", 14, 12, 120, name="mani"), "m2b")),
        Scene(script=scene_mani),
        Do(fn=lambda s: [s.spawn_enemy(E("stick", "depot_entry", 10 + k * 2, 6, 120), "m2b") for k in range(2)]),
        Defeat(existing="m2b", text="Defeat Kaatu Mani and his men"),
        Use(make=lambda s: Clue(s, P(s, "depot_office", 0, 0.6, 1.0), "slip", "Shipping slip",
                                "LOAD 40 DRUMS - CITY MAINS, VAIGAI COLONY\nDELIVER: WAREHOUSE 7, NIGHT SHIFT\nPayment on delivery.\n\n- N.V.",
                                prompt="Read the shipping slip"), text="Search the depot office"),
    ])


# =========================================================== Mission 3
def build_m3(s):
    W = "warehouse_center"

    def intro(cs):
        s = cs.s
        cs.music("stealth")
        tea = s.spot("teashop_counter")
        cs.spawn("selvi", "selvi", (tea.x - 0.5, tea.y + 1.6, 0), 180)
        cs.place("player", P(s, "teashop_inside", 1.5, 2.0), 160)
        cs.shot(P(s, "teashop_inside", -2.5, 0.5, 2.2), P(s, "teashop_inside", 1.5, 2.5, 1.3), 55,
                to_pos=P(s, "teashop_inside", -1.5, 1.0, 1.9), dur=8)
        cs.anim("player", "drink")
        yield cs.say("selvi", "Sir, you've been staring at that tanker for an hour. The tea has gone cold twice.")
        cs.anim("player", "think")
        yield cs.say("kamal", "It came in with its tyres sitting low, Selvi. It left riding high.")
        yield cs.say("kamal", "Water doesn't vanish. It moves. And anything that moves leaves a trail.")
        pos, look = front_of(s.player, 2.0, 1.7)
        cs.shot(pos, look, 38)
        yield cs.title("KAMAL HAASAN", "ULAGANAYAGAN  -  Retired forensic investigator", (0.5, 1.0, 0.6))
        yield cs.say("kamal", "Warehouse Row. Let's see who's been writing this story.")
        yield cs.fade(1.0, 1.2)
        cs.place("player", P(s, "block_4_1", 31, 22), 200)
        s.camera.yaw = 200
        cs.shot(P(s, "block_4_1", 36, 30, 6), P(s, "block_4_1", 10, 0, 2), 55)
        cs.fade(0.0, 1.0)
        yield cs.title("WAREHOUSE ROW", "11:40 PM", (0.8, 0.9, 1.0), 2.4)

    def guards(s):
        specs = [
            E("guard", W, -10, 6, 90, patrol=[(W, -10, 6), (W, 7, 6), (W, 7, 11), (W, -9, 11)]),
            E("guard", W, 0, -11, 180),
            E("guard", W, 19.5, -18, 0, patrol=[(W, 19.5, -18), (W, 19.5, 11)]),
            E("guard", W, -14, -23, 90, patrol=[(W, -14, -23), (W, 12, -23)]),
            E("guard", W, 14.5, 10.5, 200),
            E("thug", W, -6, -7, 270, patrol=[(W, -6, -6.5), (W, 6, -6.5)]),
        ]
        for sp in specs:
            s.spawn_enemy(sp, "m3")
        s.tutorial("kamal")

    def alarm(s):
        s.hud.toast("ALARM! Reinforcements at the gate - fight or vanish into the dark.", 3.0, (1, 0.5, 0.4, 1))
        for k in range(3):
            e = s.spawn_enemy(E("stick", "warehouse_gate", -2 + k * 2, 4, 0), "m3_alarm")
            e.become_alert(silent=True, spread=False)

    def clues(s):
        return [
            Clue(s, P(s, "clue_ledger"), "clue_ledger", "Ledger",
                 "Pages of tanker runs, every one marked 'Reservoir - PH Gate 2'.\nPrices: 40 rupees a pot in Vaigai Colony, 60 in the bazaar.\n"
                 "The totals are signed 'N.V.'"),
            Clue(s, P(s, "clue_key"), "clue_key", "Valve key",
                 "A heavy brass key stamped 'VNMC PUMP HOUSE - MAIN VALVE'.\nThe municipal seal has been filed off."),
            Clue(s, P(s, "clue_photo"), "clue_photo", "Photograph",
                 "The reservoir pump house at night. Someone has circled the valve hall in red ink\nand written: 'Keep it shut until the rains.'"),
        ]

    def outro(cs):
        s = cs.s
        p = s.player
        pos, look = front_of(p, 2.4, 1.7, 0.7)
        cs.shot(pos, look, 40)
        cs.anim("player", "think")
        yield cs.say("kamal", "They didn't steal the reservoir's water. They locked it in - and sold the key's worth.")
        yield cs.say("kamal", "One man can't open that pump house. Not alone, not with a gate full of Scorpions.")

    return dict(intro=intro, outro=outro, steps=[
        Do(fn=guards),
        GoTo(at=("warehouse_side", 0, 0), radius=3.5, text="Slip into Warehouse Row unseen - crouch with C"),
        Use(make=clues, text="Find the evidence in Warehouse 7 (Q: Analyze)", hide_marker=True, on_alert=alarm),
        Choice(question="Where is the city's water really being held?",
               options=["Under the Temple Tank steps - drums hidden in the water",
                        "The Reservoir Pump House - the main valve has been shut",
                        "Inside the buses at the depot"],
               answer=1,
               right=("Kamal Haasan", "The key, the ledger, the photograph... the pump house. They shut the main valve.", (0.5, 1.0, 0.6)),
               wrong=("Kamal Haasan", "No... the evidence doesn't say that. Look again.", (0.5, 1.0, 0.6))),
        GoTo(at=("warehouse_gate", 0, -10), radius=6, text="Get out of Warehouse Row"),
    ])


# =========================================================== Mission 4
def build_m4(s):
    C = "block_0_4"

    def intro(cs):
        s = cs.s
        cs.music("stealth")
        cs.place("player", P(s, "ground_center", -4, -2), 90)
        cs.shot(P(s, "ground_center", -10, 4, 2.0), P(s, "ground_center", -4, -2, 1.2), 50,
                to_pos=P(s, "ground_center", -8, 2, 1.7), dur=6)
        yield cs.say("vijay", "Arun? ...ARUN!")
        cs.anim("player", "think")
        yield cs.say("caller", "Your star player kicked a ball through our tanker's windscreen, coach.")
        yield cs.say("caller", "Come to Vaigai Colony. Alone. If you want him playing football again.")
        pos, look = front_of(s.player, 2.0, 1.7)
        cs.shot(pos, look, 40)
        yield cs.say("vijay", "You picked the wrong team to play against.")

    def setup(s):
        s.spawn_story_npc("arun", "arun", P(s, C, 0, 0), 0, pose="cower")
        spots = [(-5, -4, 30), (4, -5, -30), (6, 3, 120), (-6, 4, 200), (0, -8, 0), (3, 7, 180), (-3, 9, 160)]
        for i, (dx, dy, h) in enumerate(spots):
            s.spawn_enemy(E("stick" if i % 2 == 0 else "thug", C, dx, dy, h), "m4")

    def scene_kamal(cs):
        s = cs.s
        p = s.player
        cs.spawn("kamal", "kamal", P(s, C, 0, -16), 0)
        cs.shot(P(s, C, 5, -3, 1.8), P(s, C, 0, -10, 1.4), 45)
        cs.face("player", P(s, C, 0, -14))
        cs.anim("player", "block")
        yield cs.walk("kamal", P(s, C, 0, -4.5), 1.6)
        yield cs.say("kamal", "Easy, coach. If I wanted to hit you, you'd already be admiring the stars.")
        yield cs.say("vijay", "Who are you? You were following them too.")
        cs.anim("kamal", "think")
        yield cs.say("kamal", "Someone who reads ledgers. These boys work for the man choking this city's water. Neelan Varadhan.")
        yield cs.say("vijay", "The contractor? He cuts the ribbon at every temple festival.")
        yield cs.say("kamal", "He cuts ribbons... and pipelines.")
        cs.shot(P(s, C, -4, -9, 1.7), P(s, C, 0, -3, 1.4), 45)
        yield cs.say("kamal", "Tomorrow night. Kandaswamy temple square. Bring that temper - we will need it.")
        yield cs.walk("kamal", P(s, C, 0, -18), 2.0)

    return dict(intro=intro, steps=[
        Do(fn=setup),
        GoTo(at=(C, 0, -14), radius=8, text="Find Arun in Vaigai Colony"),
        Defeat(existing="m4", text="Take down Arun's kidnappers"),
        Use(make=lambda s: Captive(s, s.story_actor("arun"), "free_arun", "Untie Arun"), text="Free Arun"),
        Scene(script=scene_kamal),
    ])


# =========================================================== Mission 5
def build_m5(s):
    T = "temple_center"

    def intro(cs):
        s = cs.s
        cs.music("stealth")
        cs.spawn("priest", "priest", P(s, "bell", 2.5, -1.0), 200)
        cs.place("player", P(s, "bell", -1.0, -1.5), 180)
        cs.shot(P(s, "temple_center", 0, -16, 6), P(s, "bell", 0, 0, 3), 55, to_pos=P(s, "temple_center", 0, -10, 3), dur=7)
        yield cs.say("priest", "The festival pandal is ready... if the Scorpions let it stand.")
        cs.anim("player", "interact")
        cs.sfx("bell", 1.0)
        yield cs.wait(1.0)
        cs.walk("thugA", P(s, T, 0, -3), 2.0, wait=False)
        cs.shot(P(s, T, -6, 2, 1.7), P(s, T, 0, -5, 1.5), 45)
        yield cs.say("thug", "Old man, ringing bells won't bring the rain.")
        pos, look = front_of(s.player, 2.2, 1.7)
        cs.shot(pos, look, 40)
        cs.sfx("thunder", 0.8)
        cs.shake(0.3)
        yield cs.say("rajini", "Bells don't bring rain, thambi. They wake people up.")

    def w(n, kinds, key=T, dy=-7):
        out = []
        for k in range(n):
            dx = -6 + k * (12.0 / max(1, n - 1))
            out.append(E(kinds[k % len(kinds)], key, dx, dy - (k % 2) * 2, 0, name="thugA" if (k == 0 and dy == -9) else None))
        return out

    def first(s):
        for sp in w(5, ["thug", "stick"], dy=-9):
            s.spawn_enemy(sp, "m5a")

    def scene_three(cs):
        s = cs.s
        p = s.player
        cs.music("action")
        cs.shot(P(s, T, 9, -4, 3.5), P(s, T, 0, -2, 1.2), 55, to_pos=P(s, T, 7, -2, 2.2), dur=4)
        yield cs.say("thug", "Surround him! He's alone!")
        cs.spawn("vijay", "vijay", P(s, T, -9, -12), 40)
        cs.anim("vijay", "flying_kick")
        cs.sfx("kick", 1.0)
        cs.shake(0.4)
        yield cs.walk("vijay", P(s, T, -3, -2), 6.0)
        cs.shot(P(s, T, -5, 2, 1.6), P(s, T, -3, -2, 1.5), 45)
        yield cs.say("vijay", "Sir! Saved some for you.")
        cs.anim("player", "hair_flick")
        yield cs.say("rajini", "Saved some for ME? Kanna, I was still warming up.")
        cs.spawn("kamal", "kamal", P(s, "temple_gate", 0, 2), 0)
        cs.shot(P(s, "temple_gate", 3, 8, 1.7), P(s, "temple_gate", 0, 3, 1.5), 45)
        yield cs.walk("kamal", P(s, T, 3, -4), 2.4)
        yield cs.say("kamal", "Introductions later, gentlemen. A dozen of them, three of us.")
        cs.shot(P(s, T, 0, 4, 2.0), P(s, T, 0, -2, 1.6), 50, to_pos=P(s, T, 0, 6, 3.0), dur=4)
        yield cs.say("rajini", "Then it's unfair... for them.")
        yield cs.title("MOONDRU", "Three heroes. One city.  (Press 1 / 2 / 3 to switch)", (1, 0.8, 0.3), 3.2)

    def outro(cs):
        s = cs.s
        cs.weather("rain")
        cs.spawn("vijay", "vijay", P(s, "bell", -2.5, -3), 160)
        cs.spawn("kamal", "kamal", P(s, "bell", 2.5, -3), 200)
        cs.spawn("rajini_c", "rajini", P(s, "bell", 0, -2), 180)
        s.player.np.hide()
        cs.shot(P(s, "bell", 0, -9, 2.0), P(s, "bell", 0, -2, 1.5), 45, to_pos=P(s, "bell", 0, -7, 1.7), dur=8)
        cs.anim("kamal", "talk")
        yield cs.say("kamal", "Neelan's pump house. Alarm panels on the walls, guards at the gate, Neelan himself in the valve hall.")
        cs.anim("vijay", "victory")
        yield cs.say("vijay", "I'll take the gate.")
        cs.anim("rajini_c", "glasses")
        yield cs.say("rajini", "Then I'll take Neelan.")
        yield cs.say("kamal", "And I'll make sure nobody rings that alarm. At dawn, Vel Nagar gets its water back.")
        s.player.np.show()

    return dict(setup=first, intro=intro, outro=outro, steps=[
        Defeat(existing="m5a", text="Defend the temple square"),
        Waves(waves=[[E("thug", T, -5, -10, 0), E("stick", T, 5, -10, 0), E("brute", "temple_gate", 0, 3, 0),
                      E("thug", T, 8, -4, 0), E("stick", T, -8, -4, 0)]], text="Hold the square against the storm"),
        Scene(script=scene_three),
        Do(fn=lambda s: (s.set_switch(True), s.spawn_companions(), s.tutorial("switch"))),
        Waves(waves=[[E("thug", T, -6, -9, 0), E("stick", T, -2, -11, 0), E("stick", T, 2, -11, 0), E("thug", T, 6, -9, 0),
                      E("guard", T, -9, -3, 0), E("guard", T, 9, -3, 0)],
                     [E("brute", "temple_gate", 0, 3, 0), E("stick", T, -7, -8, 0), E("stick", T, 7, -8, 0), E("thug", T, 0, -12, 0)]],
              text="Fight together - switch heroes with 1 / 2 / 3"),
        Do(fn=lambda s: s.remove_companions()),
    ])


# =========================================================== Mission 6
def build_m6(s):
    Y = "pump_yard"

    def intro(cs):
        s = cs.s
        cs.music("stealth")
        cs.spawn("vijay", "vijay", P(s, "pump_gate_out", -2, -3), 90, keep=True)
        cs.spawn("rajini_c", "rajini", P(s, "pump_gate_out", -2, 2), 90, keep=True)
        cs.place("player", P(s, "pump_breach", 0, -1.5), 0)
        cs.shot(P(s, "pump_gate_out", -9, 0, 2.5), P(s, "pump_gate", 2, 0, 3), 50, to_pos=P(s, "pump_gate_out", -7, 0, 2.0), dur=7)
        yield cs.say("narrator", "The Reservoir Pump House. 3:40 AM.")
        cs.anim("rajini_c", "glasses")
        yield cs.say("rajini", "We wait for the gate. Professor, the floor is yours.")
        pos, look = front_of(s.player, 2.4, 1.6)
        cs.shot(pos, look, 45)
        yield cs.say("kamal", "Through the storm drain. Two alarm panels - and not a sound.")

    def guards(s):
        specs = [
            E("guard", Y, 0, -12, 0, patrol=[(Y, 0, -12), (Y, 14, -12)]),
            E("guard", Y, 10, 16, 180, patrol=[(Y, 8, 16), (Y, 24, 16)]),
            E("guard", Y, 32, 2, 90, patrol=[(Y, 31, -4), (Y, 31, 8)]),
            E("guard", Y, 4, 4, 270),
            E("stick", Y, 20, 20, 200),
            E("guard", Y, 26, -16, 0, patrol=[(Y, 26, -16), (Y, 26, -4)]),
        ]
        for sp in specs:
            s.spawn_enemy(sp, "m6a")
        s.gate = Gate(s, s.city.spots["gate_span"])
        s.add_interactable(s.gate)

    def alarm(s):
        s.hud.toast("ALARM! More guards pouring in - finish the panels!", 3.0, (1, 0.5, 0.4, 1))
        for k in range(4):
            e = s.spawn_enemy(E("guard", "pump_hall", -3 + k * 2, -6, 0), "m6_alarm")
            e.become_alert(silent=True, spread=False)

    def panels(s):
        return [Switch(s, P(s, "panel_1"), "panel_1"), Switch(s, P(s, "panel_2"), "panel_2")]

    def gate_lever(s):
        return Switch(s, P(s, "pump_gate", 2.0, -5.5), "gate_lever", "Release the main gate")

    def scene_gate(cs):
        s = cs.s
        s.gate.open()
        cs.shot(P(s, "pump_gate", 6, 6, 2.5), P(s, "pump_gate", -2, 0, 1.5), 50)
        cs.walk("vijay", P(s, "pump_gate", 3, -1), 4.0, wait=False)
        yield cs.walk("rajini_c", P(s, "pump_gate", 3, 2), 2.5)
        yield cs.say("vijay", "Gate's open! My turn.")
        cs.remove("vijay")
        cs.remove("rajini_c")
        s.player.set_hero("vijay", entrance=False)
        cs.place("player", P(s, "pump_gate", 3, -1), 90)

    def hall_wave(s):
        for k in range(7):
            e = s.spawn_enemy(E("guard" if k % 2 else "stick", "pump_hall", -6 - k, -5 + (k % 3) * 5, 270), "m6b")
            e.become_alert(silent=True, spread=False)

    def scene_neelan(cs):
        s = cs.s
        n = s.story_actor("neelan")
        cs.music("theme")
        cs.shot(P(s, "pump_hall", -16, 0, 2.2), P(s, "pump_hall", -6, 0, 1.6), 45, to_pos=P(s, "pump_hall", -13, 0, 1.9), dur=6)
        cs.walk("neelan", P(s, "pump_hall", -7, 0), 1.4, wait=False)
        yield cs.say("neelan", "A football coach, a bus conductor and a retired policeman. This is Vel Nagar's army?")
        yield cs.say("neelan", "You think they'll thank you? People thank whoever sells them water.")
        s.player.set_hero("rajini", entrance=False)
        p = s.player
        pos, look = front_of(p, 2.2, 1.7)
        cs.shot(pos, look, 40)
        cs.anim("player", "glasses")
        cs.sfx("glasses", 0.9)
        yield cs.say("rajini", "Neelan... water always flows downhill. So does pride.")
        cs.anim("neelan", "taunt")
        yield cs.say("neelan", "Then come up here and take it, old man!")

    def outro(cs):
        s = cs.s
        cs.music("victory")
        s.player.set_hero("rajini", entrance=False)
        cs.time(6.1)
        cs.weather("clear")
        s.water_flowing = True
        cs.spawn("vijay", "vijay", P(s, "valve", -3, -2.5), 60)
        cs.spawn("kamal", "kamal", P(s, "valve", -3, 2.5), 120)
        cs.shot(P(s, "pump_hall", -14, -10, 9), P(s, "pump_hall", 12, 0, 6), 55, to_pos=P(s, "pump_hall", -20, -14, 14), dur=9)
        cs.sfx("valve", 1.0)
        yield cs.say("narrator", "At 6:04 AM, the main valve of the Vel Nagar reservoir turned for the first time in ninety days.")
        cs.sfx("cheer", 1.0)
        pos, look = front_of(s.player, 3.0, 1.8)
        cs.shot(pos, look, 45)
        cs.anim("kamal", "think")
        yield cs.say("kamal", "Case closed.")
        cs.anim("vijay", "victory")
        yield cs.say("vijay", "Arun is going to make me tell this story ten times.")
        cs.anim("player", "glasses")
        cs.sfx("glasses", 0.8)
        yield cs.say("rajini", "Tell him the truth, kanna. Water belongs to everyone.")
        yield cs.say("rajini", "...Style, though - that belongs to me.")
        yield cs.title("MOONDRU", "Thank you for playing", (1, 0.8, 0.3), 4.0)
        yield cs.say("narrator", "A fan-made tribute with original story and characters' stylised likenesses. Not affiliated with any actor or studio.", 5.0)

    return dict(intro=intro, outro=outro, steps=[
        Do(fn=guards),
        GoTo(at=("pump_breach_in", 0, 0), radius=3.0, text="Enter the compound through the storm-drain breach"),
        Use(make=panels, text="Disable both alarm panels - quietly", on_alert=alarm),
        Use(make=gate_lever, text="Release the main gate for the others"),
        Scene(script=scene_gate),
        Do(fn=lambda s: (s.set_switch(True), s.spawn_companions(), hall_wave(s))),
        Defeat(existing="m6b", text="Break through the guards in the yard"),
        Do(fn=lambda s: s.spawn_enemy(E("boss", "pump_hall", -4, 0, 270, name="neelan"), "neelan_intro")),
        Scene(script=scene_neelan),
        Do(fn=lambda s: s.release_boss("neelan")),
        Boss(existing="neelan", name="NEELAN VARADHAN - Karuntheal boss",
             adds=[E("guard", "pump_hall", -10, -6, 0), E("guard", "pump_hall", -10, 6, 0)],
             phase_adds={1: [E("stick", "pump_gate", 3, -2, 90), E("stick", "pump_gate", 3, 2, 90)],
                         2: [E("brute", "pump_gate", 4, 0, 90), E("guard", "pump_hall", 0, 8, 0)]},
             phase_lines={1: ("Neelan Varadhan", "Boys! Earn your water money!", (1, 0.3, 0.2)),
                          2: ("Neelan Varadhan", "Enough! I'll drown you myself!", (1, 0.3, 0.2))},
             text="Defeat Neelan Varadhan"),
        Do(fn=lambda s: s.remove_companions()),
        Use(make=lambda s: Valve(s, P(s, "valve"), "valve", "Open the main valve"), text="Open the main valve - give the city its water back"),
    ])


MISSIONS = [
    dict(id="m1", chapter="Chapter 1", title="Pookadai Morning", hero="vijay", time=8.4, weather="clear", start=("ground_center", -1.5, -2.5, 20),
         music="explore", build=build_m1,
         desc="Vijay steps in when the Black Scorpions shake down the flower market."),
    dict(id="m2", chapter="Chapter 2", title="Route 21", hero="rajini", time=17.6, weather="clear", start=("depot_entry", 2, 12, 180),
         music="action", build=build_m2,
         desc="A legend returns to the bus depot where the syndicate steals the city's mains water."),
    dict(id="m3", chapter="Chapter 3", title="Ink and Rain", hero="kamal", time=23.6, weather="rain", start=("teashop_inside", 1.5, 2.0, 160),
         music="stealth", build=build_m3,
         desc="Kamal follows the tanker trail into Warehouse 7. Investigate quietly."),
    dict(id="m4", chapter="Chapter 4", title="Crossed Paths", hero="vijay", time=20.6, weather="clear", start=("ground_center", -4, -2, 90),
         music="action", build=build_m4,
         desc="Arun is taken. Vijay storms Vaigai Colony - and meets an unexpected ally."),
    dict(id="m5", chapter="Chapter 5", title="Temple Storm", hero="rajini", time=21.4, weather="storm", start=("bell", -1.0, -1.5, 180),
         music="action", build=build_m5,
         desc="The syndicate attacks the temple festival. Three heroes finally stand together."),
    dict(id="m6", chapter="Finale", title="Night of Three", hero="kamal", time=3.6, weather="storm", start=("pump_breach", 0, -1.5, 0),
         music="stealth", build=build_m6, switch=True,
         desc="Infiltrate the reservoir pump house, open the gate, defeat Neelan, free the water."),
]
MISSION_BY_ID = {m["id"]: m for m in MISSIONS}
