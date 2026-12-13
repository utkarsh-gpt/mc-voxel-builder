"""round 31 W7 overview: one row per build CAST=2 changed: photo | before (2 views) | after (2 views), dE to photo from w7_score.json.
usage: python w7pic.py <A_cycle> <A_wonders> <B_cycle> <B_wonders> <out.png>"""
import os, sys, json
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
for p in (f"{MF}/v24", f"{MF}/v25", HERE): sys.path.insert(0, p)
import view24, photo25
from w7gate import PHOTO, WOND
Ac, Aw, Bc, Bw, out = sys.argv[1:6]; SC = json.load(open(f"{HERE}/w7_score.json")); S = 420
def mp(c, w, s): return f"{MF}/v29/runs/{c}/models/m18_{s}/model.json" if s in PHOTO else f"{MF}/v29/runs/{w}/models/w_{s}/model.json"
def photo(s):
    im = photo25.photo(s) if s in PHOTO else Image.open(f"{MF}/wonders/inputs/{s}_photo.jpg").convert("RGB")
    im = im.copy(); im.thumbnail((S, S)); c = Image.new("RGB", (S, S), "white"); c.paste(im, ((S - im.width) // 2, (S - im.height) // 2)); return c
subs = [s for s in PHOTO + WOND if not SC[s]["identical"]]; F = ImageFont.load_default(20)
img = Image.new("RGB", (5 * S, len(subs) * (S + 34) + 40), "white"); dr = ImageDraw.Draw(img)
dr.text((8, 8), "W7 CAST=2: photo | WITHOUT (azim 35, -145) | WITH CAST=2 (azim 35, -145);  dE = weighted per-material dE to photo (x100 OKLab)", fill=(0, 0, 0), font=F)
for r, s in enumerate(subs):
    y = 40 + r * (S + 34); q = SC[s]
    dr.text((8, y + 6), f"{s}: dE {q['dE_w_before']:.2f} -> {q['dE_w_after']:.2f} ({q['change']:+.2f})", fill=(140, 0, 0), font=F)
    tiles = [photo(s)] + [view24.render(mp(c, w, s), az, 20, S).convert("RGB") for c, w in ((Ac, Aw), (Bc, Bw)) for az in (35, -145)]
    for i, t in enumerate(tiles): img.paste(t.resize((S, S)), (i * S, y + 34))
img.save(out); print(out, img.size)
