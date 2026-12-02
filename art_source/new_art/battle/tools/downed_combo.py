"""ONE Gemini prompt for all four downed sprites (user, 2026-12-02: "a single prompt that I can use to change all down
sprite"). Builds refs/downed_all_draft.png: 2 rows x 4 cells, each pair = [the character standing (outfit reference,
left unchanged)] [the Archer's slumped kneel of the same sex, to be redressed as that character]:
    row 1: Acolyte male stand | kneel | Acolyte female stand | kneel
    row 2: Mage male stand    | kneel | Mage female stand    | kneel
Every standing figure is scaled to the same height H; each kneel is the Archer's downed / stand ratio of H.
`python3 tools/downed_combo.py splice <gemini result>` cuts each redrawn kneel out and puts it into the downed cell of
source/<cls>_<sex>_all_sheet.png at that sheet's scale (old sheets kept in source/concepts/)."""
import os, sys, json, shutil, numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
args, sys.argv = sys.argv[1:], sys.argv[:1]
sys.path.insert(0, HERE)
import process_battle as P

CW, CH, GROUND, H = 384, 512, 476, 380
PAIRS = [('acolyte', 'm'), ('acolyte', 'f'), ('mage', 'm'), ('mage', 'f')]
LAYOUT = {'acolyte': 'acolyte_all_layout.json', 'mage': 'mage_all_layout.json'}
GREEN = (0, 255, 0)


def sheet(name, layout):
    a = np.asarray(Image.open(os.path.join(HERE, 'source', name)).convert('RGB')).copy()
    L = json.load(open(os.path.join(HERE, 'source', layout))); LH = max(c['box'][3] for c in L)
    kx, ky = a.shape[1] / 1536, a.shape[0] / LH
    return a, L, lambda c: tuple(int(round(v * k)) for v, k in zip(c['box'], (kx, ky, kx, ky)))


def stand_h(a, L, box):
    return float(np.median([P.figure_height(*P.cut_cell(a, box(c)))[0] for c in L if c['state'] == 'stand']))


def figure(a, box_):
    """RGBA cut-out of a cell's figure (magenta sticks kept), its height as the build reads it, and its feet row."""
    c, fg = P.cut_cell(a, box_)
    h, feet = P.figure_height(c, fg)
    r, g, b = [c[..., i].astype(int) for i in range(3)]
    f = fg | ((r > 150) & (b > 150) & (g < 120))
    lab, n = ndi.label(f, np.ones((3, 3))); sz = ndi.sum(f, lab, range(1, n + 1))
    f = np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 150])
    blue = (b > 150) & (r < 110) & (g < 110); f &= ~ndi.binary_dilation(blue, iterations=2)   # no quiver key
    return Image.fromarray(np.dstack([c.astype(np.uint8), (f * 255).astype(np.uint8)]), 'RGBA'), h, feet


def place(canvas, fig, h_now, h_want, feet, x0, y0):
    s = h_want / h_now
    fi = fig.resize((max(1, round(fig.width * s)), max(1, round(fig.height * s))), Image.LANCZOS)
    xs = np.where(np.asarray(fig)[..., 3].any(0))[0]
    ox = round(x0 + CW / 2 - (xs.min() + xs.max()) / 2 * s); oy = round(y0 + GROUND - feet * s)
    canvas.paste(fi.convert('RGB'), (ox, oy), fi.getchannel('A').point(lambda v: 255 if v > 128 else 0))


