"""Enemy AI: perception (sight cone + hearing + suspicion meter), group alerts,
attack tokens so only a few enemies strike at once, telegraphed attacks,
stagger/knockdown reactions, takedown vulnerability and boss phases."""
import math
import random

from panda3d.core import CardMaker, TextNode, Vec3

from .actors import Actor, angle_diff, heading_of, resolve_melee
from .characters import ATTACKS, ENEMY_TYPES, NEELAN_LOOK, thug_look
from .city import SHADOW_MASK
from .humanoid import ANIMS, make_stick

_rnd = random.Random(99)

# How many light blows a man absorbs before he folds, and how long he
# remembers them. Below the limit he only flinches and can still swing back.
POISE = {"thug": 4, "stick": 4, "guard": 4, "brute": 4, "boss": 6}
POISE_MEMORY = 1.4


class Enemy(Actor):
    def __init__(self, session, kind, x, y, h=0.0, group=None, look=None, name=None, patrol=None,
                 alert=False, guard_radius=None):
        self.kind = kind
        self.t = ENEMY_TYPES[kind]
        if look is None:
            look = NEELAN_LOOK if kind == "boss" else thug_look(_rnd, kind)
        gait = dict(swagger=0.4, guard=False, stride=1.0) if kind != "brute" else dict(swagger=0.6, stride=0.85, bob=0.7)
        super().__init__(session, look, self.t["scale"], gait)
        self.max_hp = self.hp = self.t["hp"] * session.difficulty_hp
        self.group = group
        self.name = name
        self.patrol = patrol or []
        self.patrol_i = 0
        self.state = "idle"
        self.state_t = 0.0
        self.alerted = False
        self.suspicion = 0.0
        self.last_seen = None
        self.perceive_t = _rnd.uniform(0, 0.2)
        self.atk = None
        self.cooldown = _rnd.uniform(0.6, 1.4) * getattr(session, "enemy_cooldown", 1.0)
        self.has_token = False
        self.circle_dir = _rnd.choice((-1, 1))
        self.circle_t = 0.0
        self.stuck_t = 0.0
        self.side_step = None
        self.poise = 0
        self.poise_t = 0.0
        self.dead_t = 0.0
        self.removed = False
        self.xray = False
        self.home = Vec3(x, y, 0)
        self.guard_radius = guard_radius
        self.phase = 0
        self.flash = 0.0
        self.knocked_out = False
        if self.t.get("weapon") == "stick":
            st = session.base.render.attachNewNode(make_stick())
            st.setHpr(0, -90, 0)
            self.h.attach_weapon(st)
        self.place(x, y, h)
        if self.patrol:
            self.state = "patrol"
        if alert:
            self.become_alert(silent=True)
        self._make_label()

    # --------------------------------------------------------------- labels
    def _make_label(self):
        tn = TextNode("mark")
        tn.setAlign(TextNode.ACenter)
        tn.setText("")
        tn.setTextColor(1, 0.8, 0.2, 1)
        tn.setShadow(0.05, 0.05)
        if self.s.font:
            tn.setFont(self.s.font)
        self.mark_tn = tn
        self.mark = self.np.attachNewNode(tn)
        self.mark.setZ(2.25 / max(0.5, self.scale) + 0.1)
        self.mark.setScale(0.45)
        self.mark.setBillboardPointEye()
        self.mark.setLightOff(1)
        self.mark.setDepthTest(False)
        self.mark.setBin("fixed", 40)
        self.mark.hide(SHADOW_MASK)
        cm = CardMaker("hpbg")
        cm.setFrame(-0.4, 0.4, -0.04, 0.04)
        self.bar = self.np.attachNewNode("bar")
        self.bar.setZ(2.05 / max(0.5, self.scale))
        self.bar.setBillboardPointEye()
        self.bar.setLightOff(1)
        self.bar.hide(SHADOW_MASK)
        bg = self.bar.attachNewNode(cm.generate())
        bg.setColor(0, 0, 0, 0.7)
        cm2 = CardMaker("hpfg")
        cm2.setFrame(0, 0.78, -0.03, 0.03)
        self.bar_fg = self.bar.attachNewNode(cm2.generate())
        self.bar_fg.setPos(-0.39, -0.01, 0)
        self.bar_fg.setColor(0.9, 0.15, 0.1, 1)
        self.bar.setDepthOffset(1)
        self.bar_timer = 0.0
        self.bar.hide()

    def _set_mark(self, text, color=(1, 0.8, 0.2, 1)):
        if self.mark_tn.getText() != text:
            self.mark_tn.setText(text)
            self.mark_tn.setTextColor(*color)

    # ------------------------------------------------------------ awareness
    def become_alert(self, silent=False, spread=True):
        if self.dead:
            return
        was = self.alerted
        self.alerted = True
        self.suspicion = 1.0
        if self.state in ("idle", "patrol", "suspicious"):
            self.state = "chase"
        if not was:
            if not silent:
                self.s.audio.play("alert", 0.7, pos=self.pos)
                self.s.on_enemy_alert(self)
            if spread:
                for e in self.s.enemies:
                    if e is not self and not e.alerted and not e.dead and self.dist2d(e) < 16:
                        e.become_alert(silent=True, spread=False)

    def can_see_player(self, p):
        d = self.dist2d(p)
        env = self.s.env
        view = 18.0 - 6.0 * env.night
        if self.s.city.interior_at(p.pos.x, p.pos.y) is not None:
            view *= 0.85
        view *= p.stealth_factor
        if d > view:
            return False, d
        if d > 2.2:
            dx, dy = p.pos.x - self.pos.x, p.pos.y - self.pos.y
            ang = abs(angle_diff(self.heading, heading_of(dx, dy)))
            if ang > 62:
                return False, d
        a = self.head_pos()
        b = p.chest()
        if not self.s.world.line_of_sight((a.x, a.y, a.z), (b.x, b.y, b.z)):
            return False, d
        return True, d

    def perceive(self, dt):
        p = self.s.player
        if p is None or p.dead or p.locked or self.s.ceasefire:
            return
        seen, d = self.can_see_player(p)
        if seen:
            rate = 1.6 * (1.0 - min(0.85, d / 20.0)) + 0.15
            if p.state in ("attack", "finisher", "dash"):
                rate *= 3.0
            self.suspicion = min(1.0, self.suspicion + rate * dt * self.s.difficulty_sense)
            self.last_seen = Vec3(p.pos)
        else:
            heard = p.noise * 11.0 > d
            if heard and d < 14:
                self.suspicion = min(1.0, self.suspicion + 0.35 * dt * p.noise)
                self.last_seen = Vec3(p.pos)
            else:
                self.suspicion = max(0.0, self.suspicion - 0.12 * dt)
        if self.suspicion >= 1.0:
            self.become_alert()
        elif self.suspicion > 0.3 and self.state in ("idle", "patrol"):
            self.state = "suspicious"
            self.state_t = 0.0

    def can_be_taken_down(self, p):
        if self.dead or self.alerted or self.kind in ("boss",) or self.state in ("choked", "down"):
            return False
        if self.dist2d(p) > 1.8:
            return False
        dx, dy = p.pos.x - self.pos.x, p.pos.y - self.pos.y
        return abs(angle_diff(self.heading, heading_of(dx, dy))) > 100

    def start_choked(self, p):
        self.state = "choked"
        self.state_t = 0.0
        self.h.play("choked")
        self._set_mark("")

    def knockout(self, p):
        self.knocked_out = True
        self._die(silent=True)

    # ---------------------------------------------------------------- hits
    def take_hit(self, dmg, from_pos, stun="light", kb=2.0, attacker=None):
        if self.dead:
            return False
        if self.state == "choked":
            return False
        self.hp -= dmg
        self.bar_timer = 3.0
        self.flash = 0.15
        if not self.alerted:
            self.become_alert(silent=True)
        kbv = self.pos - from_pos
        kbv.z = 0
        if kbv.length() > 0.01:
            kbv.normalize()
        if self.hp <= 0:
            self.push += kbv * kb * 1.3
            if stun == "launch":
                self.vz = 5.0
            self._die()
            return True
        armor = self.t.get("armor")
        if stun in ("light", "heavy"):
            # Poise: light blows make a man flinch, not fold. Without this a
            # player who mashes the attack key holds every thug in a stagger
            # loop and never gets hit back.
            self.poise += 1
            self.poise_t = POISE_MEMORY
            limit = POISE.get(self.kind, 3)
            if self.poise < limit:
                self.push += kbv * kb * (0.2 if armor else 0.45)
                return True
            self.poise = 0
            if armor:
                stun = "heavy"
        if self.atk is not None:
            self.atk = None
            self._release_token()
        if armor and self.kind == "boss" and stun == "knockdown" and attacker is not None and getattr(attacker, "state", "") != "finisher":
            stun = "heavy"
        self.push += kbv * kb
        if stun in ("knockdown", "launch"):
            self.state = "down"
            self.state_t = 0.0
            self.h.play("knockdown")
            self.vz = 5.5 if stun == "launch" else 2.5
            self.s.fx.dust(self.pos, 4)
        else:
            self.state = "stagger"
            self.state_t = 0.0
            self.stagger_len = 0.35 if stun == "light" else 0.7
            self.h.play("hit_light" if stun == "light" else "hit_heavy")
        if self.kind == "boss":
            self._boss_check()
        return True

    def _boss_check(self):
        ratio = self.hp / self.max_hp
        new_phase = 2 if ratio < 0.34 else (1 if ratio < 0.67 else 0)
        if new_phase > self.phase:
            self.phase = new_phase
            self.s.on_boss_phase(self, new_phase)

    def _die(self, silent=False):
        self.dead = True
        self.state = "dead"
        self.dead_t = 0.0
        self.collide_actors = False
        self._release_token()
        self.h.play("death")
        self._set_mark("")
        self.bar.hide()
        if self.h.weapon is not None:
            self.h.weapon.wrtReparentTo(self.s.base.render)
            self.h.weapon.setZ(self.pos.z + 0.05)
            self.h.weapon.setP(0)
            self.h.weapon.setR(90)
        self.s.on_enemy_defeated(self)

    def _release_token(self):
        if self.has_token:
            self.has_token = False
            self.s.release_token(self)

    # ---------------------------------------------------------------- AI
    def update(self, dt):
        self.state_t += dt
        self.flash = max(0.0, self.flash - dt)
        if self.poise:
            self.poise_t -= dt
            if self.poise_t <= 0:
                self.poise = 0
        p = self.s.player
        desired = Vec3(0, 0, 0)
        st = self.state
        if self.dead:
            self.dead_t += dt
            self.physics(dt, Vec3(0, 0, 0))
            self.h.update(dt, 0.0, True)
            self.apply()
            if self.dead_t > 8.0 and not self.removed and self.s.remove_corpses:
                self.np.setAlphaScale(max(0.0, 1.0 - (self.dead_t - 8.0)))
                if self.dead_t > 9.0:
                    self.remove()
            return
        if self.script_vel is not None or self.s.director.active:
            v = self.script_vel if self.script_vel is not None else Vec3(0, 0, 0)
            if v.length() > 0.1:
                self.heading = heading_of(v.x, v.y)
            self.physics(dt, v, 30.0)
            self.h.update(dt, self.speed2d, self.grounded, False, False)
            self.apply()
            return
        self.perceive_t -= dt
        if self.perceive_t <= 0 and st in ("idle", "patrol", "suspicious"):
            self.perceive(0.2)
            self.perceive_t = 0.2
        st = self.state
        speed = self.t["speed"] * (1.25 if (self.kind == "boss" and self.phase >= 2) else 1.0)
        if st == "idle":
            if self.guard_radius is None:
                self.heading += math.sin(self.s.time * 0.4 + self.home.x) * 8 * dt
        elif st == "patrol":
            tgt = self.patrol[self.patrol_i]
            d = Vec3(tgt[0] - self.pos.x, tgt[1] - self.pos.y, 0)
            if d.length() < 0.8:
                self.patrol_i = (self.patrol_i + 1) % len(self.patrol)
                self.state = "idle"
                self.state_t = 0.0
                self._resume_patrol = _rnd.uniform(1.5, 3.5)
            else:
                d.normalize()
                desired = d * 1.4
                self.turn_towards(heading_of(d.x, d.y), dt, 240)
        elif st == "suspicious":
            self._set_mark("?", (1, 0.85, 0.2, 1))
            if self.last_seen is not None:
                d = self.last_seen - self.pos
                d.z = 0
                if d.length() > 1.5:
                    d.normalize()
                    desired = d * 1.6
                    self.turn_towards(heading_of(d.x, d.y), dt, 200)
            if self.suspicion <= 0.05:
                self.state = "patrol" if self.patrol else "idle"
                self._set_mark("")
        elif st in ("chase", "circle"):
            self._set_mark("!", (1, 0.25, 0.15, 1)) if self.state_t < 2.0 and st == "chase" else self._set_mark("")
            if p is None or p.dead or self.s.ceasefire:
                desired = Vec3(0, 0, 0)
            else:
                d = p.pos - self.pos
                d.z = 0
                dist = d.length()
                self.face_point(p.pos, dt, 400)
                self.cooldown -= dt
                if not self.has_token and self.cooldown <= 0:
                    self.has_token = self.s.request_token(self)
                reach = ATTACKS[self.t["attacks"][0]]["reach"]
                if self.has_token:
                    if self.kind in ("brute", "boss") and dist > 5.5 and dist < 12 and _rnd.random() < 0.02:
                        self._start_attack("e_charge")
                    elif dist > reach * 0.85:
                        if dist > 0.01:
                            desired = d / dist * speed
                    else:
                        self._start_attack(_rnd.choice(self.t["attacks"][:2] if self.kind != "boss" else self.t["attacks"]))
                else:
                    ring = 3.8 if self.kind != "brute" else 4.8
                    if dist > ring + 1.5:
                        desired = d / max(dist, 0.01) * speed
                    else:
                        self.circle_t -= dt
                        if self.circle_t <= 0:
                            self.circle_t = _rnd.uniform(1.0, 2.5)
                            self.circle_dir = _rnd.choice((-1, 1))
                            if _rnd.random() < 0.15:
                                self.h.play("taunt")
                        tang = Vec3(-d.y, d.x, 0) / max(dist, 0.01) * self.circle_dir
                        radial = d / max(dist, 0.01) * (dist - ring) * 0.8
                        desired = tang * 1.6 + radial
                # unstick
                if desired.length() > 1.0 and self.speed2d < 0.3:
                    self.stuck_t += dt
                    if self.stuck_t > 0.8:
                        self.side_step = (Vec3(-d.y, d.x, 0) / max(dist, 0.01) * _rnd.choice((-1, 1)), 0.9)
                        self.stuck_t = 0.0
                else:
                    self.stuck_t = 0.0
                if self.side_step:
                    v, tt = self.side_step
                    desired = v * speed
                    tt -= dt
                    self.side_step = (v, tt) if tt > 0 else None
        elif st == "attack":
            desired = None
            self._update_attack(dt)
        elif st == "stagger":
            if self.state_t > self.stagger_len:
                self.state = "chase"
        elif st == "down":
            if self.state_t > 1.6:
                self.h.play("getup", 0.9)
                self.state = "getup"
                self.state_t = 0.0
        elif st == "getup":
            if self.state_t > 1.0:
                self.state = "chase"
        elif st == "choked":
            pass
        if st == "idle" and self.patrol and self.state_t > getattr(self, "_resume_patrol", 2.0):
            self.state = "patrol"
        self.physics(dt, desired, 16.0)
        self.separate(self.s.enemies)
        if p is not None and not p.dead:
            self.separate([p])
        combat = self.alerted and st in ("chase", "circle", "attack")
        self.h.update(dt, self.speed2d if self.grounded else 0, self.grounded, False, combat)
        self.apply()
        # colour feedback
        if self.flash > 0:
            self.np.setColorScale(1.8, 1.8, 1.8, 1)
        elif self.atk is not None and self.state_t < self.atk.get("windup", 0.3):
            k = 0.5 + 0.5 * math.sin(self.state_t * 40)
            self.np.setColorScale(1.0 + 0.7 * k, 0.75, 0.75, 1)
        else:
            self.np.clearColorScale()
        if self.s.analyze_t > 0 and not self.xray:
            self.xray = True
            self.np.setDepthTest(False)
            self.np.setBin("fixed", 30)
            self.np.setColorScale(1.6, 0.5, 0.5, 1)
        elif self.s.analyze_t <= 0 and self.xray:
            self.xray = False
            self.np.setDepthTest(True)
            self.np.clearBin()
        if self.xray and self.flash <= 0:
            self.np.setColorScale(1.6, 0.5, 0.5, 1)
        self.bar_timer -= dt
        if self.bar_timer > 0 and not self.dead:
            self.bar.show()
            self.bar_fg.setSx(max(0.001, self.hp / self.max_hp))
        else:
            self.bar.hide()

    def _start_attack(self, name):
        atk = ATTACKS[name]
        self.atk = atk
        self.state = "attack"
        self.state_t = 0.0
        self.hit_idx = 0
        self.hit_set = set()
        self.atk_dur = ANIMS[atk["anim"]]["dur"] / atk["speed"]
        self.h.play(atk["anim"], atk["speed"])
        if name == "e_charge":
            self.s.audio.play("whoosh_big", 0.6, pos=self.pos)
        else:
            # The telegraph, for the ears: the red flash only helps if the man
            # is on screen. Pitched down for the heavy blows that hurt most,
            # and detuned a little so four of them are a crowd, not a chorus.
            heavy = atk["dmg"] >= 14
            self.s.audio.play("windup", 0.55 if heavy else 0.4,
                              rate=_rnd.uniform(0.94, 1.06) * (0.75 if heavy else 1.0),
                              pos=self.pos, max_dist=20.0)

    def _update_attack(self, dt):
        atk = self.atk
        p = self.s.player
        if atk is None:
            self.state = "chase"
            return
        t = self.state_t
        wind = atk.get("windup", 0.3)
        if t < wind and p is not None:
            self.face_point(p.pos, dt, 300)
            self.vel *= 0.8
        elif t < wind + 0.25 and atk["lunge"] > 0:
            close = p is not None and self.dist2d(p) < 1.2
            v = self.forward() * (0 if close else atk["lunge"] / 0.25)
            self.vel = Vec3(v.x, v.y, 0)
        else:
            self.vel *= 0.6
        hits = atk["hits"]
        while self.hit_idx < len(hits) and t >= hits[self.hit_idx] / atk["speed"]:
            if p is not None and not p.dead:
                resolve_melee(self.s, self, atk, self.hit_set, [p], self.s.difficulty_dmg)
            self.hit_idx += 1
            if atk["anim"] == "brute_slam":
                self.s.fx.dust(self.pos + self.forward() * 1.5, 6)
                self.s.shake(0.3)
                self.s.audio.play("smash", 0.7, pos=self.pos)
        if t >= self.atk_dur:
            self.atk = None
            self.state = "chase"
            self.state_t = 0.0
            rest = getattr(self.s, "enemy_cooldown", 1.0)
            if self.kind == "boss" and self.phase >= 2:
                rest *= 0.6
            self.cooldown = _rnd.uniform(0.9, 1.8) * rest
            self._release_token()

    def remove(self):
        self.removed = True
        self.np.removeNode()
