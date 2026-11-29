"""Fit a single redrawn bust (cut from a comparison image) into one cell of a portrait body sheet (user, 2026-11-29).
The grey mannequin head is the same in both, so the new bust is scaled and placed so its head matches the cell's head
(top and widest point), then the whole cell is replaced. Old sheet kept in source/concepts/.
Usage: python3 fit_bust_panel.py <image> <x0,y0,x1,y1 of the bust panel> <sex> <cell id>"""
import os, sys, shutil, numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__))
IDS = ['soldier', 'archer', 'cleric', 'mage', 'warrior', 'rogue']


def head(a):
    a = a.astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    grey = (np.abs(r - g) < 14) & (np.abs(g - b) < 14) & (r > 110)
    lab, n = ndi.label(grey); m = lab == (np.argmax(ndi.sum(grey, lab, range(1, n + 1))) + 1)
    ys, xs = np.where(m); top = ys.min()
    rows = [(np.where(m[y])[0]) for y in range(top, top + int(0.5 * (ys.max() - top)))]
    w = max(len(x) and (x.max() - x.min()) for x in rows)
    cx = np.mean([(x.min() + x.max()) / 2 for x in rows if len(x)])
    return top, w, cx


src, box, sex, cid = sys.argv[1], [int(v) for v in sys.argv[2].split(',')], sys.argv[3], sys.argv[4]
panel = np.asarray(Image.open(src).convert('RGB').crop(box))
sheet_p = os.path.join(HERE, 'source', f'body_{sex}_sheet.png')
bak = os.path.join(HERE, 'source', 'concepts', f'body_{sex}_sheet_before_{cid}.png')
os.makedirs(os.path.dirname(bak), exist_ok=True)
if not os.path.exists(bak): shutil.copy(sheet_p, bak)
sheet = Image.open(bak).convert('RGB'); W, H = sheet.size; cw, ch = W // 3, H // 2
k = IDS.index(cid); ry, rx = divmod(k, 3); x0, y0 = rx * cw, ry * ch
cell = np.asarray(sheet.crop((x0, y0, x0 + cw, y0 + ch)))
ct, cwid, ccx = head(cell); pt, pw, pcx = head(panel)
s = cwid / pw
p = Image.fromarray(panel).resize((round(panel.shape[1] * s), round(panel.shape[0] * s)), Image.LANCZOS)
ox, oy = round(ccx - pcx * s), round(ct - pt * s)
new = Image.new('RGB', (cw, ch), (0, 255, 0)); new.paste(p, (ox, oy))
n = np.asarray(new).copy(); r, g, b = [n[..., i].astype(int) for i in range(3)]
n[(g - r > 40) & (g - b > 40)] = (0, 255, 0)                       # one flat green
sheet.paste(Image.fromarray(n), (x0, y0)); sheet.save(sheet_p)
print(sex, cid, 'scale', round(s, 3), 'offset', ox, oy)
