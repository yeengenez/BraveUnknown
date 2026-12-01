"""New-art battle sprites: cut a ChatGPT sheet (templates/<class>_template.png filled in, guide rods in the fists)
into per-state body layers + grip data, then build the sprites with the existing weapon/frame code.

  python3 process_battle.py soldier            # both sexes
Writes
  layers/<class>_<sex>_<stance>_<state>_fixed.png / _skin.png   (skin = value map, LA; tinted with the portrait ramp)
  grips/<class>_<sex>_<stance>_<state>.json
  sprites/<class>_<sex>_<loadout>_<state>.png   (399x270, same frame as the Legacy sprites: feet at y~250, centred)
  review_<class>.png

Reused, not rewritten: rod reading, grip fitting and rod inpainting from battle_sprites/poses/process_pose.py, the
weapons and frame() from battle_sprites/animation/anim.py (scripts are not Legacy; only the Canva images are).
New here: cutting a sheet, the yellow skin key, and a SAMPLE hair layer (the portrait hair scaled onto the sprite
head - a stand-in until sprite hair is drawn).
"""
import os, sys, json, math, numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.join(HERE, '..', '..', 'battle_sprites')
PORT = os.path.join(HERE, '..', 'portraits')
cwd = os.getcwd()
sys.path.insert(0, os.path.join(BS, 'poses')); sys.path.insert(0, os.path.join(BS, 'grip_bodies'))
sys.path.insert(0, os.path.join(BS, 'animation')); sys.path.insert(0, PORT); sys.path.insert(0, HERE)
import process_pose as PP          # (chdirs to poses/)
import anim as A                   # (chdirs to animation/)
from skin_layers import tint
import finish
from make_refs import CLASSES, cells, states_for, EXTRA_SHEETS, SHEET_ROWS
os.chdir(cwd)

FIG_H = 190                         # stand figure height in sprite pixels (Legacy: ~197 incl. outline)
BODY_W, BODY_H, FEET_Y = 400, 230, 226
CANVAS_FEET = (199, 250)            # where the stand figure's feet go on the 399x270 sprite

def one_hand(w, shield=False):      # same rule as poses/compose.py: weapon in the right hand ('back')
    st = [('back', w, 'under')] + ([('front', 'shield', 'over')] if shield else [])
    at = ([('front', 'shield', 'over')] if shield else []) + [('back', w, 'over')]
    return {'stand': st, 'attack': at, 'hit': st}
