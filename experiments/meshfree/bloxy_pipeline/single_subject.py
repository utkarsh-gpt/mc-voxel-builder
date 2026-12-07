"""One subject per drawing: counting separate figures in a foreground mask (free, deterministic).

Why it exists. A job's photo showed two Sonics side by side (the classic and the modern design). The parts-list summary
repeated "two versions of Sonic ... side by side" and that summary is pasted into every drawing prompt, so the model drew
two of them in every view; where their quills touched, the old "several drawings" check (separate blobs) saw a single
object. Three places now guard against it:
  * prep:   a photo with several separate figures is cut down to ONE (the largest) before anything looks at it;
  * views:  every generated drawing is counted, with the reference's own count as the baseline; a failing drawing is
            redrawn (bounded) and, if it still shows several figures, only the largest is kept (or the job fails);
  * prompts: every view prompt says exactly one object, never a twin / second version / turnaround / reflection.

Counting. The mask is shrunk so its longest side is WORK_PX, then
  mode "joined": blobs with a gap of at least GAP_FRAC of the longest side between them are separate figures;
  mode "twins":  the mask is first opened (OPEN_FRAC of the longest side) so figures that only touch at thin tips (quills,
                 spires, fingers) fall apart; used only for near-equal twins (share >= TWIN_SHARE of the largest).
A blob is a further subject when its area is >= `sig` x the largest and its bounding box is less than MAX_COVER inside the
largest's box (a tower on the same base, sails, a bail handle and detached small parts are never counted: the first three
are joined to the body, the last are far below `sig`).  A multi-part subject whose parts are only joined by a thin bridge
(twin towers with a sky-bridge) is counted in "twins" mode, so the caller compares with the reference's own count.
"""
from __future__ import annotations

import os

import numpy as np
from scipy import ndimage

WORK_PX = 256            # longest side of the working mask
GAP_FRAC = 0.012         # joined: figures closer than this (of the longest side) are one blob
OPEN_FRAC = 0.03         # twins: opening radius (of the longest side)
SIG_INPUT = 0.35         # input photo: a further figure is >= 35% of the largest figure's area
SIG_VIEW = 0.20          # generated view, separate blobs: >= 20% (the long-standing copies rule)
TWIN_SHARE = 0.60        # generated view, touching blobs: near-equal twins only
TWIN_IOU = 0.45          # twins: the two silhouettes (box-normalised, mirrored or not) must overlap at least this much
SIDE_BY_SIDE = 0.50      # twins: their x-ranges overlap less than this share of the narrower one (a roof turret on a house is above it)
MAX_COVER = 0.50         # a blob whose box lies >= 50% inside the largest's box is a part of it, not another figure

THRESHOLDS = {"work_px": WORK_PX, "gap_frac": GAP_FRAC, "open_frac": OPEN_FRAC, "sig_input": SIG_INPUT, "sig_view": SIG_VIEW,
              "twin_share": TWIN_SHARE, "twin_iou": TWIN_IOU, "side_by_side": SIDE_BY_SIDE, "mode_defaults": "joined|twins", "max_cover": MAX_COVER}


def _disk(r):
    r = max(1, int(r)); y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return (x * x + y * y) <= r * r


def _small(mask):
    """mask shrunk so the longest side is WORK_PX (never enlarged) -> (small bool mask, scale = small px per original px)"""
    H, W = mask.shape; s = min(1.0, WORK_PX / max(H, W, 1))
    if s >= 1.0: return mask.astype(bool), 1.0
    h, w = max(1, round(H * s)), max(1, round(W * s))
    from PIL import Image                                          # box-average (not point sampling) so thin strokes survive the shrink
    im = Image.fromarray((mask.astype(np.uint8) * 255)).resize((w, h), Image.BOX)
    return np.asarray(im) >= 64, s


