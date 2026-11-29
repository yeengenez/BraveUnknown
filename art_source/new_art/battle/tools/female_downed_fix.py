"""Female downed cell fix (user, 2026-11-29: "Is down pose for all female has big frame? as your template use male").
The Acolyte and Mage combined sheets got their downed cell from the armoured MALE Soldier's kneeling figure; Gemini kept
that frame for the female sheet and bulked it up. This puts the Soldier's FEMALE kneeling figure (ponytail removed,
refs/acolyte_downed_pose_draft.png top-middle) into the downed cell of the finished female sheet, scaled so its height is
the Soldier's own female kneel/stand ratio of the sheet's standing figure. Gemini then re-dresses only that figure.
Usage: python3 tools/female_downed_fix.py <acolyte|mage>  ->  refs/<cls>_f_downed_fix_draft.png"""
import os, sys, json, numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
cls = sys.argv[1]
LAYOUT = {'acolyte': 'acolyte_all_layout.json', 'mage': 'mage_all_layout.json'}[cls]
STAND_CELL = {'acolyte': (1, 0), 'mage': (1, 0)}[cls]       # one-handed stand: nothing raised above the head
KNEEL_RATIO = 131 / 189        # Soldier female sprites: downed height / stand height


def figure(a):
    """Character pixels of a sheet cell: not green screen, not the ground / dashed lines, not magenta."""
    r, g, b = a[..., 0].astype(int), a[..., 1].astype(int), a[..., 2].astype(int)
    f = ~((g > 140) & (g - r > 50) & (g - b > 50)) & ~((r > 150) & (b > 150) & (g < 120))
    f[:6] = f[-6:] = False; f[:, :6] = f[:, -6:] = False
    lines = (f.mean(1) > 0.6); f[lines] = False                                  # ground line rows
    f = ndi.binary_opening(f, iterations=1)
    lab, n = ndi.label(f, np.ones((3, 3))); sz = ndi.sum(f, lab, range(1, n + 1))
    return np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 300])


lay = json.load(open(os.path.join(HERE, 'source', LAYOUT))); LH = max(c['box'][3] for c in lay)
sheet = np.asarray(Image.open(os.path.join(HERE, 'source', f'{cls}_f_all_sheet.png')).convert('RGB')).copy()
H, W, _ = sheet.shape; kx, ky = W / 1536, H / LH
box = lambda c: [int(round(v * k)) for v, k in zip(c['box'], (kx, ky, kx, ky))]
st = [c for c in lay if (c['row'], c['col']) == STAND_CELL][0]; x0, y0, x1, y1 = box(st)
sf = figure(sheet[y0:y1, x0:x1]); ys = np.where(sf.any(1))[0]; stand_h = ys.max() - ys.min()
dc = [c for c in lay if c['state'] == 'downed'][0]; x0, y0, x1, y1 = box(dc); cell = sheet[y0:y1, x0:x1]
dark = (cell.astype(int).sum(-1) < 200).mean(1); lo = int(0.7 * cell.shape[0])
ground = lo + int(np.argmax(dark[lo:-8] > 0.45))                          # the cell's ground line (not the frame edge)
old = figure(cell); old[ground - 1:] = False; ys, xs = np.where(old); cx = (xs.min() + xs.max()) / 2
feet = ground - 1
gr = np.median(cell[~old & (cell[..., 1] > 200)], 0).astype(np.uint8)
clr = np.zeros(cell.shape[:2], bool); clr[int(0.25 * cell.shape[0]):ground - 1, 4:-4] = True   # below the dashed line
r_, g_, b_ = cell[..., 0].astype(int), cell[..., 1].astype(int), cell[..., 2].astype(int)
cell[clr] = gr                                                            # clear the old figure (keep the lines)
# the Soldier's female kneeling figure from the Acolyte downed draft (ponytail already removed)
dn = np.asarray(Image.open(os.path.join(HERE, 'refs', 'acolyte_downed_pose_draft.png')).convert('RGB')).astype(int)
k = dn[0:500, 512:1024]; r, g, b = k[..., 0], k[..., 1], k[..., 2]
km = ~((g - r > 60) & (g - b > 60)) & ~((r < 80) & (g > 120) & (b < 120)); km[455:] = False; km[:, :6] = km[:, -6:] = False
lab, n = ndi.label(km, np.ones((3, 3))); sz = ndi.sum(km, lab, range(1, n + 1)); km = np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 150])
ys_, xs_ = np.where(km); kh = ys_.max() - ys_.min()
s = KNEEL_RATIO * stand_h / kh
fi = Image.fromarray(np.dstack([k.astype(np.uint8), (km * 255).astype(np.uint8)]), 'RGBA')
fi = fi.resize((round(fi.width * s), round(fi.height * s)), Image.LANCZOS)
ox = round(x0 + cx - (xs_.min() + xs_.max()) / 2 * s); oy = round(y0 + feet - ys_.max() * s)
out = Image.fromarray(sheet); out.paste(fi.convert('RGB'), (ox, oy), fi.getchannel('A').point(lambda v: 255 if v > 128 else 0))
out.save(os.path.join(HERE, 'refs', f'{cls}_f_downed_fix_draft.png'))
print(cls, 'stand h', stand_h, 'old downed h', np.ptp(np.where(old.any(1))[0]), 'new downed h', round(kh * s), 'scale', round(s, 3))
