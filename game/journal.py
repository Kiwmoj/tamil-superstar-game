"""Hero Journal (J / Tab): skills, inventory & shop, side jobs, achievements, stats."""
from direct.gui.DirectGui import DGG, DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import TextNode

from .achievements import ACHIEVEMENTS
from .characters import HERO_ORDER, HEROES
from .progression import ITEM_ORDER, ITEMS, skills_for
from .uinav import ButtonNav

PAGES = ["Skills", "Inventory", "Side Jobs", "Achievements", "Stats"]
BTN_COLORS = ((0.15, 0.15, 0.2, 0.9), (0.85, 0.55, 0.1, 0.95), (0.95, 0.65, 0.15, 1), (0.1, 0.1, 0.1, 0.4))


def _btn(parent, text, cmd, pos, font, w=0.3, scale=0.042, enabled=True):
    b = DirectButton(parent=parent, text=text, text_font=font, text_scale=scale, text_fg=(1, 1, 1, 1),
                     frameColor=BTN_COLORS, frameSize=(-w, w, -0.035, 0.06), relief=DGG.FLAT, pos=pos, command=cmd,
                     rolloverSound=None, clickSound=None)
    if not enabled:
        b["state"] = DGG.DISABLED
        b["text_fg"] = (1, 1, 1, 0.35)
    return b


