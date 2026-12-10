"""round 27 wrap-up: aligned overview v27/renders/overview27.png from the existing per-building cmp_<s>.png strips
(photo | A2 | LEAK4 | P_calm_two | P_calm_single | P_mot_two | P_mot_single | D_calm_two | D_calm_single | D_mot_two | D_mot_single,
render27.py cmp order). Panels are cut at the white gaps between them, put on an aligned grid, and given one big header per column.
No rendering, no builds.   python over27.py"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); R = f"{HERE}/renders"
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
ORDER = ["photo", "A2", "LEAK4", "P_calm_two", "P_calm_single", "P_mot_two", "P_mot_single", "D_calm_two", "D_calm_single", "D_mot_two", "D_mot_single"]
COLS = [("photo", ""), ("A2", "round 26 base"), ("LEAK4", "off-palette blocks\nstopped"), ("P_calm_two", "LEAK + paint:\ncalm, two materials"),
        ("P_mot_two", "LEAK + paint:\nmottled, two materials"), ("P_calm_single", "LEAK + paint:\ncalm, single wall ramp"),
        ("D_mot_two", "P_mot_two + D:\nflat blocks / stairs")]
ROWS = ["st_james", "university_college", "robarts", "mississauga_ss", "cathedral"]
PH, PW, HH, GAP, LAB = 330, 340, 96, 10, 150
def panels(s):
    im = Image.open(f"{R}/cmp_{s}.png").convert("RGB"); a = np.asarray(im).astype(int)
    white = (a[20:].min(axis=2) >= 250).mean(axis=0)
    gaps, st = [], None
    for i, m in enumerate(white > 0.99):
        if m and st is None: st = i
        if not m and st is not None:
            if i - st >= 6: gaps.append((st, i))
            st = None
    cuts = [0] + [(g[0] + g[1]) // 2 for g in gaps] + [im.width]
    ps = [im.crop((cuts[k], 16, cuts[k + 1], im.height)) for k in range(len(cuts) - 1)]
    assert len(ps) == len(ORDER), (s, len(ps))
    return dict(zip(ORDER, ps))
def trim(im):
    a = np.asarray(im).astype(int); ys, xs = np.where(a.min(axis=2) < 245)
    return im.crop((max(0, xs.min() - 3), max(0, ys.min() - 3), min(im.width, xs.max() + 4), min(im.height, ys.max() + 4)))
def main():
    f = ImageFont.truetype(F, 28); fs = ImageFont.truetype(F, 17)
    W = LAB + len(COLS) * (PW + GAP) + GAP; H = HH + len(ROWS) * (PH + GAP) + GAP
    out = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(out)
    for j, (name, sub) in enumerate(COLS):
        x = LAB + j * (PW + GAP)
        d.text((x + 6, 6), name if name != "photo" else "photo", fill="black", font=f)
        d.text((x + 6, 42), sub, fill=(70, 70, 70), font=fs)
    for i, s in enumerate(ROWS):
        P = panels(s); y = HH + i * (PH + GAP)
        d.text((8, y + PH // 2 - 14), s.replace("_", "\n"), fill="black", font=fs)
        for j, (name, _) in enumerate(COLS):
            p = trim(P[name]); sc = min(PW / p.width, (PH - 6) / p.height)
            p = p.resize((max(1, int(p.width * sc)), max(1, int(p.height * sc))), Image.LANCZOS)
            x = LAB + j * (PW + GAP)
            out.paste(p, (x + (PW - p.width) // 2, y + PH - p.height))
    out.save(f"{R}/overview27.png"); print("overview27", out.size)
if __name__ == "__main__": main()
