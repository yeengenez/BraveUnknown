"""Acolyte downed pose sheet (user, 2026-11-29): the Soldier's finished downed sheet (male and female kneeling in the top
row, their standing figures below for the scale) with the red ponytails removed; Gemini re-dresses all four figures as
the Acolyte. Output: refs/acolyte_downed_pose_draft.png. Result -> source/acolyte_downed_sheet.png (process_downed())."""
import os, numpy as np
from PIL import Image
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dn = np.asarray(Image.open(os.path.join(HERE, 'source', 'soldier_downed_sheet.png')).convert('RGB').resize((1536, 1024))).copy()
r, g, b = [dn[..., i].astype(int) for i in range(3)]
hair = (r > 110) & (g < 0.2 * r) & (b < 0.2 * r)
hl, hn = ndi.label(ndi.binary_dilation(hair, iterations=2))
if hn: hair &= np.isin(hl, [i + 1 for i, z in enumerate(ndi.sum(hair, hl, range(1, hn + 1))) if z > 60])
gone = ndi.binary_dilation(hair, iterations=1) & ((r > 70) & (g < 0.35 * r) & (b < 0.35 * r))
dn[gone] = (0, 255, 0)
r, g, b = [dn[..., i].astype(int) for i in range(3)]
fig = ~((g - r > 60) & (g - b > 60))
near = ndi.binary_dilation(gone, iterations=6) & ~gone
thin = fig & ~ndi.binary_opening(fig, iterations=2)
dn[near & thin & (dn.astype(int).sum(-1) < 330)] = (0, 255, 0)
dn[ndi.binary_dilation(gone, iterations=10) & (g > r + 25) & (g > b + 25)] = (0, 255, 0)
Image.fromarray(dn).save(os.path.join(HERE, 'refs', 'acolyte_downed_pose_draft.png')); print('ok')
