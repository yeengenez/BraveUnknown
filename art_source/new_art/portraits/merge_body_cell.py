"""Put one redrawn outfit cell back into a portrait body sheet (user, 2026-11-29: portrait outfits must match the battle
sprites). The Gemini result is scaled to the sheet size and only the given cell is taken; the old sheet is kept in
source/concepts/. Then run process_bodies.py <sex> (it also runs the neck clean-up).
Usage: python3 merge_body_cell.py <gemini sheet> <sex> <cell id: soldier|archer|cleric|mage|warrior|rogue>"""
import os, sys, shutil
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
IDS = ['soldier', 'archer', 'cleric', 'mage', 'warrior', 'rogue']
src, sex, cid = sys.argv[1], sys.argv[2], sys.argv[3]
sheet_p = os.path.join(HERE, 'source', f'body_{sex}_sheet.png')
os.makedirs(os.path.join(HERE, 'source', 'concepts'), exist_ok=True)
bak = os.path.join(HERE, 'source', 'concepts', f'body_{sex}_sheet_before_{cid}.png')
if not os.path.exists(bak): shutil.copy(sheet_p, bak)
sheet = Image.open(sheet_p).convert('RGB'); W, H = sheet.size
new = Image.open(src).convert('RGB').resize((W, H), Image.LANCZOS)
k = IDS.index(cid); ry, rx = divmod(k, 3); box = (rx * W // 3, ry * H // 2, (rx + 1) * W // 3, (ry + 1) * H // 2)
sheet.paste(new.crop(box), box[:2]); sheet.save(sheet_p); print('replaced', cid, box)
