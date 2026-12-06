"""Procedural articulated humanoid with blended procedural + keyframed animation.

Each character is an 11-segment rig (hips, torso, head, arms, forearms,
thighs, shins). Locomotion (walk / run / crouch / air / fighting stance) is
synthesised from gait parameters so every hero moves differently; actions
(combos, finishers, hit reactions, cinematic poses) are keyframed poses that
blend on top.
"""
import math

from panda3d.core import NodePath

from .meshgen import MeshBuilder, shade

JOINTS = ("hips", "torso", "head", "sh_l", "el_l", "sh_r", "el_r", "hip_l", "kn_l", "hip_r", "kn_r", "pivot")
HIPS_Z = 0.97


# ============================================================== geometry
def _part(name):
    return MeshBuilder(name)



def _attach(joint, mb):
    """Attach a body-part mesh. Meshes are modelled facing -Y; the rig and
    all movement code treat +Y as forward, so turn each part around its joint."""
    np = joint.attachNewNode(mb.build())
    np.setH(180)
    np.flattenLight()
    return np

def build_rig(look, scale=1.0):
    """Returns (root NodePath, joints dict)."""
    skin = look.get("skin", (0.6, 0.42, 0.3))
    shirt = look.get("shirt", (0.8, 0.8, 0.8))
    pants = look.get("pants", (0.2, 0.2, 0.25))
    shoes = look.get("shoes", (0.1, 0.08, 0.07))
    hair = look.get("hair", (0.05, 0.04, 0.04))
    width = look.get("build", 1.0)
    sleeves = look.get("sleeves", "half")
    jacket = look.get("jacket")
    skirt = look.get("skirt")          # (color, length) lungi/veshti/saree
    belly = look.get("belly", 0.0)

    root = NodePath("character")
    pivot = root.attachNewNode("pivot")
    pivot.setZ(HIPS_Z)
    body = pivot.attachNewNode("body")
    body.setZ(-HIPS_Z)
    hips = body.attachNewNode("hips")
    hips.setZ(HIPS_Z)

    # pelvis
    mb = _part("pelvis")
    mb.box(-0.17 * width, -0.11, -0.12, 0.17 * width, 0.11, 0.12, pants)
    mb.box(-0.175 * width, -0.115, 0.07, 0.175 * width, 0.115, 0.12, look.get("belt", (0.12, 0.08, 0.05)))
    if skirt:
        col, length = skirt
        mb.cylinder(0, 0, -length, 0.27 * width, length + 0.1, col, segs=10, radius_top=0.19 * width, caps=False)
        mb.box(-0.02, -0.2, -length * 0.8, 0.02, -0.19, 0.05, shade(col, 0.8))
        stripes = look.get("skirt_stripes")
        if stripes:
            for k in range(3):
                z = -length + 0.05 + k * length * 0.28
                mb.cylinder(0, 0, z, 0.27 * width - (0.08 * width) * ((z + length) / (length + 0.1)) + 0.005, 0.04,
                            stripes, segs=10, caps=False)
    coat = look.get("coat_tail")
    if coat:  # long winter-coat skirt panels hanging from the waist
        cw = 0.19 * width
        mb.box(-cw - 0.02, -0.14, -0.42, -0.03, -0.12, 0.12, coat)
        mb.box(0.03, -0.14, -0.42, cw + 0.02, -0.12, 0.12, coat)
        mb.box(-cw - 0.02, 0.12, -0.46, cw + 0.02, 0.14, 0.12, coat)
        mb.box(-cw - 0.04, -0.14, -0.4, -cw - 0.02, 0.14, 0.12, shade(coat, 0.85))
        mb.box(cw + 0.02, -0.14, -0.4, cw + 0.04, 0.14, 0.12, shade(coat, 0.85))
    _attach(hips, mb)

    torso = hips.attachNewNode("torso")
    torso.setZ(0.1)
    mb = _part("torso")
    w = 0.2 * width
    mb.box(-w * 0.85 - belly * 0.05, -0.11 - belly * 0.06, 0.0, w * 0.85 + belly * 0.05, 0.11 + belly * 0.04, 0.28, shirt)
    mb.box(-w, -0.12, 0.25, w, 0.12, 0.5, shirt)
    mb.box(-w * 0.75, -0.1, 0.5, w * 0.75, 0.1, 0.54, shirt)
    mb.cylinder(0, 0, 0.5, 0.055, 0.1, skin, segs=8)
    # collar V
    mb.box(-0.06, -0.125, 0.42, 0.06, -0.12, 0.52, skin)
    if look.get("pattern") == "check":
        dark = shade(shirt, 0.65)
        for k in range(5):
            z = 0.04 + k * 0.1
            mb.box(-w - 0.002, -0.125, z, w + 0.002, -0.121, z + 0.03, dark)
            mb.box(-w - 0.002, 0.121, z, w + 0.002, 0.125, z + 0.03, dark)
        for k in range(5):
            x = -w + 0.04 + k * w * 0.48
            mb.box(x, -0.125, 0.0, x + 0.025, -0.121, 0.5, dark)
    if jacket:
        jw = w + 0.025
        mb.box(-jw, -0.135, 0.0, -0.05, -0.115, 0.52, jacket)
        mb.box(0.05, -0.135, 0.0, jw, -0.115, 0.52, jacket)
        mb.box(-jw, 0.115, 0.0, jw, 0.135, 0.52, jacket)
        mb.box(-jw - 0.02, -0.135, 0.0, -jw, 0.135, 0.52, jacket)
        mb.box(jw, -0.135, 0.0, jw + 0.02, 0.135, 0.52, jacket)
        mb.box(-0.09, -0.14, 0.38, -0.04, -0.13, 0.52, shade(jacket, 1.25))
        mb.box(0.04, -0.14, 0.38, 0.09, -0.13, 0.52, shade(jacket, 1.25))
    if look.get("scarf"):
        sc = look["scarf"]
        mb.cylinder(0, 0, 0.47, 0.085, 0.08, sc, segs=10)
        mb.box(-0.05, -0.135, 0.22, 0.0, -0.12, 0.5, sc)
    if look.get("chain"):
        mb.box(-0.07, -0.126, 0.43, 0.07, -0.118, 0.45, (0.95, 0.78, 0.2))
        mb.box(-0.02, -0.127, 0.36, 0.02, -0.118, 0.43, (0.95, 0.78, 0.2))
    if look.get("towel"):  # shoulder towel (thundu)
        tc = look["towel"]
        mb.box(-w - 0.01, -0.13, 0.42, -w + 0.12, 0.13, 0.56, tc)
        mb.box(-w - 0.01, -0.13, 0.1, -w + 0.06, -0.11, 0.45, tc)
    _attach(torso, mb)

    head = torso.attachNewNode("head")
    head.setZ(0.58)
    mb = _part("head")
    mb.sphere(0, 0, 0.12, 0.115, skin, segs=12, rings=9, scale=(0.9, 1.0, 1.12))
    mb.box(-0.018, -0.12, 0.08, 0.018, -0.095, 0.13, shade(skin, 0.92))  # nose
    for ex in (-0.04, 0.04):
        mb.box(ex - 0.016, -0.104, 0.135, ex + 0.016, -0.096, 0.152, (0.97, 0.97, 0.95))
        mb.box(ex - 0.008, -0.106, 0.137, ex + 0.008, -0.1, 0.15, (0.08, 0.05, 0.03))
        mb.box(ex - 0.022, -0.107, 0.165, ex + 0.022, -0.097, 0.175, shade(hair, 1.0))  # brows
    for ex in (-0.105, 0.105):
        mb.sphere(ex, 0.0, 0.12, 0.028, skin, segs=6, rings=4, scale=(0.5, 1, 1.2))
    mb.box(-0.03, -0.103, 0.055, 0.03, -0.097, 0.065, (0.45, 0.2, 0.18))  # mouth
    style = look.get("hair_style", "short")
    hc = hair
    if style != "bald":
        mb.sphere(0, 0.012, 0.15, 0.123, hc, segs=12, rings=8, hemi=True, scale=(0.95, 1.05, 1.0))
        mb.box(-0.11, -0.02, 0.1, 0.11, 0.12, 0.2, hc)
        if style == "swept":
            mb.sphere(0.02, -0.07, 0.235, 0.07, hc, segs=8, rings=5, scale=(1.4, 0.9, 0.6))
        elif style == "wavy":
            mb.sphere(-0.03, -0.06, 0.24, 0.07, hc, segs=8, rings=5, scale=(1.5, 1.0, 0.55))
            mb.sphere(0.0, 0.08, 0.15, 0.1, hc, segs=8, rings=5, scale=(1.1, 0.8, 0.9))
        elif style == "slick":  # combed straight back with volume at the crown
            mb.sphere(0.0, 0.0, 0.235, 0.085, hc, segs=8, rings=5, scale=(1.3, 1.3, 0.55))
            mb.sphere(0.0, 0.09, 0.17, 0.1, hc, segs=8, rings=5, scale=(1.1, 0.9, 0.9))
            mb.box(-0.105, -0.06, 0.1, -0.095, 0.05, 0.19, hc)
            mb.box(0.095, -0.06, 0.1, 0.105, 0.05, 0.19, hc)
        elif style == "long":
            mb.box(-0.12, 0.0, -0.05, 0.12, 0.13, 0.18, hc)
        elif style == "bun":
            mb.sphere(0, 0.12, 0.17, 0.06, hc, segs=8, rings=5)
            mb.box(-0.12, 0.0, -0.08, 0.12, 0.12, 0.18, hc)
    else:
        mb.box(-0.115, -0.02, 0.06, 0.115, 0.11, 0.15, hc)
    beard = look.get("beard")
    bc = look.get("beard_color", hair)
    if beard in ("stubble", "full", "goatee"):
        th = 0.012 if beard == "stubble" else 0.03
        col = shade(bc, 1.0) if beard != "stubble" else tuple(0.5 * a + 0.5 * b for a, b in zip(bc, skin))
        mb.box(-0.085, -0.1 - th, -0.005, 0.085, -0.03, 0.06, col)
        mb.box(-0.1, -0.06, 0.0, -0.085, 0.05, 0.12, col)
        mb.box(0.085, -0.06, 0.0, 0.1, 0.05, 0.12, col)
        if beard == "full":
            mb.box(-0.06, -0.12, -0.04, 0.06, -0.05, 0.02, col)
    if look.get("mustache") or beard in ("full", "goatee", "stubble"):
        mc = look.get("mustache_color", bc)
        thick = 0.02 if look.get("mustache") == "thick" else 0.013
        mb.box(-0.045, -0.112, 0.07, 0.045, -0.1, 0.07 + thick, mc)
    if look.get("glasses") == "sun":
        g = (0.03, 0.03, 0.035)
        mb.box(-0.075, -0.118, 0.125, -0.012, -0.108, 0.165, g)
        mb.box(0.012, -0.118, 0.125, 0.075, -0.108, 0.165, g)
        mb.box(-0.012, -0.117, 0.15, 0.012, -0.11, 0.158, g)
        mb.box(-0.105, -0.11, 0.15, -0.098, 0.04, 0.158, g)
        mb.box(0.098, -0.11, 0.15, 0.105, 0.04, 0.158, g)
    elif look.get("glasses") == "frames":  # thick dark rectangular frames, clear lenses
        g = (0.05, 0.04, 0.04)
        for ex in (-0.042, 0.042):
            mb.box(ex - 0.034, -0.116, 0.12, ex + 0.034, -0.109, 0.128, g)
            mb.box(ex - 0.034, -0.116, 0.16, ex + 0.034, -0.109, 0.17, g)
            mb.box(ex - 0.034, -0.116, 0.12, ex - 0.027, -0.109, 0.17, g)
            mb.box(ex + 0.027, -0.116, 0.12, ex + 0.034, -0.109, 0.17, g)
        mb.box(-0.008, -0.116, 0.15, 0.008, -0.11, 0.157, g)
        mb.box(-0.105, -0.11, 0.155, -0.098, 0.04, 0.163, g)
        mb.box(0.098, -0.11, 0.155, 0.105, 0.04, 0.163, g)
    elif look.get("glasses") == "specs":
        g = (0.25, 0.2, 0.15)
        for ex in (-0.04, 0.04):
            mb.box(ex - 0.03, -0.114, 0.125, ex + 0.03, -0.11, 0.13, g)
            mb.box(ex - 0.03, -0.114, 0.16, ex + 0.03, -0.11, 0.165, g)
    if look.get("bindi"):
        mb.box(-0.008, -0.111, 0.175, 0.008, -0.105, 0.19, look["bindi"])
    if look.get("tilak"):
        mb.box(-0.006, -0.112, 0.17, 0.006, -0.104, 0.215, (0.9, 0.2, 0.1))
        mb.box(-0.035, -0.111, 0.19, 0.035, -0.104, 0.198, (0.95, 0.95, 0.9))
    if look.get("headband"):
        mb.cylinder(0, 0.0, 0.17, 0.122, 0.03, look["headband"], segs=12, caps=False)
    if look.get("flowers"):  # jasmine strand in the hair
        mb.box(-0.06, 0.12, 0.08, 0.06, 0.14, 0.2, (0.98, 0.98, 0.95))
    _attach(head, mb)

    joints = {"pivot": pivot, "body": body, "hips": hips, "torso": torso, "head": head}
    arm_col = shirt if sleeves == "long" else skin
    sleeve_col = jacket if jacket else shirt
    for side, sx in (("l", -1), ("r", 1)):
        sh = torso.attachNewNode("sh_" + side)
        sh.setPos(sx * (w + 0.05), 0, 0.46)
        mb = _part("uarm")
        if sleeves == "none":
            mb.cylinder(0, 0, -0.29, 0.05, 0.31, skin, segs=8)
        else:
            mb.cylinder(0, 0, -0.29, 0.05, 0.31, skin, segs=8)
            mb.cylinder(0, 0, -0.17 if sleeves == "half" else -0.3, 0.064, 0.22 if sleeves == "half" else 0.35,
                        sleeve_col if (jacket or sleeves != "none") else shirt, segs=8)
        mb.sphere(0, 0, 0.0, 0.066, sleeve_col if sleeves != "none" else skin, segs=8, rings=5)
        _attach(sh, mb)
        el = sh.attachNewNode("el_" + side)
        el.setZ(-0.29)
        mb = _part("farm")
        fcol = (jacket or shirt) if sleeves == "long" else skin
        mb.cylinder(0, 0, -0.25, 0.042, 0.26, fcol, segs=8, radius_top=0.048)
        mb.box(-0.035, -0.045, -0.35, 0.035, 0.045, -0.24, skin)
        if look.get("bangle") and side == "r":
            mb.cylinder(0, 0, -0.24, 0.05, 0.025, look["bangle"], segs=8, caps=False)
        if look.get("watch") and side == "l":
            mb.box(-0.05, -0.05, -0.24, 0.05, 0.05, -0.21, (0.1, 0.1, 0.1))
        _attach(el, mb)
        hand = el.attachNewNode("hand_" + side)
        hand.setZ(-0.32)
        joints["sh_" + side] = sh
        joints["el_" + side] = el
        joints["hand_" + side] = hand

        hp = hips.attachNewNode("hip_" + side)
        hp.setPos(sx * 0.095 * width, 0, -0.06)
        mb = _part("thigh")
        mb.cylinder(0, 0, -0.45, 0.068, 0.47, pants, segs=8, radius_top=0.082)
        _attach(hp, mb)
        kn = hp.attachNewNode("kn_" + side)
        kn.setZ(-0.45)
        mb = _part("shin")
        shin_col = skin if (skirt and look.get("bare_legs")) else pants
        mb.cylinder(0, 0, -0.4, 0.052, 0.41, shin_col, segs=8, radius_top=0.064)
        mb.box(-0.055, -0.15, -0.5, 0.055, 0.07, -0.4, shoes)
        if look.get("boots"):
            mb.cylinder(0, 0, -0.42, 0.062, 0.16, shoes, segs=8)
        _attach(kn, mb)
        joints["hip_" + side] = hp
        joints["kn_" + side] = kn
    root.setScale(scale)
    return root, joints