LOADOUTS = {
    # a one-handed weapon without a shield uses the dual stance (left hand empty) - shield rule 2026-11-20
    'soldier': [('longsword', 'dual', {s: [('back', 'longsword', 'over')] for s in ('stand', 'attack', 'hit')}),
                # the shield stance always shows the class's own shield, drawn into the body (Soldier: square shield);
                # the equipped shield item (light / heavy / tower) changes rules only, not the look
                ('sword_shield', '1h', {s: [('back', 'longsword', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('dual_swords', 'dual', {s: [('front', 'longsword', 'over'), ('back', 'longsword', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('greataxe', '2h', {s: [('back', 'greataxe', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('longspear', 'reach', {s: [('back', 'longspear', 'over')] for s in ('stand', 'attack', 'hit')})],
    # Archer (combined sheet, 2026-11-25): bow = cyan stick in the far hand, arrow = magenta line; crossbow = one magenta
    # stock in both fists (crossbows are Archer-only); one dagger in the near hand (off-hand open); dual daggers
    'archer': [('bow', 'bow', {s: [] for s in ('stand', 'attack', 'hit')}),
               ('crossbow', 'crossbow', dict({s: [('back', 'crossbow', 'over')] for s in ('stand', 'aim')},
                                             attack=[('back', 'crossbow_empty', 'over')], hit=[('back', 'crossbow_empty', 'over')])),
               ('dagger', '1h', {s: [('back', 'dagger', 'over')] for s in ('stand', 'attack', 'hit')}),
               ('dual_daggers', 'dual', {s: [('front', 'dagger', 'over'), ('back', 'dagger', 'over')] for s in ('stand', 'attack', 'hit')})],
    # Acolyte (combined sheet, 2026-11-29): mace + round shield (drawn into the body), mace with the off-hand open
    # (layout stance 'dual'), quarterstaff (2h), longspear (reach); channel / cast = spell frames
    'acolyte': [('mace_shield', '1h', {s: [('back', 'mace', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('mace', 'dual', {s: [('back', 'mace', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('quarterstaff', '2h', {s: [('back', 'quarterstaff', 'over')] for s in ('stand', 'attack', 'hit')}),
                ('longspear', 'reach', {s: [('back', 'longspear', 'over')] for s in ('stand', 'attack', 'hit')})],
    # Mage (combined sheet, 2026-12-01; proficiencies Staff + Wand): one staff in both fists (quarterstaff, and the
    # code-drawn magic staff with its violet orb), wand in the near hand with the off-hand open (spell frames only)
    'mage': [('quarterstaff', '2h', {s: [('back', 'quarterstaff', 'over')] for s in ('stand', 'attack', 'hit')}),
             ('magic_staff', '2h', {s: [('back', 'staff', 'over')] for s in ('stand', 'attack', 'hit')}),
             ('wand', '1h', {s: [('back', 'wand', 'over')] for s in ('stand', 'attack', 'hit')})],
}
# all poses of a class on ONE sheet per sex: source/<cls>_<sex>_all_sheet.png, cells from a layout json (1536 wide)
COMBINED = {'archer': 'archer_m_all_layout.json', 'acolyte': 'acolyte_all_layout.json', 'mage': 'mage_all_layout.json'}
# single-hand rods read as "blade on the longer side of the fist" (the drafts draw sticks mostly weapon-side)
TOWARD_LONGER = {'archer', 'acolyte', 'mage'}
# maces held head-up (user, 2026-11-29): the head points up in every pose but the strike, which swings it forward
MACE_HEAD_UP = {'acolyte'}
# faces drawn next to gold trim of the same hue: only pure-yellow face cores, grown a little (user, 2026-11-29)
STRICT_FACE = {'acolyte'}
# bare hands in the skin key (user's Mage concept, 2026-12-01): every yellow blob is skin - face, both hands, the open
# off-hand and the downed hands - while the gold piping (a more orange hue, G/R < 0.78) stays cloth
BARE_HANDS = {'mage'}
# violet robes: the rod clean-up must not take the robe for magenta blends (it smeared the robe around every stick)
VIOLET_CLOTH = {'mage'}
# classes whose battle sprites wear headgear drawn into the body (user, 2026-11-20): no hair layer on the sprite
HEADGEAR = {'soldier', 'archer', 'acolyte', 'mage'}   # archer / acolyte / mage: hood up
# classes whose red-key hair shows for EVERY hairstyle (user, 2026-11-25: the Archer's hood hides long hair, so the hair
# inside the hood stands for long and short hair alike); other classes show it only for long hairstyles
HAIR_ALWAYS = {'archer', 'acolyte', 'mage'}
# plate armour drawn with a rosy tint by ChatGPT/Gemini -> neutral cool steel (user, 2026-11-21: "make them all metallic")
METAL_ARMOUR = {'soldier'}


def to_steel(rgba):
    """Rosy greys (armour, shield rim and cross, their outlines) -> cool steel of the same brightness. Leaves blue
    cloth and shield face (blue > red), brown leather and gold trim (blue < green) and saturated reds alone."""
    a = rgba[..., :3].astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    sat = (r - np.minimum(g, b)) / np.maximum(r, 1)
    arm = (rgba[..., 3] > 0) & (r - g > 5) & (b >= g - 8) & ((sat < 0.6) | (r < 80))
    v = (r + g + b) / 3 * 1.06
    v = np.clip(128 + (v - 128) * 1.12, 0, 255)                           # a little more contrast reads as polished metal
    steel = np.dstack([v * 0.94, v * 0.99, v * 1.07])
    # maroon padding between the plates -> dark steel (mail); brown leather (blue < green) stays
    pad = (rgba[..., 3] > 0) & ~arm & (r - g > 25) & (b >= g - 8) & (r < 175)
    vp = (r + g + b) / 3 * 1.25
    mail = np.dstack([vp * 0.93, vp * 0.98, vp * 1.08])
    out = rgba.copy(); out[..., :3][arm] = np.clip(steel[arm], 0, 255).astype(np.uint8)
    out[..., :3][pad] = np.clip(mail[pad], 0, 255).astype(np.uint8)
    return out
HAIR_LEN = json.load(open(os.path.join(HERE, 'hair_length.json')))
SAMPLE_HAIR = {'m': [('long', 'brown', 'fair'), ('messy', 'black', 'tan'), ('ponytail', 'auburn', 'deep')],
               'f': [('ponytail', 'auburn', 'fair'), ('bob', 'black', 'tan'), ('braids', 'blonde', 'bronze')]}


# ---------------------------------------------------------------- cutting
def cut_cell(a, box):
    x0, y0, x1, y1 = box
    c = a[y0 + 4:y1 - 4, x0 + 4:x1 - 4].astype(int)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    fg = ~((g - r > 50) & (g - b > 50))
    # ground line: long dark horizontal runs in the lower part of the cell
    dark = fg & (c.max(2) < 90)
    H = c.shape[0]
    for y in range(int(H * 0.8), H):
        row = dark[y]; runs = np.split(np.arange(len(row)), np.where(np.diff(row.astype(int)) != 0)[0] + 1)
        for run in runs:
            if row[run[0]] and len(run) > 60: fg[max(0, y - 1):y + 2, run] = False
    # ...and its short pieces left under the feet: every dark pixel on the ground row and just below it
    linepx = (c.max(2) < 130) & (r < 45) & (b < 45)          # the line: dark green, black where it meets the feet
    lower = linepx[int(H * 0.8):]
    if lower.any():
        yg = int(H * 0.8) + int(np.argmax(lower.sum(1)))
        band = np.zeros_like(fg); band[yg - 2:yg + 3] = True
        fg &= ~(band & (c.max(2) < 100))
    lab, n = ndi.label(fg, np.ones((3, 3))); sz = ndi.sum(fg, lab, range(1, n + 1))
    fg = np.isin(lab, [i + 1 for i in range(n) if sz[i] > 40])
    return c, fg


def figure_height(c, fg):
    rods = PP.rod_mask(c) | PP.cyan_mask(c)
    ys = np.where((fg & ~ndi.binary_dilation(rods, iterations=2)).any(1))[0]
    return ys.max() - ys.min(), ys.max()


def to_body(c, fg, s, ground):
    """Scale a cell (premultiplied box filter) onto a white BODY_W x BODY_H canvas, ground at FEET_Y."""
    al = fg.astype(np.float32)
    W, H = round(c.shape[1] * s), round(c.shape[0] * s)
    pm = [np.asarray(Image.fromarray((c[..., k] * al).astype(np.float32)).resize((W, H), Image.BOX)) for k in range(3)]
    am = np.asarray(Image.fromarray(al).resize((W, H), Image.BOX))
    rgb = np.dstack(pm) / np.maximum(am, 1e-6)[..., None]
    on = am > 0.5
    out = np.full((BODY_H, BODY_W, 3), 255, np.uint8)
    oy = FEET_Y - round(ground * s); ox = (BODY_W - W) // 2
    ys, xs = np.where(on)
    ty, tx = ys + oy, xs + ox; k = (ty >= 0) & (ty < BODY_H) & (tx >= 0) & (tx < BODY_W)
    out[ty[k], tx[k]] = np.clip(rgb[ys[k], xs[k]], 0, 255).astype(np.uint8)
    mask = np.zeros((BODY_H, BODY_W), bool); mask[ty[k], tx[k]] = True     # the real silhouette (white highlights stay)
    return out, mask


def clean_rods(a, rods, on, violet=False):
    """PP.clean inpaints the rod pixels from their neighbours; on its own that leaves grey smears where a rod stuck
    out over the background. The coverage (body / background) is inpainted the same way, and rod pixels that come
    out as background are cleared."""
    import cv2
    zone = ndi.binary_dilation(rods, iterations=3)
    mm = ndi.binary_dilation(rods, iterations=1) | zone & (a[..., 0] - a[..., 1] > 6) & (a[..., 2] - a[..., 1] > 6)
    if violet:     # violet cloth is "magenta-ish" too: only strong magenta blends around the stick go (Mage, 2026-12-01)
        mm = ndi.binary_dilation(rods, iterations=1) | zone & (a[..., 0] - a[..., 1] > 60) & (a[..., 2] - a[..., 1] > 60)
    mm |= zone & (a[..., 1] - a[..., 0] > 25) & (a[..., 2] - a[..., 0] > 25)          # cyan glints left on the fist
    out = cv2.inpaint(a.astype(np.uint8), mm.astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
    cover = (on & ~mm).astype(np.uint8) * 255
    est = cv2.inpaint(cover, mm.astype(np.uint8) * 255, 4, cv2.INPAINT_TELEA)
    gone = mm & (est < 128)
    out[gone] = 255; on = on & ~gone
    # leftover ground-line slivers: thin flat pieces at the very bottom
    lab, n = ndi.label(on, np.ones((3, 3)))
    for i, sl in enumerate(ndi.find_objects(lab)):
        h = sl[0].stop - sl[0].start
        if sl[0].start >= FEET_Y - 6 and h <= 3: on[lab == i + 1] = False
    return out, on


# ---------------------------------------------------------------- skin key (shades of yellow/orange)
def skin_split(a, fgm, grips, head_frac=0.24, strict=False, bare=False):
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    key = fgm & (r > 120) & (g > 0.5 * r) & (b < 0.55 * r) & (r - b > 70)
    if strict:      # pure-yellow face cores, grown by 3 px into the darker yellow edge; gold trim stays out
        core = fgm & (r > 100) & (g > 0.8 * r) & (b < 0.45 * r)
        key = core | (ndi.binary_dilation(core, iterations=3) & fgm & (r > 90) & (g > 0.6 * r) & (b < 0.5 * r))
    lab, n = ndi.label(key, np.ones((3, 3)))
    ys = np.where(fgm.any(1))[0]; top, bot = ys.min(), ys.max(); Hh = bot - top
    keep = []
    for i in range(1, n + 1):
        m = lab == i; sz = m.sum()
        if sz < 6: continue
        cy, cx = np.argwhere(m).mean(0)
        head = (cy - top) / Hh < head_frac and sz >= 25
        hand = any(m[max(0, int(p[1]) - 6):int(p[1]) + 7, max(0, int(p[0]) - 6):int(p[0]) + 7].any() for p in grips)
        if head or hand: keep.append(i)
    m = np.isin(lab, keep)
    if bare:   # yellow skin anywhere: blobs of 25+ px whose median G/R >= 0.77 (the orange piping sits at 0.72-0.75)
        core0 = fgm & (r > 120) & (g >= 0.72 * r) & (b < 0.7 * r) & (r - b > 50)       # pale-lit fists included
        lc, nc = ndi.label(core0, np.ones((3, 3)))
        gr_ = g / np.maximum(r, 1)
        core = np.isin(lc, [i for i in range(1, nc + 1) if (lc == i).sum() >= 25 and np.median(gr_[lc == i]) >= 0.77]) if nc else core0
        core0 &= g >= 0.77 * r
        core |= core0 & ndi.binary_dilation(core, iterations=5)                       # fingertips split off the hand
        m = core | (ndi.binary_dilation(core) & key)
        yel = fgm & (r > 100) & (g > 0.65 * r) & (b < 0.75 * r) & (r - b > 30)       # the soft yellow edge of the skin
        for _ in range(3): m |= ndi.binary_dilation(m) & yel
        warm = fgm & (r > 110) & (r - b > 40) & (g > 0.45 * r)                       # fist pixels mixed by the rod inpaint
        m |= ndi.binary_dilation(m, iterations=3) & warm & ndi.binary_dilation(core, iterations=6)
    lum = a[..., 0] * 0.35 + a[..., 1] * 0.45 + a[..., 2] * 0.2
    med = np.median(lum[m]) if m.any() else 180
    val = np.clip(204 + (lum - med) * 1.15, 40, 245)
    # hair under the headgear, drawn in shades of pure red (user, 2026-11-20): its own value-map layer, tinted with the
    # hero's hair colour and shown only for long portrait hairstyles (hair_length.json)
    red = fgm & ~m & (r > 45) & (g < 0.3 * r) & (b < 0.3 * r)
    lab_r, nr = ndi.label(red, np.ones((3, 3)))
    bright = red & (r > 150) & (g < 0.25 * r) & (b < 0.25 * r)       # the key has bright pure red; maroon leather has none
    red = np.isin(lab_r, [i + 1 for i in range(nr) if (lab_r == i + 1).sum() >= 15 and (bright & (lab_r == i + 1)).sum() >= 8])
    # ...plus its soft edge: reddish pixels right next to it (outline / blend with the outline or background)
    red |= fgm & ~m & ndi.binary_dilation(red, iterations=2) & (r - g > 25) & (r - b > 25)
    near = ndi.binary_dilation(red, iterations=3) & fgm & ~m & ~red
    red |= near & (g - b > 25) & (np.abs(r - g) < 70)            # red + green-screen blends (olive) on the hair edge
    hairp = None
    if red.sum() > 40:
        lo_, hi_ = np.percentile(r[red], [2, 98])
        hv_ = np.clip(25 + (r - lo_) / max(1, hi_ - lo_) * 210, 10, 245)
        hairp = np.zeros(a.shape[:2] + (2,), np.uint8); hairp[..., 0] = hv_.astype(np.uint8); hairp[..., 1] = red * 255
    else:
        red = np.zeros_like(red)
    keep_f = fgm & ~m & ~red
    lab_f, nf = ndi.label(keep_f, np.ones((3, 3)))            # specks left floating where the hair was
    if nf: keep_f &= ~np.isin(lab_f, [i + 1 for i, z in enumerate(ndi.sum(keep_f, lab_f, range(1, nf + 1))) if z <= 4])
    fixed = np.dstack([a, keep_f * 255]).astype(np.uint8)
    skin = np.zeros(a.shape[:2] + (2,), np.uint8); skin[..., 0] = val.astype(np.uint8); skin[..., 1] = m * 255
    # head box for the hair: the skin blob at the top
    hl, hn = ndi.label(m & (np.arange(a.shape[0])[:, None] < top + 0.3 * Hh))
    head = None
    if hn:
        big = np.argmax(ndi.sum(m, hl, range(1, hn + 1))) + 1; hy, hx = np.where(hl == big)
        head = dict(top=int(hy.min()), left=int(hx.min()), right=int(hx.max()), bottom=int(hy.max()))
    return fixed, skin, head, hairp


# ---------------------------------------------------------------- sample hair (portrait hair scaled to the sprite head)
PH = {}
def portrait_head(sex):
    if sex not in PH:
        B = np.asarray(Image.open(os.path.join(PORT, f'{sex}_head_skin.png')))[..., 3] > 0
        ys, xs = np.where(B[:100]); PH[sex] = dict(top=34, left=int(xs.min()), right=int(xs.max()))
    return PH[sex]

def hair_layer(sex, style, ramp, head):
    hv = np.asarray(Image.open(os.path.join(PORT, f'{sex}_hair_{style}.png')).convert('RGBA')).astype(np.float32)
    P = portrait_head(sex)
    k = (head['right'] - head['left'] + 3) / (P['right'] - P['left'])
    W = max(1, round(200 * k))
    al = hv[..., 3] / 255
    v = np.asarray(Image.fromarray(hv[..., 0] * al).resize((W, W), Image.BOX))
    am = np.asarray(Image.fromarray(al).resize((W, W), Image.BOX))
    val = v / np.maximum(am, 1e-6)
    rgb = finish.ramp_rgb(finish.PAL['hair'][ramp], val)
    out = np.dstack([rgb, (am > 0.5) * 255]).astype(np.uint8)
    ox = head['left'] - 1 - round(P['left'] * k); oy = head['top'] - 1 - round(P['top'] * k)
    return out, ox, oy


# ---------------------------------------------------------------- main
FIST_G = [0.5]     # bare-hand classes: 0.75, so the orange-gold piping next to a stick is not read as the fist


def fist_grip(rod, a):
    """Grip from the (yellow) fist that holds the rod: the fist's centre projected onto the rod axis. More reliable
    than reading the gap in the rod when the two rod pieces do not line up exactly. None if no fist touches the rod."""
    import math
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    key = (a.min(2) < 245) & (r > 120) & (g > FIST_G[0] * r) & (b < 0.55 * r) & (r - b > 70)
    lab, n = ndi.label(key, np.ones((3, 3)))
    near = ndi.binary_dilation(rod, iterations=2)
    best, hits = 0, 0
    for i in range(1, n + 1):
        h = ((lab == i) & near).sum()
        if h > hits and (lab == i).sum() >= 12: best, hits = i, h
    if not best: return None
    pts = np.argwhere(rod)[:, ::-1].astype(float); c0 = pts.mean(0)
    _, _, vt = np.linalg.svd(pts - c0); d = vt[0]
    f = np.argwhere(lab == best)[:, ::-1].astype(float)
    p = c0 + d * ((f.mean(0) - c0) @ d)
    t = (f - c0) @ d
    return dict(point=[round(float(p[0]), 1), round(float(p[1]), 1)], angle=round(float(math.degrees(math.atan2(d[1], d[0]))), 1),
                fist_gap=round(float(t.max() - t.min()), 1))


def hand(rod, a):
    return fist_grip(rod, a) or PP.hand_of(rod, a)


def toward_longer(v, mask):
    """Point the grip's angle at the longer stretch of rod beyond the fist."""
    import math
    th = math.radians(v['angle']); d = np.array([math.cos(th), math.sin(th)])
    pts = np.argwhere(mask)[:, ::-1] - np.array(v['point'])
    t = pts @ d
    if (t > 0).sum() < (t < 0).sum(): v['angle'] = round(float((v['angle'] + 360) % 360 - 180), 1)
    return v


# drawn effects (slash waves from the user's Gemini redraws): cut cell RGBA in, body-canvas RGBA out
CELL_FX, FX_LAYERS, GRIP_AT = {}, {}, {}


def fx_to_body(f, s, ground, cell_w=None):
    """Same geometry as to_body, keeping the effect's soft alpha. f = cell-sized RGBA, or (rgba, offx, offy) with the
    effect's top-left in cut-cell px (effects that reach past the cell)."""
    offx = offy = 0
    if isinstance(f, tuple): f, offx, offy = f
    cell_w = cell_w or f.shape[1]
    al = f[..., 3].astype(np.float32) / 255
    W, H = round(f.shape[1] * s), round(f.shape[0] * s)
    pm = [np.asarray(Image.fromarray(f[..., k].astype(np.float32) * al).resize((W, H), Image.BOX)) for k in range(3)]
    am = np.asarray(Image.fromarray(al).resize((W, H), Image.BOX))
    rgb = np.dstack(pm) / np.maximum(am, 1e-6)[..., None]
    out = np.zeros((BODY_H, BODY_W, 4), np.uint8)
    oy = FEET_Y - round(ground * s) + round(offy * s); ox = (BODY_W - round(cell_w * s)) // 2 + round(offx * s)
    ys, xs = np.where(am > 0.004)
    ty, tx = ys + oy, xs + ox; k = (ty >= 0) & (ty < BODY_H) & (tx >= 0) & (tx < BODY_W)
    out[ty[k], tx[k], :3] = np.clip(rgb[ys[k], xs[k]], 0, 255).astype(np.uint8)
    out[ty[k], tx[k], 3] = np.clip(am[ys[k], xs[k]] * 255, 0, 255).astype(np.uint8)
    return out


def one_cell(cls, sex, stance, state, c, fg, s):
    st = state.split('_')[0]
    # attack2 reads like attack; a spear's ready keeps its tip forward (like attack), other wind-ups keep the weapon up
    st = 'attack' if st.startswith('attack') or (st == 'ready' and stance == 'reach') else ('hit' if st == 'ready' else st)
    ground = figure_height(c, fg)[1]
    FIST_G[0] = 0.75 if cls in BARE_HANDS else 0.5
    body, on = to_body(c, fg, s, ground); body = body.astype(int)
    m = PP.rod_mask(body); cy = PP.cyan_mask(body)
    if cls in VIOLET_CLOTH:      # rod_mask grows from the stick into violet robe folds: keep the stick and its 1 px edge
        core = (body[..., 0] > 150) & (body[..., 2] > 150) & (body[..., 1] < 110) & (np.abs(body[..., 0] - body[..., 2]) < 70)
        m &= ndi.binary_dilation(core, iterations=1)
    bl = (body[..., 2] > 170) & (body[..., 0] < 90) & (body[..., 1] < 90)        # quiver / bolt-case marker (blue bar)
    PP.ANIM = st if st != 'stand' else 'hit'
    o = 'attack' if st == 'attack' else 'hit'
    single = cy.sum() <= 8 and m.sum() > 8
    if stance == 'bow':
        pts = np.argwhere(cy)[:, ::-1].astype(float); c0 = pts.mean(0)
        _, _, vt = np.linalg.svd(pts - c0); d = vt[0] if vt[0][1] < 0 else -vt[0]       # bow axis, pointing up
        t = (pts - c0) @ d
        ts = np.sort(t); gaps = np.diff(ts); k = int(np.argmax(gaps)) if len(gaps) else 0
        if m.sum() > 8:                                   # nocked: the bow fist is where the arrow meets the bow
            ay = np.argwhere(m)[:, 0].mean(); tf = (ay - c0[1]) / d[1]
        elif len(gaps) and gaps[k] > 3:                   # the fist hides a piece of the stick
            tf = (ts[k] + ts[k + 1]) / 2
        else:
            hf_ = hand(cy, body); tf = (np.array(hf_['point']) - c0) @ d
        p_ = c0 + d * tf
        f = dict(point=[round(float(p_[0]), 1), round(float(p_[1]), 1)], fist_gap=float(gaps[k]) if len(gaps) and gaps[k] > 3 else 10.0)
        ang = math.degrees(math.atan2(d[1], d[0]))
        g = {'front': dict(point=f['point'], angle=round(ang, 1), fist_gap=f.get('fist_gap', 10)),
             'bow': dict(length=round(float(t.max() - t.min()), 1), angle=round(ang, 1))}
        if m.sum() > 8:        # nocked arrow: the drawing hand is the arrow end farthest from the bow fist
            mp = np.argwhere(m)[:, ::-1].astype(float); far = mp[np.argmax(np.linalg.norm(mp - f['point'], axis=1))]
            g['back'] = dict(point=[round(float(far[0]), 1), round(float(far[1]), 1)], angle=0.0, fist_gap=8.0)
            g['arrow'] = dict(y=round(float(mp[:, 1].mean()), 1))
        else:
            g['back'] = dict(g['front'], fist_gap=0.0)
        rods = m | cy
    elif stance == 'crossbow':
        g = PP.grips_for(m, '2h', body)
        for k_ in ('back', 'front'):                        # the stock points forward (to the right)
            if k_ in g and math.cos(math.radians(g[k_]['angle'])) < 0: g[k_]['angle'] = round((g[k_]['angle'] + 360) % 360 - 180, 1)
        if 'front' in g and g['front']['point'][0] < g['back']['point'][0]: g['back'], g['front'] = g['front'], g['back']
        rods = m
    elif stance == 'downed':                  # knocked out: empty hands, no rods, shared by every loadout
        g = {}; rods = np.zeros_like(m)
    elif stance == 'dual' and state in SLASH_HIDE and min(m.sum(), cy.sum()) <= 8:
        # the swinging hand's weapon is drawn as a smear in the effect layer: only the other hand has a rod
        vis = 'back' if SLASH_HIDE[state][0] == 'front' else 'front'; vr = m if vis == 'back' else cy
        g = {vis: toward_longer(hand(vr, body), vr)}
        rods = m | cy
    elif stance == 'dual' and cy.sum() > 8:
        # two blades: each points along its rod's longer side past the fist (rods are drawn mostly blade-side)
        g = {'back': toward_longer(hand(m, body), m), 'front': toward_longer(hand(cy, body), cy)}
        if (cls, sex, stance, state) in SWAP_HANDS:      # ChatGPT swapped the rod colours between the hands in this pose
            g = {'back': g['front'], 'front': g['back']}
        rods = m | cy
    elif single and cls in TOWARD_LONGER and stance in ('1h', 'dual'):
        mg = m
        if cls in MACE_HEAD_UP or cls in BARE_HANDS:     # grip from the stick itself, not stray magenta specks on the robe
            lb, n_ = ndi.label(m, np.ones((3, 3)))
            if n_ > 1: mg = lb == 1 + int(np.argmax(ndi.sum(m, lb, range(1, n_ + 1))))
        g = {'back': toward_longer(hand(mg, body), mg)}; rods = m
        if cls in MACE_HEAD_UP:
            v_ = g['back']; a_ = math.radians(v_['angle'])
            v_['fist_gap'] = min(v_['fist_gap'], 12.0)   # gold trim read as the fist: a big gap paints body over the mace
            if (math.cos(a_) < 0) if state.startswith('attack') else (math.sin(a_) > 0):
                v_['angle'] = round(float((v_['angle'] + 360) % 360 - 180), 1); a_ = math.radians(v_['angle'])
            if state in ('stand', 'hit'):    # arm low, stick hanging from the fist: the fist is at the stick's upper end
                d_ = np.array([math.cos(a_), math.sin(a_)])
                t_ = (np.argwhere(mg)[:, ::-1] - np.array(v_['point'])) @ d_
                if t_.max() > -t_.min():     # grip found at the lower end: move it up to the top end
                    q_ = np.array(v_['point']) + d_ * (t_.max() - 2)
                    v_['point'] = [round(float(q_[0]), 1), round(float(q_[1]), 1)]
    elif stance == '1h' and cy.sum() > 8:
        g = PP.orient({'back': hand(m, body)}, o); g['front'] = PP.orient({'f': hand(cy, body)}, 'hit')['f']
        rods = m | cy
    elif stance == '1h':                     # shield drawn into the body: only the sword hand has a rod
        g = PP.orient({'back': hand(m, body)}, o); rods = m
    else:
        g = PP.orient(PP.grips_for(m, stance, body), o); rods = m
    for h_ in ('back', 'front'):                           # hand-given fist positions (see <sheet>_grips.json)
        if (sex, stance, state, h_) in GRIP_AT and h_ in g:
            cx_, cy_ = GRIP_AT[(sex, stance, state, h_)]
            W_ = round(c.shape[1] * s)
            g[h_]['point'] = [round(cx_ * s + (BODY_W - W_) // 2, 1), round(cy_ * s + FEET_Y - round(ground * s), 1)]
    if state in SLASH_HIDE and SLASH_HIDE[state][0] in g:    # hidden blade points along its swing
        hh, kind = SLASH_HIDE[state]; a_ = math.radians(g[hh]['angle'])
        if (kind == 'sweep' and math.cos(a_) < 0) or (kind == 'chop' and math.sin(a_) < 0):
            g[hh]['angle'] = round(float((g[hh]['angle'] + 360) % 360 - 180), 1)
    if bl.sum() > 8:                                       # quiver slot: where the blue bar was, then cleaned away
        bp = np.argwhere(bl)[:, ::-1].astype(float); c0 = bp.mean(0); _, _, vt = np.linalg.svd(bp - c0); d = vt[0]
        t = (bp - c0) @ d; e = [c0 + d * t.min(), c0 + d * t.max()]; e.sort(key=lambda q: q[1])
        g['quiver'] = dict(top=[round(float(e[0][0]), 1), round(float(e[0][1]), 1)], bottom=[round(float(e[1][0]), 1), round(float(e[1][1]), 1)])
        rods = rods | bl
    clean, on = clean_rods(body, rods, on, violet=cls in VIOLET_CLOTH)
    pts = [v['point'] for v in g.values() if isinstance(v, dict) and 'point' in v]
    hf = 0.24
    if stance == 'downed':                  # kneeling: the face sits lower; the gloves rest on the ground (no grips)
        hf = 0.42
        r_, g_, b_ = [clean[..., i].astype(int) for i in range(3)]
        key = on & (r_ > 120) & (g_ > 0.5 * r_) & (b_ < 0.55 * r_) & (r_ - b_ > 70) & (g_ < 0.75 * r_)   # orange gloves, not gold trim
        lab_, n_ = ndi.label(key, np.ones((3, 3))); ys_ = np.where(on.any(1))[0]
        for i in range(1, n_ + 1):
            yy_, xx_ = np.where(lab_ == i)
            if len(yy_) >= 25 and yy_.mean() > ys_.min() + 0.7 * (ys_.max() - ys_.min()): pts.append([xx_.mean(), yy_.mean()])
    fixed, skin, head, hairp = skin_split(clean, on, pts, hf, strict=cls in STRICT_FACE, bare=cls in BARE_HANDS)
    n = f'{cls}_{sex}_{stance}_{state}'
    if cls in METAL_ARMOUR: fixed = to_steel(fixed)
    Image.fromarray(fixed).save(os.path.join(HERE, 'layers', f'{n}_fixed.png'))
    Image.fromarray(skin, 'LA').save(os.path.join(HERE, 'layers', f'{n}_skin.png'))
    json.dump({'grips': g, 'head': head, 'scale': round(s, 4)}, open(os.path.join(HERE, 'grips', f'{n}.json'), 'w'))
    print(n, {k: (v.get('point'), v.get('angle')) for k, v in g.items() if isinstance(v, dict) and 'point' in v}, 'head', head)
    if hairp is not None: Image.fromarray(hairp, 'LA').save(os.path.join(HERE, 'layers', f'{n}_hair.png'))
    if (sex, stance, state) in CELL_FX:
        fxl = fx_to_body(CELL_FX[(sex, stance, state)], s, ground, c.shape[1])
        FX_LAYERS[(sex, stance, state)] = fxl
        Image.fromarray(fxl).save(os.path.join(HERE, 'layers', f'{n}_fx.png'))
    return fixed, skin, g, head, hairp


# fix sheets: (sex, stance, state, tag, file) -> extra state '<state>_<tag>'. 'shield' = the 1h attack with the shield
# arm braced at the chest; loadouts with a shield use it, the others keep the plain attack.
EXTRA = {}
# poses where the drawn rod colours are on the wrong hands (the arm that held magenta in STAND holds cyan here):
# the grips are swapped back so each weapon stays in its own hand
SWAP_HANDS = set()   # (the v5 male dual row needed stand/hit swapped; the dual stance now comes from its own sheet)
# rows waiting for a new ChatGPT drawing: not cut, and their loadouts are not built (Soldier shield row: old code-shield
# poses removed 2026-11-20, waiting for the drawn-in square shield)
PENDING = {}


def process(cls):
    for d in ('layers', 'grips', 'sprites', 'source'): os.makedirs(os.path.join(HERE, d), exist_ok=True)
    data = {}
    for sex in 'mf':
        if cls in COMBINED and process_combined(cls, sex, data): continue
        rows = SHEET_ROWS.get((cls, sex), CLASSES[cls])
        sheets = [(f'{cls}_{sex}_sheet.png', rows)] + [(f'{cls}_{nm}_{sex}_sheet.png', r_) for nm, r_ in EXTRA_SHEETS.get(cls, {}).items()]
        have = [(f, r_) for f, r_ in sheets if os.path.exists(os.path.join(HERE, 'source', f))]
        if not have: print('no sheet yet:', cls, sex); continue
        extra_stances = {st for f, r_ in have[1:] if f != sheets[0][0] for st, _ in r_}
        s = None
        for fname, rws in have:
            a = np.asarray(Image.open(os.path.join(HERE, 'source', fname)).convert('RGB'))
            sx, sy = a.shape[1] / 1536, a.shape[0] / 1024
            main = fname == sheets[0][0]
            cut = {}
            fxp = os.path.join(HERE, 'source', fname.replace('_sheet.png', '_fx.png'))
            fxa = np.asarray(Image.open(fxp).convert('RGBA')) if os.path.exists(fxp) else None
            for r, c, stance, state, (x0, y0, x1, y1) in cells(rws, cls):
                if main and stance in extra_stances: continue          # that stance comes from its own sheet now
                box = (round(x0 * sx), round(y0 * sy), round(x1 * sx), round(y1 * sy))
                cut[(stance, state)] = cut_cell(a, box)
                gjp = os.path.join(HERE, 'source', fname.replace('_sheet.png', '_grips.json'))
                if os.path.exists(gjp):                       # fists hidden in a drawn effect: positions given by hand
                    for h_, (gx_, gy_) in json.load(open(gjp)).get(state, {}).items():
                        GRIP_AT[(sex, stance, state, h_)] = (gx_ * sx - 4, gy_ * sy - 4)   # cell px -> cut-cell px
                if fxa is not None:
                    f_ = fxa[box[1] + 4:box[3] - 4, box[0] + 4:box[2] - 4]
                    if f_[..., 3].any(): CELL_FX[(sex, stance, state)] = f_
            hs = [figure_height(*cut[k])[0] for k in cut if k[1] == 'stand']
            s_sheet = FIG_H / float(np.median(hs))                  # each sheet scaled by its own stand figures
            if main: s = s_sheet
            for (stance, state), (c, fg) in cut.items():
                if stance in PENDING.get(cls, ()): continue
                data[(sex, stance, state)] = one_cell(cls, sex, stance, state, c, fg, s_sheet)
        if s is None: s = s_sheet
        # extra cells from fix sheets (same grid): e.g. the shield-braced 1h attack, used only with a shield
        for (xs, stance, state, tag, fname) in EXTRA.get(cls, []):
            if xs != sex or not os.path.exists(os.path.join(HERE, 'source', fname)): continue
            b2 = np.asarray(Image.open(os.path.join(HERE, 'source', fname)).convert('RGB'))
            box = [bx for _, _, st, sta, bx in cells(rows, cls) if (st, sta) == (stance, state)][0]
            k2 = (b2.shape[1] / 1536, b2.shape[0] / 1024)
            c, fg = cut_cell(b2, (round(box[0] * k2[0]), round(box[1] * k2[1]), round(box[2] * k2[0]), round(box[3] * k2[1])))
            name = f'{state}_{tag}' if tag else state          # empty tag = the fix sheet REPLACES that cell
            data[(sex, stance, name)] = one_cell(cls, sex, stance, name, c, fg, s)
    if cls not in COMBINED: process_downed(cls, data)        # combined sheets carry their own downed cell
    return data


def process_combined(cls, sex, data):
    """All poses of a class on one sheet (Archer, Acolyte): cells from source/<layout>.json (1536 wide), one scale for
    the whole sheet from its STAND figures; the downed cell uses the same scale. Slash effects from
    source/<cls>_<sex>_all_fx/ (tools/combined_slash_fx.py). Returns False if the sheet does not exist."""
    p = os.path.join(HERE, 'source', f'{cls}_{sex}_all_sheet.png')
    if not os.path.exists(p): return False
    a = np.asarray(Image.open(p).convert('RGB')).copy()
    r, g, b = [a[..., i].astype(int) for i in range(3)]
    dull = (r > 130) & (b > 110) & (g < 0.55 * r) & (b > 0.6 * r) & (r - g > 70)     # sticks dulled by a later Gemini pass
    a[dull] = (255, 0, 255)
    L = json.load(open(os.path.join(HERE, 'source', COMBINED[cls])))
    LH = max(c_['box'][3] for c_ in L); kx, ky = a.shape[1] / 1536, a.shape[0] / LH
    fxd = os.path.join(HERE, 'source', f'{cls}_{sex}_all_fx')
    offs = json.load(open(os.path.join(fxd, 'offsets.json')))['offsets'] if os.path.exists(os.path.join(fxd, 'offsets.json')) else {}
    cut = {}
    for c_ in L:
        x0, y0, x1, y1 = c_['box']
        cut[(c_['stance'], c_['state'])] = cut_cell(a, (round(x0 * kx), round(y0 * ky), round(x1 * kx), round(y1 * ky)))
        if c_['state'] in offs and c_['stance'] == 'dual':
            f_ = np.asarray(Image.open(os.path.join(fxd, f"{c_['state']}.png")).convert('RGBA'))
            CELL_FX[(sex, c_['stance'], c_['state'])] = (f_, *offs[c_['state']])
    hs = [figure_height(*v)[0] for k, v in cut.items() if k[1] == 'stand']
    s_ = FIG_H / float(np.median(hs))
    for (stance, state), (c, fg) in cut.items():
        data[(sex, stance, state)] = one_cell(cls, sex, stance, state, c, fg, s_)
    return True


def process_downed(cls, data):
    """<cls>_downed_sheet.png (templates/<cls>_downed_template.png, user 2026-11-24): one downed sprite per sex for every
    loadout. Top row: male | female downed; bottom row: their STAND figures, which give the scale (a kneeling figure
    must not be scaled up to standing height)."""
    p = os.path.join(HERE, 'source', f'{cls}_downed_sheet.png')
    if not os.path.exists(p): return
    a = np.asarray(Image.open(p).convert('RGB')); sx, sy = a.shape[1] / 1536, a.shape[0] / 1024
    for col, sex in ((0, 'm'), (1, 'f')):
        box = lambda r: (round(col * 512 * sx), round(r * 512 * sy), round((col + 1) * 512 * sx), round((r + 1) * 512 * sy))
        s_ = FIG_H / figure_height(*cut_cell(a, box(1)))[0]
        c, fg = cut_cell(a, box(0))
        data[(sex, 'downed', 'downed')] = one_cell(cls, sex, 'downed', 'downed', c, fg, s_)


def split2h(g):
    """Same as poses/compose.py: a 2h rod read as one gap is split into two touching fists."""
    import math
    g = {k: dict(v) if isinstance(v, dict) else v for k, v in g.items()}
    if 'front' not in g and 'back' in g:
        b = g['back']; th = math.radians(b['angle']); d = np.array([math.cos(th), math.sin(th)]); q = b['fist_gap'] / 4
        p = np.array(b['point']); g['back'] = dict(b, point=(p - d * q).tolist(), fist_gap=b['fist_gap'] / 2)
        g['front'] = dict(b, point=(p + d * q).tolist(), fist_gap=b['fist_gap'] / 2)
    return g


# slash frames (user, 2026-11-21): the swinging hand's weapon is not drawn; the user's Gemini slash arc + weapon smear
# (effect layer <sheet>_fx.png) stands in for it, else slash_wave() in code. Both weapons show again in FINISH. slash_left = off-hand (cyan, 'front') chop, slash_right = main hand (magenta, 'back') sweep.
SLASH_HIDE = {'slash_left': ('front', 'chop'), 'slash_right': ('back', 'sweep')}


def slash_wave(im, kind, F, ang, L, SS=4):
    """Crescent slash trail on a frame (RGBA uint8 array). F = fist (frame px), ang = blade angle (deg), L = blade length.
    The thick bright end is where the blade is now; it thins and fades along the path it came from."""
    import math
    F = np.array(F, float); d = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    T = F + d * L
    n = 64
    if kind == 'chop':          # tip came down from overhead: circle around a point above and behind the fist
        C = F + np.array([-0.15 * L, -0.6 * L]); R = np.linalg.norm(T - C) * 1.02
        th1 = math.atan2(*(T - C)[::-1]); th0 = th1 - math.radians(155)
        ts = np.linspace(th1, th0, n)                                    # u = 0 at the blade, 1 at the oldest end
        outer = C + R * np.stack([np.cos(ts), np.sin(ts)], 1); inward = (C - outer) / R
        wmax = 0.42 * L
    else:                       # sweep: flat ellipse at waist height, from the hand round the front of the body and curling up
        a_ = 1.5 * L; b_ = 0.3 * a_
        C = F + np.array([a_, 0.0])
        ph = np.linspace(math.pi, -math.radians(25), n)                 # pi = at the hand, pi/2 = in front of the body
        outer = C + np.stack([a_ * np.cos(ph), b_ * np.sin(ph)], 1)
        inward = np.stack([np.zeros(n), -np.ones(n)], 1)                 # thickness goes up (the blurred inner side)
        wmax = 0.36 * L
    u = np.linspace(0, 1, n)
    w = wmax * np.minimum(1, u / 0.05) * (1 - u) ** 0.8
    fade = 1 - 0.7 * u
    H, W = im.shape[:2]
    lay = Image.new('RGBA', (W * SS, H * SS), (0, 0, 0, 0)); dr = ImageDraw.Draw(lay)
    bands = [(0.0, 0.16, (255, 255, 246), 1.0), (0.16, 0.45, (255, 212, 118), 0.95), (0.45, 1.0, (118, 104, 122), 0.5)]
    for i in range(n - 1):
        for f0, f1, col, al in bands:
            q = [outer[i] + inward[i] * w[i] * f0, outer[i + 1] + inward[i + 1] * w[i + 1] * f0,
                 outer[i + 1] + inward[i + 1] * w[i + 1] * f1, outer[i] + inward[i] * w[i] * f1]
            dr.polygon([tuple(p * SS) for p in q], fill=col + (int(255 * al * fade[i]),))
    lay = lay.resize((W, H), Image.BOX)
    out = Image.fromarray(im).convert('RGBA'); out.alpha_composite(lay)
    return np.asarray(out)


def feet(b):
    ys, xs = np.where(b[..., 3] > 0); bot = ys.max(); low = ys > bot - 10
    return float(xs[low].mean()), float(bot)


def render(cls, data):
    rows = []
    for sex in 'mf':
        for li, (load, stance, items) in enumerate(LOADOUTS[cls]):
            if stance in PENDING.get(cls, ()) or not any(k[0] == sex and k[1] == stance for k in data): continue
            hair, hramp, sramp = SAMPLE_HAIR[sex][li % len(SAMPLE_HAIR[sex])]
            frames = {}
            ref = None
            ORDER = ['stand', 'ready', 'nock', 'aim', 'attack', 'attack2', 'slash_left', 'slash_right', 'finish', 'hit', 'channel', 'cast']
            sts = [t for t in ORDER if (sex, stance, t) in data]
            if not any(w for h_, w, _ in items['attack'] if h_ == 'front'):   # one weapon: only the main-hand (magenta) moves
                sts = [t for t in sts if t not in ('attack2', 'slash_left')] if 'slash_right' not in sts else \
                      [t for t in sts if t not in ('ready', 'slash_left')]
            for state in sts:
                its = items.get(state) or items['attack']
                shielded = any(w == 'shield' for _, w, _ in its)
                fixed, skin, g, head, hairp = data.get((sex, stance, f'{state}_shield') if shielded else None) or data[(sex, stance, state)]
                b = tint(fixed, skin, sramp)
                if hairp is not None and (cls in HAIR_ALWAYS or hair in HAIR_LEN[sex]['long']):     # long hair shows under the helmet
                    hm = hairp[..., 1] > 0
                    b = b.copy(); b[hm, :3] = finish.ramp_rgb(finish.PAL['hair'][hramp], hairp[..., 0][hm].astype(float)).astype(np.uint8); b[hm, 3] = 255
                fx_, fy = feet(b)
                if ref is None: ref = (CANVAS_FEET[0] - fx_, CANVAS_FEET[1] - fy)
                dx = round(ref[0]) - A.CELL; dy = round(ref[1]) - A.TOP
                g2 = split2h(g) if stance != 'dual' else dict(g)
                hide, kind = SLASH_HIDE.get(state, (None, None))
                hidden = [w for h_, w, _ in its if h_ == hide]
                bowinfo, bfx = None, None
                if stance == 'bow':           # code-drawn bow along the cyan stick; string to the drawing hand when nocked
                    import class_weapons as CW
                    g2 = dict(g)
                    bowinfo = dict(length=g['bow']['length'], bow=CW.bow(int(g['bow']['length']), g['bow']['angle']))
                    if 'arrow' in g:
                        bowinfo['arrow'] = CW.arrow(int(abs(g['front']['point'][0] - g['back']['point'][0]) + 14)); bowinfo['arrow_y'] = g['arrow']['y']
                        bfx = 'nock'
                im = A.frame(cls, f'{sex}_{stance}', sramp, [i for i in its if i[0] != hide], (dx, dy, 0, 0, bfx), [], 'attack', g2, b, bowinfo)
                if hidden:
                    fxl = FX_LAYERS.get((sex, stance, state))
                    if fxl is not None:              # slash arc + weapon smear drawn by the user (Gemini), over the body
                        o_ = Image.fromarray(im).convert('RGBA'); lay = np.zeros_like(np.asarray(o_)); A.paste(lay, fxl, A.CELL + dx, A.TOP + dy)
                        o_.alpha_composite(Image.fromarray(lay)); im = np.asarray(o_)
                    elif hide in g2:                 # no drawn effect: code slash wave, weapon hidden
                        p, ang = g2[hide]['point'], g2[hide]['angle']
                        im = slash_wave(im, kind, (A.CELL + dx + p[0], A.TOP + dy + p[1]), ang, A.WEAPON[hidden[0]](ang)[2])
                if head and hair and cls not in HEADGEAR:
                    hl, hx, hy = hair_layer(sex, hair, hramp, head)
                    A.paste(im := im.copy(), hl, A.CELL + dx + hx, A.TOP + dy + hy)
                frames[state] = im
                Image.fromarray(im).save(os.path.join(HERE, 'sprites', f'{cls}_{sex}_{load}_{state}.png'))
            if (sex, 'downed', 'downed') in data and ref is not None:
                fixed, skin, g, head, hairp = data[(sex, 'downed', 'downed')]
                b = tint(fixed, skin, sramp)
                if hairp is not None and (cls in HAIR_ALWAYS or hair in HAIR_LEN[sex]['long']):
                    hm = hairp[..., 1] > 0
                    b = b.copy(); b[hm, :3] = finish.ramp_rgb(finish.PAL['hair'][hramp], hairp[..., 0][hm].astype(float)).astype(np.uint8); b[hm, 3] = 255
                fx_, fy = feet(b)
                dx = round(CANVAS_FEET[0] - fx_) - A.CELL; dy = round(CANVAS_FEET[1] - fy) - A.TOP
                im = A.frame(cls, f'{sex}_downed', sramp, [], (dx, dy, 0, 0, None), [], 'attack', {}, b)
                frames['downed'] = im
                Image.fromarray(im).save(os.path.join(HERE, 'sprites', f'{cls}_{sex}_{load}_downed.png'))
            rows.append((f'{cls} {sex} {load}  (sample hair: {hair}, {hramp}; skin {sramp})', frames))
    x0, x1 = 20, 399
    cw = x1 - x0; ch = 270
    NC = max(len(fr) for _, fr in rows) if rows else 4
    sheet = Image.new('RGB', (2 * (cw * NC + 12), ((len(rows) + 1) // 2) * (ch + 16)), (236, 230, 216)); d = ImageDraw.Draw(sheet)
    for i, (lab, fr) in enumerate(rows):
        ox = (i % 2) * (cw * NC + 12); oy = (i // 2) * (ch + 16)
        d.text((ox + 4, oy + 2), lab, fill=(60, 50, 40))
        for j, st in enumerate(fr):
            t = Image.fromarray(fr[st][:, x0:x1]); sheet.paste(t, (ox + j * cw, oy + 14), t)
    sheet.save(os.path.join(HERE, f'review_{cls}.png'))


if __name__ == '__main__':
    cls = sys.argv[1] if len(sys.argv) > 1 else 'soldier'
    render(cls, process(cls))
