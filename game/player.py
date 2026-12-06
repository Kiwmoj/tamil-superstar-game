"""Third-person player controller with three distinct heroes.

Vijay   - fast combos, double jump (with flip), Rush Dash, Whirlwind Finale.
Rajini  - super armour, slow heavy hits, Style Time slow-mo, Thunder Stomp,
          cinematic sunglasses entrance when he steps in.
Kamal   - parry/counter (hold RMB), stealth crouch + silent takedowns,
          Analyze vision, Pressure Point Chain.
"""
import math

from panda3d.core import Vec3

from .actors import Actor, angle_diff, fwd_of, heading_of, resolve_melee
from .characters import ATTACKS, HEROES, HERO_ORDER
from .humanoid import ANIMS, Humanoid

DASH_ATK = dict(dmg=14, reach=1.3, arc=360, kb=6.0, stun="heavy", sfx="punch_heavy")
WHIRL_ATK = dict(dmg=20, reach=5.5, arc=360, kb=4.0, stun="heavy", sfx="kick")
WHIRL_LAST = dict(dmg=26, reach=5.8, arc=360, kb=9.0, stun="launch", sfx="smash")
PRESSURE_ATK = dict(dmg=40, reach=2.2, arc=360, kb=3.0, stun="knockdown", sfx="smash")


