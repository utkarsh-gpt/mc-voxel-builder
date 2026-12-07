"""Round 16 item 3: shape vs colour for fox and tavern. Every shape {v8, P14, N16, Tripo} is recoloured with every colour source
{v8, P14, Tripo} by nearest-surface-voxel transfer in normalised-bbox coordinates. Scores against the ORIGINAL drawings:
  shape  = block-level silhouette IoU (drawing stretched onto the model's own grid, the way the pipeline does it)
  colour = mean dE76 (Lab) of the first visible block's colour vs the median drawing colour behind it, on cells where BOTH
           model and drawing are present (so a missing/extra piece does not count as a colour error).
Free: no fal, no LLM."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, os, copy
import numpy as np
from scipy.spatial import cKDTree
from scipy import ndimage
from skimage.transform import resize
from skimage import color as skc
E = f"{MFROOT}"; sys.path.insert(0, f"{E}/scripts"); sys.path.insert(0, f"{E}/v2")
from compare import load, render
import lib
from PIL import Image, ImageDraw, ImageFont
HERE = f"{E}/v16"; OUT = f"{HERE}/shapecol"; os.makedirs(OUT, exist_ok=True)
R16 = json.load(open(f"{HERE}/run16.json"))
def models(s): return {"v8": f"{E}/v8/results/{s}__V8/model.json", "P14": R16[f"P14_{s}"]["model"], "N16": R16[f"N16_{s}"]["model"], "Tripo": lib.SUBJECTS[s]["base"]}
def surface(o): return o & ~ndimage.binary_erosion(o)
def transfer(o_t, src_o, src_c):
    S = surface(src_o); P = np.argwhere(S); n_s = np.array(src_o.shape, float); n_t = np.array(o_t.shape, float)
    lo_s = P.min(0); hi_s = P.max(0) + 1; Pt = np.argwhere(o_t); lo_t = Pt.min(0); hi_t = Pt.max(0) + 1
    tree = cKDTree((P - lo_s + .5) / (hi_s - lo_s)); _, i = tree.query((Pt - lo_t + .5) / (hi_t - lo_t))
    c = np.zeros(o_t.shape + (3,), np.uint8); c[tuple(Pt.T)] = src_c[tuple(P[i].T)]; return c
def first_hit(o, c, v):
    """(H, cols) colour + mask in image orientation (row 0 = top, col = image column), same camera as face_samples"""
    W, H, D = o.shape
    if v == "front": oo, cc, ax = o[:, :, ::-1], c[:, :, ::-1], 2
    elif v == "back": oo, cc, ax = o, c, 2
    elif v == "right": oo, cc, ax = o[::-1], c[::-1], 0
    else: oo, cc, ax = o, c, 0
    hit = oo.any(ax); idx = oo.argmax(ax)
    if ax == 2: X, Y = np.indices((W, H)); col = cc[X, Y, idx]; hit, col = hit.T, col.transpose(1, 0, 2)          # (H, W)
    else: Y, Z = np.indices((H, D)); col = cc[idx, Y, Z]                                                            # (H, D)
    hit, col = hit[::-1], col[::-1]
    if v in ("back", "right"): hit, col = hit[:, ::-1], col[:, ::-1]
    return hit, col
def score(o, c, s):
    out = {}
    for v, p in lib.SUBJECTS[s]["views"].items():
        V = lib.load_view(p); hit, col = first_hit(o, c, v); H, cols = hit.shape; k = 6
        lab = skc.rgb2lab(V["rgb"][..., :3].astype(float) / 255); m = V["mask"]
        g = resize(lab, (H * k, cols * k, 3), order=1); mm = resize(m.astype(float), (H * k, cols * k), order=0) > .5
        g = g.reshape(H, k, cols, k, 3).transpose(0, 2, 1, 3, 4).reshape(H, cols, k * k, 3); mm = mm.reshape(H, k, cols, k).transpose(0, 2, 1, 3).reshape(H, cols, k * k)
        dm = mm.mean(2) >= .5
        med = np.zeros((H, cols, 3))
        for y, x in zip(*np.nonzero(dm)): med[y, x] = np.median(g[y, x][mm[y, x]], 0)
        both = dm & hit; ml = skc.rgb2lab(col.astype(float) / 255)
        de = np.linalg.norm(ml - med, axis=2)[both]
        out[v] = dict(iou=round(float((dm & hit).sum() / max((dm | hit).sum(), 1)), 3), dE=round(float(de.mean()), 1), dE_med=round(float(np.median(de)), 1))
    out["all"] = dict(iou=round(np.mean([out[v]["iou"] for v in out]), 3), dE=round(np.mean([out[v]["dE"] for v in out]), 1))
    return out
F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15); FS = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 13)
def fitb(im, w, h): k = min(w / im.width, h / im.height); return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
res = {}
SH = ["v8", "P14", "N16", "Tripo"]; CO = ["v8", "P14", "Tripo"]
for s in ("fox", "tavern"):
    M = {k: load(p) for k, p in models(s).items()}; res[s] = {}
    o, c = M["Tripo"][0], M["Tripo"][1]; best = max(range(4), key=lambda k: score(np.rot90(o, k, (0, 2)), np.rot90(c, k, (0, 2)), s)["all"]["iou"])
    M["Tripo"] = (np.ascontiguousarray(np.rot90(o, best, (0, 2))), np.ascontiguousarray(np.rot90(c, best, (0, 2)))); res[s]["tripo_yaw_k"] = best
    Wc, Hc = 300, 250
    img = Image.new("RGB", (len(CO) * (Wc + 8) + 130, len(SH) * (Hc + 30) + 40), "white"); d = ImageDraw.Draw(img)
    d.text((10, 8), f"{s.upper()}: rows = SHAPE, columns = COLOUR source (front-right view). numbers vs original drawings: silhouette IoU / colour dE (lower = better)", fill=(20, 20, 90), font=FS)
    for j, cs in enumerate(CO): d.text((130 + j * (Wc + 8), 24), f"colour from {cs}", fill=(20, 20, 90), font=F)
    for i, sh in enumerate(SH):
        o = M[sh][0]; d.text((8, 40 + i * (Hc + 30) + Hc // 2), f"shape {sh}", fill=(20, 20, 90), font=F)
        for j, cs in enumerate(CO):
            c = M[sh][1] if cs == sh else transfer(o, M[cs][0], M[cs][1]); r = score(o, c, s); res[s][f"{sh}|{cs}"] = r
            x, y = 130 + j * (Wc + 8), 40 + i * (Hc + 30)
            img.paste(fitb(render(o, c, s=7), Wc, Hc - 22), (x, y)); a = r["all"]; fr = r["front"]
            d.text((x, y + Hc - 20), f"all: IoU {a['iou']} dE {a['dE']} | front: {fr['iou']} / {fr['dE']}" + ("  [own]" if cs == sh else ""), fill=(60, 60, 60), font=FS)
    img.save(f"{OUT}/{s}_shape_x_colour.png")
json.dump(res, open(f"{OUT}/shapecol16.json", "w"), indent=1)
for s in res:
    print(s)
    for k, r in res[s].items():
        if k == 'tripo_yaw_k': print('  tripo yaw k', r); continue
        print(f"  shape {k.split('|')[0]:5s} colour {k.split('|')[1]:5s}  all IoU {r['all']['iou']} dE {r['all']['dE']} | front IoU {r['front']['iou']} dE {r['front']['dE']} | " + " ".join(f"{v}:{r[v]['dE']}" for v in ('right','back','left')))
