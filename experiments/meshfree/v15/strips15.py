import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v15")
import h15, hybrid14 as H14
from h15 import *
from PIL import Image, ImageDraw, ImageFont
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 14); FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 12)
def panel(V, v, occ, dims, K=3):
    W, H, D = dims; shape = (H, W if v in ("front", "back") else D)
    m6, thin = thin_set(V[v]["mask"], shape)
    p = projections(occ)[v]
    if p.shape != shape:  # subvoxel stage: resize to frame
        P = resize(p.astype(float), m6.shape, order=0) > 0.5
    else: P = resize(p.astype(float), m6.shape, order=0) > 0.5
    img = np.full(m6.shape + (3,), 245, np.uint8)
    img[m6 & ~thin] = (200, 200, 200)                    # silhouette (thick)
    img[m6 & P & ~thin] = (150, 190, 150)                # silhouette covered
    img[thin & P] = (30, 150, 60)                        # thin covered (green)
    img[thin & ~P] = (220, 30, 30)                       # thin MISSED (red)
    img[P & ~m6] = (70, 110, 220)                        # projection beyond the drawn mask (blue)
    rec = (thin & P).sum() / max(thin.sum(), 1)
    return Image.fromarray(img).resize((m6.shape[1], m6.shape[0]), Image.NEAREST), rec
def strip(s, var, outp):
    views, a0, rho, _ = H14.select(s) if var == "P14" else (dict(lib.SUBJECTS[s]["views"]), None, None, None)
    rep, stages, final, V, tr, st = h15.run(f"s{var.lower()}_{s}", s, views, a0, rho); dims = rep["dims"]
    cols = [("1 hull", tr["hull"]), ("2 +depth", tr["depth"]), ("3 blocks .5", tr["tb_pre"]), ("4 +compl.", tr["tb_out"]), ("5 +thin fill", st["thin"]), ("6 final", st["clean"])]
    vs = [v for v in ("front", "right") if v in V]
    ims = [[panel(V, v, occ, dims) for _, occ in cols] for v in vs]
    cw = max(i.width for r in ims for i, _ in r) + 8; ch = max(i.height for r in ims for i, _ in r) + 24
    img = Image.new("RGB", (len(cols) * cw + 10, len(vs) * ch + 60), "white"); d = ImageDraw.Draw(img)
    d.text((8, 4), f"{s} / {var}  - thin features of the input mask: GREEN kept, RED missing; blue = model beyond drawn mask; grey = thick silhouette", fill=(20, 20, 90), font=F)
    for r, v in enumerate(vs):
        for c, (lab, _) in enumerate(cols):
            im, rec = ims[r][c]; x = 8 + c * cw; y = 30 + r * ch
            d.text((x, y), f"{v}: {lab}", fill=(0, 0, 0), font=FS); d.text((x, y + 13), f"thin recall {rec:.2f}", fill=(150, 0, 0), font=FS); img.paste(im, (x, y + 28))
    img.save(outp); print(outp, [(v, [round(r, 2) for _, r in ims[i]]) for i, v in enumerate(vs)])
for s in sys.argv[1:] or ("tavern", "fox", "santorini_chapel", "castle"):
    for var in (("P14", "v8") if s == "tavern" else ("P14",)): strip(s, var, f"{MFROOT}/v15/strips/{s}_{var}_strip.png")
