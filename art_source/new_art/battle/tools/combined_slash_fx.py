"""Slash arc + weapon smear for a class whose dual poses copy the Soldier's, on its COMBINED sheet (user, 2026-11-29:
female Archer slash arcs; the build reads the combined sheets). The Soldier's effect cell (source/soldier_dual_<sex>_fx.png)
is scaled by the ratio of the two dual STAND figure heights and placed on the target figure's feet, plus a hand-set
nudge so the smear starts at the swinging hand. Arcs reach past the cell, so each effect is saved whole:
source/<cls>_<sex>_all_fx/<state>.png at the target sheet's own pixel scale, offsets.json = top-left in cut-cell px
(cell box + 4, as cut_cell crops). Preview: review_<cls>_<sex>_slash_fx.png. Usage: python3 tools/combined_slash_fx.py archer m f"""
import os, sys, json, numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT = {'archer': 'archer_m_all_layout.json'}
# nudges in 1536-wide sheet px (scaled to the target sheet): the smear must start at the swinging (empty) hand
NUDGE = {('archer', 'm', 'slash_left'): (-40, -12), ('archer', 'm', 'slash_right'): (3, -35),
         ('archer', 'f', 'slash_left'): (-40, -12), ('archer', 'f', 'slash_right'): (3, -35)}


def figure(cell):
    a = cell.astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
    fig = ~((g - r > 60) & (g - b > 60)) & ~((r < 80) & (g > 120) & (b < 120))
    for y in range(fig.shape[0]):
        if y > 0.75 * fig.shape[0] and (a[y].sum(-1) < 200).mean() > 0.3: fig[y] = False
    fig[:4] = fig[-4:] = False; fig[:, :4] = fig[:, -4:] = False
    lab, n = ndi.label(fig, np.ones((3, 3))); sz = ndi.sum(fig, lab, range(1, n + 1))
    fig = np.isin(lab, [i + 1 for i, z in enumerate(sz) if z > 100])
    ys, xs = np.where(fig); feet = ys.max()
    return ys.min(), feet, xs[ys > feet - 10].mean()


def main(cls, sex):
    sol = np.asarray(Image.open(os.path.join(HERE, 'source', f'soldier_dual_{sex}_sheet.png')).convert('RGB'))
    sfx = np.asarray(Image.open(os.path.join(HERE, 'source', f'soldier_dual_{sex}_fx.png')).convert('RGBA'))
    k = sol.shape[1] / 1536
    scell = lambda r, c: (round(c * 512 * k), round(r * 512 * k), round((c + 1) * 512 * k), round((r + 1) * 512 * k))
    sbox = {'stand': scell(0, 0), 'slash_left': scell(0, 2), 'slash_right': scell(1, 0)}
    tgt_im = Image.open(os.path.join(HERE, 'source', f'{cls}_{sex}_all_sheet.png')).convert('RGB'); tgt = np.asarray(tgt_im)
    L = json.load(open(os.path.join(HERE, 'source', LAYOUT[cls])))
    LH = max(c['box'][3] for c in L); kx, ky = tgt.shape[1] / 1536, tgt.shape[0] / LH
    tbox = {(c['stance'], c['state']): [round(c['box'][0] * kx), round(c['box'][1] * ky), round(c['box'][2] * kx), round(c['box'][3] * ky)] for c in L}
    crop = lambda a, b: a[b[1]:b[3], b[0]:b[2]]
    st, sf, _ = figure(crop(sol, sbox['stand'])); tt, tf, _ = figure(crop(tgt, tbox[('dual', 'stand')]))
    s = (tf - tt) / (sf - st)
    outd = os.path.join(HERE, 'source', f'{cls}_{sex}_all_fx'); os.makedirs(outd, exist_ok=True)
    offs, prev = {}, tgt_im.convert('RGBA')
    for state in ('slash_left', 'slash_right'):
        _, sfeet, sfx_ = figure(crop(sol, sbox[state])); b = tbox[('dual', state)]; _, tfeet, tfx_ = figure(crop(tgt, b))
        f = crop(sfx, sbox[state]).astype(np.float32); al = f[..., 3] / 255
        W, H = round(f.shape[1] * s), round(f.shape[0] * s)
        pm = np.dstack([np.asarray(Image.fromarray(f[..., i] * al).resize((W, H), Image.BOX)) for i in range(3)])
        am = np.asarray(Image.fromarray(al).resize((W, H), Image.BOX))
        lay = Image.fromarray(np.dstack([np.clip(pm / np.maximum(am, 1e-6)[..., None], 0, 255), np.clip(am * 255, 0, 255)]).astype(np.uint8), 'RGBA')
        nx, ny = NUDGE.get((cls, sex, state), (0, 0))
        ox, oy = round(tfx_ - sfx_ * s + nx * kx), round(tfeet - sfeet * s + ny * kx)      # in cell px
        lay.save(os.path.join(outd, f'{state}.png')); offs[state] = [ox - 4, oy - 4]           # cut-cell px
        full = Image.new('RGBA', prev.size, (0, 0, 0, 0)); full.paste(lay, (b[0] + ox, b[1] + oy), lay); prev.alpha_composite(full)
    json.dump({'scale': round(s, 4), 'offsets': offs}, open(os.path.join(outd, 'offsets.json'), 'w'), indent=1)
    prev.convert('RGB').save(os.path.join(HERE, f'review_{cls}_{sex}_slash_fx.png')); print(cls, sex, round(s, 3), offs)


if __name__ == '__main__':
    for sx in sys.argv[2:]: main(sys.argv[1], sx)