# ============================================================ animation
def P(**kw):
    """Pose helper: joint=(h,p,r); bodyz=float."""
    return kw


ANIMS = {
    # ---------------- shared / generic
    "jab": dict(dur=0.32, keys=[
        (0.0, P(sh_r=(0, 40, -10), el_r=(0, 110, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0), torso=(10, 0, 0))),
        (0.08, P(sh_r=(0, 90, -5), el_r=(0, 5, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0), torso=(-25, -6, 0))),
        (0.18, P(sh_r=(0, 88, -5), el_r=(0, 8, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0), torso=(-25, -6, 0))),
        (0.32, P(sh_r=(0, 55, -10), el_r=(0, 100, 0), sh_l=(0, 60, 10), el_l=(0, 105, 0), torso=(0, 0, 0)))]),
    "cross": dict(dur=0.34, keys=[
        (0.0, P(sh_l=(0, 40, 10), el_l=(0, 110, 0), sh_r=(0, 60, -10), el_r=(0, 110, 0), torso=(-10, 0, 0))),
        (0.09, P(sh_l=(0, 92, 5), el_l=(0, 5, 0), sh_r=(0, 60, -10), el_r=(0, 115, 0), torso=(30, -8, 0))),
        (0.2, P(sh_l=(0, 90, 5), el_l=(0, 8, 0), sh_r=(0, 60, -10), el_r=(0, 115, 0), torso=(30, -8, 0))),
        (0.34, P(sh_l=(0, 55, 10), el_l=(0, 100, 0), sh_r=(0, 55, -10), el_r=(0, 100, 0), torso=(0, 0, 0)))]),
    "hook": dict(dur=0.4, keys=[
        (0.0, P(torso=(-35, 0, 0), sh_r=(0, 70, -65), el_r=(0, 95, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0))),
        (0.13, P(torso=(40, -6, 0), sh_r=(0, 88, -15), el_r=(0, 90, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0))),
        (0.24, P(torso=(42, -6, 0), sh_r=(0, 85, -10), el_r=(0, 90, 0), sh_l=(0, 60, 10), el_l=(0, 110, 0))),
        (0.4, P(torso=(0, 0, 0), sh_r=(0, 55, -10), el_r=(0, 100, 0), sh_l=(0, 55, 10), el_l=(0, 100, 0)))]),
    "uppercut": dict(dur=0.45, keys=[
        (0.0, P(sh_r=(0, 15, -10), el_r=(0, 125, 0), torso=(-15, -12, 0), hip_l=(0, 25, 0), kn_l=(0, -40, 0), hip_r=(0, 10, 0), kn_r=(0, -30, 0), bodyz=-0.12)),
        (0.12, P(sh_r=(0, 160, -5), el_r=(0, 55, 0), torso=(-10, 8, 0), hip_l=(0, 5, 0), kn_l=(0, -5, 0), hip_r=(0, -5, 0), kn_r=(0, -5, 0), bodyz=0.12)),
        (0.25, P(sh_r=(0, 165, -5), el_r=(0, 50, 0), torso=(-10, 10, 0), bodyz=0.1)),
        (0.45, P(sh_r=(0, 55, -10), el_r=(0, 100, 0), torso=(0, 0, 0), bodyz=0.0))]),
    "spin_kick": dict(dur=0.55, keys=[
        (0.0, P(pivot=(0, 0, 0), hip_r=(0, 0, 0), kn_r=(0, -20, 0), hip_l=(0, 10, 0), kn_l=(0, -30, 0), sh_l=(0, 30, 40), sh_r=(0, 30, -40), bodyz=0.0)),
        (0.12, P(pivot=(140, 0, 0), hip_r=(0, 88, -10), kn_r=(0, -5, 0), hip_l=(0, -10, 0), kn_l=(0, -45, 0), sh_l=(0, 20, 70), sh_r=(0, 20, -70), bodyz=0.25)),
        (0.3, P(pivot=(300, 0, 0), hip_r=(0, 90, -10), kn_r=(0, -5, 0), hip_l=(0, -10, 0), kn_l=(0, -45, 0), sh_l=(0, 20, 70), sh_r=(0, 20, -70), bodyz=0.25)),
        (0.55, P(pivot=(360, 0, 0), hip_r=(0, 0, 0), kn_r=(0, -10, 0), hip_l=(0, 0, 0), kn_l=(0, -10, 0), sh_l=(0, 50, 10), sh_r=(0, 50, -10), bodyz=0.0))]),
    "flying_kick": dict(dur=0.62, keys=[
        (0.0, P(hip_l=(0, 40, 0), kn_l=(0, -80, 0), hip_r=(0, 40, 0), kn_r=(0, -80, 0), torso=(0, -15, 0), bodyz=-0.22)),
        (0.14, P(hip_r=(0, 92, 0), kn_r=(0, 0, 0), hip_l=(0, -25, 0), kn_l=(0, -105, 0), torso=(0, 18, 0), sh_l=(0, 10, 70), sh_r=(0, 10, -70), bodyz=0.55)),
        (0.36, P(hip_r=(0, 90, 0), kn_r=(0, 0, 0), hip_l=(0, -25, 0), kn_l=(0, -100, 0), torso=(0, 18, 0), sh_l=(0, 10, 70), sh_r=(0, 10, -70), bodyz=0.4)),
        (0.62, P(hip_r=(0, 20, 0), kn_r=(0, -30, 0), hip_l=(0, 20, 0), kn_l=(0, -30, 0), torso=(0, -5, 0), bodyz=-0.05))]),
    "slide_kick": dict(dur=0.6, keys=[
        (0.0, P(bodyz=0.0, torso=(0, 0, 0))),
        (0.12, P(bodyz=-0.55, hip_r=(0, 80, 0), kn_r=(0, -5, 0), hip_l=(0, 20, 0), kn_l=(0, -120, 0), torso=(0, 40, 0), sh_l=(0, -40, 20), sh_r=(0, -40, -20))),
        (0.4, P(bodyz=-0.55, hip_r=(0, 82, 0), kn_r=(0, -5, 0), hip_l=(0, 20, 0), kn_l=(0, -120, 0), torso=(0, 40, 0), sh_l=(0, -40, 20), sh_r=(0, -40, -20))),
        (0.6, P(bodyz=0.0, torso=(0, 0, 0)))]),
    "haymaker": dict(dur=0.62, keys=[
        (0.0, P(torso=(0, 0, 0), sh_r=(0, 40, -20), el_r=(0, 90, 0))),
        (0.22, P(torso=(-45, 6, 0), sh_r=(0, -25, -75), el_r=(0, 60, 0), sh_l=(0, 70, 30), el_l=(0, 60, 0))),
        (0.32, P(torso=(50, -12, 0), sh_r=(0, 90, -8), el_r=(0, 10, 0), sh_l=(0, 20, 20), el_l=(0, 70, 0))),
        (0.42, P(torso=(52, -12, 0), sh_r=(0, 88, -8), el_r=(0, 10, 0), sh_l=(0, 20, 20), el_l=(0, 70, 0))),
        (0.62, P(torso=(0, 0, 0), sh_r=(0, 30, -15), el_r=(0, 60, 0), sh_l=(0, 20, 15), el_l=(0, 50, 0)))]),
    "hammer": dict(dur=0.7, keys=[
        (0.0, P(sh_r=(0, 40, -10), el_r=(0, 80, 0), torso=(0, 0, 0))),
        (0.25, P(sh_r=(0, 175, -5), el_r=(0, 40, 0), sh_l=(0, 160, 5), el_l=(0, 40, 0), torso=(0, 15, 0), bodyz=0.05)),
        (0.36, P(sh_r=(0, 60, -5), el_r=(0, 5, 0), sh_l=(0, 55, 5), el_l=(0, 5, 0), torso=(0, -25, 0), bodyz=-0.12, hip_l=(0, 20, 0), kn_l=(0, -40, 0), hip_r=(0, 20, 0), kn_r=(0, -40, 0))),
        (0.5, P(sh_r=(0, 60, -5), el_r=(0, 5, 0), sh_l=(0, 55, 5), el_l=(0, 5, 0), torso=(0, -25, 0), bodyz=-0.12)),
        (0.7, P(sh_r=(0, 30, -10), el_r=(0, 60, 0), torso=(0, 0, 0), bodyz=0.0))]),
    "double_palm": dict(dur=0.6, keys=[
        (0.0, P(sh_l=(0, 0, 10), el_l=(0, 120, 0), sh_r=(0, 0, -10), el_r=(0, 120, 0), torso=(0, 5, 0))),
        (0.18, P(sh_l=(0, -10, 15), el_l=(0, 130, 0), sh_r=(0, -10, -15), el_r=(0, 130, 0), torso=(0, 12, 0), bodyz=-0.05)),
        (0.28, P(sh_l=(0, 88, 8), el_l=(0, 0, 0), sh_r=(0, 88, -8), el_r=(0, 0, 0), torso=(0, -15, 0), hip_l=(0, 30, 0), kn_l=(0, -20, 0), hip_r=(0, -20, 0))),
        (0.42, P(sh_l=(0, 88, 8), el_l=(0, 0, 0), sh_r=(0, 88, -8), el_r=(0, 0, 0), torso=(0, -15, 0))),
        (0.6, P(sh_l=(0, 30, 10), el_l=(0, 60, 0), sh_r=(0, 30, -10), el_r=(0, 60, 0), torso=(0, 0, 0)))]),
    "stomp": dict(dur=1.0, keys=[
        (0.0, P(hip_r=(0, 0, 0), kn_r=(0, 0, 0), sh_l=(0, 0, 0), sh_r=(0, 0, 0))),
        (0.35, P(hip_r=(0, 95, 0), kn_r=(0, -95, 0), sh_l=(0, 30, 70), sh_r=(0, 30, -70), torso=(0, 8, 0), head=(0, 10, 0))),
        (0.48, P(hip_r=(0, 15, 0), kn_r=(0, -10, 0), hip_l=(0, 10, 0), kn_l=(0, -40, 0), sh_l=(0, 10, 50), sh_r=(0, 10, -50), torso=(0, -20, 0), bodyz=-0.15)),
        (0.75, P(hip_r=(0, 15, 0), kn_r=(0, -10, 0), hip_l=(0, 10, 0), kn_l=(0, -40, 0), sh_l=(0, 10, 50), sh_r=(0, 10, -50), torso=(0, -20, 0), bodyz=-0.15)),
        (1.0, P(torso=(0, 0, 0), bodyz=0.0))]),
    "shoulder_charge": dict(dur=0.55, keys=[
        (0.0, P(torso=(-20, 0, 0))),
        (0.15, P(torso=(-60, -25, 0), sh_l=(0, 60, 10), el_l=(0, 100, 0), sh_r=(0, 10, -20), el_r=(0, 60, 0), hip_l=(0, 40, 0), kn_l=(0, -30, 0), hip_r=(0, -30, 0), bodyz=-0.1)),
        (0.38, P(torso=(-60, -25, 0), sh_l=(0, 60, 10), el_l=(0, 100, 0), sh_r=(0, 10, -20), el_r=(0, 60, 0), hip_l=(0, 40, 0), kn_l=(0, -30, 0), hip_r=(0, -30, 0), bodyz=-0.1)),
        (0.55, P(torso=(0, 0, 0)))]),
    "palm_strike": dict(dur=0.32, keys=[
        (0.0, P(sh_r=(0, 20, -15), el_r=(0, 120, 0), torso=(15, 0, 0), hip_l=(0, 30, 12), kn_l=(0, -35, 0), hip_r=(0, -20, -12), kn_r=(0, -20, 0), bodyz=-0.12)),
        (0.08, P(sh_r=(0, 92, 0), el_r=(0, 0, 0), sh_l=(0, 40, 30), el_l=(0, 120, 0), torso=(-30, -5, 0), hip_l=(0, 30, 12), kn_l=(0, -35, 0), hip_r=(0, -20, -12), kn_r=(0, -20, 0), bodyz=-0.12)),
        (0.17, P(sh_r=(0, 90, 0), el_r=(0, 0, 0), sh_l=(0, 40, 30), el_l=(0, 120, 0), torso=(-30, -5, 0), bodyz=-0.12)),
        (0.32, P(sh_r=(0, 50, -15), el_r=(0, 100, 0), torso=(0, 0, 0), bodyz=-0.06))]),
    "elbow": dict(dur=0.36, keys=[
        (0.0, P(torso=(-30, 0, 0), sh_l=(0, 80, -40), el_l=(0, 150, 0), bodyz=-0.1)),
        (0.1, P(torso=(45, -6, 0), sh_l=(0, 85, 60), el_l=(0, 150, 0), sh_r=(0, 40, -20), el_r=(0, 110, 0), bodyz=-0.1)),
        (0.2, P(torso=(45, -6, 0), sh_l=(0, 85, 60), el_l=(0, 150, 0), sh_r=(0, 40, -20), el_r=(0, 110, 0), bodyz=-0.1)),
        (0.36, P(torso=(0, 0, 0), sh_l=(0, 55, 10), el_l=(0, 100, 0), bodyz=-0.06))]),
    "side_kick": dict(dur=0.5, keys=[
        (0.0, P(pivot=(0, 0, 0), hip_r=(0, 30, 0), kn_r=(0, -90, 0))),
        (0.14, P(pivot=(70, 0, 0), hip_r=(0, 95, 0), kn_r=(0, 0, 0), torso=(-60, 25, 0), sh_l=(0, 40, 40), el_l=(0, 90, 0), sh_r=(0, 30, -20), el_r=(0, 100, 0))),
        (0.3, P(pivot=(70, 0, 0), hip_r=(0, 95, 0), kn_r=(0, 0, 0), torso=(-60, 25, 0), sh_l=(0, 40, 40), el_l=(0, 90, 0), sh_r=(0, 30, -20), el_r=(0, 100, 0))),
        (0.5, P(pivot=(0, 0, 0), hip_r=(0, 10, 0), kn_r=(0, -20, 0), torso=(0, 0, 0)))]),
    "knee": dict(dur=0.42, keys=[
        (0.0, P(sh_l=(0, 80, 20), el_l=(0, 60, 0), sh_r=(0, 80, -20), el_r=(0, 60, 0))),
        (0.14, P(hip_r=(0, 105, 0), kn_r=(0, -125, 0), sh_l=(0, 60, 10), el_l=(0, 100, 0), sh_r=(0, 60, -10), el_r=(0, 100, 0), torso=(0, -15, 0), bodyz=0.08)),
        (0.26, P(hip_r=(0, 105, 0), kn_r=(0, -125, 0), sh_l=(0, 60, 10), el_l=(0, 100, 0), sh_r=(0, 60, -10), el_r=(0, 100, 0), torso=(0, -15, 0), bodyz=0.08)),
        (0.42, P(hip_r=(0, 0, 0), kn_r=(0, 0, 0), torso=(0, 0, 0), bodyz=0.0))]),
    "block": dict(dur=0.3, hold=True, keys=[
        (0.0, P(sh_l=(0, 40, 20), el_l=(0, 80, 0), sh_r=(0, 40, -20), el_r=(0, 80, 0))),
        (0.08, P(sh_l=(0, 105, 28), el_l=(0, 125, 0), sh_r=(0, 105, -28), el_r=(0, 125, 0), torso=(0, -6, 0), head=(0, -10, 0), bodyz=-0.06)),
        (0.3, P(sh_l=(0, 105, 28), el_l=(0, 125, 0), sh_r=(0, 105, -28), el_r=(0, 125, 0), torso=(0, -6, 0), head=(0, -10, 0), bodyz=-0.06))]),
    "counter": dict(dur=0.55, keys=[
        (0.0, P(sh_l=(0, 105, 28), el_l=(0, 125, 0), sh_r=(0, 105, -28), el_r=(0, 125, 0))),
        (0.1, P(torso=(-50, 0, 0), sh_l=(0, 90, 50), el_l=(0, 40, 0), sh_r=(0, 30, -20), el_r=(0, 120, 0), bodyz=-0.1)),
        (0.22, P(torso=(40, -10, 0), sh_l=(0, 60, 20), el_l=(0, 80, 0), sh_r=(0, 95, 0), el_r=(0, 0, 0), bodyz=-0.12)),
        (0.36, P(torso=(40, -10, 0), sh_r=(0, 95, 0), el_r=(0, 0, 0), bodyz=-0.12)),
        (0.55, P(torso=(0, 0, 0), bodyz=0.0))]),
    "takedown": dict(dur=1.3, keys=[
        (0.0, P(sh_l=(0, 60, 10), el_l=(0, 60, 0), sh_r=(0, 60, -10), el_r=(0, 60, 0))),
        (0.2, P(sh_l=(0, 95, -35), el_l=(0, 100, 0), sh_r=(0, 95, 35), el_r=(0, 100, 0), torso=(0, 10, 0), bodyz=-0.05)),
        (1.0, P(sh_l=(0, 95, -35), el_l=(0, 100, 0), sh_r=(0, 95, 35), el_r=(0, 100, 0), torso=(8, 15, 0), bodyz=-0.15, hip_l=(0, 30, 0), kn_l=(0, -40, 0))),
        (1.3, P(torso=(0, 0, 0), bodyz=0.0))]),
    "dodge": dict(dur=0.5, keys=[
        (0.0, P(pivot=(0, 0, 0), bodyz=0.0)),
        (0.1, P(pivot=(0, -100, 0), bodyz=-0.45, hip_l=(0, 100, 0), kn_l=(0, -130, 0), hip_r=(0, 100, 0), kn_r=(0, -130, 0), sh_l=(0, 120, 0), el_l=(0, 90, 0), sh_r=(0, 120, 0), el_r=(0, 90, 0))),
        (0.3, P(pivot=(0, -280, 0), bodyz=-0.45, hip_l=(0, 100, 0), kn_l=(0, -130, 0), hip_r=(0, 100, 0), kn_r=(0, -130, 0), sh_l=(0, 120, 0), el_l=(0, 90, 0), sh_r=(0, 120, 0), el_r=(0, 90, 0))),
        (0.5, P(pivot=(0, -360, 0), bodyz=0.0))]),
    "sway": dict(dur=0.45, keys=[
        (0.0, P(torso=(0, 0, 0))),
        (0.12, P(torso=(-20, 35, 20), head=(0, 15, 0), hip_l=(0, -20, 0), kn_l=(0, -30, 0), hip_r=(0, 30, 0), kn_r=(0, -50, 0), bodyz=-0.12, sh_l=(0, 20, 40), sh_r=(0, 20, -40))),
        (0.3, P(torso=(-20, 35, 20), head=(0, 15, 0), bodyz=-0.12, sh_l=(0, 20, 40), sh_r=(0, 20, -40))),
        (0.45, P(torso=(0, 0, 0), bodyz=0.0))]),
    "hit_light": dict(dur=0.32, keys=[
        (0.0, P()), (0.07, P(torso=(10, 22, 6), head=(0, 25, 0), sh_l=(0, 20, 25), sh_r=(0, 20, -25))), (0.32, P())]),
    "hit_heavy": dict(dur=0.55, keys=[
        (0.0, P()), (0.08, P(pivot=(0, 18, 0), torso=(15, 30, 8), head=(0, 30, 0), sh_l=(0, 40, 50), sh_r=(0, 40, -50), hip_l=(0, -20, 0))),
        (0.3, P(pivot=(0, 10, 0), torso=(10, 20, 0), head=(0, 10, 0))), (0.55, P())]),
    "knockdown": dict(dur=1.6, hold=True, keys=[
        (0.0, P(pivot=(0, 0, 0), bodyz=0.0)),
        (0.12, P(pivot=(0, 35, 0), bodyz=0.1, torso=(0, 20, 0), sh_l=(0, 60, 60), sh_r=(0, 60, -60), hip_l=(0, 30, 0), hip_r=(0, 50, 0), kn_r=(0, -40, 0))),
        (0.42, P(pivot=(0, 88, 0), bodyz=-0.78, torso=(0, 5, 0), head=(0, 10, 0), sh_l=(0, 40, 70), sh_r=(0, 30, -75), hip_l=(0, 20, 0), kn_l=(0, -20, 0), hip_r=(0, 35, 0), kn_r=(0, -50, 0))),
        (1.6, P(pivot=(0, 88, 0), bodyz=-0.78, torso=(0, 5, 0), head=(0, 10, 0), sh_l=(0, 40, 70), sh_r=(0, 30, -75), hip_l=(0, 20, 0), kn_l=(0, -20, 0), hip_r=(0, 35, 0), kn_r=(0, -50, 0)))]),
    "getup": dict(dur=0.9, keys=[
        (0.0, P(pivot=(0, 88, 0), bodyz=-0.78, sh_l=(0, 40, 70), sh_r=(0, 30, -75), hip_l=(0, 20, 0), kn_l=(0, -20, 0), hip_r=(0, 35, 0), kn_r=(0, -50, 0))),
        (0.35, P(pivot=(0, 30, 0), bodyz=-0.5, torso=(0, -40, 0), hip_l=(0, 110, 0), kn_l=(0, -140, 0), hip_r=(0, 90, 0), kn_r=(0, -130, 0), sh_l=(0, -20, 20), sh_r=(0, -20, -20))),
        (0.65, P(pivot=(0, 0, 0), bodyz=-0.3, torso=(0, -20, 0), hip_l=(0, 70, 0), kn_l=(0, -100, 0), hip_r=(0, 60, 0), kn_r=(0, -90, 0))),
        (0.9, P(pivot=(0, 0, 0), bodyz=0.0))]),
    "death": dict(dur=1.0, hold=True, keys=[
        (0.0, P(pivot=(0, 0, 0))),
        (0.2, P(pivot=(10, 40, 0), bodyz=0.0, torso=(0, 20, 10), sh_l=(0, 30, 60), sh_r=(0, 30, -60))),
        (0.55, P(pivot=(20, 89, 0), bodyz=-0.8, torso=(0, 5, 10), head=(30, 10, 0), sh_l=(0, 20, 80), sh_r=(0, 10, -80), hip_r=(0, 20, 0))),
        (1.0, P(pivot=(20, 89, 0), bodyz=-0.8, torso=(0, 5, 10), head=(30, 10, 0), sh_l=(0, 20, 80), sh_r=(0, 10, -80), hip_r=(0, 20, 0)))]),
    "choked": dict(dur=1.3, keys=[
        (0.0, P()), (0.2, P(head=(0, 30, 0), sh_l=(0, 120, 20), el_l=(0, 120, 0), sh_r=(0, 120, -20), el_r=(0, 120, 0), torso=(0, 15, 0))),
        (0.6, P(head=(10, 35, 0), sh_l=(0, 100, 30), el_l=(0, 90, 0), sh_r=(0, 140, -10), el_r=(0, 130, 0), torso=(0, 18, 0))),
        (1.0, P(head=(0, 20, 0), sh_l=(0, 20, 20), el_l=(0, 20, 0), sh_r=(0, 20, -20), el_r=(0, 20, 0), torso=(0, 10, 0), bodyz=-0.2)),
        (1.3, P(head=(0, 20, 0), sh_l=(0, 10, 20), sh_r=(0, 10, -20), torso=(0, 10, 0), bodyz=-0.3))]),
    "glasses": dict(dur=2.0, keys=[
        (0.0, P()),
        (0.4, P(sh_r=(0, 145, -35), el_r=(0, 145, 0), head=(0, -6, 0), sh_l=(0, -10, 25), el_l=(0, 60, 0))),
        (1.0, P(sh_r=(0, 150, -35), el_r=(0, 150, 0), head=(-8, -10, 0), sh_l=(0, -10, 25), el_l=(0, 60, 0))),
        (1.2, P(sh_r=(0, 100, -80), el_r=(0, 20, 0), head=(12, 5, 0), torso=(15, 0, 0), sh_l=(0, -10, 25), el_l=(0, 60, 0))),
        (1.6, P(sh_r=(0, 90, -85), el_r=(0, 10, 0), head=(12, 5, 0), torso=(15, 0, 0), sh_l=(0, -10, 25), el_l=(0, 60, 0))),
        (2.0, P())]),
    "hair_flick": dict(dur=1.4, keys=[
        (0.0, P()),
        (0.35, P(sh_r=(0, 170, -10), el_r=(0, 120, 0), head=(-15, -10, 0), torso=(0, 5, 0))),
        (0.7, P(sh_r=(0, 140, -60), el_r=(0, 90, 0), head=(20, 8, 0), torso=(-10, 0, 0))),
        (1.0, P(sh_r=(0, 10, -15), el_r=(0, 20, 0), head=(5, 0, 0))), (1.4, P())]),
    "victory": dict(dur=1.4, keys=[
        (0.0, P()), (0.3, P(sh_r=(0, 175, -15), el_r=(0, 30, 0), torso=(0, 8, 0), head=(0, 12, 0), sh_l=(0, 40, 40), el_l=(0, 90, 0))),
        (1.1, P(sh_r=(0, 175, -15), el_r=(0, 30, 0), torso=(0, 8, 0), head=(0, 12, 0), sh_l=(0, 40, 40), el_l=(0, 90, 0))), (1.4, P())]),
    "think": dict(dur=1.6, keys=[
        (0.0, P()), (0.4, P(sh_r=(0, 55, -15), el_r=(0, 145, 0), head=(0, -10, 0), sh_l=(0, 30, 30), el_l=(0, 100, 0))),
        (1.3, P(sh_r=(0, 55, -15), el_r=(0, 145, 0), head=(10, -10, 0), sh_l=(0, 30, 30), el_l=(0, 100, 0))), (1.6, P())]),
    "talk": dict(dur=1.6, keys=[
        (0.0, P()), (0.3, P(sh_r=(0, 45, -20), el_r=(0, 70, 0), head=(5, 0, 0))),
        (0.7, P(sh_r=(0, 30, -30), el_r=(0, 50, 0), sh_l=(0, 35, 20), el_l=(0, 60, 0), head=(-5, 3, 0))),
        (1.2, P(sh_l=(0, 45, 25), el_l=(0, 70, 0), head=(0, -3, 0))), (1.6, P())]),
    "point": dict(dur=1.4, keys=[
        (0.0, P()), (0.3, P(sh_r=(0, 95, -10), el_r=(0, 0, 0), head=(0, -5, 0))),
        (1.1, P(sh_r=(0, 95, -10), el_r=(0, 0, 0), head=(0, -5, 0))), (1.4, P())]),
    "cower": dict(dur=1.2, keys=[
        (0.0, P()), (0.2, P(sh_l=(0, 150, 30), el_l=(0, 120, 0), sh_r=(0, 150, -30), el_r=(0, 120, 0), torso=(0, -30, 0), head=(0, -25, 0),
                            hip_l=(0, 60, 0), kn_l=(0, -90, 0), hip_r=(0, 60, 0), kn_r=(0, -90, 0), bodyz=-0.35)),
        (1.0, P(sh_l=(0, 150, 30), el_l=(0, 120, 0), sh_r=(0, 150, -30), el_r=(0, 120, 0), torso=(0, -30, 0), head=(0, -25, 0),
                hip_l=(0, 60, 0), kn_l=(0, -90, 0), hip_r=(0, 60, 0), kn_r=(0, -90, 0), bodyz=-0.35)), (1.2, P())]),
    "cheer": dict(dur=1.2, keys=[
        (0.0, P()), (0.25, P(sh_l=(0, 165, 20), el_l=(0, 20, 0), sh_r=(0, 165, -20), el_r=(0, 20, 0), bodyz=0.08)),
        (0.5, P(sh_l=(0, 150, 30), el_l=(0, 50, 0), sh_r=(0, 150, -30), el_r=(0, 50, 0))),
        (0.8, P(sh_l=(0, 165, 20), el_l=(0, 20, 0), sh_r=(0, 165, -20), el_r=(0, 20, 0), bodyz=0.08)), (1.2, P())]),
    "interact": dict(dur=0.6, keys=[
        (0.0, P()), (0.2, P(sh_r=(0, 70, -10), el_r=(0, 30, 0), torso=(0, -15, 0), head=(0, -15, 0))),
        (0.4, P(sh_r=(0, 70, -10), el_r=(0, 30, 0), torso=(0, -15, 0), head=(0, -15, 0))), (0.6, P())]),
    "drink": dict(dur=1.6, keys=[
        (0.0, P()), (0.4, P(sh_r=(0, 60, -10), el_r=(0, 150, 0), head=(0, 15, 0))),
        (1.2, P(sh_r=(0, 70, -10), el_r=(0, 155, 0), head=(0, 22, 0))), (1.6, P())]),
    # ---------------- enemy moves
    "thug_punch": dict(dur=0.7, keys=[
        (0.0, P(sh_r=(0, 30, -20), el_r=(0, 90, 0))),
        (0.32, P(sh_r=(0, 10, -45), el_r=(0, 110, 0), torso=(-30, 5, 0))),
        (0.42, P(sh_r=(0, 88, -5), el_r=(0, 5, 0), torso=(25, -8, 0))),
        (0.52, P(sh_r=(0, 88, -5), el_r=(0, 5, 0), torso=(25, -8, 0))), (0.7, P())]),
    "thug_swing": dict(dur=0.85, keys=[
        (0.0, P(sh_r=(0, 40, -10), el_r=(0, 60, 0))),
        (0.4, P(sh_r=(0, 165, -30), el_r=(0, 70, 0), torso=(-20, 10, 0))),
        (0.52, P(sh_r=(0, 45, 10), el_r=(0, 10, 0), torso=(20, -15, 0))),
        (0.62, P(sh_r=(0, 40, 10), el_r=(0, 10, 0), torso=(20, -15, 0))), (0.85, P())]),
    "brute_slam": dict(dur=1.15, keys=[
        (0.0, P()), (0.55, P(sh_l=(0, 170, 20), el_l=(0, 40, 0), sh_r=(0, 170, -20), el_r=(0, 40, 0), torso=(0, 15, 0), bodyz=0.05)),
        (0.7, P(sh_l=(0, 60, 10), el_l=(0, 10, 0), sh_r=(0, 60, -10), el_r=(0, 10, 0), torso=(0, -30, 0), bodyz=-0.15,
                hip_l=(0, 30, 0), kn_l=(0, -50, 0), hip_r=(0, 30, 0), kn_r=(0, -50, 0))),
        (0.9, P(sh_l=(0, 60, 10), el_l=(0, 10, 0), sh_r=(0, 60, -10), el_r=(0, 10, 0), torso=(0, -30, 0), bodyz=-0.15)), (1.15, P())]),
    "brute_charge": dict(dur=0.9, keys=[
        (0.0, P()), (0.25, P(torso=(-10, -35, 0), sh_l=(0, 30, 40), sh_r=(0, 30, -40), head=(0, 20, 0), bodyz=-0.1)),
        (0.7, P(torso=(-10, -35, 0), sh_l=(0, 30, 40), sh_r=(0, 30, -40), head=(0, 20, 0), bodyz=-0.1)), (0.9, P())]),
    "taunt": dict(dur=1.3, keys=[
        (0.0, P()), (0.3, P(sh_r=(0, 100, -40), el_r=(0, 100, 0), sh_l=(0, 100, 40), el_l=(0, 100, 0), torso=(0, 10, 0), head=(0, 15, 0))),
        (0.6, P(sh_r=(0, 100, -40), el_r=(0, 60, 0), sh_l=(0, 100, 40), el_l=(0, 60, 0), torso=(0, 10, 0), head=(0, 15, 0))),
        (0.9, P(sh_r=(0, 100, -40), el_r=(0, 100, 0), sh_l=(0, 100, 40), el_l=(0, 100, 0))), (1.3, P())]),
}

