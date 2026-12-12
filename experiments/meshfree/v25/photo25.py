"""round 25, 2a: the photo cutout with a fallback chain, and the photo registry for the photo checks.
Rules fixed 2026-12-09 ~20:55 BEFORE any mask of this file was looked at or scored (PLAN.md 2a; thresholds from the plan).

Photos (checks only; the build input never changes): robarts, university_college, mississauga_ss, cathedral = v19/inputs/<new19.SUBJ file>;
st_james = the daylight photo outside git (env N25_STJ_PHOTO, default /workspace/meshfree-r22-data/photos_r25/st_james/
st_james_daylight_A_upright.jpg; credit kept outside git) chosen by Utkarsh for St James' checks.
NEAR_FRONTAL (may change a build, PLAN 2b + Utkarsh 2026-12-09): university_college, robarts, st_james. 3/4 (scored only):
mississauga_ss, cathedral.

Working size: the photo's longest side 800 px (as r24 sheet24). Chain, first ACCEPTED mask wins, else n/a:
  1. isnet   rembg isnet-general-use, mask = alpha > 128.
  2. grabcut OpenCV GrabCut (5 iterations, mask init) with
             - sure background: the SKY = pixels within dE76 12 of one of 3 k-means centres of the photo's top 2% rows
               (Lab) that are connected to the top edge;
             - prior rectangle (probable foreground): if isnet covered >= 2%: isnet's bounding box rows, and its width
               widened (centred on the isnet box) to at least box height / the sheet front's aspect (h/w), clipped to the
               image; if isnet < 2%: x 10-90%, y 5-95% of the image. Everything else: probable background;
             - sure foreground: the isnet mask eroded by 3 px (when isnet >= 2%).
             Result: (probable) foreground, the connected part holding most isnet pixels (largest part if no isnet),
             holes filled.
Acceptance (each stage): area 5-85% of the image; the largest connected part >= 85% of the mask; near-frontal photos also
IoU >= 0.50 with the sheet's front silhouette (v19/views/o5_<s>/front.png, lib.load_view mask) after the best scale and
shift (align_iou: both cropped to their boxes, the sheet scaled to the photo box height x {0.9, 0.95, 1, 1.05, 1.1},
bottoms aligned, x shift over +-15% of the photo box width in 1% steps). A rejected mask is reported, never used.
partial (report flag): the accepted mask came from isnet and isnet's box covers < 80% of the grabcut box width -> the
photo outline is scored as recall (model silhouette must cover the mask), not IoU. (Fixed with the rest; no other use.)
RULE v2 (2026-12-09 21:12, before any shape scoring; applied to the GrabCut stage only, then that stage is re-accepted):
  vegetation pixel = HSV hue in [45, 150] deg AND saturation >= 0.18 AND excess green (2g - r - b on r,g,b = R,G,B / sum) >= 0.03
  (oxidised copper is cyan-green, hue > 150, so a copper spire is kept), opened by 3x3; removed from the mask.
  ground: in the bottom 12% of the mask's box, (i) pixels outside the building's width measured at the band's top row
  (+2% of the box width each side) and (ii) green-ish pixels (hue [45, 150], saturation >= 0.10) are removed.
  Then: the connected part holding most isnet pixels (else the largest), holes filled, vegetation removed again (a tree in
  front of a wall stays a hole: occluded, not building).
  veg_cols (report, used by 2b): columns of the 800-px frame whose v1 GrabCut skyline (topmost mask pixel) was vegetation;
  the skyline check ignores them.
Outputs: v25/cache/mask_<s>.png (accepted mask, 800 px frame), v25/photo25_masks.json. Both outside git (cache/)."""
import os, sys, json
import numpy as np
from PIL import Image, ImageOps
from scipy import ndimage as ndi
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); V19 = f"{E}/v19"
STJ = os.environ.get("N25_STJ_PHOTO", os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")), "external", "photos_r25", "st_james", "st_james_daylight_A_upright.jpg"))
SUBJECTS = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
NEAR_FRONTAL = ("university_college", "robarts", "st_james")
RULE = int(os.environ.get("N25_MASK_RULE", "2"))
AREA = (0.05, 0.85); MAIN = 0.85; IOU_MIN = 0.50; SKY_DE = 12.0; SIDE = 800
def photo_path(s):
    if s == "st_james": return STJ
    sys.path.insert(0, V19); import new19; return f"{V19}/inputs/{new19.SUBJ[s][0]}"
def photo(s):
    im = ImageOps.exif_transpose(Image.open(photo_path(s))).convert("RGB"); im.thumbnail((SIDE, SIDE)); return im
def sheet_front(s, panel="front"):
    for p in (f"{E}/v2", f"{E}/scripts"):
        if p not in sys.path: sys.path.insert(0, p)
    import lib; return lib.load_view(f"{V19}/views/o5_{s}/{panel}.png")["mask"]
def crop(m):
    ys, xs = np.nonzero(m); return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
def _resize(m, h, w): return np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((max(1, w), max(1, h)), Image.BILINEAR)) > 127
def align_iou(photo_m, sheet_m):
    """best IoU of the sheet silhouette placed on the photo silhouette (uniform scale, bottoms aligned, x shift); -> iou, (scale, shift)"""
    a = crop(photo_m); b0 = crop(sheet_m); ha, wa = a.shape; best = (0.0, None)
    for k in (0.9, 0.95, 1.0, 1.05, 1.1):
        hb = max(2, round(ha * k)); wb = max(2, round(b0.shape[1] * hb / b0.shape[0])); b = _resize(b0, hb, wb)
        Hc = max(ha, hb) + 2; pad = round(0.15 * wa) + wb + wa
        for sh in range(-15, 16):
            ca = np.zeros((Hc, pad * 2 + wa), bool); cb = np.zeros_like(ca)
            ca[Hc - ha:, pad:pad + wa] = a; x0 = pad + (wa - wb) // 2 + round(sh / 100 * wa); cb[Hc - hb:, x0:x0 + wb] = b
            j = (ca & cb).sum() / max((ca | cb).sum(), 1)
            if j > best[0]: best = (float(j), (k, sh / 100))
    return best
