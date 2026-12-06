"""Keyboard / gamepad navigation for any DirectGui panel.

Scans a panel for enabled buttons and sliders, orders them by screen
position, and lets arrows / d-pad move a highlight, Enter / A activate, and
left / right adjust sliders. The highlight only appears once the player
navigates, so mouse users see no change.
"""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGuiBase import DirectGuiWidget

HILITE = (0.95, 0.65, 0.15, 1)


class ButtonNav:
    def __init__(self, root, inp, audio=None):
        self.root = root
        self.inp = inp
        self.audio = audio
        self.items = []
        self.i = 0
        self.active = False
        self.cur = None
        self.cur_color = None
        self.pending = False

    def _scan(self):
        out = []
        if self.root is None or self.root.isEmpty():
            return out
        a2d = self.root.getTop()
        for np in self.root.findAllMatches("**/+PGItem"):
            name = np.getName()
            gid = name.split("-", 1)[-1]
            w = DirectGuiWidget.guiDict.get(gid)
            if w is None or np.isHidden():
                continue
            kind = type(w).__name__
            if kind == "DirectButton":
                if np.getParent().getName().startswith("DirectSlider"):
                    continue
                if w["state"] == DGG.DISABLED:
                    continue
            elif kind != "DirectSlider":
                continue
            p = np.getPos(a2d)
            out.append((-round(p.z, 2), round(p.x, 2), w))
        out.sort(key=lambda t: (t[0], t[1]))
        return [t[2] for t in out]

    def _highlight(self, w):
        if self.cur is not None and self.cur is not w:
            try:
                if self.cur_color is not None:
                    self.cur["frameColor"] = self.cur_color
            except Exception:
                pass
            self.cur = None
        if w is not None and self.cur is not w and type(w).__name__ == "DirectButton":
            self.cur_color = w["frameColor"]
            fc = w["frameColor"]
            if isinstance(fc, (list, tuple)) and fc and isinstance(fc[0], (list, tuple)):
                w["frameColor"] = (HILITE,) + tuple(fc[1:])
            else:
                w["frameColor"] = HILITE
            self.cur = w
        elif w is not None and type(w).__name__ == "DirectSlider":
            self.cur = w
            self.cur_color = None

    def update(self):
        inp = self.inp
        if self.pending:
            self.pending = False
            items = self._scan()
            if items:
                self.i = min(self.i, len(items) - 1)
                self._highlight(items[self.i])
        up, down = inp.pressed("arrow_up"), inp.pressed("arrow_down")
        left, right = inp.pressed("arrow_left"), inp.pressed("arrow_right")
        ok = inp.pressed("enter")
        if not (up or down or left or right or ok):
            return
        items = self._scan()
        if not items:
            return
        prev = self.cur if self.cur in items else None
        if prev is not None:
            self.i = items.index(prev)
        self.i = min(self.i, len(items) - 1)
        if not self.active:
            self.active = True
            self._highlight(items[self.i])
            if not ok:
                return
        w = items[self.i]
        slider = type(w).__name__ == "DirectSlider"
        if slider and (left or right):
            lo, hi = w["range"]
            w["value"] = max(lo, min(hi, w["value"] + (hi - lo) * (0.05 if right else -0.05)))
            w.commandFunc()
            return
        if up or left:
            self.i = (self.i - 1) % len(items)
        elif down or right:
            self.i = (self.i + 1) % len(items)
        elif ok and not slider:
            for k in ("enter", "space"):
                inp.consume(k)
            self._highlight(None)
            self.cur = None
            self.pending = True
            if self.audio is not None:
                self.audio.play("ui_click", 0.5)
            w.commandFunc(None)
            return
        if self.audio is not None:
            self.audio.play("ui_move", 0.4)
        self._highlight(items[self.i])