_ANIM_JOINTS = {}
for _name, _a in ANIMS.items():
    js = set()
    for _t, _p in _a["keys"]:
        js.update(_p.keys())
    _ANIM_JOINTS[_name] = js


def _smooth(t):
    return t * t * (3 - 2 * t)


def sample_anim(name, t):
    a = ANIMS[name]
    keys = a["keys"]
    js = _ANIM_JOINTS[name]
    if t <= keys[0][0]:
        k0 = k1 = keys[0]
        f = 0.0
    elif t >= keys[-1][0]:
        k0 = k1 = keys[-1]
        f = 0.0
    else:
        for i in range(len(keys) - 1):
            if keys[i][0] <= t <= keys[i + 1][0]:
                k0, k1 = keys[i], keys[i + 1]
                span = k1[0] - k0[0]
                f = _smooth((t - k0[0]) / span) if span > 0 else 0.0
                break
    out = {}
    for j in js:
        a0 = k0[1].get(j, 0.0 if j == "bodyz" else (0, 0, 0))
        a1 = k1[1].get(j, 0.0 if j == "bodyz" else (0, 0, 0))
        if j == "bodyz":
            out[j] = a0 + (a1 - a0) * f
        else:
            out[j] = (a0[0] + (a1[0] - a0[0]) * f, a0[1] + (a1[1] - a0[1]) * f, a0[2] + (a1[2] - a0[2]) * f)
    return out