def stats(m):
    a = float(m.mean()); lab, n = ndi.label(m); main = float(ndi.sum(m, lab, range(1, n + 1)).max() / m.sum()) if n else 0.0
    return dict(area=round(a, 4), main=round(main, 3))
def isnet(im):
    from rembg import remove, new_session
    global _S
    try: _S
    except NameError: _S = new_session("isnet-general-use")
    return np.asarray(remove(im, session=_S, only_mask=True)) > 128
def sky(im):
    from skimage import color as skc
    from scipy.cluster.vq import kmeans2
    L = skc.rgb2lab(np.asarray(im) / 255.0); h = L.shape[0]; top = L[:max(2, int(0.02 * h))].reshape(-1, 3)
    np.random.seed(0); C, _ = kmeans2(top, 3, minit="++", seed=0)
    d = np.min(np.linalg.norm(L[:, :, None, :] - C[None, None], axis=3), axis=2); s = d < SKY_DE
    lab, n = ndi.label(s); keep = set(np.unique(lab[0])) - {0}; return np.isin(lab, list(keep))
def grabcut(im, isn, aspect):
    import cv2
    a = np.asarray(im); H, W = isn.shape; g = np.full((H, W), cv2.GC_PR_BGD, np.uint8); sk = sky(im)
    if isn.mean() >= 0.02:
        ys, xs = np.nonzero(isn); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        w = max(x1 - x0, int(round((y1 - y0) / aspect))); cx = (x0 + x1) // 2; x0, x1 = max(0, cx - w // 2), min(W, cx + w // 2 + 1)
    else: y0, y1, x0, x1 = int(0.05 * H), int(0.95 * H), int(0.10 * W), int(0.90 * W)
    g[y0:y1, x0:x1] = cv2.GC_PR_FGD; g[sk] = cv2.GC_BGD
    if isn.mean() >= 0.02: g[ndi.binary_erosion(isn, iterations=3)] = cv2.GC_FGD
    bg, fg = np.zeros((1, 65)), np.zeros((1, 65)); cv2.grabCut(np.ascontiguousarray(a[:, :, ::-1]), g, None, bg, fg, 5, cv2.GC_INIT_WITH_MASK)
    m = np.isin(g, (cv2.GC_FGD, cv2.GC_PR_FGD)); lab, n = ndi.label(m)
    if n:
        if isn.any() and (lab[isn] > 0).any(): k = np.bincount(lab[isn][lab[isn] > 0]).argmax()
        else: k = np.bincount(lab[lab > 0]).argmax()
        m = ndi.binary_fill_holes(lab == k)
    return m, sk, (x0, y0, x1, y1)
def veg(im, sat_min=0.18):
    import cv2
    a = np.asarray(im).astype(float); hsv = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2HSV).astype(float); h = hsv[..., 0] * 2; sat = hsv[..., 1] / 255
    ch = a / np.maximum(a.sum(-1, keepdims=True), 1); exg = 2 * ch[..., 1] - ch[..., 0] - ch[..., 2]
    v = (h >= 45) & (h <= 150) & (sat >= sat_min) & (exg >= 0.03)
    return ndi.binary_opening(v, np.ones((3, 3))) if sat_min >= 0.18 else v
