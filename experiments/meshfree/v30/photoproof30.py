"""round 30: is a build closer to its PHOTO? (proof tool for the N26_PHOTO decision; measure only, never used by a build)
Rules fixed before any number was looked at (2026-12-12):
  photo mask = v25 cache/mask_<s>.png (the accepted cutout), put on cam25's 160-px canvas.
  camera     = (a) the camera round 26 USED for the nudge (v26/cache/tie26.json fit_used), the same for both builds, and
               (b) each build's own best cam25 fit (so a build is not penalised for a camera chosen on the other one).
               Wonders (no round-26 fit; added 2026-12-12 before any Wonders number): (a) = build A's own best fit, used for
               both builds; mask = v30/cache/mask_<s>.png (photoforce30), photo = wonders/inputs/<s>_photo.jpg.
  numbers    = IoU, recall (photo covered), precision (model inside the photo), and skyline error: for every canvas column
               where both have pixels, |top row of model - top row of photo| as a share of the photo's height; mean and p90.
  picture    = photo | build A overlay | build B overlay; overlay colours: grey = both, red = model where the photo is empty
               (extra), blue = photo where the model is empty (missing).
    python photoproof30.py <subject> <model A.json> <model B.json> <out.png> [labelA labelB]"""
import os, sys, json
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (f"{E}/v25", f"{E}/v19", f"{E}/v2", f"{E}/scripts"):
    if p not in sys.path: sys.path.insert(0, p)
import cam25, photo25

def placed(M, cam, tgt):
    """model silhouette on the target canvas at cam -> bool canvas"""
    sil = cam25.silhouette(M, cam["az"], cam["el"], cam["fov"]); j, rc, (k, ox, oy) = cam25.place(sil, tgt)
    ys, xs = np.nonzero(tgt); hb = ys.max() + 1 - ys.min(); wb = max(1, round(sil.shape[1] * k)); s = cam25._rs(sil, hb, wb)
    c = np.zeros_like(tgt); a0, a1 = max(0, ox), min(tgt.shape[1], ox + wb)
    c[oy:oy + hb, a0:a1] = s[:, a0 - ox:a1 - ox]; return c

def nums(c, t):
    inter = (c & t).sum(); ys = np.nonzero(t)[0]; h = ys.max() - ys.min() + 1; err = []
    for x in range(t.shape[1]):
        a, b = np.nonzero(c[:, x])[0], np.nonzero(t[:, x])[0]
        if len(a) and len(b): err.append(abs(int(a.min()) - int(b.min())) / h)
    err = np.array(err) if err else np.zeros(1)
    return dict(iou=round(float(inter / max((c | t).sum(), 1)), 3), recall=round(float(inter / max(t.sum(), 1)), 3),
                precision=round(float(inter / max(c.sum(), 1)), 3), sky_mean=round(float(err.mean()), 4), sky_p90=round(float(np.percentile(err, 90)), 4))

def overlay(c, t, z=4):
    im = np.full(t.shape + (3,), 255, np.uint8); im[c & t] = (150, 150, 150); im[c & ~t] = (220, 40, 40); im[t & ~c] = (40, 90, 230)
    return Image.fromarray(im).resize((t.shape[1] * z, t.shape[0] * z), Image.NEAREST)

def main(s, pa, pb, out, la="A", lb="B"):
    tie = json.load(open(f"{E}/v26/cache/tie26.json")); wonder = s not in tie
    if wonder:
        from PIL import ImageOps
        m = np.asarray(Image.open(f"{HERE}/cache/mask_{s}.png")) > 127
        ph = ImageOps.exif_transpose(Image.open(f"{E}/wonders/inputs/{s}_photo.jpg")).convert("RGB"); ph.thumbnail((photo25.SIDE, photo25.SIDE))
    else: m = photo25.load_mask(s); ph = photo25.photo(s)
    tgt = cam25.canvas(m); used = cam25.fit(cam25.Model(pa), tgt) if wonder else tie[s]["fit_used"]
    res = {"camera": {k: used[k] for k in ("az", "el", "fov")}}; tiles = []
    ys, xs = np.nonzero(m)
    crop = ph.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)); z = 4
    ty, tx = np.nonzero(tgt); tiles.append(("photo", crop.resize(((tx.max() - tx.min() + 1) * z, (ty.max() - ty.min() + 1) * z))))
    for lab, p in ((la, pa), (lb, pb)):
        M = cam25.Model(p); own = cam25.fit(M, tgt)
        cu, co = placed(M, used, tgt), placed(M, own, tgt)
        res[lab] = dict(used_camera=nums(cu, tgt), own_fit=dict(nums(co, tgt), az=own["az"], el=own["el"], fov=own["fov"]), blocks=int(M.occ.sum()))
        r = res[lab]["used_camera"]
        tiles.append((f"{lab}: IoU {r['iou']}  skyline err {100 * r['sky_mean']:.1f}%", overlay(cu, tgt, z).crop((tx.min() * z, ty.min() * z, (tx.max() + 1) * z, (ty.max() + 1) * z))))
    W = sum(t.width for _, t in tiles) + 20 * (len(tiles) + 1); H = max(t.height for _, t in tiles) + 70
    sheet = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(sheet); x = 20
    for cap, t in tiles: sheet.paste(t, (x, 40)); d.text((x, 12), cap, fill="black"); x += t.width + 20
    d.text((20, H - 22), "grey = both   red = model where the photo is empty (extra)   blue = photo where the model is empty (missing)", fill="black")
    sheet.save(out); print(json.dumps(res, indent=1)); return res

if __name__ == "__main__":
    a = sys.argv[1:]; r = main(*a[:4], *(a[4:6] or ["A", "B"]))
    json.dump(r, open(os.path.splitext(a[3])[0] + ".json", "w"), indent=1)
