#!/usr/bin/env python3
"""v8 sheet parsing + validation on the EXISTING v7 sheets (no fal).
cells: v7 gutter split (whole cells) -> v8 clean: frame lines + caption text removed, cropped to the object with margin.
masks: rembg via lib.load_view. Per-panel shadow strip (smooth, neutral, bg-darkened region touching the outline).
validation (front = anchor):
  dup(a,b): image NCC >= 0.92 and silhouette IoU >= 0.90  -> panel is a copy
  back : dropped if copy of front, or not the mirror of front (mirrored IoU < 0.80 or aspect off > 12%: perspective/inconsistent)
  right: dropped if copy of front/back unless a kept top says the footprint is square (+-15%)
  left : dropped if copy of front, or matches front better than mirrored right, or aspect vs right off > 12%
  top  : dropped if copy of / IoU >= 0.85 with an elevation, or footprint aspect (W:D from front/side widths) off > 20%
         (after shadow strip; 90-degree rotation allowed)
  iso  : validation only."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json
import numpy as np
from PIL import Image
from scipy import ndimage
from skimage.transform import resize
E = f"{MFROOT}"; V7S = f"{E}/v7/sheet"; HERE = f"{E}/v8/sheet"
sys.path.insert(0, f"{E}/v2"); import lib
sys.path.insert(0, HERE); import lv8; lv8.install()

def _band(a, o, b):
    h, w = a.shape[:2]
    return np.concatenate([a[o:o + b, o:w - o].reshape(-1, 3), a[h - o - b:h - o, o:w - o].reshape(-1, 3), a[o:h - o, o:o + b].reshape(-1, 3), a[o:h - o, w - o - b:w - o].reshape(-1, 3)])
def border_bg(a):
    """background colour: median of the outer band, unless a thick frame occupies it -> the colour agreed by the inner bands"""
    b = max(3, int(0.02 * min(a.shape[:2]))); meds = [np.median(_band(a, int(f * min(a.shape[:2])), b), 0) for f in (0.0, 0.04, 0.08)]
    if np.abs(meds[0] - meds[1]).max() < 20 or np.abs(meds[0] - meds[2]).max() < 20: return meds[0]
    return meds[1] if np.abs(meds[1] - meds[2]).max() < 20 else meds[2]

def clean_cell(a):
    a = a.copy(); h, w, _ = a.shape; bg = border_bg(a); notes = []
    d = np.abs(a.astype(int) - bg).max(-1) > 20
    # frame components (v7 rule, applied first): span > 80% of the cell in either dim with a sparse bbox (< 25% filled)
    lab, k = ndimage.label(d)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        ring = hh > 0.8 * h and ww > 0.8 * w and (lab[sl] == i).mean() < 0.25
        line = (hh > 0.8 * h and ww < 0.03 * w) or (ww > 0.8 * w and hh < 0.03 * h)
        if ring or line:                                 # erase only the straight runs (the object may touch the frame)
            c = lab == i; er = np.zeros_like(c)
            rows = c.sum(1) > 0.6 * ww; cols = c.sum(0) > 0.6 * hh
            yy = np.arange(c.shape[0]); xx = np.arange(c.shape[1]); ey, ex = 0.06 * hh, 0.06 * ww   # only near the frame's own edges
            rows &= (np.abs(yy - sl[0].start) < ey) | (np.abs(yy - (sl[0].stop - 1)) < ey)
            cols &= (np.abs(xx - sl[1].start) < ex) | (np.abs(xx - (sl[1].stop - 1)) < ex)
            er[rows] = c[rows]; er[:, cols] |= c[:, cols]
            a[ndimage.binary_dilation(er, iterations=2)] = bg; notes.append("frame component")
    d = np.abs(a.astype(int) - bg).max(-1) > 20
    # frame lines: near-edge rows/cols that are mostly ink
    for ax, n in ((0, h), (1, w)):
        frac = d.mean(1 - ax); band = int(0.10 * n); hit = []
        for side in (range(band), range(n - 1, n - 1 - band, -1)):      # per side: contiguous ink runs (frame lines) <= 5% thick
            run = []
            for i in side:
                if frac[i] > 0.85: run.append(i)
                elif run: break
            if run and len(run) <= max(3, 0.05 * n): hit += run
        for i in hit:
            if ax == 0: a[max(0, i - 1):i + 2] = bg
            else: a[:, max(0, i - 1):i + 2] = bg
        if hit: notes.append(f"frame {'rows' if ax == 0 else 'cols'} {len(hit)}")
    # caption text: letter clusters (grouped horizontally) lying wholly in the top/bottom 15% band, small vs the object
    d = np.abs(a.astype(int) - bg).max(-1) > 28
    lab, k = ndimage.label(ndimage.binary_dilation(d, np.ones((5, 21))))
    if k > 1:
        sz = ndimage.sum(d, lab, range(1, k + 1)); big = sz.max(); objs = ndimage.find_objects(lab); ms = objs[int(np.argmax(sz))]
        for i, sl in enumerate(objs, 1):
            outside = sl[0].stop <= ms[0].start or sl[0].start >= ms[0].stop      # wholly above / below the object
            if sz[i - 1] < 0.06 * big and outside and (sl[0].stop <= 0.2 * h or sl[0].start >= 0.8 * h):
                a[lab == i] = bg; notes.append("caption")
    # (no crop / no repaint: white fur or cream roofs equal to the backdrop would be cut; lib.load_view segments the cell)
    # background normalisation: own bg-difference mask (closed, filled) minus cast shadow; everything else -> pure white,
    # so lib.load_view takes its white-page path (rembg UNION non-white) instead of rembg alone (which drops top views)
    om = np.abs(a.astype(int) - bg).max(-1) > 24
    for ax in (0, 1):                                    # faint frame lines left near the edges: rows/cols > 85% ink in the outer 10%
        n = om.shape[ax]; frac = om.mean(1 - ax); band = int(0.10 * n)
        for i in [i for i in list(range(band)) + list(range(n - band, n)) if frac[i] > 0.85]:
            if ax == 0: om[max(0, i - 1):i + 2] = False
            else: om[:, max(0, i - 1):i + 2] = False
    om = ndimage.binary_opening(ndimage.binary_closing(om, np.ones((5, 5)), iterations=2), np.ones((3, 3)))
    lab, k = ndimage.label(om)                          # residual frame loops would fill the whole cell: drop sparse spanning rings
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        hh, ww = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if hh > 0.8 * om.shape[0] and ww > 0.8 * om.shape[1] and (lab[sl] == i).mean() < 0.25: om[lab == i] = False
    om = ndimage.binary_fill_holes(om)
    lab, k = ndimage.label(om)
    if k: sz = np.bincount(lab.ravel()); sz[0] = 0; om = np.isin(lab, np.nonzero(sz >= 0.04 * sz.max())[0])
    _, sh = shadow_strip(a, om, bg); shf = float(sh.sum() / max(om.sum(), 1))
    if shf >= 0.02: om &= ~ndimage.binary_dilation(sh, iterations=2); notes.append(f"shadow {shf:.2f}")
    om = ndimage.binary_opening(om, np.ones((3, 3)))
    return a, bg, notes, om        # om = sidecar object mask (used only where rembg fails, i.e. top views)

def shadow_strip(a, m_full, bg):
    """cast shadow = smooth (local std < 5), neutral, bg-darkened (ratio 0.35-0.93, channel spread < 0.07) region inside the
    rembg mask, touching the mask outline, >= 2% of the mask. Returns (image with shadow painted bg, shadow mask)"""
    f = a.astype(float); g = f.mean(-1)
    std = np.sqrt(np.maximum(ndimage.uniform_filter(g ** 2, 5) - ndimage.uniform_filter(g, 5) ** 2, 0))
    r = f / np.maximum(bg, 1); rm = r.mean(-1); spread = r.max(-1) - r.min(-1)
    cand = m_full & (std < 4) & (rm > 0.35) & (rm < 0.92) & (spread < 0.05)
    cand = ndimage.binary_opening(cand, np.ones((3, 3)))
    edge = m_full & ~ndimage.binary_erosion(m_full, iterations=2)
    lab, k = ndimage.label(cand); sh = np.zeros_like(cand)
    for i in range(1, k + 1):
        c = lab == i
        if (c & edge).any() and c.sum() >= 0.02 * m_full.sum(): sh |= c
    out = a.copy(); out[ndimage.binary_dilation(sh, iterations=2)] = bg.astype(np.uint8)
    return out, sh

def full_mask(path):
    v = lib.load_view(path); m = np.zeros(v["full_size"][::-1] if "full_size" in v else Image.open(path).size[::-1], bool)
    y0, x0, y1, x1 = v["box"] if len(v["box"]) == 4 else (0, 0) + m.shape
    try: m[y0:y1, x0:x1] = v["mask"]
    except Exception: m = None
    return v, m

def gray_thumb(v):
    rgb = v["rgb"].astype(float).mean(-1); m = v["mask"]; t = resize(np.where(m, rgb, 255), (48, 48), anti_aliasing=True)
    t = t - t.mean(); return t / max(np.linalg.norm(t), 1e-6)
def ncc(a, b, flip=False): return float((a * (b[:, ::-1] if flip else b)).sum())
def _sq(m, n=128):
    h, w = m.shape; s_ = max(h, w); z = np.zeros((s_, s_), bool); z[(s_ - h) // 2:(s_ - h) // 2 + h, (s_ - w) // 2:(s_ - w) // 2 + w] = m
    return resize(z.astype(float), (n, n), order=1) > 0.5
def sil_iou(a, b, flip=False):
    """silhouette IoU at true aspect (each mask padded to a square, centred, scaled to the same size)"""
    b = b[:, ::-1] if flip else b; A, B = _sq(a), _sq(b)
    return float((A & B).sum() / max((A | B).sum(), 1))
def asp(m): return m.shape[1] / max(m.shape[0], 1)

def ink_map(im):
    """ink vs a row-adaptive background estimated from the sheet border columns (handles studio floor gradients)"""
    a = im.astype(int); b = max(4, int(0.01 * a.shape[1]))
    rowbg = np.median(np.concatenate([a[:, :b], a[:, -b:]], 1), 1)          # (H,3)
    return np.abs(a - rowbg[:, None, :]).max(-1) > 30
def gaps(prof, n_cut, n, min_frac=0.004):
    """positions of the n_cut widest runs where prof <= min_frac (excluding the outer margins); fall back to nominal lines"""
    empty = prof <= min_frac; runs = []; i = 0
    while i < n:
        if empty[i]:
            j = i
            while j < n and empty[j]: j += 1
            if i > 0 and j < n: runs.append((j - i, (i + j) // 2))
            i = j
        else: i += 1
    runs = sorted(runs, reverse=True)[:n_cut]
    if len(runs) < n_cut: return None
    return [0] + sorted(c for _, c in runs) + [n]
def bounds_quality(ink, B):
    """share of cells whose ink (row-adaptive global map) is ONE dominant piece not touching the cell edge"""
    ok = 0
    for (y0, y1, x0, x1) in B:
        m = ink[y0:y1, x0:x1]
        if min(m.shape) < 20: continue
        lab, k = ndimage.label(ndimage.binary_dilation(m, iterations=3))
        if not k: continue
        sz = np.bincount(lab.ravel()); sz[0] = 0; big = np.nonzero(sz >= 0.15 * sz.max())[0]
        mm = np.isin(lab, big); ys, xs = np.nonzero(mm); h, w = mm.shape; e = 2
        if len(big) == 1 and ys.min() > e and xs.min() > e and ys.max() < h - 1 - e and xs.max() < w - 1 - e: ok += 1
    return ok / max(len(B), 1)
def v7_bounds(im, r, c):
    """the v7 rule: emptiest row/col near each nominal grid line (+-15% of a cell)"""
    sys.path.insert(0, V7S); import split as v7split
    full, _ = v7split.objmask_raw(im); H, W = full.shape
    def cut(prof, n, k):
        pos = []
        for j in range(1, k):
            c0 = n * j // k; w_ = int(0.15 * n / k * 2); lo, hi = max(1, c0 - w_), min(n - 1, c0 + w_)
            seg = prof[lo:hi]; mn = seg.min(); cand = np.nonzero(seg <= mn + 0.002)[0] + lo
            pos.append(int(cand[np.abs(cand - c0).argmin()]))
        return [0] + pos + [n]
    ry = cut(full.mean(1), H, r); B = []
    for k in range(r):
        cx = cut(full[ry[k]:ry[k + 1]].mean(0), W, c); B += [(ry[k], ry[k + 1], cx[j], cx[j + 1]) for j in range(c)]
    return B
def gap_bounds(ink, r, c):
    H, W = ink.shape; ry = gaps(ink.mean(1), r - 1, H)
    if ry is None: return None
    B = []
    for k in range(r):
        cx = gaps(ink[ry[k]:ry[k + 1]].mean(0), c - 1, W)
        if cx is None: return None
        B += [(ry[k], ry[k + 1], cx[j], cx[j + 1]) for j in range(c)]
    return B
def detect_cells(tag, meta):
    im = np.asarray(Image.open(f"{V7S}/{tag}_sheet.png").convert("RGB")); ink = ndimage.binary_opening(ink_map(im), np.ones((3, 3)))
    r, c = meta["rows"], meta["cols"]; cand = [("v7 gutters", v7_bounds(im, r, c))]
    gb = gap_bounds(ink, r, c)
    if gb: cand.append(("widest empty runs", gb))
    sc = [(bounds_quality(ink, B), -i, n_, B) for i, (n_, B) in enumerate(cand)]; q, _, name, B = max(sc, key=lambda t: (t[0], t[1]))
    cells = []
    for (y0, y1, x0, x1) in B:
        iy, ix = int(0.01 * (y1 - y0)), int(0.01 * (x1 - x0)); cells.append(im[y0 + iy:y1 - iy, x0 + ix:x1 - ix])
    return cells, f"{name}; quality " + ", ".join(f"{t[2]} {t[0]:.2f}" for t in sc)

def process(tag):
    meta = json.load(open(f"{V7S}/{tag}_sheet.json")); od = f"{HERE}/views/{tag}"; os.makedirs(od, exist_ok=True)
    P = {}; rep = {"layout": f"{meta['rows']}x{meta['cols']}", "panels": {}}
    cells, how = detect_cells(tag, meta); rep["cells"] = how
    for v, cell in zip(meta["order"], cells):
        a, bg, notes, om = clean_cell(cell)
        p = f"{od}/{v}.png"; Image.fromarray(a).save(p); Image.fromarray((om * 255).astype(np.uint8)).save(f"{od}/{v}_mask.png")
        vv = lib.load_view(p); info = {"clean": notes}
        P[v] = {"path": p, "v": vv, "m": vv["mask"], "t": gray_thumb(vv)}; rep["panels"][v] = info
    def dup(a, b):
        if a not in P or b not in P: return False, None
        n = ncc(P[a]["t"], P[b]["t"]); j = sil_iou(P[a]["m"], P[b]["m"]); return (n >= 0.92 and j >= 0.90), {"ncc": round(n, 3), "iou": round(j, 3)}
    keep = {v: P[v]["path"] for v in P if v != "iso"}; why = {}
    def drop(v, w):
        if v in keep: keep.pop(v); why[v] = w
    # duplicates first (any pair, front anchors)
    D = {}
    for a in ("back", "right", "left", "top", "iso"):
        for b in ("front", "back", "right", "left"):
            if a != b and a in P and b in P:
                isd, s = dup(a, b); D[f"{a}~{b}"] = s
                if isd and a not in ("iso", "right", "top") and not (a == "left" and b == "right"):
                    if a == "back" and b != "front": continue
                    drop(a, f"copy of {b} (ncc {s['ncc']}, iou {s['iou']})")
    rep["dup_scores"] = D
    # back: mirror of front (perspective / inconsistency)
    if "back" in keep:
        jm = sil_iou(P["front"]["m"], P["back"]["m"], flip=True); da = abs(np.log(asp(P["back"]["m"]) / asp(P["front"]["m"])))
        rep["back"] = {"iou_vs_mirrored_front": round(jm, 3), "aspect_diff": round(float(np.exp(da)), 3)}
        js = max([sil_iou(P[q]["m"], P["back"]["m"], flip=True) for q in ("right", "left") if q in P] + [0])
        rep["back"]["iou_vs_side"] = round(js, 3)
        if (jm < 0.5 and js > jm) or js > jm + 0.15: drop("back", f"is a side view, not the back (IoU vs mirrored front {jm:.2f} < vs side {js:.2f})")
        elif jm < 0.80 or da > np.log(1.12): rep["back"]["flag"] = "front/back disagree (perspective or redraw) -> kept; pair check b decides"
    # top: elevation-like (copy-ish of an elevation) / footprint aspect, with the top as arbiter against a copied right panel
    right_copy = None
    for b in ("front", "back"):
        if b not in keep: continue
        isd, sc = dup("right", b)
        if isd: right_copy = (b, sc)
    if "top" in keep:
        js = {e: (ncc(P[e]["t"], P["top"]["t"]), sil_iou(P[e]["m"], P["top"]["m"])) for e in ("front", "back", "right", "left") if e in P}
        e_, (n_, j_) = max(js.items(), key=lambda kv: kv[1][1]); tinfo = {"iou_vs_elevation": round(j_, 3), "ncc_vs_elevation": round(max(v[0] for v in js.values()), 3)}
        if j_ >= 0.85 or any(n >= 0.6 and j >= 0.7 for n, j in js.values()): drop("top", f"looks like an elevation ({e_}: IoU {j_:.2f})")
        else:
            side = "right" if ("right" in keep and not right_copy) else ("left" if "left" in keep else None)
            if side:
                want = P["front"]["m"].shape[1] / max(P[side]["m"].shape[1], 1) * (P[side]["m"].shape[0] / max(P["front"]["m"].shape[0], 1))
                got = asp(P["top"]["m"]); r = got / max(want, 1e-6); r90 = (1 / max(got, 1e-6)) / max(want, 1e-6)
                best = r if abs(np.log(r)) <= abs(np.log(r90)) else r90; tinfo["footprint_aspect_vs_expected"] = round(float(best), 3)
                if abs(np.log(best)) > np.log(1.3):
                    jrf = max(sil_iou(P["front"]["m"], P[side]["m"]), sil_iou(P["front"]["m"], P[side]["m"], flip=True))
                    tinfo["side_vs_front_iou"] = round(jrf, 3)
                    if jrf >= 0.85 and j_ < 0.8:   # the side panel repeats the front outline -> the side is the suspect, not the top
                        drop(side, f"repeats the front outline (IoU {jrf:.2f}) while the top footprint disagrees ({best:.2f}x)")
                    else: drop("top", f"footprint aspect off ({best:.2f}x)")
        rep["top"] = tinfo
    top_square = None
    if "top" in keep: g = asp(P["top"]["m"]); top_square = bool(abs(np.log(g)) < np.log(1.25))
    if right_copy and "right" in keep:
        if top_square: why["right_note"] = f"similar to {right_copy[0]} but top footprint is square -> kept"
        else: drop("right", f"copy of {right_copy[0]} (ncc {right_copy[1]['ncc']}, iou {right_copy[1]['iou']})" + (" and top footprint is not square" if "top" in keep else ""))
    # sides vs a kept top: side depth/width ratio must agree with the top footprint (either orientation, +-25%)
    if "top" in keep:
        ga = asp(P["top"]["m"]); fa = asp(P["front"]["m"])
        for sd in ("right", "left"):
            if sd not in keep: continue
            q = asp(P[sd]["m"]) / max(fa, 1e-6); ok = min(abs(np.log(q * ga)), abs(np.log(q / ga))) <= np.log(1.3)
            rep.setdefault("side_vs_top", {})[sd] = {"depth_over_width_side": round(float(q), 3), "top_aspect": round(float(ga), 3), "ok": bool(ok)}
            rf = max(sil_iou(P[e]["m"], P[sd]["m"], flip=f) for e in ("front", "back") if e in P for f in (False, True))
            if not ok and rf >= 0.85: drop(sd, f"repeats the front/back outline (IoU {rf:.2f}) but the top footprint says depth/width {1/ga:.2f} or {ga:.2f}, side gives {q:.2f}")
    if "left" in keep:
        ref = "right" if "right" in keep else None
        jf = sil_iou(P["front"]["m"], P["left"]["m"]); info = {"iou_vs_front": round(jf, 3)}
        if ref:
            jm = sil_iou(P[ref]["m"], P["left"]["m"], flip=True); da = abs(np.log(asp(P["left"]["m"]) / asp(P[ref]["m"])))
            info.update(iou_vs_mirrored_right=round(jm, 3), aspect_diff=round(float(np.exp(da)), 3))
            if jf > jm or jm < 0.5: drop("left", f"not the mirror of right (IoU {jm:.2f} vs front {jf:.2f}, aspect x{np.exp(da):.2f})")
        rep["left"] = info
    if "right" not in keep and "left" in keep:          # a true left view mirrored IS the right view
        lp = keep.pop("left"); rp = lp.replace("/left.png", "/right_from_left.png")
        Image.open(lp).transpose(Image.FLIP_LEFT_RIGHT).save(rp)
        Image.open(lp[:-4] + "_mask.png").transpose(Image.FLIP_LEFT_RIGHT).save(rp[:-4] + "_mask.png")
        keep["right"] = rp; why["left_as_right"] = "right dropped -> mirrored left used as right"
    if "right" not in keep and "left" not in keep:      # never leave the build without a depth source
        for sd in ("right", "left"):
            if sd in P: keep[sd] = P[sd]["path"]; why[sd + "_restored"] = "no other side panel survived -> kept (flagged low trust)"; break
    # elevation heights in one sheet scale (report; nano-banana rescales panels so this is informative only)
    hs = {v: int(P[v]["m"].shape[0]) for v in ("front", "right", "back", "left") if v in P}
    rep["elevation_heights_px"] = hs
    # bottom flatness (perspective hint): share of columns whose lowest pixel is within 3% of the bottom
    def flat(m):
        cols = m.any(0); low = np.where(cols, m.shape[0] - 1 - np.argmax(m[::-1], 0), -1)[cols]
        return round(float((low >= m.shape[0] * 0.97 - 1).mean()), 3)
    rep["bottom_flatness"] = {v: flat(P[v]["m"]) for v in hs}
    rep["dropped"] = why; rep["kept"] = list(keep)
    usable = "front" in keep and (("right" in keep) or ("left" in keep) or ("top" in keep))
    rep["usable"] = bool(usable)
    return keep, rep, P.get("iso", {}).get("path")

if __name__ == "__main__":
    tags = sys.argv[1:] or sorted(os.listdir(f"{V7S}/views")); allrep = {}
    for t in tags:
        keep, rep, iso = process(t); allrep[t] = {"views": keep, "iso": iso, "checks": rep}
        print(t, "kept", rep["kept"], "dropped", rep["dropped"], "shadow", {k: v.get("shadow_frac") for k, v in rep["panels"].items()})
    json.dump(allrep, open(f"{HERE}/split8_report.json", "w"), indent=1)