def analyse(mask, mode="joined", sig=None):
    """count the figures in a bool mask -> dict(n, areas, shares, boxes, main, labels (full-size int map: each foreground
    pixel -> the figure it belongs to, 0 outside), mode, thresholds). `labels` assigns every foreground pixel (thin parts and
    scraps included) to its nearest counted figure, so `largest_only` keeps a figure with its own thin parts."""
    mask = np.asarray(mask, bool); out = {"mode": mode, "n": 0, "areas": [], "shares": [], "boxes": [], "main": None, "labels": np.zeros(mask.shape, np.int32)}
    if not mask.any(): return out
    ys, xs = np.nonzero(mask); D = max(ys.max() - ys.min() + 1, xs.max() - xs.min() + 1)
    small, s = _small(mask); Ds = max(2, int(round(D * s)))
    if mode == "twins":
        w = ndimage.binary_opening(small, _disk(OPEN_FRAC * Ds))
        if not w.any(): w = small                                  # nothing survives the opening (a line drawing): count as drawn
        lab, k = ndimage.label(w); sig = TWIN_SHARE if sig is None else sig
    else:
        g = max(1, int(round(GAP_FRAC * Ds)))
        d = ndimage.binary_dilation(small, _disk(g)); lab, k = ndimage.label(d); lab = np.where(small, lab, 0)
        sig = SIG_VIEW if sig is None else sig
    if k == 0: return out
    ar = np.bincount(lab.ravel(), minlength=k + 1)[1:].astype(float); sl = ndimage.find_objects(lab)
    boxes = [(s_[0].start, s_[0].stop, s_[1].start, s_[1].stop) for s_ in sl]
    order = sorted(range(k), key=lambda i: (-ar[i], boxes[i][2], boxes[i][0]))      # largest first, ties: leftmost, then topmost
    m = order[0]; keep = [m]
    def cover(i):
        y0, y1, x0, x1 = boxes[m]; a0, a1, b0, b1 = boxes[i]
        oy = max(0, min(y1, a1) - max(y0, a0)); ox = max(0, min(x1, b1) - max(x0, b0))
        return oy * ox / max(1, (a1 - a0) * (b1 - b0))
    def like_main(i):
        """twins only: beside the main figure and the same shape (mirrored or not), not a turret / wing / dome on it"""
        (a0, a1, b0, b1), (y0, y1, x0, x1) = boxes[i], boxes[m]
        if min(b1 - b0, x1 - x0) <= 0 or max(0, min(b1, x1) - max(b0, x0)) / min(b1 - b0, x1 - x0) >= SIDE_BY_SIDE: return False
        def norm(j):
            c0, c1, d0, d1 = boxes[j]; from PIL import Image
            return np.asarray(Image.fromarray(((lab[c0:c1, d0:d1] == j + 1) * 255).astype(np.uint8)).resize((48, 48))) > 127
        A, B = norm(m), norm(i)
        iou = lambda P, Q: (P & Q).sum() / max(1, (P | Q).sum())
        return max(iou(A, B), iou(A, B[:, ::-1])) >= TWIN_IOU
    for i in order[1:]:
        if ar[i] >= sig * ar[m] and cover(i) < MAX_COVER and (mode != "twins" or like_main(i)): keep.append(i)
    seeds = np.zeros_like(lab)
    for new, i in enumerate(keep, 1): seeds[lab == i + 1] = new
    _, (iy, ix) = ndimage.distance_transform_edt(seeds == 0, return_indices=True)
    near = seeds[iy, ix]                                                # nearest counted figure for every small-grid pixel
    if s < 1.0:
        H, W = mask.shape
        yy = np.minimum((np.arange(H) * s).astype(int), near.shape[0] - 1); xx = np.minimum((np.arange(W) * s).astype(int), near.shape[1] - 1)
        full = near[np.ix_(yy, xx)]
    else: full = near
    out.update(n=len(keep), areas=[int(ar[i]) for i in keep], shares=[round(float(ar[i] / ar[m]), 3) for i in keep],
               boxes=[tuple(int(round(v / s)) for v in boxes[i]) for i in keep], main=1, labels=np.where(mask, full, 0).astype(np.int32))
    return out


def largest_only(mask, info):
    """the foreground of the largest figure only (its own thin parts included); `info` from analyse(mask, ...)"""
    if info["n"] <= 1: return np.asarray(mask, bool)
    return info["labels"] == info["main"]


def describe(info):
    """small json-able record for the job report"""
    return {"mode": info["mode"], "n": info["n"], "shares": info["shares"], "boxes_yxyx": info["boxes"]}


def background_mask(rgb, dev=40, uniform=12):
    """foreground of a photo on a plain background (a flat illustration, a cut-out on white / sky-blue): pixels more than `dev` away
    from the border's median colour, holes filled. None when the border is not uniform (a real photo: rembg's mask is used alone)."""
    a = np.asarray(rgb).astype(int)
    if a.ndim != 3 or min(a.shape[:2]) < 8: return None
    border = np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3), a[:, :3].reshape(-1, 3), a[:, -3:].reshape(-1, 3)])
    bg = np.median(border, 0)
    if np.abs(border - bg).max(1).mean() > uniform: return None
    fg = np.abs(a - bg).max(-1) > dev
    return ndimage.binary_fill_holes(ndimage.binary_closing(fg, np.ones((3, 3))))


VISION_PROMPT = ("Look at the attached image. How many DISTINCT subjects does it show: separate objects, characters or buildings (several copies, "
                 "versions or designs of the same thing count separately)? ONE building with several towers, wings, domes or a detached tower on "
                 "the same base is ONE subject; one character with its prop is ONE. Reply with ONLY a JSON object: {\"subjects\": <integer>}.")


def vision_count(path):
    """optional Haiku yes/no for the one ambiguous case (figures that only touch): the number of distinct subjects, or None when
    the LLM is unavailable (no key / no_llm / error). Costs one tiny call and only runs when the free geometry cannot tell."""
    from .context import current
    try:
        if current().settings.no_llm: return None
        from . import llm
        d, _, _ = llm.ask_json(VISION_PROMPT, [path], item="subject-count", max_tokens=60)
        n = int((d or {}).get("subjects"))
        return n if n >= 1 else None
    except Exception:
        return None


def reference_counts(n):
    """the reference's own figure count, the baseline for its drawings: (joined, twins), each >= 1. prep records it on the kept figure
    (art/final/meta/<n>_prep.json -> subjects.ref_counts); else from refs/<n>_mask.png; (1, 1) when neither exists."""
    import json
    from PIL import Image
    from .context import p as _p
    try:
        rc = json.load(open(_p(f"art/final/meta/{n}_prep.json")))["subjects"]["ref_counts"]
        return max(1, int(rc["joined"])), max(1, int(rc["twins"]))
    except Exception:
        pass
    path = _p(f"refs/{n}_mask.png")
    if not os.path.exists(path): return 1, 1
    m = np.asarray(Image.open(path).convert("L")) > 127
    return max(1, analyse(m, "joined", SIG_INPUT)["n"]), max(1, analyse(m, "twins")["n"])
