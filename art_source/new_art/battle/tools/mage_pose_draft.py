"""Mage pose draft (user, 2026-11-29): ONE combined sheet, scholarly caster poses (upright, composed, narrow stance).
Weapon access from the user's weapon sheet (Proficiencies tab, 2026-11-29): Mage = Staff (quarterstaff, two-handed;
magic staves not designed yet) and Wand (one-handed, none designed yet). No shield, no dual wield.
Rows (cells 256 x 341, layout source/mage_all_layout.json):
  staff (2h): stand | ready | attack | hit | channel | cast   (weapon attack = ready + attack; spell = channel + cast)
  wand  (1h, off hand open): stand | hit | channel | cast | downed
A wand has no melee strike: the Mage's normal attack is a cantrip, so the wand row has only the spell frames.
Spells use the weapon as the focus (user's choice): the staff / wand is raised for channel and pointed at the target for
the cast. Mannequins as archer_pose_draft.draw: NEAR arm darker (right hand, magenta stick), FAR arm lighter (open).
The head is a neutral grey mannequin head: the headgear comes from the user's concept."""
import os, sys, json
from PIL import Image, ImageDraw
import numpy as np
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, 'tools')); sys.path.insert(0, HERE)
import archer_pose_draft as A
A.HOOD = (196, 196, 206)                                 # neutral grey head, not a hood colour
MAG = A.MAG

SCHOLAR = dict(head=(200, 106), Sn=(166, 160), Sf=(212, 156), Hn=(178, 277), Hf=(208, 272), Kn=(172, 372), Fn=(166, 466),
               Kf=(216, 370), Ff=(228, 466))                     # upright, feet close together
BRACE = dict(head=(196, 110), Sn=(162, 162), Sf=(208, 158), Hn=(176, 278), Hf=(206, 274), Kn=(162, 374), Fn=(150, 466),
             Kf=(226, 372), Ff=(242, 466))                       # a small guard stance
STEP = dict(head=(212, 114), Sn=(178, 164), Sf=(224, 160), Hn=(182, 280), Hf=(214, 276), Kn=(160, 374), Fn=(142, 466),
            Kf=(240, 370), Ff=(256, 466))                        # a measured step into the jab
RECOIL = dict(A.RECOIL)
UPWARD = dict(head=(202, 102), Sn=(166, 158), Sf=(212, 154), Hn=(178, 277), Hf=(208, 272), Kn=(172, 372), Fn=(166, 466),
              Kf=(216, 370), Ff=(228, 466))                      # channel: upright, chin up toward the focus
LEAN = dict(head=(208, 110), Sn=(174, 162), Sf=(220, 158), Hn=(182, 280), Hf=(212, 276), Kn=(166, 372), Fn=(154, 466),
            Kf=(236, 370), Ff=(250, 466))                        # cast: leaning a little toward the target


def wand(w, d, back=8, ahead=62):
    """A short wand through the fist w along unit d: a little pommel behind the fist, the tip ahead."""
    return [('near', MAG, (round(w[0] - d[0] * back), round(w[1] - d[1] * back)),
             (round(w[0] + d[0] * ahead), round(w[1] + d[1] * ahead)))]


STAFF = [   # both fists on one staff (quarterstaff / magic staff)
    dict(SCHOLAR, En=(190, 236), Wn=(245, 214), Ef=(232, 214), Wf=(244, 262), rods=[('both', MAG, (250, 60), (238, 464))]),
    dict(BRACE, En=(146, 216), Wn=(164, 250), Ef=(222, 212), Wf=(204, 236), rods=[('both', MAG, (110, 269), (330, 192))]),
    dict(STEP, En=(196, 206), Wn=(230, 218), Ef=(248, 196), Wf=(270, 214), rods=[('both', MAG, (150, 226), (384, 203))]),
    dict(RECOIL, En=(136, 214), Wn=(150, 250), Ef=(214, 204), Wf=(196, 212), rods=[('both', MAG, (110, 283), (240, 176))]),
    dict(UPWARD, En=(188, 210), Wn=(239, 182), Ef=(236, 198), Wf=(240, 214), rods=[('both', MAG, (236, 28), (244, 390))]),
    dict(LEAN, En=(198, 188), Wn=(222, 190), Ef=(246, 182), Wf=(254, 177), rods=[('both', MAG, (160, 223), (350, 140))]),
]
WAND = [    # wand in the near (right) hand, the far hand open and empty
    dict(SCHOLAR, En=(160, 224), Wn=(170, 284), Ef=(236, 216), Wf=(220, 258), open_far=True, rods=wand((170, 284), (0.5, 0.866))),
    dict(RECOIL, En=(134, 224), Wn=(124, 276), Ef=(222, 222), Wf=(250, 250), open_far=True, rods=wand((124, 276), (-0.6, -0.8))),
    dict(UPWARD, En=(184, 226), Wn=(240, 186), Ef=(238, 214), Wf=(250, 224), open_far=True, rods=wand((240, 186), (0.14, -0.99))),
    dict(LEAN, En=(222, 176), Wn=(272, 178), Ef=(238, 212), Wf=(254, 204), open_far=True, rods=wand((272, 178), (0.97, -0.24))),
]
ROWS = [('2h', STAFF, ['stand', 'ready', 'attack', 'hit', 'channel', 'cast']),
        ('1h', WAND, ['stand', 'hit', 'channel', 'cast'])]