class Journal:
    def __init__(self, session, page="Skills"):
        self.s = session
        self.page = page
        self.hero = session.player.hero_id
        self.frame = DirectFrame(frameColor=(0.02, 0.02, 0.04, 0.88), frameSize=(-3, 3, -1, 1), sortOrder=80)
        self.body = None
        self.nav = ButtonNav(self.frame, session.inp, session.audio)
        self._build()

    def page_step(self, d):
        self.show(PAGES[(PAGES.index(self.page) + d) % len(PAGES)])

    def _build(self):
        if self.body is not None:
            self.body.destroy()
        s = self.s
        f, fb = s.font, s.font_bold
        self.body = b = DirectFrame(parent=self.frame, frameColor=(0, 0, 0, 0))
        OnscreenText(parent=b, text="HERO JOURNAL", pos=(0, 0.84), scale=0.08, fg=(1, 0.8, 0.3, 1), font=fb)
        pr = s.prog
        xp, need = pr.xp_progress()
        OnscreenText(parent=b, text=f"Level {pr.level}   XP {xp}/{need}   Skill points {pr.points}   Cash Rs {pr.cash}",
                     pos=(0, 0.76), scale=0.04, fg=(1, 1, 1, 0.85), font=f)
        for i, name in enumerate(PAGES):
            bt = _btn(b, name, lambda n=name: self.show(n), (-1.0 + i * 0.5, 0, 0.63), fb, 0.23)
            if name == self.page:
                bt["frameColor"] = (0.85, 0.55, 0.1, 0.95)
        getattr(self, "_page_" + self.page.lower().replace(" ", "_"))(b)
        OnscreenText(parent=b, text="Esc / J  close     Arrows / D-pad + Enter / A  navigate     LB / RB  change page", pos=(0, -0.92), scale=0.035, fg=(1, 1, 1, 0.5), font=f)

    def show(self, page):
        self.page = page
        self.s.audio.play("ui_click", 0.4)
        self._build()

    # -------------------------------------------------------------- pages
    def _page_skills(self, b):
        s, f, fb = self.s, self.s.font, self.s.font_bold
        heroes = [h for h in HERO_ORDER if h in s.unlocked_heroes()] or [s.player.hero_id]
        if self.hero not in heroes:
            self.hero = heroes[0]
        for i, hid in enumerate(heroes):
            bt = _btn(b, HEROES[hid]["name"], lambda h=hid: self._pick_hero(h), (-0.6 + i * 0.6, 0, 0.47), fb, 0.27)
            if hid == self.hero:
                bt["frameColor"] = tuple(HEROES[hid]["color"]) + (0.9,)
        y = 0.3
        for key, name, desc, mx in skills_for(self.hero):
            r = s.prog.rank(self.hero, key)
            pips = "#" * r + "-" * (mx - r)
            OnscreenText(parent=b, text=f"{name}  [{pips}]", pos=(-1.1, y), scale=0.045, align=TextNode.ALeft, fg=(1, 1, 1, 1), font=fb)
            OnscreenText(parent=b, text=desc, pos=(-1.1, y - 0.055), scale=0.033, align=TextNode.ALeft, fg=(1, 1, 1, 0.65), font=f)
            ok = s.prog.can_upgrade(self.hero, key)
            label = "MAX" if r >= mx else "Upgrade (1 pt)"
            _btn(b, label, lambda k=key: self._upgrade(k), (0.85, 0, y - 0.02), fb, 0.25, enabled=ok)
            y -= 0.17
        OnscreenText(parent=b, text="Earn XP by defeating enemies, finding clues, clearing street crimes and finishing jobs. "
                                    "Every level gives one skill point.", pos=(0, -0.72), scale=0.033, fg=(1, 1, 1, 0.55),
                     font=f, wordwrap=60)

    def _pick_hero(self, hid):
        self.hero = hid
        self._build()

    def _upgrade(self, key):
        s = self.s
        if s.prog.upgrade(self.hero, key):
            s.audio.play("mission", 0.5)
            s.player.refresh_stats()
            s.check_achievements()
        self._build()

    def _page_inventory(self, b):
        s, f, fb = self.s, self.s.font, self.s.font_bold
        near = s.near_shop()
        OnscreenText(parent=b, text="Use items in the field with keys 4 / 5 / 6." +
                     ("" if near else "   Visit Annamalai's tea stall to buy more."),
                     pos=(0, 0.47), scale=0.036, fg=(1, 0.9, 0.6, 1), font=f)
        y = 0.3
        for item in ITEM_ORDER:
            it = ITEMS[item]
            OnscreenText(parent=b, text=f"[{it['key']}]  {it['name']}   x{s.prog.count(item)}", pos=(-1.1, y), scale=0.047,
                         align=TextNode.ALeft, fg=(1, 1, 1, 1), font=fb)
            OnscreenText(parent=b, text=it["desc"], pos=(-1.1, y - 0.06), scale=0.034, align=TextNode.ALeft, fg=(1, 1, 1, 0.65), font=f)
            _btn(b, f"Buy  Rs {it['price']}", lambda i=item: self._buy(i), (0.85, 0, y - 0.02), fb, 0.25,
                 enabled=near and s.prog.cash >= it["price"] and s.prog.count(item) < 9)
            y -= 0.2
        found = len(s.progress.get("reels", []))
        OnscreenText(parent=b, text=f"Collectibles: film reels found {found}/{s.total_reels()}", pos=(-1.1, -0.35), scale=0.04,
                     align=TextNode.ALeft, fg=(0.8, 0.9, 1, 1), font=f)
        clues = s.stats.get("clues", 0)
        OnscreenText(parent=b, text=f"Evidence examined: {clues}", pos=(-1.1, -0.43), scale=0.04, align=TextNode.ALeft,
                     fg=(0.8, 0.9, 1, 1), font=f)

    def _buy(self, item):
        s = self.s
        if s.prog.buy(item):
            s.stats["bought"] = s.stats.get("bought", 0) + 1
            s.audio.play("heal", 0.5)
            s.check_achievements()
        self._build()

    def _page_side_jobs(self, b):
        s, f, fb = self.s, self.s.font, self.s.font_bold
        jobs = s.side_jobs_status()
        if not jobs:
            OnscreenText(parent=b, text="No side jobs yet.", pos=(0, 0.3), scale=0.045, fg=(1, 1, 1, 0.7), font=f)
            return
        y = 0.45
        for title, desc, state in jobs:
            col = {"done": (0.5, 1, 0.6, 1), "active": (1, 0.85, 0.3, 1)}.get(state, (1, 1, 1, 1))
            tag = {"done": "[done]", "active": "[active]", "locked": "[locked]"}.get(state, "")
            OnscreenText(parent=b, text=f"{tag}  {title}", pos=(-1.1, y), scale=0.042, align=TextNode.ALeft, fg=col, font=fb)
            OnscreenText(parent=b, text=desc, pos=(-1.0, y - 0.05), scale=0.032, align=TextNode.ALeft, fg=(1, 1, 1, 0.6), font=f,
                         wordwrap=70)
            y -= 0.14
        OnscreenText(parent=b, text="Side jobs show as blue markers in free roam. Walk up and press E.", pos=(0, -0.8),
                     scale=0.033, fg=(1, 1, 1, 0.55), font=f)

    def _page_achievements(self, b):
        s, f = self.s, self.s.font
        ach = s.achievements
        n = sum(1 for a in ACHIEVEMENTS if ach.is_unlocked(a[0]))
        OnscreenText(parent=b, text=f"{n} / {len(ACHIEVEMENTS)} unlocked", pos=(0, 0.5), scale=0.04, fg=(1, 0.9, 0.6, 1), font=f)
        half = (len(ACHIEVEMENTS) + 1) // 2
        for i, (aid, title, desc, _fn) in enumerate(ACHIEVEMENTS):
            col, row = divmod(i, half)
            x = -1.15 + col * 1.2
            y = 0.4 - row * 0.115
            ok = ach.is_unlocked(aid)
            OnscreenText(parent=b, text=("[x] " if ok else "[  ] ") + title, pos=(x, y), scale=0.036, align=TextNode.ALeft,
                         fg=(1, 0.85, 0.3, 1) if ok else (1, 1, 1, 0.45), font=f)
            OnscreenText(parent=b, text=desc, pos=(x + 0.07, y - 0.045), scale=0.027, align=TextNode.ALeft,
                         fg=(1, 1, 1, 0.6 if ok else 0.35), font=f)

    def _page_stats(self, b):
        s, f = self.s, self.s.font
        st = s.stats
        pt = int(s.progress.get("playtime", 0))
        rows = [
            ("Play time", f"{pt // 3600}h {pt % 3600 // 60:02d}m"),
            ("Story chapters", f"{len(s.progress['completed'])} / 6"),
            ("Side jobs", f"{len(s.progress.get('side_done', []))} / {len(s.side_jobs_status())}"),
            ("Enemies defeated", st.get("defeated", 0)),
            ("Stealth takedowns", st.get("takedowns", 0)),
            ("Parry counters", st.get("parries", 0)),
            ("Street crimes stopped", st.get("crimes", 0)),
            ("Clues examined", st.get("clues", 0)),
            ("Knock-outs", st.get("knockouts", 0)),
            ("Damage taken", int(st.get("damage_taken", 0))),
        ]
        for i, (k, v) in enumerate(rows):
            y = 0.45 - i * 0.1
            OnscreenText(parent=b, text=k, pos=(-0.7, y), scale=0.042, align=TextNode.ALeft, fg=(1, 1, 1, 0.75), font=f)
            OnscreenText(parent=b, text=str(v), pos=(0.7, y), scale=0.042, align=TextNode.ARight, fg=(1, 0.9, 0.6, 1), font=f)

    def destroy(self):
        self.frame.destroy()