class Player(Actor):
    def __init__(self, session, hero_id="vijay"):
        hero = HEROES[hero_id]
        super().__init__(session, hero["look"], 1.0, hero["gait"])
        self.rigs = {hero_id: self.h}
        for hid in HERO_ORDER:
            if hid not in self.rigs:
                hd = HEROES[hid]
                hm = Humanoid(hd["look"], 1.0, hd["gait"])
                hm.root.reparentTo(session.base.render)
                hm.root.hide()
                self.rigs[hid] = hm
        self.hp_by = {hid: self.max_hp_of(hid) for hid in HERO_ORDER}
        self.cool = {hid: 0.0 for hid in HERO_ORDER}
        self.meter = 0.0
        self.hero_id = None
        self.set_hero(hero_id, entrance=False)
        self.state = "free"
        self.state_t = 0.0
        self.atk = None
        self.combo_i = 0
        self.combo_timer = 0.0
        self.queued = False
        self.crouch = False
        self.air_jumps = 0
        self.last_damage = 99.0
        self.dodge_dir = Vec3(0, 0, 0)
        self.fin = None
        self.target = None
        self.takedown_target = None
        self.noise = 0.0
        self.locked = False   # cutscenes
        self.water_splash_t = 0.0

    # ------------------------------------------------------------ heroes
    @property
    def hero(self):
        return HEROES[self.hero_id]

    # --------------------------------------------------------- progression
    def max_hp_of(self, hid):
        return self.s.prog.max_hp(hid, HEROES[hid]["hp"])

    def add_meter(self, amount):
        self.meter = min(100.0, self.meter + amount * self.s.prog.meter_mult(self.hero_id))

    def dmg_mult(self):
        return self.s.prog.damage_mult(self.hero_id)

    def max_air_jumps(self):
        return self.s.prog.air_jumps(self.hero_id, self.hero.get("air_jumps", 0))

    def refresh_stats(self):
        """Re-apply skill upgrades (called after buying one)."""
        for hid in HERO_ORDER:
            new_max = self.max_hp_of(hid)
            if hid == self.hero_id:
                self.hp = min(new_max, self.hp + max(0.0, new_max - self.max_hp))
                self.max_hp = new_max
                self.hp_by[hid] = self.hp
            else:
                self.hp_by[hid] = min(new_max, self.hp_by[hid] + 0.15 * HEROES[hid]["hp"])

    def set_hero(self, hero_id, entrance=True):
        if self.hero_id is not None:
            self.hp_by[self.hero_id] = self.hp
            self.h.root.hide()
        self.hero_id = hero_id
        self.h = self.rigs[hero_id]
        self.np = self.h.root
        self.np.show()
        self.max_hp = self.max_hp_of(hero_id)
        self.hp = max(1.0, self.hp_by[hero_id])
        self.apply()
        self.state = "free"
        if entrance and hero_id == "rajini":
            self.h.play("glasses", 1.4)
            self.s.audio.play("glasses", 0.8)
            self.s.slowmo(0.45, 1.3)
            self.s.fx.dust(self.pos, 10, spread=3.0)
            self.state = "entrance"
            self.state_t = 0.0
        elif entrance and hero_id == "vijay":
            self.h.play("victory", 1.6)
        elif entrance and hero_id == "kamal":
            self.h.play("think", 1.8)

    def heal(self, amount):
        self.hp = min(self.max_hp, self.hp + amount)
        self.hp_by[self.hero_id] = self.hp

    def full_heal(self):
        for hid in HERO_ORDER:
            self.hp_by[hid] = self.max_hp_of(hid)
        self.hp = self.max_hp
        self.dead = False

    # ------------------------------------------------------------- input
    def _move_input(self):
        inp = self.s.inp
        f = (1 if inp.down("w") else 0) - (1 if inp.down("s") else 0)
        r = (1 if inp.down("d") else 0) - (1 if inp.down("a") else 0)
        if f == 0 and r == 0:
            sx, sy = inp.stick if inp.enabled else (0.0, 0.0)
            if sx == 0 and sy == 0:
                return Vec3(0, 0, 0)
            r, f = sx, sy
        yaw = self.s.camera.yaw
        fw = fwd_of(yaw)
        rt = Vec3(fw.y, -fw.x, 0)
        v = fw * f + rt * r
        v.normalize()
        return v

    def pick_target(self, direction=None, max_dist=5.5):
        best, best_score = None, 1e9
        fw = direction if direction is not None and direction.length() > 0.1 else self.forward()
        for e in self.s.enemies:
            if e.dead:
                continue
            d = e.pos - self.pos
            d.z = 0
            dist = d.length()
            if dist > max_dist or dist < 0.01:
                continue
            d /= dist
            dot = d.dot(fw)
            if dot < 0.2 and dist > 1.8:
                continue
            score = dist * (2.0 - dot)
            if score < best_score:
                best, best_score = e, score
        return best

    # ------------------------------------------------------------ actions
    def start_attack(self, name, target=None):
        atk = ATTACKS[name]
        self.atk = atk
        self.atk_name = name
        self.state = "attack"
        self.state_t = 0.0
        self.hit_set = set()
        self.hit_idx = 0
        self.queued = False
        self.atk_dur = ANIMS[atk["anim"]]["dur"] / atk["speed"]
        self.target = target or self.pick_target(self._move_input())
        if self.target is not None:
            self.face_point(self.target.pos)
        self.h.play(atk["anim"], atk["speed"])
        self.s.audio.play("whoosh", 0.45, rate=1.1 if self.hero_id == "vijay" else 0.85)
        self.noise = 1.5

    def start_dodge(self, mv=None):
        """Roll or sway. Called from a standing start and from a dodge-cancel."""
        h = self.hero
        mv = mv if mv is not None else self._move_input()
        self.state = "dodge"
        self.state_t = 0.0
        self.crouch = False
        self.atk = None
        if h["dodge"] == "sway":
            self.invuln = 0.45
            self.h.play("sway", 1.0)
            self.dodge_dir = self.forward() * -2.5
        else:
            self.invuln = 0.38
            self.h.play("dodge", 1.15)
            d = mv if mv.length() > 0.1 else self.forward()
            self.heading = heading_of(d.x, d.y)
            self.dodge_dir = d * (10.5 if h["id"] == "vijay" else 8.5)
        self.s.audio.play("whoosh", 0.6)

    def _update_attack(self, dt):
        atk = self.atk
        t = self.state_t
        lunge_t = self.atk_dur * 0.4
        if t < lunge_t and atk["lunge"] > 0:
            close = self.target is not None and not self.target.dead and self.dist2d(self.target) < 1.25 + self.target.radius
            if not close:
                v = self.forward() * (atk["lunge"] / lunge_t)
                self.vel = Vec3(v.x, v.y, 0)
            else:
                self.vel = Vec3(0, 0, 0)
        else:
            self.vel *= 0.5
        hits = atk["hits"]
        while self.hit_idx < len(hits) and t >= hits[self.hit_idx] / atk["speed"]:
            mult = 1.25 if (self.hero_id == "rajini" and self.s.style_time > 0) else 1.0
            n = resolve_melee(self.s, self, atk, self.hit_set if atk["arc"] < 360 else set(), self.s.enemies,
                                 mult * self.dmg_mult())
            if atk["arc"] >= 360:
                pass
            if n:
                self.add_meter(atk.get("meter", 5) * n)
                self.s.hitstop(0.09 if atk["stun"] in ("knockdown", "launch") else 0.05)
                self.s.shake(0.35 if atk["stun"] in ("knockdown", "launch") else 0.15)
            self.hit_idx += 1
        # Dodge-cancel: once this blow's hits have all resolved, F escapes the
        # recovery instead of waiting it out. The wind-up and the active frames
        # are still a commitment -- you cannot throw a punch and take it back.
        if (self.s.inp.pressed("f") and self.grounded and self.hit_idx >= len(hits)
                and not self.locked and not self.dead):
            self.combo_timer = 0.5          # the string survives the cancel
            if self.atk_name in self.hero["combo"]:
                self.combo_i = (self.hero["combo"].index(self.atk_name) + 1) % len(self.hero["combo"])
            self.start_dodge()
            return
        if self.s.inp.pressed("mouse1") and t > self.atk_dur * 0.3:
            self.queued = True
        if t >= self.atk_dur * (0.62 if self.hero_id != "rajini" else 0.75) and self.queued and self.atk_name in self.hero["combo"]:
            nxt = (self.hero["combo"].index(self.atk_name) + 1) % len(self.hero["combo"])
            self.combo_i = nxt
            self.start_attack(self.hero["combo"][nxt])
            return
        if t >= self.atk_dur:
            self.state = "free"
            self.combo_timer = 0.5
            if self.atk_name in self.hero["combo"]:
                self.combo_i = (self.hero["combo"].index(self.atk_name) + 1) % len(self.hero["combo"])

    def _ability(self):
        hid = self.hero_id
        if self.cool[hid] > 0:
            self.s.hud.toast(f"{self.hero['ability']['name']} recharging ({self.cool[hid]:.0f}s)", 1.0)
            return
        self.cool[hid] = self.hero["ability"]["cooldown"] * self.s.prog.cooldown_mult(hid)
        if hid == "vijay":
            d = self._move_input()
            tgt = self.pick_target(d, 9.0)
            if tgt is not None:
                self.face_point(tgt.pos)
            elif d.length() > 0.1:
                self.heading = heading_of(d.x, d.y)
            self.state = "dash"
            self.state_t = 0.0
            self.hit_set = set()
            self.invuln = 0.4
            self.h.play("dodge", 2.0)
            self.s.audio.play("dash", 0.9)
            self.noise = 1.5
        elif hid == "rajini":
            self.s.start_style_time(11.0 if self.s.prog.rank(hid, "presence") else 7.0)
            self.h.play("glasses", 2.2)
        elif hid == "kamal":
            self.s.start_analyze(12.0 if self.s.prog.rank(hid, "ghost") else 8.0)
            self.h.play("think", 1.6)

    def _finisher(self):
        if self.meter < 100:
            self.s.hud.toast("Finisher needs a full special meter (land hits to charge)", 1.5)
            return
        hid = self.hero_id
        if hid == "kamal":
            targets = sorted([e for e in self.s.enemies if not e.dead and self.dist2d(e) < 11.0], key=self.dist2d)[:4]
            if not targets:
                self.s.hud.toast("No targets in range", 1.0)
                return
            self.fin = dict(targets=targets, idx=-1)
        else:
            self.fin = dict()
        self.meter = 0.0
        self.state = "finisher"
        self.state_t = 0.0
        self.invuln = 3.0
        self.s.audio.play("finisher", 1.0)
        self.s.hud.banner(self.hero["finisher"]["name"].upper(), self.hero["color"])
        if hid == "vijay":
            self.s.slowmo(0.3, 1.9)
            self.s.camera.cinematic("orbit", 1.9, self)
            self.h.play("spin_kick", 0.8)
            self.fin["hits"] = [0.25, 0.8, 1.35]
            self.fin["replays"] = [0.62, 1.2]
        elif hid == "rajini":
            self.s.slowmo(0.25, 1.7)
            self.s.camera.cinematic("low", 1.7, self)
            self.h.play("stomp", 0.8)
            self.fin["stomped"] = False
        else:
            self.s.slowmo(0.35, 0.42 * len(self.fin["targets"]) + 0.6)
            self.s.camera.cinematic("follow_close", 0.42 * len(self.fin["targets"]) + 0.6, self)

    def _update_finisher(self, dt):
        t = self.state_t
        hid = self.hero_id
        f = self.fin
        if hid == "vijay":
            for r in list(f["replays"]):
                if t >= r:
                    f["replays"].remove(r)
                    self.h.play("spin_kick", 0.8)
            for i, ht in enumerate(list(f["hits"])):
                if t >= ht:
                    f["hits"].remove(ht)
                    last = not f["hits"]
                    n = resolve_melee(self.s, self, WHIRL_LAST if last else WHIRL_ATK, set(), self.s.enemies,
                                     self.dmg_mult())
                    self.s.fx.ring(self.pos, 6.0, (0.4, 0.7, 1.0, 1), 0.45)
                    self.s.shake(0.5 if last else 0.25)
                    self.s.audio.play("whoosh_big", 0.8)
            self.vel = Vec3(0, 0, 0)
            self.s.fx.aura(self.pos, (0.4, 0.7, 1.0, 1), 2, 1.0)
            if t > 1.8:
                self.state = "free"
        elif hid == "rajini":
            if not f["stomped"] and t >= 0.6:
                f["stomped"] = True
                self.s.audio.play("stomp", 1.0)
                self.s.fx.ring(self.pos, 12.0, (1.0, 0.8, 0.4, 1), 0.8)
                self.s.fx.ring(self.pos, 7.0, (1.0, 0.95, 0.8, 1), 0.5)
                self.s.fx.dust(self.pos, 16, spread=6.0, size=1.2)
                self.s.shake(1.2)
                for e in list(self.s.enemies):
                    if e.dead:
                        continue
                    d = self.dist2d(e)
                    if d < 11.0:
                        e.take_hit((18 + 40 * (1 - d / 11.0)) * self.dmg_mult(), self.pos, "launch", 8.0 + 6 * (1 - d / 11.0), self)
                for b in self.s.breakables:
                    if not b.broken and self.dist2d(b) < 9:
                        b.smash(self.s)
            self.vel = Vec3(0, 0, 0)
            if t > 1.3:
                self.state = "free"
        else:
            idx = int(t / 0.42)
            tg = f["targets"]
            if idx != f["idx"] and idx < len(tg):
                f["idx"] = idx
                e = tg[idx]
                if not e.dead:
                    d = self.pos - e.pos
                    d.z = 0
                    if d.length() < 0.1:
                        d = Vec3(0, -1, 0)
                    d.normalize()
                    self.s.fx.trail(self.chest(), (0.5, 1.0, 0.6, 0.9), 0.8)
                    self.pos = Vec3(e.pos.x + d.x * 1.1, e.pos.y + d.y * 1.1, e.pos.z)
                    self.face_point(e.pos)
                    self.h.play("palm_strike" if idx % 2 == 0 else "elbow", 1.4)
                    e.take_hit(PRESSURE_ATK["dmg"] * self.dmg_mult(), self.pos, "knockdown", 3.0, self)
                    self.s.fx.impact(e.chest(), True, (0.5, 1.0, 0.6, 1))
                    self.s.fx.aura(e.pos, (0.5, 1.0, 0.6, 1), 8, 0.5)
                    self.s.audio.play("smash", 0.9)
                    self.s.shake(0.3)
            self.vel = Vec3(0, 0, 0)
            if t > 0.42 * len(tg) + 0.5:
                self.h.play("think", 1.8)
                self.state = "free"

    def try_takedown(self):
        if self.hero_id != "kamal":
            return False
        for e in self.s.enemies:
            if e.can_be_taken_down(self):
                self.takedown_target = e
                self.state = "takedown"
                self.state_t = 0.0
                back = e.forward() * -0.75
                self.pos = Vec3(e.pos.x + back.x, e.pos.y + back.y, e.pos.z)
                self.heading = e.heading
                self.h.play("takedown", 1.0)
                e.start_choked(self)
                self.s.audio.play("takedown", 0.9)
                self.invuln = 1.4
                return True
        return False

    # ------------------------------------------------------------- damage
    def take_hit(self, dmg, from_pos, stun="light", kb=2.0, attacker=None):
        if self.dead or self.invuln > 0 or self.locked:
            return False
        if self.state in ("dodge", "dash", "finisher", "takedown"):
            return False
        if self.state == "block":
            d = from_pos - self.pos
            facing = math.cos(math.radians(angle_diff(self.heading, heading_of(d.x, d.y)))) > 0.0
            if facing:
                if self.state_t < self.s.parry_window and attacker is not None and not attacker.dead:
                    # PARRY -> counter strike
                    self.s.audio.play("parry", 1.0)
                    self.s.fx.sparks(self.chest() + self.forward() * 0.4, 18, (0.6, 1.0, 0.7, 1), 7.0)
                    attacker.take_hit(0, self.pos, "heavy", 2.0, self)
                    self.s.slowmo(0.25, 0.5)
                    self.add_meter(12)
                    self.s.hud.toast("PARRY!", 0.7, (0.6, 1.0, 0.7, 1))
                    self.start_attack("k_counter", attacker)
                    self.s.stats["parries"] = self.s.stats.get("parries", 0) + 1
                    return False
                self.s.audio.play("block", 0.8)
                self.hp -= dmg * 0.15
                kbv = self.pos - from_pos
                kbv.z = 0
                if kbv.length() > 0.01:
                    kbv.normalize()
                self.push += kbv * kb * 0.6
                self.s.fx.sparks(self.chest() + self.forward() * 0.3, 6)
                self._check_death()
                return False
        armored = self.hero.get("armor") and self.state in ("attack", "finisher", "entrance") and stun in ("light", "heavy")
        self.hp -= dmg * (0.6 if armored else 1.0)
        self.last_damage = 0.0
        self.add_meter(3)
        self.s.on_player_hurt(dmg)
        kbv = self.pos - from_pos
        kbv.z = 0
        if kbv.length() > 0.01:
            kbv.normalize()
        if self._check_death():
            return True
        if armored:
            self.s.fx.sparks(self.chest(), 5, (1, 0.9, 0.5, 1))
            return True
        self.push += kbv * kb
        if stun in ("knockdown", "launch"):
            self.state = "down"
            self.state_t = 0.0
            self.h.play("knockdown")
            self.vz = 4.0 if stun == "launch" else 2.0
            self.invuln = 1.6
        else:
            self.state = "stun"
            self.state_t = 0.0
            self.stun_len = 0.3 if stun == "light" else 0.55
            self.h.play("hit_light" if stun == "light" else "hit_heavy")
        self.atk = None
        return True

    def _check_death(self):
        if self.hp <= 0:
            self.hp = 0
            self.dead = True
            self.state = "dead"
            self.h.play("death")
            self.s.on_player_down()
            return True
        return False

    def on_land(self, speed):
        self.s.audio.play("land", min(1.0, speed / 10.0))
        if speed > 8:
            self.s.fx.dust(self.pos, 5)
        self.air_jumps = self.max_air_jumps()

    # ------------------------------------------------------------- update
    def update(self, dt):
        h = self.hero
        inp = self.s.inp
        self.state_t += dt
        self.invuln = max(0.0, self.invuln - dt)
        self.combo_timer = max(0.0, self.combo_timer - dt)
        self.last_damage += dt
        self.noise = max(0.0, self.noise - dt * 2.0)
        for k in self.cool:
            self.cool[k] = max(0.0, self.cool[k] - dt)
        if not self.dead and self.last_damage > 5.0 and self.hp < self.max_hp:
            self.hp = min(self.max_hp, self.hp + 4.0 * dt)
        desired = Vec3(0, 0, 0)
        accel = h["accel"]
        mv = self._move_input() if not self.locked else Vec3(0, 0, 0)
        st = self.state
        controllable = not self.locked and not self.dead

        if st == "free" and controllable:
            if inp.pressed("c"):
                self.crouch = not self.crouch
            sprint = inp.down("shift") and not self.crouch
            walk = inp.down("control") or self.crouch
            if self.crouch:
                spd = 2.1 if h.get("stealthy") else 1.6
            elif walk:
                spd = h["walk"]
            else:
                spd = h["run"] * (1.3 if sprint else 0.85)
            if self.in_water:
                spd *= 0.55
            desired = mv * spd
            if mv.length() > 0.1:
                self.turn_towards(heading_of(mv.x, mv.y), dt, 900 if h["id"] == "vijay" else 600)
                self.noise = max(self.noise, 0.12 if self.crouch and h.get("stealthy") else (0.35 if self.crouch else (0.6 if walk else 1.0)))
            if inp.pressed("space"):
                if self.grounded:
                    self.vz = h["jump"]
                    self.grounded = False
                    self.crouch = False
                    self.air_jumps = self.max_air_jumps()
                    self.s.audio.play("jump", 0.6)
                elif self.air_jumps > 0:
                    self.air_jumps -= 1
                    self.vz = h["jump"] * 0.92
                    self.h.play("dodge", 1.5)
                    self.s.audio.play("whoosh", 0.6, 1.3)
                    self.s.fx.ring(self.pos, 1.5, (0.5, 0.8, 1.0, 1), 0.3)
            if inp.pressed("mouse1"):
                self.crouch = False
                self.start_attack(h["combo"][self.combo_i if self.combo_timer > 0 else 0])
            elif inp.pressed("mouse3"):
                if h["heavy"] == "block":
                    self.state = "block"
                    self.state_t = 0.0
                    self.h.play("block")
                else:
                    self.crouch = False
                    self.start_attack(h["heavy"])
            elif inp.pressed("f") and self.grounded:
                self.start_dodge(mv)
            elif inp.pressed("q"):
                self._ability()
            elif inp.pressed("r"):
                self._finisher()
            elif inp.pressed("e"):
                if not self.try_takedown():
                    if self.s.try_interact():
                        self.h.play("interact")
        elif st == "attack":
            self._update_attack(dt)
            desired = None
        elif st == "block":
            desired = mv * 1.3
            if not inp.down("mouse3") or self.locked:
                self.state = "free"
                self.h.stop_action()
        elif st == "dodge":
            desired = None
            k = max(0.0, 1.0 - self.state_t / 0.45)
            self.vel = Vec3(self.dodge_dir.x * k, self.dodge_dir.y * k, 0)
            if self.state_t > 0.45:
                self.state = "free"
        elif st == "dash":
            desired = None
            v = self.forward() * 26.0
            self.vel = Vec3(v.x, v.y, 0)
            n = resolve_melee(self.s, self, DASH_ATK, self.hit_set, self.s.enemies, self.dmg_mult())
            if n:
                self.add_meter(5 * n)
                self.s.shake(0.2)
            self.s.fx.trail(self.chest(), (0.4, 0.7, 1.0, 0.9), 0.6)
            if self.state_t > 0.34:
                self.state = "free"
                self.vel *= 0.2
        elif st == "finisher":
            desired = None
            self._update_finisher(dt)
        elif st == "takedown":
            desired = None
            self.vel = Vec3(0, 0, 0)
            e = self.takedown_target
            if e is not None and self.state_t >= 1.0 and not e.dead:
                e.knockout(self)
                self.s.stats["takedowns"] = self.s.stats.get("takedowns", 0) + 1
                self.add_meter(40 if self.s.prog.rank(self.hero_id, "ghost") else 15)
                self.s.prog.reward("takedown")
            if self.state_t >= 1.3:
                self.state = "free"
                self.takedown_target = None
        elif st == "stun":
            desired = Vec3(0, 0, 0)
            if self.state_t > self.stun_len:
                self.state = "free"
        elif st == "down":
            desired = Vec3(0, 0, 0)
            if self.state_t > 1.3 and not self.h.is_playing("getup"):
                self.h.play("getup", 1.2)
                self.state = "getup"
                self.state_t = 0.0
        elif st == "getup":
            desired = Vec3(0, 0, 0)
            if self.state_t > 0.75:
                self.state = "free"
        elif st == "entrance":
            desired = Vec3(0, 0, 0)
            if self.state_t > 1.4:
                self.state = "free"
        elif st == "dead":
            desired = Vec3(0, 0, 0)
        else:
            desired = Vec3(0, 0, 0)

        if self.locked and self.script_vel is not None:
            desired = self.script_vel
            if desired.length() > 0.1:
                self.heading = heading_of(desired.x, desired.y)
            accel = 30.0
        self.physics(dt, desired, accel)
        self.separate(self.s.enemies)
        # water splashes / footsteps
        if self.grounded and self.speed2d > 1.0:
            self.step_timer -= dt
            if self.step_timer <= 0:
                self.step_timer = (0.72 if self.speed2d < 3.5 else 0.36) * (1.15 if h["id"] == "rajini" else 1.0)
                if self.in_water:
                    self.s.audio.play("splash", 0.5)
                    self.s.fx.splash(Vec3(self.pos.x, self.pos.y, self.s.city.water_z), 5)
                elif not (self.crouch and h.get("stealthy")):
                    self.s.audio.play("step", 0.25 if self.crouch else 0.45, rate=0.9 + self.s.rnd.random() * 0.2)
        combat = self.s.combat_near
        self.h.update(dt, self.speed2d if self.grounded else 0.0, self.grounded, self.crouch and st == "free", combat)
        self.apply()
        if self.pos.z < -20:
            self.place(*self.s.safe_spot())
        self.hp_by[self.hero_id] = self.hp

    @property
    def stealth_factor(self):
        f = 1.0
        if self.crouch:
            f *= 0.38 if self.hero.get("stealthy") else 0.7
        return f