def rule_v2(im, m, isn):
    """-> (cleaned mask, veg_cols)"""
    V = veg(im); out = m & ~V; H, W = m.shape; vc = []
    for x in range(W):
        ys = np.nonzero(m[:, x])[0]
        if len(ys) and V[ys[0], x]: vc.append(x)
    if out.any():
        ys, xs = np.nonzero(out); y0, y1 = ys.min(), ys.max() + 1; b0 = int(y1 - round(0.12 * (y1 - y0))); row = np.nonzero(out[max(b0 - 1, 0)])[0]
        if len(row):
            mg = round(0.02 * (xs.max() - xs.min() + 1)); lo, hi = row.min() - mg, row.max() + mg; band = np.zeros_like(out); band[b0:y1] = True
            cols = np.zeros_like(out); cols[:, :max(lo, 0)] = True; cols[:, hi + 1:] = True
            out &= ~(band & (cols | veg(im, 0.10)))
    lab, n = ndi.label(out)
    if n:
        k = np.bincount(lab[isn][lab[isn] > 0]).argmax() if (isn.any() and (lab[isn] > 0).any()) else np.bincount(lab[lab > 0]).argmax()
        out = ndi.binary_fill_holes(lab == k) & ~V
    return out, vc
def accept(s, m, front):
    st = stats(m); why = []
    if not (AREA[0] <= st["area"] <= AREA[1]): why.append(f"area {st['area']:.3f}")
    if st["main"] < MAIN: why.append(f"main part {st['main']:.2f}")
    if s in NEAR_FRONTAL and m.any():
        j, fit = align_iou(m, front); st["sheet_iou"] = round(j, 3); st["fit"] = fit
        if j < IOU_MIN: why.append(f"sheet IoU {j:.2f}")
    return (not why), st, why
def mask(s, save=True):
    im = photo(s); front = sheet_front(s); asp = front.shape[0] / front.shape[1]; rep = {"photo": os.path.basename(photo_path(s)), "size": im.size}
    isn = isnet(im); ok, st, why = accept(s, isn, front); rep["isnet"] = dict(st, ok=ok, why=why); out = isn if ok else None; stage = "isnet" if ok else None
    gc, sk, box = grabcut(im, isn, asp); gc1 = gc
    if RULE >= 2: gc, vc = rule_v2(im, gc, isn); rep["veg_cols"] = vc; rep["rule"] = RULE
    ok2, st2, why2 = accept(s, gc, front); rep["grabcut"] = dict(st2, ok=ok2, why=why2, box=[int(q) for q in box], sky=round(float(sk.mean()), 3), v1_area=round(float(gc1.mean()), 4))
    if out is None and ok2: out, stage = gc, "grabcut"
    rep["stage"] = stage or "n/a"
    if stage == "isnet" and gc.any():
        wi = np.ptp(np.nonzero(isn)[1]); wg = np.ptp(np.nonzero(gc)[1]); rep["partial"] = bool(wi < 0.8 * wg)
    else: rep["partial"] = False
    if save and out is not None: Image.fromarray(out.astype(np.uint8) * 255).save(f"{HERE}/cache/mask_{s}.png")
    if save: Image.fromarray(isn.astype(np.uint8) * 255).save(f"{HERE}/cache/isnet_{s}.png"); Image.fromarray(gc.astype(np.uint8) * 255).save(f"{HERE}/cache/grabcut_{s}.png"); Image.fromarray(gc1.astype(np.uint8) * 255).save(f"{HERE}/cache/grabcut_v1_{s}.png")
    return out, rep
def load_mask(s):
    p = f"{HERE}/cache/mask_{s}.png"; return (np.asarray(Image.open(p)) > 127) if os.path.exists(p) else None
def report():
    p = f"{HERE}/photo25_masks.json"; return json.load(open(p)) if os.path.exists(p) else {}
if __name__ == "__main__":
    subs = sys.argv[1:] or list(SUBJECTS); allr = report()
    for s in subs:
        m, r = mask(s); allr[s] = r; print(s, json.dumps(r), flush=True)
    json.dump(allr, open(f"{HERE}/photo25_masks.json", "w"), indent=1)
    acc = [s for s in SUBJECTS if allr.get(s, {}).get("stage", "n/a") != "n/a"]
    print("accepted", len(acc), "of", len(SUBJECTS), acc, "| criterion: >= 4 of 5")