DEFAULT_GAIT = dict(stride=1.0, arm=1.0, bob=1.0, lean=0.0, swagger=0.0, run_lean=14.0, elbow=15.0,
                    guard=False, idle_sway=1.0, hand_on_hip=False, step_len=0.75, run_step=1.15)


class Humanoid:
    """Rig + animator. Call update() every frame."""

    def __init__(self, look, scale=1.0, gait=None):
        self.root, self.j = build_rig(look, scale)
        self.scale = scale
        self.gait = dict(DEFAULT_GAIT)
        if gait:
            self.gait.update(gait)
        self.phase = 0.0
        self.t = 0.0
        self.action = None
        self.action_t = 0.0
        self.action_speed = 1.0
        self.action_w = 0.0
        self.action_done = True
        self.crouch = 0.0
        self.air = 0.0
        self.combat = 0.0
        self.extra = {}
        self.weapon = None

    # --------------------------------------------------------- actions
    def play(self, name, speed=1.0, restart=True):
        if not restart and self.action == name and not self.action_done:
            return
        self.action = name
        self.action_t = 0.0
        self.action_speed = speed
        self.action_done = False

    def stop_action(self):
        self.action_done = True

    def is_playing(self, name=None):
        if self.action_done:
            return False
        return name is None or self.action == name

    def action_progress(self):
        if self.action is None:
            return 1.0
        return self.action_t / ANIMS[self.action]["dur"]

    def attach_weapon(self, node):
        self.weapon = node
        node.reparentTo(self.j["hand_r"])

    # ---------------------------------------------------------- update
    def update(self, dt, speed, grounded=True, crouch=False, combat=False):
        g = self.gait
        self.t += dt
        self.crouch += ((1.0 if crouch else 0.0) - self.crouch) * min(1.0, dt * 10)
        self.air += ((0.0 if grounded else 1.0) - self.air) * min(1.0, dt * 12)
        self.combat += ((1.0 if (combat or g["guard"]) else 0.0) - self.combat) * min(1.0, dt * 6)
        step = g["step_len"] if speed < 3.5 else g["run_step"]
        if grounded:
            self.phase += speed * dt / max(0.2, step * self.scale) * math.pi
        wf = min(1.0, speed / 1.6)
        rf = max(0.0, min(1.0, (speed - 3.2) / 2.5))
        s = math.sin(self.phase)
        c = math.cos(self.phase)
        A = (24 + 18 * rf) * g["stride"] * wf
        K = (12 + 55 * rf) * wf
        arm = (18 + 34 * rf) * g["arm"] * wf
        pose = {}
        cr = self.crouch
        pose["hip_l"] = (0, A * s + cr * 45, 0)
        pose["hip_r"] = (0, -A * s + cr * 45, 0)
        pose["kn_l"] = (0, -K * max(0.0, c) - 6 * wf - cr * 85, 0)
        pose["kn_r"] = (0, -K * max(0.0, -c) - 6 * wf - cr * 85, 0)
        breathe = math.sin(self.t * 1.7) * 2.0 * g["idle_sway"]
        el_base = g["elbow"] + 65 * rf
        cb = self.combat
        sh_l = (0, -arm * s, 7 + 4 * (1 - wf))
        sh_r = (0, arm * s, -7 - 4 * (1 - wf))
        el_l = (0, el_base + 8, 0)
        el_r = (0, el_base + 8, 0)
        if cb > 0.01:
            k = cb * (1 - rf)
            sh_l = (0, sh_l[1] * (1 - k) + 55 * k, sh_l[2] * (1 - k) + 12 * k)
            sh_r = (0, sh_r[1] * (1 - k) + 50 * k, sh_r[2] * (1 - k) - 12 * k)
            el_l = (0, el_l[1] * (1 - k) + 110 * k, 0)
            el_r = (0, el_r[1] * (1 - k) + 105 * k, 0)
        if g["hand_on_hip"] and wf < 0.3 and cb < 0.5:
            k = 1 - wf / 0.3
            sh_l = (0, sh_l[1] * (1 - k) - 15 * k, sh_l[2] * (1 - k) + 35 * k)
            el_l = (0, el_l[1] * (1 - k) + 100 * k, 0)
        pose["sh_l"], pose["sh_r"], pose["el_l"], pose["el_r"] = sh_l, sh_r, el_l, el_r
        twist = g["swagger"] * 12 * s * wf
        lean = -(g["lean"] + g["run_lean"] * rf) - cr * 25 - cb * 6
        pose["torso"] = (twist, lean + breathe * (1 - wf), g["swagger"] * 4 * c * wf)
        pose["head"] = (-twist * 0.8, -lean * 0.5, 0)
        pose["hips"] = (-twist * 0.4, 0, 0)
        bob = g["bob"] * (0.035 + 0.06 * rf) * wf
        pose["bodyz"] = -bob * abs(c) - cr * 0.33 - cb * 0.05 * (1 - wf)
        pose["pivot"] = (0, 0, 0)
        if self.air > 0.01:
            a = self.air
            air = {"hip_l": (0, 35, 0), "kn_l": (0, -70, 0), "hip_r": (0, -10, 0), "kn_r": (0, -35, 0),
                   "sh_l": (0, 40, 45), "sh_r": (0, 40, -45), "el_l": (0, 60, 0), "el_r": (0, 60, 0)}
            for jn, v in air.items():
                p0 = pose[jn]
                pose[jn] = tuple(p0[i] * (1 - a) + v[i] * a for i in range(3))
        # ---- blend action
        if self.action is not None:
            a = ANIMS[self.action]
            if not self.action_done:
                self.action_t += dt * self.action_speed
                if self.action_t >= a["dur"]:
                    if a.get("hold"):
                        self.action_t = a["dur"]
                    else:
                        self.action_done = True
                self.action_w = min(1.0, self.action_w + dt * 18)
            else:
                self.action_w = max(0.0, self.action_w - dt * 8)
            if self.action_w > 0.001:
                ap = sample_anim(self.action, min(self.action_t, a["dur"]))
                w = self.action_w
                for jn, v in ap.items():
                    if jn == "bodyz":
                        pose["bodyz"] = pose["bodyz"] * (1 - w) + v * w
                    else:
                        p0 = pose.get(jn, (0, 0, 0))
                        pose[jn] = (p0[0] * (1 - w) + v[0] * w, p0[1] * (1 - w) + v[1] * w, p0[2] * (1 - w) + v[2] * w)
        for jn, v in self.extra.items():
            p0 = pose.get(jn, (0, 0, 0))
            pose[jn] = (p0[0] + v[0], p0[1] + v[1], p0[2] + v[2])
        j = self.j
        for jn in ("hips", "torso", "head", "sh_l", "el_l", "sh_r", "el_r", "hip_l", "kn_l", "hip_r", "kn_r", "pivot"):
            v = pose.get(jn)
            if v is not None:
                j[jn].setHpr(v[0], v[1], v[2])
        j["pivot"].setZ(HIPS_Z + pose.get("bodyz", 0.0))
        return pose

    def hand_pos(self, render, side="r"):
        return self.j["hand_" + side].getPos(render)


def make_stick(length=0.95, color=(0.45, 0.32, 0.18)):
    mb = MeshBuilder("stick")
    mb.cylinder(0, 0, -0.05, 0.025, length, color, segs=6)
    return mb.build()
