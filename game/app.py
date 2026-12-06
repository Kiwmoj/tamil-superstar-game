"""Application shell: window, loading screen, shared world, menu <-> game."""
import sys
import time

from panda3d.core import WindowProperties, loadPrcFileData

from . import fonts, savegame
from .settings import GAME_SUBTITLE, GAME_TITLE, Settings


def configure_window(settings, offscreen=False):
    q = settings.q
    w, h = settings["resolution"]
    msaa = q["msaa"]
    prc = [
        f"window-title {GAME_TITLE} - {GAME_SUBTITLE}",
        f"win-size {w} {h}",
        f"fullscreen {'#t' if settings['fullscreen'] else '#f'}",
        "sync-video #t",
        f"framebuffer-multisample {'#t' if msaa else '#f'}",
        f"multisamples {msaa}",
        "textures-power-2 none",
        "audio-library-name p3openal_audio",
        "audio-cache-limit 64",
        "default-directnotify-level warning",
        "notify-level-display error",
        "notify-level-glgsg error",
        "notify-level-text error",
        "notify-level-audio error",
    ]
    if offscreen:
        prc.append("window-type offscreen")
        prc.append("audio-library-name null")
    loadPrcFileData("", "\n".join(prc))
    fonts.configure()


class App:
    def __init__(self, offscreen=False):
        self.settings = Settings()
        self.started_quality = self.settings["quality"]
        configure_window(self.settings, offscreen)
        from direct.showbase.ShowBase import ShowBase
        self.base = base = ShowBase()
        base.disableMouse()
        base.setBackgroundColor(0.05, 0.04, 0.06, 1)
        base.setFrameRateMeter(bool(self.settings["show_fps"]))
        self.font, self.font_bold = fonts.load_fonts(base.loader)
        if self.font is not None:
            from direct.gui import DirectGuiGlobals as DGG
            DGG.setDefaultFont(self.font)
        self.session = None
        self.menu = None
        self._loading()

    # ============================================================ loading
    def _loading(self):
        from direct.gui.OnscreenText import OnscreenText
        base = self.base
        title = OnscreenText(text=GAME_TITLE, pos=(0, 0.15), scale=0.16, fg=(1, 0.78, 0.25, 1), font=self.font_bold)
        sub = OnscreenText(text=GAME_SUBTITLE, pos=(0, 0.04), scale=0.05, fg=(1, 1, 1, 0.85), font=self.font)
        msg = OnscreenText(text="", pos=(0, -0.2), scale=0.04, fg=(1, 1, 1, 0.75), font=self.font)

        def show(text):
            msg.setText(text)
            base.graphicsEngine.renderFrame()
            base.graphicsEngine.renderFrame()

        from .audio import AudioManager
        self.audio = AudioManager(base, self.settings)
        if self.audio.missing():
            show("Composing the soundtrack (first launch only)...")

            def prog(i, n, name):
                if i % 3 == 0:
                    show(f"Composing the soundtrack (first launch only)...  {int(100 * i / max(1, n))}%")
            self.audio.generate(prog)
        show("Tuning the nadaswaram...")
        self.audio.load()

        show("Building Vel Nagar...")
        t0 = time.time()
        from .city import City
        self.city = City(self.settings.q, font=self.font)
        self.city.root.reparentTo(base.render)
        self.build_time = time.time() - t0
        q = self.settings.q
        if q["shaders"]:
            base.render.setShaderAuto()
        base.camLens.setNearFar(0.2, q["far"] + 200)
        show("Lighting the lamps...")
        from .environment import Environment
        self.env = Environment(base, self.city, self.settings)
        self.filters = None
        if q.get("bloom") and q["shaders"]:
            try:
                from direct.filter.CommonFilters import CommonFilters
                self.filters = CommonFilters(base.win, base.cam)
                if not self.filters.setBloom(blend=(0.3, 0.4, 0.3, 0.0), mintrigger=0.75, maxtrigger=1.0, desat=0.1,
                                             intensity=0.6, size="small"):
                    self.filters = None
            except Exception:
                self.filters = None
        from .camera import Input
        self.inp = Input(base)
        for w in (title, sub, msg):
            w.destroy()
        base.taskMgr.add(self._update, "app_update", sort=10)
        self.to_menu()

    # =========================================================== flow
    def to_menu(self):
        if self.session is not None:
            self.session.destroy()
            self.session = None
        if self.menu is None:
            from .menu import MainMenu
            self.menu = MainMenu(self)
        self.inp.clear()

    def _start_session(self, **kw):
        if self.menu is not None:
            self.menu.destroy()
            self.menu = None
        if self.session is not None:
            self.session.destroy()
            self.session = None
        from .gameplay import GameSession
        self.inp.clear()
        self.session = GameSession(self, **kw)

    def new_game(self):
        savegame.delete()
        self._start_session(mode="new")

    def continue_game(self):
        p = savegame.load()
        if p is None:
            return
        self._start_session(mode="continue", progress=p, hero=p.get("hero"))

    def load_game(self):
        p = savegame.load()
        if p is None:
            if self.session is not None:
                self.session.hud.toast("No saved game found.", 1.5)
            return
        self._start_session(mode="continue", progress=p, hero=p.get("hero"))

    def play_mission(self, mid):
        p = savegame.load() or savegame.new_progress()
        self._start_session(mode="mission", progress=p, mission_id=mid)

    def free_roam(self, hero):
        p = savegame.load() or savegame.new_progress()
        self._start_session(mode="free", progress=p, hero=hero)

    def quit(self):
        self.settings.save()
        if self.session is not None and not self.session.director.active:
            pass
        self.base.userExit()

    def apply_settings(self, key):
        s = self.settings
        base = self.base
        if key in ("resolution", "fullscreen"):
            props = WindowProperties()
            w, h = s["resolution"]
            props.setSize(w, h)
            props.setFullscreen(bool(s["fullscreen"]))
            base.win.requestProperties(props)
        elif key == "show_fps":
            base.setFrameRateMeter(bool(s["show_fps"]))

    # ============================================================ frame
    def _update(self, task):
        dt = self.base.clock.getDt()
        ss = self.session
        self.inp.ui_mode = ss is None or ss.paused or ss.doc_open
        self.inp.frame()
        try:
            if self.session is not None:
                self.session.update(dt)
            elif self.menu is not None:
                self.menu.update(min(dt, 0.1))
        except Exception:
            import traceback
            traceback.print_exc()
            if "--strict" in sys.argv:
                raise
        return task.cont

    def run(self):
        self.base.run()
