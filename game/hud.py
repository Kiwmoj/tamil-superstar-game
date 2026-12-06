"""In-game HUD: health / special / ability, hero switcher, objective tracker,
radar, prompts, toasts, banners, subtitles, documents, boss bar, overlays."""
import math

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib

from .characters import HEROES, HERO_ORDER


def _bar(parent, x, y, w, h, color, bg=(0, 0, 0, 0.55)):
    back = DirectFrame(parent=parent, frameColor=bg, frameSize=(0, w, 0, h), pos=(x, 0, y))
    fill = DirectFrame(parent=back, frameColor=color, frameSize=(0, w, 0, h), pos=(0, 0, 0))
    return back, fill


class HUD:
    def __init__(self, session):
        self.s = session
        base = session.base
        self.base = base
        font = session.font
        self.font = font
        self.root = base.aspect2d.attachNewNode("hud")
        self.items = []
        a = base.a2dBottomLeft
        # --- hero panel (bottom-left)
        self.panel = DirectFrame(parent=base.a2dBottomLeft, frameColor=(0, 0, 0, 0.35), frameSize=(0, 0.95, 0, 0.36), pos=(0.04, 0, 0.04))
        self.hero_title = OnscreenText(parent=self.panel, text="", pos=(0.04, 0.29), scale=0.04, align=TextNode.ALeft, font=font,
                                       fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.8))
        self.hero_name = OnscreenText(parent=self.panel, text="", pos=(0.04, 0.235), scale=0.055, align=TextNode.ALeft, font=font,
                                      fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.8))
        self.hp_back, self.hp_fill = _bar(self.panel, 0.04, 0.175, 0.86, 0.035, (0.85, 0.15, 0.12, 1))
        self.hp_text = OnscreenText(parent=self.panel, text="", pos=(0.88, 0.183), scale=0.028, align=TextNode.ARight, font=font, fg=(1, 1, 1, 1))
        self.sp_back, self.sp_fill = _bar(self.panel, 0.04, 0.13, 0.86, 0.022, (1.0, 0.75, 0.15, 1))
        self.sp_text = OnscreenText(parent=self.panel, text="", pos=(0.04, 0.085), scale=0.03, align=TextNode.ALeft, font=font, fg=(1, 0.9, 0.5, 1))
        self.lvl_text = OnscreenText(parent=self.panel, text="", pos=(0.9, 0.29), scale=0.032, align=TextNode.ARight, font=font,
                                     fg=(1, 0.9, 0.6, 1), shadow=(0, 0, 0, 0.8))
        self.item_text = OnscreenText(parent=base.a2dBottomLeft, text="", pos=(1.05, 0.3), scale=0.03, align=TextNode.ALeft,
                                      font=font, fg=(1, 1, 1, 0.85), shadow=(0, 0, 0, 1))
        self.ab_text = OnscreenText(parent=self.panel, text="", pos=(0.04, 0.04), scale=0.03, align=TextNode.ALeft, font=font, fg=(0.8, 0.9, 1, 1))
        # hero switcher
        self.switch_frame = DirectFrame(parent=base.a2dBottomLeft, frameColor=(0, 0, 0, 0), pos=(0.04, 0, 0.43))
        self.switch_items = {}
        for i, hid in enumerate(HERO_ORDER):
            hd = HEROES[hid]
            t = OnscreenText(parent=self.switch_frame, text=f"{i + 1}  {hd['name']}", pos=(0.0 + i * 0.32, 0.03), scale=0.03,
                             align=TextNode.ALeft, font=font, fg=hd["color"] + (1,), shadow=(0, 0, 0, 0.9))
            b, f = _bar(self.switch_frame, i * 0.32, 0.0, 0.28, 0.012, hd["color"] + (1,))
            self.switch_items[hid] = (t, b, f)
        # --- objective (top-left)
        self.obj_frame = DirectFrame(parent=base.a2dTopLeft, frameColor=(0, 0, 0, 0.35), frameSize=(0, 1.05, -0.2, 0), pos=(0.04, 0, -0.04))
        self.mission_text = OnscreenText(parent=self.obj_frame, text="", pos=(0.03, -0.055), scale=0.038, align=TextNode.ALeft, font=font,
                                         fg=(1, 0.8, 0.3, 1), shadow=(0, 0, 0, 0.9))
        self.obj_text = OnscreenText(parent=self.obj_frame, text="", pos=(0.03, -0.11), scale=0.034, align=TextNode.ALeft, font=font,
                                     fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.9), wordwrap=29)
        # --- location (top-right)
        self.loc_text = OnscreenText(parent=base.a2dTopRight, text="", pos=(-0.05, -0.08), scale=0.04, align=TextNode.ARight, font=font,
                                     fg=(1, 1, 1, 1), shadow=(0, 0, 0, 0.9))
        self.time_text = OnscreenText(parent=base.a2dTopRight, text="", pos=(-0.05, -0.13), scale=0.032, align=TextNode.ARight, font=font,
                                      fg=(0.85, 0.9, 1, 1), shadow=(0, 0, 0, 0.9))
        # --- marker arrow (top-center)
        self.arrow = OnscreenText(parent=base.a2dTopCenter, text="", pos=(0, -0.1), scale=0.07, font=font, fg=(1, 0.8, 0.3, 1),
                                  shadow=(0, 0, 0, 0.9))
        self.arrow_dist = OnscreenText(parent=base.a2dTopCenter, text="", pos=(0, -0.155), scale=0.032, font=font, fg=(1, 0.9, 0.6, 1),
                                       shadow=(0, 0, 0, 0.9))
        # --- radar (bottom-right)
        self.radar = DirectFrame(parent=base.a2dBottomRight, frameColor=(0, 0, 0, 0.35), frameSize=(-0.22, 0.22, -0.22, 0.22),
                                 pos=(-0.28, 0, 0.28))
        DirectFrame(parent=self.radar, frameColor=(1, 1, 1, 0.9), frameSize=(-0.012, 0.012, -0.012, 0.02))
        self.radar_dots = []
        for k in range(24):
            d = DirectFrame(parent=self.radar, frameColor=(1, 0.2, 0.2, 1), frameSize=(-0.008, 0.008, -0.008, 0.008))
            d.hide()
            self.radar_dots.append(d)
        self.radar_obj = DirectFrame(parent=self.radar, frameColor=(1, 0.8, 0.2, 1), frameSize=(-0.014, 0.014, -0.014, 0.014))
        self.radar_obj.hide()
        self.radar_n = OnscreenText(parent=self.radar, text="N", pos=(0, 0.18), scale=0.03, font=font, fg=(1, 1, 1, 0.8))
        # --- prompt, toasts, banner, subtitles
        self.prompt = OnscreenText(parent=base.aspect2d, text="", pos=(0, -0.45), scale=0.045, font=font, fg=(1, 1, 1, 1),
                                   shadow=(0, 0, 0, 1), bg=(0, 0, 0, 0.0))
        self.toast_text = OnscreenText(parent=base.aspect2d, text="", pos=(0, -0.58), scale=0.04, font=font, fg=(1, 1, 1, 1),
                                       shadow=(0, 0, 0, 1))
        self.toast_t = 0.0
        self.banner_text = OnscreenText(parent=base.aspect2d, text="", pos=(0, 0.3), scale=0.11, font=session.font_bold or font,
                                        fg=(1, 1, 1, 1), shadow=(0, 0, 0, 1))
        self.banner_t = 0.0
        self.sub_speaker = OnscreenText(parent=base.a2dBottomCenter, text="", pos=(0, 0.25), scale=0.042, font=session.font_bold or font,
                                        fg=(1, 0.8, 0.3, 1), shadow=(0, 0, 0, 1))
        self.sub_text = OnscreenText(parent=base.a2dBottomCenter, text="", pos=(0, 0.19), scale=0.046, font=font, fg=(1, 1, 1, 1),
                                     shadow=(0, 0, 0, 1), wordwrap=34)
        self.sub_t = 0.0
        # --- boss bar
        self.boss_frame = DirectFrame(parent=base.a2dTopCenter, frameColor=(0, 0, 0, 0), pos=(0, 0, -0.24))
        self.boss_name = OnscreenText(parent=self.boss_frame, text="", pos=(0, 0.02), scale=0.04, font=session.font_bold or font,
                                      fg=(1, 0.4, 0.3, 1), shadow=(0, 0, 0, 1))
        self.boss_back, self.boss_fill = _bar(self.boss_frame, -0.6, -0.03, 1.2, 0.03, (0.85, 0.12, 0.1, 1))
        self.boss_frame.hide()
        self.boss = None
        # --- suspicion meter
        self.sus_frame = DirectFrame(parent=base.a2dTopCenter, frameColor=(0, 0, 0, 0), pos=(0, 0, -0.32))
        self.sus_back, self.sus_fill = _bar(self.sus_frame, -0.18, 0, 0.36, 0.018, (1, 0.8, 0.2, 1))
        self.sus_label = OnscreenText(parent=self.sus_frame, text="", pos=(0, 0.03), scale=0.03, font=font, fg=(1, 0.85, 0.3, 1),
                                      shadow=(0, 0, 0, 1))
        self.sus_frame.hide()
        self.stealth_text = OnscreenText(parent=base.a2dBottomLeft, text="", pos=(1.05, 0.08), scale=0.035, align=TextNode.ALeft,
                                         font=font, fg=(0.6, 1, 0.7, 1), shadow=(0, 0, 0, 1))
        # --- overlays
        self.vignette = DirectFrame(parent=base.render2d, frameColor=(0.8, 0, 0, 0), frameSize=(-1, 1, -1, 1))
        self.vignette.setTransparency(TransparencyAttrib.MAlpha)
        self.tint = DirectFrame(parent=base.render2d, frameColor=(0.9, 0.7, 0.4, 0), frameSize=(-1, 1, -1, 1))
        self.tint.setTransparency(TransparencyAttrib.MAlpha)
        self.dmg = 0.0
        # letterbox + fade
        self.lb_top = DirectFrame(parent=base.render2d, frameColor=(0, 0, 0, 1), frameSize=(-1, 1, 0.78, 1.0))
        self.lb_bot = DirectFrame(parent=base.render2d, frameColor=(0, 0, 0, 1), frameSize=(-1, 1, -1.0, -0.78))
        self.lb_top.hide()
        self.lb_bot.hide()
        self.fader = DirectFrame(parent=base.render2d, frameColor=(0, 0, 0, 0), frameSize=(-1, 1, -1, 1), sortOrder=50)
        self.fader.setTransparency(TransparencyAttrib.MAlpha)
        self.fade_a = 0.0
        self.fade_target = 0.0
        self.fade_speed = 1.0
        # document popup
        self.doc = DirectFrame(parent=base.aspect2d, frameColor=(0.96, 0.92, 0.8, 0.95), frameSize=(-0.75, 0.75, -0.32, 0.32), pos=(0, 0, 0.12))
        self.doc_title = OnscreenText(parent=self.doc, text="", pos=(0, 0.22), scale=0.05, font=session.font_bold or font, fg=(0.3, 0.1, 0.05, 1))
        self.doc_text = OnscreenText(parent=self.doc, text="", pos=(0, 0.13), scale=0.038, font=font, fg=(0.1, 0.08, 0.05, 1), wordwrap=36)
        self.doc_hint = OnscreenText(parent=self.doc, text="[E / Enter] Close", pos=(0, -0.27), scale=0.03, font=font, fg=(0.4, 0.3, 0.2, 1))
        self.doc.hide()
        # choice dialog
        self.choice = DirectFrame(parent=base.aspect2d, frameColor=(0.05, 0.06, 0.1, 0.9), frameSize=(-0.85, 0.85, -0.35, 0.3), pos=(0, 0, 0.05))
        self.choice_q = OnscreenText(parent=self.choice, text="", pos=(0, 0.2), scale=0.045, font=session.font_bold or font, fg=(1, 0.85, 0.4, 1),
                                     wordwrap=34)
        self.choice_opts = [OnscreenText(parent=self.choice, text="", pos=(-0.75, 0.02 - i * 0.11), scale=0.04, font=font, align=TextNode.ALeft,
                                         fg=(1, 1, 1, 1), wordwrap=36) for i in range(3)]
        self.choice.hide()
        # help overlay
        self.help = DirectFrame(parent=base.aspect2d, frameColor=(0, 0, 0, 0.8), frameSize=(-0.9, 0.9, -0.7, 0.7))
        OnscreenText(parent=self.help, text="CONTROLS", pos=(0, 0.6), scale=0.06, font=session.font_bold or font, fg=(1, 0.8, 0.3, 1))
        lines = [
            "WASD  Move          Mouse  Look / orbit camera      Wheel  Zoom",
            "Shift  Sprint        Ctrl  Walk        Space  Jump (Vijay: double jump)",
            "Left click  Combo attack        Right click  Heavy attack / Kamal: Block & Parry",
            "F  Dodge (Rajini: Sway)        Q  Hero ability        R  Finisher (full meter)",
            "E  Interact / Talk / Kamal: silent takedown from behind",
            "C  Crouch (stealth - Kamal is far harder to spot)",
            "1 / 2 / 3  Switch hero (free roam & finale)",
            "Esc  Pause / Save / Load / Settings        F5  Quick save    F9  Quick load",
            "J / Tab  Hero Journal (skills, items, jobs)     4 / 5 / 6  Use Vada / Coffee / First-aid kit",
            "Enter / Space  Advance dialogue        Esc  Skip cutscene        H  Toggle this help",
        ]
        for i, l in enumerate(lines):
            OnscreenText(parent=self.help, text=l, pos=(-0.82, 0.45 - i * 0.12), scale=0.036, font=font, align=TextNode.ALeft, fg=(1, 1, 1, 1))
        self.help.hide()
        self.visible = True
        self.marker_world = None

    # ---------------------------------------------------------------- api
    def toast(self, text, dur=2.0, color=(1, 1, 1, 1)):
        self.toast_text.setText(text)
        self.toast_text.setFg(color)
        self.toast_t = dur

    def banner(self, text, color=(1, 1, 1), dur=2.0):
        self.banner_text.setText(text)
        self.banner_text.setFg(tuple(color[:3]) + (1,))
        self.banner_color = tuple(color[:3])
        self.banner_t = dur

    def subtitle(self, speaker, text, color=(1, 0.8, 0.3), dur=None):
        self.sub_speaker.setText(speaker.upper() if speaker else "")
        self.sub_speaker.setFg(tuple(color[:3]) + (1,))
        self.sub_text.setText(text)
        self.sub_t = dur if dur is not None else 999

    def clear_subtitle(self):
        self.sub_speaker.setText("")
        self.sub_text.setText("")
        self.sub_t = 0

    def set_objective(self, mission, text):
        self.mission_text.setText(mission or "")
        self.obj_text.setText(text or "")
        if mission or text:
            self.obj_frame.show()
        else:
            self.obj_frame.hide()

    def show_document(self, title, text):
        self.doc_title.setText(title)
        self.doc_text.setText(text)
        self.doc.show()

    def hide_document(self):
        self.doc.hide()

    def show_choice(self, question, options):
        self.choice_q.setText(question)
        for i, t in enumerate(self.choice_opts):
            t.setText(f"[{i + 1}]  {options[i]}" if i < len(options) else "")
        self.choice.show()

    def hide_choice(self):
        self.choice.hide()

    def letterbox(self, on):
        if on:
            self.lb_top.show()
            self.lb_bot.show()
        else:
            self.lb_top.hide()
            self.lb_bot.hide()

    def fade(self, target, speed=1.5):
        self.fade_target = target
        self.fade_speed = speed

    def set_fade(self, a):
        self.fade_a = self.fade_target = a
        self.fader["frameColor"] = (0, 0, 0, a)

    def set_boss(self, enemy, name):
        self.boss = enemy
        if enemy is None:
            self.boss_frame.hide()
        else:
            self.boss_name.setText(name)
            self.boss_frame.show()

    def hurt(self, amount):
        self.dmg = min(0.55, self.dmg + amount * 0.02)

    def toggle_help(self):
        if self.help.isHidden():
            self.help.show()
        else:
            self.help.hide()

    def set_visible(self, on):
        self.visible = on
        for w in (self.panel, self.switch_frame, self.obj_frame, self.radar, self.loc_text, self.time_text, self.arrow, self.arrow_dist,
                  self.stealth_text):
            if on:
                w.show()
            else:
                w.hide()
        if not on:
            self.prompt.setText("")
            self.boss_frame.hide()
            self.sus_frame.hide()
        elif self.boss is not None:
            self.boss_frame.show()

    # ------------------------------------------------------------- update
    def update(self, dt):
        s = self.s
        p = s.player
        self.toast_t -= dt
        if self.toast_t <= 0:
            self.toast_text.setText("")
        self.banner_t -= dt
        if self.banner_t <= 0:
            self.banner_text.setText("")
        else:
            k = min(1.0, self.banner_t)
            c = getattr(self, "banner_color", (1, 1, 1))
            self.banner_text.setFg((c[0], c[1], c[2], k))
        if self.sub_t < 900:
            self.sub_t -= dt
            if self.sub_t <= 0:
                self.clear_subtitle()
        # fade
        if self.fade_a != self.fade_target:
            step = dt * self.fade_speed
            if self.fade_a < self.fade_target:
                self.fade_a = min(self.fade_target, self.fade_a + step)
            else:
                self.fade_a = max(self.fade_target, self.fade_a - step)
            self.fader["frameColor"] = (0, 0, 0, self.fade_a)
        # vignette / tint
        self.dmg = max(0.0, self.dmg - dt * 0.6)
        low = 0.0
        if p is not None and p.max_hp > 0 and p.hp / p.max_hp < 0.3 and not p.dead:
            low = 0.12 + 0.08 * math.sin(s.time * 5)
        self.vignette["frameColor"] = (0.7, 0.0, 0.0, max(self.dmg, low))
        if s.style_time > 0:
            self.tint["frameColor"] = (0.95, 0.75, 0.35, 0.18)
        elif s.analyze_t > 0:
            self.tint["frameColor"] = (0.2, 0.9, 1.0, 0.12)
        elif s.slowmo_t > 0:
            self.tint["frameColor"] = (0.8, 0.85, 1.0, 0.08)
        else:
            self.tint["frameColor"] = (0, 0, 0, 0)
        if p is None or not self.visible:
            return
        hd = p.hero
        self.hero_title.setText(hd["title"])
        self.hero_title.setFg(hd["color"] + (1,))
        self.hero_name.setText(hd["name"])
        self.hp_fill.setSx(max(0.001, p.hp / p.max_hp))
        self.hp_text.setText(f"{int(p.hp)}/{int(p.max_hp)}")
        self.sp_fill.setSx(max(0.001, p.meter / 100.0))
        if p.meter >= 100:
            on = int(s.time * 4) % 2 == 0
            self.sp_text.setText(f"[R] {hd['finisher']['name']} READY!")
            self.sp_text.setFg((1, 0.9, 0.3, 1) if on else (1, 0.6, 0.2, 1))
        else:
            self.sp_text.setText(f"Special {int(p.meter)}%")
            self.sp_text.setFg((1, 0.9, 0.5, 1))
        pr = s.prog
        self.lvl_text.setText(f"Lv {pr.level}   Rs {pr.cash}" + ("   +SKILL PT [J]" if pr.points else ""))
        self.item_text.setText(f"[4] Vada x{pr.count('vada')}   [5] Coffee x{pr.count('coffee')}   [6] Kit x{pr.count('kit')}")
        cd = p.cool[p.hero_id]
        self.ab_text.setText(f"[Q] {hd['ability']['name']}" + (f"  ({cd:.0f}s)" if cd > 0 else "  READY"))
        # hero switcher
        if s.switch_allowed:
            self.switch_frame.show()
            for hid, (t, b, f) in self.switch_items.items():
                hp = p.hp_by[hid] if hid != p.hero_id else p.hp
                f.setSx(max(0.001, hp / p.max_hp_of(hid)))
                t.setScale(0.036 if hid == p.hero_id else 0.028)
        else:
            self.switch_frame.hide()
        # location / time
        self.loc_text.setText(s.city.district_at(p.pos.x, p.pos.y))
        w = s.env.weather.capitalize()
        self.time_text.setText(f"{s.env.describe_time()}  -  {w}")
        # stealth
        if p.crouch:
            self.stealth_text.setText("CROUCHED - " + ("hidden in shadow" if (s.env.night > 0.5) else "stay out of sight"))
        else:
            self.stealth_text.setText("")
        sus = 0.0
        for e in s.enemies:
            if not e.dead and not e.alerted:
                sus = max(sus, e.suspicion)
        if sus > 0.05:
            self.sus_frame.show()
            self.sus_fill.setSx(max(0.001, sus))
            self.sus_label.setText("SUSPICIOUS" if sus < 0.99 else "DETECTED")
        else:
            self.sus_frame.hide()
        # boss
        if self.boss is not None:
            if self.boss.dead:
                self.set_boss(None, "")
            else:
                self.boss_fill.setSx(max(0.001, self.boss.hp / self.boss.max_hp))
        # objective arrow + radar
        yaw = s.camera.yaw
        m = s.marker_pos
        if m is not None:
            dx, dy = m.x - p.pos.x, m.y - p.pos.y
            dist = math.hypot(dx, dy)
            ang = math.degrees(math.atan2(-dx, dy)) - yaw
            self.arrow.setText("^")
            self.arrow.setR(-ang)
            self.arrow_dist.setText(f"{int(dist)} m")
        else:
            self.arrow.setText("")
            self.arrow_dist.setText("")
        self._radar(p, yaw, m)
        # interaction prompt
        it = s.focus_interactable
        if it is not None:
            self.prompt.setText(f"[E]  {it}")
        else:
            self.prompt.setText("")

    def _radar(self, p, yaw, m):
        R = 0.2
        rng = 45.0
        c, sn = math.cos(math.radians(-yaw)), math.sin(math.radians(-yaw))
        k = 0
        for e in self.s.enemies:
            if e.dead or k >= len(self.radar_dots):
                continue
            dx, dy = e.pos.x - p.pos.x, e.pos.y - p.pos.y
            if dx * dx + dy * dy > rng * rng:
                continue
            rx = dx * c - dy * sn
            ry = dx * sn + dy * c
            dot = self.radar_dots[k]
            dot.setPos(rx / rng * R, 0, ry / rng * R)
            dot["frameColor"] = (1, 0.2, 0.15, 1) if e.alerted else (1, 0.8, 0.2, 1)
            dot.show()
            k += 1
        for j in range(k, len(self.radar_dots)):
            self.radar_dots[j].hide()
        if m is not None:
            dx, dy = m.x - p.pos.x, m.y - p.pos.y
            rx = dx * c - dy * sn
            ry = dx * sn + dy * c
            d = math.hypot(rx, ry)
            if d > rng:
                rx, ry = rx / d * rng, ry / d * rng
            self.radar_obj.setPos(rx / rng * R, 0, ry / rng * R)
            self.radar_obj.show()
        else:
            self.radar_obj.hide()
        self.radar_n.setPos(-sn * 0.18, c * 0.18)

    def destroy(self):
        for w in (self.panel, self.switch_frame, self.obj_frame, self.loc_text, self.time_text, self.arrow, self.arrow_dist, self.radar,
                  self.prompt, self.toast_text, self.banner_text, self.sub_speaker, self.sub_text, self.boss_frame, self.sus_frame,
                  self.stealth_text, self.vignette, self.tint, self.lb_top, self.lb_bot, self.fader, self.doc, self.choice, self.help):
            w.destroy()
        self.root.removeNode()