if __name__ == '__main__':
    from scipy import ndimage as ndi
    CW, CH = 256, 341; K = CH / 512
    im = Image.new('RGB', (1536, CH * 2), (0, 255, 0)); d = ImageDraw.Draw(im); layout = []

    def frame(x0, y0):
        d.rectangle([x0, y0, x0 + CW - 1, y0 + CH - 1], outline=(0, 190, 0), width=2)
        g = y0 + round(0.92 * CH); t = g - round(0.78 * CH)
        d.line([(x0 + 8, g), (x0 + CW - 8, g)], fill=(20, 20, 20), width=2)
        for x in range(x0 + 8, x0 + CW - 8, 14): d.line([(x, t), (x + 7, t)], fill=(0, 200, 60), width=1)
    for r, (stance, poses, states) in enumerate(ROWS):
        for c, (P, st) in enumerate(zip(poses, states)):
            x0, y0 = c * CW, r * CH; frame(x0, y0)
            tmp = Image.new('RGBA', (640, 512), (0, 0, 0, 0)); A.draw(ImageDraw.Draw(tmp), P, 128, 0)
            tmp = tmp.resize((round(640 * K), CH), Image.LANCZOS)
            cx = round((128 + 200) * K)
            tmp = tmp.crop((cx - CW // 2, 0, cx + CW // 2, CH))          # long sticks are clipped at the cell edge
            im.paste(tmp.convert('RGB'), (x0, y0), tmp.getchannel('A').point(lambda v: 255 if v > 110 else 0))
            layout.append(dict(row=r, col=c, box=[x0, y0, x0 + CW, y0 + CH], stance=stance, state=st))
    # downed (cell 5 of the wand row): the same kneeling figure as the Acolyte's sheet (the Soldier's downed pose)
    dn = np.asarray(Image.open(os.path.join(HERE, 'refs', 'acolyte_downed_pose_draft.png')).convert('RGB')).astype(int)

    def figmask(c):
        rr, gg, bb = c[..., 0], c[..., 1], c[..., 2]
        f = ~((gg - rr > 60) & (gg - bb > 60)) & ~((rr < 80) & (gg > 120) & (bb < 120))
        for y in range(c.shape[0]):
            if y > 0.8 * c.shape[0] and (c[y].sum(-1) < 200).mean() > 0.3: f[y] = False
        f[:4] = f[-4:] = False; f[:, :4] = f[:, -4:] = False
        lab, n = ndi.label(f, np.ones((3, 3))); sz = ndi.sum(f, lab, range(1, n + 1))
        return np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 150])
    stand = figmask(dn[512:1024, 0:512]); ys = np.where(stand.any(1))[0]
    s_ = (0.78 * CH) / (ys.max() - ys.min())
    cell = dn[0:512, 0:512]; f = figmask(cell); ys, xs = np.where(f); feet = ys.max()
    fi = Image.fromarray(np.dstack([cell.astype(np.uint8), (f * 255).astype(np.uint8)]), 'RGBA')
    fi = fi.resize((round(512 * s_), round(512 * s_)), Image.LANCZOS)
    x0, y0 = 4 * CW, CH; frame(x0, y0)
    xs_ = np.where(f.any(0))[0]; fx = (xs_.min() + xs_.max()) / 2
    ox, oy = round(x0 + CW / 2 - fx * s_), round(y0 + 0.92 * CH - feet * s_)
    im.paste(fi.convert('RGB'), (ox, oy), fi.getchannel('A').point(lambda v: 255 if v > 128 else 0))
    layout.append(dict(row=1, col=4, box=[x0, y0, x0 + CW, y0 + CH], stance='downed', state='downed'))
    # the last cell stays empty green (no frame)
    im.save(os.path.join(HERE, 'refs', 'mage_m_all_pose_draft.png'))
    json.dump(layout, open(os.path.join(HERE, 'source', 'mage_all_layout.json'), 'w'), indent=1)
    print(im.size, len(layout), 'cells')
