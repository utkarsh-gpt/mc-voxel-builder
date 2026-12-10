"""round 24: one picture of every sheet with its free-gate result (v24/sheet24.json): rows = subjects, columns = V0 / S / ST.
    python gates24img.py   -> v24/renders/gates24.png"""
import os, json
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); G = json.load(open(f"{HERE}/sheet24.json"))
try: F = ImageFont.truetype("DejaVuSans.ttf", 18)
except Exception: F = ImageFont.load_default()
T = 420; rows = ["st_james", "university_college", "mississauga_ss", "cathedral"]
im = Image.new("RGB", (T * 4, (T + 50) * len(rows)), "white"); d = ImageDraw.Draw(im)
for i, s in enumerate(rows):
    y = i * (T + 50); ph = Image.open(f"{E}/v19/inputs/{s}.jpg" if s == "cathedral" else f"{E}/v19/inputs/{s}_photo.jpg").convert("RGB"); ph.thumbnail((T, T)); im.paste(ph, (0, y + 40)); d.text((5, y + 10), s, fill=(0, 0, 0), font=F)
    for j, v in enumerate(["", "_S", "_ST"]):
        k = s + v; p = f"{E}/v19/raw/o5_{k}.png"
        if not os.path.exists(p): continue
        sh = Image.open(p).convert("RGB").resize((T, T)); im.paste(sh, (T * (j + 1), y + 40)); g = G.get(k, {})
        d.text((T * (j + 1) + 5, y + 10), f"{['V0','S','ST'][j]}: failed {', '.join(g.get('failed', [])) or 'none'}", fill=(150, 0, 0) if g.get("failed") else (0, 120, 0), font=F)
im.save(f"{HERE}/renders/gates24.png"); print(f"{HERE}/renders/gates24.png", im.size)
