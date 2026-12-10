"""picture of the photo masks (photo | isnet | grabcut | accepted overlay) -> renders/masks25.png"""
import json, numpy as np
from PIL import Image, ImageDraw
import photo25 as P
R = P.report(); rows = []
for s in P.SUBJECTS:
    im = P.photo(s); a = np.asarray(im).astype(float)
    def ov(m, c):
        o = a.copy(); o[m] = 0.5 * o[m] + 0.5 * np.array(c); return Image.fromarray(o.astype(np.uint8))
    isn = np.asarray(Image.open(f"{P.HERE}/cache/isnet_{s}.png")) > 127; gc = np.asarray(Image.open(f"{P.HERE}/cache/grabcut_{s}.png")) > 127
    g1 = f"{P.HERE}/cache/grabcut_v1_{s}.png"; g1 = (np.asarray(Image.open(g1)) > 127) if __import__("os").path.exists(g1) else gc
    acc = P.load_mask(s); last = ov(acc, (0, 200, 0)) if acc is not None else im.copy(); dl = ImageDraw.Draw(last)
    for x in R[s].get("veg_cols", []): dl.line([(x, 0), (x, 12)], fill=(255, 0, 255))
    tiles = [ov(isn, (255, 0, 0)), ov(g1, (0, 90, 255)), ov(gc, (0, 90, 255)), last]
    rows.append((s, tiles))
H = 300; out = Image.new("RGB", (4 * 460, len(rows) * (H + 24)), "white"); d = ImageDraw.Draw(out)
for i, (s, t) in enumerate(rows):
    r = R[s]; d.text((4, i * (H + 24) + 4), f"{s}: isnet {r['isnet']['area']:.2f} {'ok' if r['isnet']['ok'] else r['isnet']['why']} | grabcut {r['grabcut']['area']:.2f} {'ok' if r['grabcut']['ok'] else r['grabcut']['why']} | used: {r['stage']} partial={r['partial']}  [isnet | grabcut v1 | grabcut v2 | used (+magenta ticks: veg columns ignored)]", fill="black")
    for k, im in enumerate(t):
        im = im.copy(); im.thumbnail((450, H)); out.paste(im, (k * 460, i * (H + 24) + 20))
out.save(f"{P.HERE}/renders/masks25.png"); print(out.size)
