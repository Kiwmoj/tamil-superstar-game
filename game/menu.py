"""3D main menu: the three heroes posed on Kalai football ground at golden
hour, with New Game / Continue / Character Selection / Story Missions /
Settings / Exit."""
import math

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame, DirectSlider
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode, TransparencyAttrib, Vec3

from . import savegame, textures
from .characters import HERO_ORDER, HEROES
from .uinav import ButtonNav
from .humanoid import Humanoid
from .settings import GAME_SUBTITLE, GAME_TITLE, QUALITY, RESOLUTIONS
from .story import MISSIONS

BTN_COLORS = ((0.08, 0.08, 0.12, 0.78), (0.85, 0.55, 0.1, 0.95), (0.95, 0.65, 0.15, 1), (0.1, 0.1, 0.1, 0.35))
IDLE_POSES = {"vijay": "hair_flick", "rajini": "glasses", "kamal": "think"}


def _btn(parent, text, cmd, pos, font, width=0.5, scale=0.058, align="center", state=DGG.NORMAL):
    return DirectButton(parent=parent, text=text, text_font=font, text_scale=scale, text_fg=(1, 1, 1, 1),
                        text_align=TextNode.ACenter if align == "center" else TextNode.ALeft,
                        text_pos=(0, 0) if align == "center" else (-width + 0.04, 0),
                        frameColor=BTN_COLORS, frameSize=(-width, width, -0.042, 0.075), relief=DGG.FLAT,
                        pos=pos, command=cmd, state=state, rolloverSound=None, clickSound=None)