def build():
    im = Image.new('RGB', (CW * 4, CH * 2), GREEN); d = ImageDraw.Draw(im); layout = []
    archer = {}
    for sex in 'mf':
        a, L, box = sheet(f'archer_{sex}_all_sheet.png', 'archer_m_all_layout.json')
        dc = [c for c in L if c['state'] == 'downed'][0]; fig, h, feet = figure(a, box(dc))
        archer[sex] = (fig, h, feet, h / stand_h(a, L, box))
    for i, (cls, sex) in enumerate(PAIRS):
        r, col = i // 2, (i % 2) * 2
        a, L, box = sheet(f'{cls}_{sex}_all_sheet.png', LAYOUT[cls])
        st = [c for c in L if (c['row'], c['col']) == (1, 0)][0]
        fig, h, feet = figure(a, box(st))
        place(im, fig, h, H, feet, col * CW, r * CH)
        afig, ah, afeet, ratio = archer[sex]
        place(im, afig, ah, ratio * H, afeet, (col + 1) * CW, r * CH)
        layout.append(dict(cls=cls, sex=sex, stand=[col * CW, r * CH, (col + 1) * CW, (r + 1) * CH],
                           kneel=[(col + 1) * CW, r * CH, (col + 2) * CW, (r + 1) * CH], H=H, ratio=round(ratio, 3)))
    for k in range(4):
        for rr in range(2):
            x0, y0 = k * CW, rr * CH
            d.line([(x0 + 10, y0 + GROUND + 1), (x0 + CW - 10, y0 + GROUND + 1)], fill=(20, 20, 20), width=3)
    for x in range(CW, CW * 4, CW): d.line([(x, 0), (x, CH * 2)], fill=(20, 20, 20), width=2 if x % (2 * CW) else 6)
    d.line([(0, CH), (CW * 4, CH)], fill=(20, 20, 20), width=6)
    im.save(os.path.join(HERE, 'refs', 'downed_all_draft.png'))
    json.dump(layout, open(os.path.join(HERE, 'source', 'downed_all_layout.json'), 'w'), indent=1)
    print('refs/downed_all_draft.png', im.size)


def splice(path):
    res = np.asarray(Image.open(path).convert('RGB')).copy(); kx, ky = res.shape[1] / (CW * 4), res.shape[0] / (CH * 2)
    for e in json.load(open(os.path.join(HERE, 'source', 'downed_all_layout.json'))):
        cls, sex = e['cls'], e['sex']
        fig, h, feet = figure(res, tuple(int(round(v * k)) for v, k in zip(e['kneel'], (kx, ky, kx, ky))))
        name = f'{cls}_{sex}_all_sheet.png'; src = os.path.join(HERE, 'source', name)
        keep = os.path.join(HERE, 'source', 'concepts', name.replace('.png', '_before_archer_downed.png'))
        if not os.path.exists(keep): shutil.copy(src, keep)
        a, L, box = sheet(name, LAYOUT[cls])
        want = e['ratio'] * stand_h(a, L, box)
        x0, y0, x1, y1 = box([c for c in L if c['state'] == 'downed'][0]); cell = a[y0:y1, x0:x1]
        dark = (cell.astype(int).sum(-1) < 200).mean(1); lo = int(0.7 * cell.shape[0])
        ground = lo + int(np.where(dark[lo:-8] > 0.45)[0].max())
        r_, g_, b_ = [cell[..., i].astype(int) for i in range(3)]
        gr = np.median(cell[(g_ > 200) & (r_ < 80)], 0).astype(np.uint8)
        cell[int(0.25 * cell.shape[0]):ground - 1, 4:-4] = gr
        out = Image.fromarray(a); s = want / h
        fi = fig.resize((max(1, round(fig.width * s)), max(1, round(fig.height * s))), Image.LANCZOS)
        xs = np.where(np.asarray(fig)[..., 3].any(0))[0]
        ox = round(x0 + (x1 - x0) / 2 - (xs.min() + xs.max()) / 2 * s); oy = round(y0 + ground - 1 - feet * s)
        out.paste(fi.convert('RGB'), (ox, oy), fi.getchannel('A').point(lambda v: 255 if v > 128 else 0))
        out.save(src); print(f'{name}: downed {want:.0f} px = {e["ratio"]:.2f} x stand')


if __name__ == '__main__':
    splice(args[1]) if args[:1] == ['splice'] else build()
