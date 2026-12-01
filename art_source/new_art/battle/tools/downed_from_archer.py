"""Downed cell from the ARCHER's slumped kneel (user, 2026-12-01: "use archer").
The Acolyte and Mage downed cells copied the Soldier's upright kneel, so on the built sprites they stood 68-74 % of the
standing height and their robes spread to 91-123 % of the standing area (Archer: 59 % / 68 %). This puts the Archer's
downed figure of the same sex (source/archer_<sex>_all_sheet.png) into the downed cell of the finished sheet, scaled so
downed / stand height equals the Archer's own ratio (heights read as the build reads them: cut_cell + figure_height).
Gemini then re-dresses only that figure (PROMPTS.md).
Usage: python3 tools/downed_from_archer.py <acolyte|mage> <m|f>  ->  refs/<cls>_<sex>_downed_archer_draft.png"""
import os, sys, json, numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv, (cls, sex) = sys.argv[:1], sys.argv[1:3]
sys.path.insert(0, HERE)
import process_battle as P


def cells(sheet, layout):
    a = np.asarray(Image.open(os.path.join(HERE, 'source', sheet)).convert('RGB')).copy()
    L = json.load(open(os.path.join(HERE, 'source', layout))); LH = max(c['box'][3] for c in L)
    kx, ky = a.shape[1] / 1536, a.shape[0] / LH
    box = lambda c: tuple(int(round(v * k)) for v, k in zip(c['box'], (kx, ky, kx, ky)))
    return a, L, box


def heights(a, L, box):
    st = [P.figure_height(*P.cut_cell(a, box(c)))[0] for c in L if c['state'] == 'stand']
    dc = [c for c in L if c['state'] == 'downed'][0]
    return float(np.median(st)), P.figure_height(*P.cut_cell(a, box(dc)))[0], dc


# the Archer's ratio and figure
aa, aL, abox = cells(f'archer_{sex}_all_sheet.png', 'archer_m_all_layout.json')
a_st, a_dn, a_dc = heights(aa, aL, abox)
ratio = a_dn / a_st
c, fg = P.cut_cell(aa, abox(a_dc))                       # cut cell (4 px inset), fg = figure without the ground line
lab, n = ndi.label(fg, np.ones((3, 3))); sz = ndi.sum(fg, lab, range(1, n + 1))
fig = np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 150])
blue = (c[..., 2] > 150) & (c[..., 0] < 110) & (c[..., 1] < 110)            # the quiver key (blue bar): not wanted
fig &= ~ndi.binary_dilation(blue, iterations=2)
lab, n = ndi.label(fig, np.ones((3, 3))); sz = ndi.sum(fig, lab, range(1, n + 1))
fig = np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 150])
ys, xs = np.where(fig); fh = ys.max() - ys.min()

# the target sheet
layout = {'acolyte': 'acolyte_all_layout.json', 'mage': 'mage_all_layout.json'}[cls]
ta, tL, tbox = cells(f'{cls}_{sex}_all_sheet.png', layout)
t_st, t_dn, t_dc = heights(ta, tL, tbox)
x0, y0, x1, y1 = tbox(t_dc); cell = ta[y0:y1, x0:x1]
dark = (cell.astype(int).sum(-1) < 200).mean(1); lo = int(0.7 * cell.shape[0])
ground = lo + int(np.where(dark[lo:-8] > 0.45)[0].max())   # the cell's ground line: the lowest long dark row
r_, g_, b_ = [cell[..., i].astype(int) for i in range(3)]
old = ~((g_ > 140) & (g_ - r_ > 50) & (g_ - b_ > 50)); old[ground - 1:] = False; old[:int(0.25 * cell.shape[0])] = False
old[:, :6] = old[:, -6:] = False
oys, oxs = np.where(old); cx = (oxs.min() + oxs.max()) / 2
gr = np.median(cell[(g_ > 200) & (r_ < 80)], 0).astype(np.uint8)
cell[int(0.25 * cell.shape[0]):ground - 1, 4:-4] = gr      # clear the old figure (keep the lines)

s = ratio * t_st / fh
fi = Image.fromarray(np.dstack([c.astype(np.uint8), (fig * 255).astype(np.uint8)]), 'RGBA')
fi = fi.resize((max(1, round(fi.width * s)), max(1, round(fi.height * s))), Image.LANCZOS)
ox = round(x0 + cx - (xs.min() + xs.max()) / 2 * s); oy = round(y0 + ground - 1 - ys.max() * s)
out = Image.fromarray(ta); out.paste(fi.convert('RGB'), (ox, oy), fi.getchannel('A').point(lambda v: 255 if v > 128 else 0))
dst = os.path.join(HERE, 'refs', f'{cls}_{sex}_downed_archer_draft.png'); out.save(dst)
print(f'{cls} {sex}: archer downed/stand {ratio:.2f}; target stand {t_st:.0f} px, old downed {t_dn} px '
      f'({t_dn / t_st:.2f}), new downed {fh * s:.0f} px ({fh * s / t_st:.2f}) -> {os.path.relpath(dst, HERE)}')