class MainMenu:
    def __init__(self, app):
        self.app = app
        base = self.base = app.base
        self.font = app.font
        self.bold = app.font_bold
        city = app.city
        self.t = 0.0
        self.selected = 0
        self.panel = None
        self.focus_hero = None
        # --- 3D backdrop: heroes in the temple square
        c = city.spots.get("ground_center", (0, 0, 0))
        self.center = Vec3(c[0] - 6.0, c[1] + 4.0, 0)
        self.heroes = {}
        for k, hid in enumerate(HERO_ORDER):
            hero = HEROES[hid]
            h = Humanoid(hero["look"], 1.0, hero["gait"])
            h.root.reparentTo(base.render)
            x = self.center.x + (k - 1) * 1.7
            y = self.center.y - abs(k - 1) * 0.5
            z = city.world.ground_at(x, y, 1.0, step=1.2)
            h.root.setPos(x, y, z)
            h.root.setH((k - 1) * 12)  # face the orbiting camera (+Y side)
            self.heroes[hid] = h
        self.pose_t = 1.0
        self.pose_i = 0
        app.env.set_time(17.6)
        app.env.set_weather("clear", instant=True)
        app.env.time_flow = False
        # --- UI
        self.root = DirectFrame(frameColor=(0, 0, 0, 0), frameSize=(-2, 2, -1, 1))
        self.shade = DirectFrame(parent=base.a2dLeftCenter, frameColor=(1, 1, 1, 0.62), frameSize=(0, 1.2, -1, 1),
                                 frameTexture=textures.side_fade())
        self.shade.setTransparency(TransparencyAttrib.MAlpha)
        self.title = OnscreenText(parent=base.a2dTopLeft, text=GAME_TITLE, pos=(0.1, -0.24), scale=0.16, align=TextNode.ALeft,
                                  fg=(1, 0.78, 0.25, 1), shadow=(0, 0, 0, 0.8), font=self.bold)
        self.sub = OnscreenText(parent=base.a2dTopLeft, text=GAME_SUBTITLE, pos=(0.12, -0.32), scale=0.05, align=TextNode.ALeft,
                                fg=(1, 1, 1, 0.9), shadow=(0, 0, 0, 0.8), font=self.font)
        self.tamil = OnscreenText(parent=base.a2dTopLeft, text="மூன்று", pos=(0.12, -0.41), scale=0.06, align=TextNode.ALeft,
                                  fg=(1, 0.6, 0.3, 0.95), shadow=(0, 0, 0, 0.8), font=self.font)
        self.footer = OnscreenText(parent=base.a2dBottomLeft, text="Fan-made tribute - original story. Not affiliated with any actor or studio.",
                                   pos=(0.06, 0.05), scale=0.032, align=TextNode.ALeft, fg=(1, 1, 1, 0.55), font=self.font)
        self.main_buttons = []
        self._build_main()
        app.audio.play_music("theme")
        app.audio.set_ambience("city", 0.25)

    # ================================================================ main
    def _build_main(self):
        has = savegame.has_save()
        items = [
            ("New Game", self.new_game, True),
            ("Continue", self.app.continue_game, has),
            ("Character Selection", self.open_characters, True),
            ("Story Missions", self.open_missions, True),
            ("Settings", self.open_settings, True),
            ("Exit", self.app.quit, True),
        ]
        y = 0.25
        for label, cmd, enabled in items:
            b = _btn(self.base.a2dLeftCenter, label, self._click(cmd), (0.47, 0, y), self.bold, 0.38, 0.06,
                     state=DGG.NORMAL if enabled else DGG.DISABLED)
            if not enabled:
                b["text_fg"] = (1, 1, 1, 0.35)
            self.main_buttons.append((b, enabled))
            y -= 0.14
        self.cursor = OnscreenText(parent=self.base.a2dLeftCenter, text=">", pos=(0.06, 0.25), scale=0.07, fg=(1, 0.75, 0.2, 1),
                                   font=self.bold)
        self.selected = 1 if has else 0
        if has:
            p = savegame.load()
            if p:
                done = len(p.get("completed", []))
                mins = int(p.get("playtime", 0) // 60)
                self.save_info = OnscreenText(parent=self.base.a2dLeftCenter, text=f"{done}/6 chapters  -  {mins} min played",
                                              pos=(0.47, 0.08), scale=0.03, fg=(1, 1, 1, 0.6), font=self.font)
            else:
                self.save_info = None
        else:
            self.save_info = None

    def _click(self, cmd):
        def run():
            self.app.audio.play("ui_click", 0.6)
            cmd()
        return run

    def new_game(self):
        if savegame.has_save() and not getattr(self, "_confirm_new", False):
            self._confirm_new = True
            self.app.audio.play("ui_move", 0.6)
            b = self.main_buttons[0][0]
            b["text"] = "Overwrite save? Click again"
            return
        self.app.new_game()

    # ============================================================ panels
    def _close_panel(self):
        if self.focus_hero is not None:
            self.app.audio.play_music("theme")
        if self.panel is not None:
            self.panel.destroy()
            self.panel = None
        self.focus_hero = None
        for b, _ in self.main_buttons:
            b.show()
        self.cursor.show()

    def _open_panel(self, title):
        self._close_panel()
        for b, _ in self.main_buttons:
            b.hide()
        self.cursor.hide()
        self.panel = DirectFrame(parent=self.base.a2dLeftCenter, frameColor=(0.02, 0.02, 0.05, 0.8), frameSize=(0.05, 1.45, -0.78, 0.5),
                                 pos=(0, 0, 0))
        OnscreenText(parent=self.panel, text=title, pos=(0.1, 0.4), scale=0.065, align=TextNode.ALeft, fg=(1, 0.78, 0.25, 1),
                     font=self.bold)
        _btn(self.panel, "< Back", self._click(self._close_panel), (0.27, 0, -0.71), self.bold, 0.16, 0.045)
        self.nav = ButtonNav(self.panel, self.app.inp, self.app.audio)
        return self.panel

    # --------------------------------------------------- character select
    def open_characters(self):
        p = self._open_panel("Character Selection")
        self.char_i = 0
        self.char_text = OnscreenText(parent=p, text="", pos=(0.1, 0.18), scale=0.04, align=TextNode.ALeft, fg=(1, 1, 1, 1),
                                      font=self.font, wordwrap=31)
        self.char_name = OnscreenText(parent=p, text="", pos=(0.1, 0.27), scale=0.07, align=TextNode.ALeft, fg=(1, 1, 1, 1),
                                      font=self.bold)
        _btn(p, "<", self._click(lambda: self._char_step(-1)), (0.17, 0, -0.42), self.bold, 0.06, 0.06)
        _btn(p, ">", self._click(lambda: self._char_step(1)), (0.33, 0, -0.42), self.bold, 0.06, 0.06)
        _btn(p, "Free roam as this hero", self._click(lambda: self.app.free_roam(HERO_ORDER[self.char_i])), (0.93, 0, -0.42),
             self.bold, 0.45, 0.045)
        OnscreenText(parent=p, text="Free roam: explore Vel Nagar, stop street crimes, switch heroes with 1/2/3.",
                     pos=(0.1, -0.58), scale=0.032, align=TextNode.ALeft, fg=(1, 1, 1, 0.6), font=self.font, wordwrap=40)
        self._char_step(0)

    def _char_step(self, d):
        self.char_i = (self.char_i + d) % len(HERO_ORDER)
        hid = HERO_ORDER[self.char_i]
        h = HEROES[hid]
        self.focus_hero = hid
        self.char_name.setText(h["name"])
        self.char_name.setFg(h["color"] + (1,))
        lines = [h["title"] + (f"   -   look inspired by {h['film']}" if h.get("film") else ""), "", h["role"], "",
                 f"Health {h['hp']}    Speed {h['run']:.1f}    {'Double jump' if h.get('air_jumps') else ''}"
                 f"{'Armoured' if h.get('armor') else ''}{'Silent stealth' if h.get('stealthy') else ''}",
                 f"Q  {h['ability']['name']}: {h['ability']['desc']}",
                 f"R  {h['finisher']['name']}: {h['finisher']['desc']}"]
        self.char_text.setText("\n".join(lines))
        self.heroes[hid].play(IDLE_POSES[hid], 1.0)
        self.app.audio.play_music("hero_" + hid)   # preview his theme

    # ----------------------------------------------------- story missions
    def open_missions(self):
        p = self._open_panel("Story Missions")
        prog = savegame.load() if savegame.has_save() else None
        done = set(prog.get("completed", [])) if prog else set()
        nxt_found = False
        y = 0.27
        for m in MISSIONS:
            unlocked = m["id"] in done or not nxt_found
            if m["id"] not in done:
                nxt_found = True
            label = f"{m['chapter']}: {m['title']}  ({HEROES[m['hero']]['name']})"
            if m["id"] in done:
                label = "[done]  " + label
            elif not unlocked:
                label = "[locked]  " + m["chapter"]
            b = _btn(p, label, self._click(lambda mid=m["id"]: self.app.play_mission(mid)), (0.75, 0, y), self.font, 0.64, 0.038,
                     align="left", state=DGG.NORMAL if unlocked else DGG.DISABLED)
            if not unlocked:
                b["text_fg"] = (1, 1, 1, 0.35)
            if unlocked:
                OnscreenText(parent=p, text=m["desc"], pos=(0.15, y - 0.05), scale=0.026, align=TextNode.ALeft,
                             fg=(1, 1, 1, 0.55), font=self.font)
            y -= 0.155

    # ------------------------------------------------------------ settings
    def open_settings(self):
        p = self._open_panel("Settings")
        s = self.app.settings
        self.set_rows = []
        y = 0.28

        def cycle(key, options, fmt=str):
            def run():
                cur = s[key]
                i = options.index(cur) if cur in options else 0
                s[key] = options[(i + 1) % len(options)]
                s.save()
                self._refresh_settings()
                self.app.apply_settings(key)
            return run

        rows = [
            ("Graphics quality", "quality", cycle("quality", list(QUALITY.keys()))),
            ("Resolution", "resolution", cycle("resolution", RESOLUTIONS)),
            ("Fullscreen", "fullscreen", cycle("fullscreen", [False, True])),
            ("Difficulty", "difficulty", cycle("difficulty", ["easy", "normal", "hard"])),
            ("Invert mouse Y", "invert_y", cycle("invert_y", [False, True])),
            ("Day length (minutes)", "day_minutes", cycle("day_minutes", [8, 16, 24, 48])),
            ("Show FPS", "show_fps", cycle("show_fps", [False, True])),
        ]
        for label, key, cmd in rows:
            OnscreenText(parent=p, text=label, pos=(0.1, y), scale=0.038, align=TextNode.ALeft, fg=(1, 1, 1, 0.9), font=self.font)
            b = _btn(p, "", self._click(cmd), (1.12, 0, y - 0.005), self.bold, 0.26, 0.036)
            self.set_rows.append((key, b))
            y -= 0.085
        for label, key in (("Mouse sensitivity", "mouse_sensitivity"), ("Master volume", "master_volume"),
                           ("Music volume", "music_volume"), ("Effects volume", "sfx_volume")):
            OnscreenText(parent=p, text=label, pos=(0.1, y), scale=0.038, align=TextNode.ALeft, fg=(1, 1, 1, 0.9), font=self.font)
            rng = (0.2, 3.0) if key == "mouse_sensitivity" else (0.0, 1.0)
            sl = DirectSlider(parent=p, range=rng, value=s[key], pageSize=0.1, scale=0.26, pos=(1.12, 0, y + 0.012),
                              frameColor=(0.2, 0.2, 0.25, 0.9), thumb_frameColor=(0.95, 0.65, 0.15, 1), thumb_relief=DGG.FLAT)
            sl["command"] = self._slider(key, sl)
            y -= 0.075
        self.restart_note = OnscreenText(parent=p, text="", pos=(0.1, -0.62), scale=0.03, align=TextNode.ALeft, fg=(1, 0.7, 0.4, 0.9),
                                         font=self.font)
        self._refresh_settings()

    def _slider(self, key, sl):
        def run():
            self.app.settings[key] = float(sl["value"])
            self.app.settings.save()
        return run

    def _refresh_settings(self):
        s = self.app.settings
        for key, b in self.set_rows:
            v = s[key]
            if isinstance(v, bool):
                txt = "On" if v else "Off"
            elif key == "resolution":
                txt = f"{v[0]} x {v[1]}"
            else:
                txt = str(v).capitalize()
            b["text"] = txt
        if s["quality"] != self.app.started_quality:
            self.restart_note.setText("Graphics quality changes apply after restarting the game.")
        else:
            self.restart_note.setText("")

    # ============================================================== update
    def update(self, dt):
        self.t += dt
        app = self.app
        inp = app.inp
        # camera: slow orbit, or close-up on the selected hero
        if self.focus_hero:
            h = self.heroes[self.focus_hero].root
            hp = h.getPos()
            target_pos = hp + Vec3(0.2, 3.3, 1.55)
            look = hp + Vec3(0.85, 0, 1.2)
        else:
            a = math.radians(200 + math.sin(self.t * 0.07) * 25)
            target_pos = self.center + Vec3(math.sin(a) * 8.5 + 1.8, -math.cos(a) * 8.5 - 1, 2.3 + math.sin(self.t * 0.2) * 0.3)
            look = self.center + Vec3(1.4, 0, 1.9)
        cam = app.base.camera
        cur = cam.getPos()
        k = 1.0 if not hasattr(self, "_look") else min(1.0, dt * 1.8)
        cam.setPos(cur + (target_pos - cur) * k)
        if not hasattr(self, "_look"):
            self._look = Vec3(look)
        self._look += (look - self._look) * k
        cam.lookAt(self._look)
        app.base.camLens.setFov(55)
        # idle hero poses
        self.pose_t -= dt
        if self.pose_t <= 0 and not self.focus_hero:
            hid = HERO_ORDER[self.pose_i % 3]
            self.heroes[hid].play(IDLE_POSES[hid], 0.9)
            self.pose_i += 1
            self.pose_t = 3.5
        for h in self.heroes.values():
            h.update(dt, 0.0, True, False, False)
        # keyboard navigation of the main list
        if self.panel is None:
            enabled = [i for i, (_, en) in enumerate(self.main_buttons) if en]
            if inp.pressed("arrow_down") or inp.pressed("s"):
                nxt = [i for i in enabled if i > self.selected]
                self.selected = nxt[0] if nxt else enabled[0]
                app.audio.play("ui_move", 0.5)
            if inp.pressed("arrow_up") or inp.pressed("w"):
                prv = [i for i in enabled if i < self.selected]
                self.selected = prv[-1] if prv else enabled[-1]
                app.audio.play("ui_move", 0.5)
            self.cursor.setPos(0.06, 0.25 - self.selected * 0.14)
            if inp.pressed("enter"):
                self.main_buttons[self.selected][0].commandFunc(None)
        else:
            if not self.focus_hero:
                self.nav.update()
            if inp.pressed("escape"):
                self._close_panel()
            elif self.focus_hero and (inp.pressed("arrow_left") or inp.pressed("a")):
                self._char_step(-1)
            elif self.focus_hero and (inp.pressed("arrow_right") or inp.pressed("d")):
                self._char_step(1)
        app.env.update(dt, self.center)

    def destroy(self):
        self._close_panel()
        for b, _ in self.main_buttons:
            b.destroy()
        for w in (self.cursor, self.title, self.sub, self.tamil, self.footer):
            w.destroy()
        if self.save_info is not None:
            self.save_info.destroy()
        self.shade.destroy()
        self.root.destroy()
        for h in self.heroes.values():
            h.root.removeNode()
        self.heroes = {}
