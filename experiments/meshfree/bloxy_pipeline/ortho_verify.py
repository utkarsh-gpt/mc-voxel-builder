#!/usr/bin/env python3
"""Cheap ($0) verification layer for ortho sheets: geometric cross-view checks and the framing check used by
stages.stage_sheets to pick a sheet and drop bad views; plus the shared sheet-prompt wording (COM, auto_spec)."""
from .context import p as _p, subject_label
import os
import numpy as np
from PIL import Image
from skimage.transform import resize
from . import ortho_carve, shading_check
from scipy import ndimage
COM = ("Match the photo EXACTLY in shape, proportions, number of parts and colours; do not stylise, simplify, beautify or add anything. "
       "Draw ONLY the main object: no props, ground lines, walls or base plates. Colours must be sampled from the photo. No labels, text or panel frames. "
       "Flat albedo colours with NO shadows, shading, ambient occlusion or directional light: the same material has the same colour in every panel.")
VIEWS = ("front", "right", "back", "top")

def auto_spec(n, parts=None):
    """(hint, specifics) for the sheet prompt from the job's subject hint and the parts-list summary (no per-subject table)."""
    hint = subject_label(n)
    summary = ""
    try:
        from . import parts_list
        P = parts if parts is not None else parts_list.load(n)
        if P: summary = (P.get("summary") or "").strip()
    except Exception:
        P = parts; summary = ((P or {}).get("summary") or "").strip()
    one = " Draw exactly ONE {0}: a single object, never two or a second version of it.".format(hint)
    spec = (summary[:400] + " Draw ONLY the subject, isolated, no extra props, ground, sky or labels." + one) if summary else (
        f"Draw the {hint} exactly as in the photo: isolated, complete, no extra props, ground, sky or labels. Colours sampled from the photo." + one)
    return hint, spec

def get_spec(n, parts=None):
    return auto_spec(n, parts)

def _bbox(m):
    ys, xs = np.nonzero(m)
    if len(ys) == 0: return None
    return int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())

def framing_check(prefix, n=None):
    """Fail a sheet whose elevations are cropped, squashed, or inconsistent with each other.

    The old test compared the front ELEVATION's aspect with the 3/4-view photo cut-out, which measures a different
    projection (and a cut-out rembg may have clipped). Proportions are now checked by INTERNAL panel consistency:
      hard (fail the sheet -> buys sheet 2): an elevation touching any panel edge / filling > 92% of it, side height vs
        front height > 8%, front vs back aspect (h/w) > 25%
      soft (rank only + mark the top plan bad): front width vs top width, right width vs top depth > 25%
    `aspect_error` (the _sheet_key tie-break) = the largest ln-ratio among the elevation pairs (+ top pairs within 25%).
    `bad_views` lists every framing problem; `drop_views` is the narrower set unusable as a Hyper3D input (missing
    panels, or a top plan whose scale is clearly wrong)."""
    import math
    from . import ortho_carve
    issues, soft, bad, drop = [], [], set(), set()
    n = n or prefix.rsplit("_", 1)[0]
    M, bb, IM = {}, {}, {}
    from . import ortho_gen
    for v in ortho_gen.views_of(prefix):
        path = _p(f"ortho/{prefix}_{v}.png")
        if not os.path.exists(path):
            issues.append(f"{v} panel missing"); bad.add(v); drop.add(v); continue
        im = np.asarray(Image.open(path).convert("RGB")); IM[v] = im
        m, _ = ortho_carve.mask_of(path); M[v] = (m, im.shape[:2])
        # mask_of returns the mask CROPPED to the subject (so a bbox of it always touches its own edges, which made
        # every sheet fail framing): locate the subject inside the full panel from its non-white extent instead
        full = ndimage.binary_closing(im.min(-1) < 235, np.ones((5, 5)))
        lab, k = ndimage.label(full)
        if k:
            sz = np.bincount(lab.ravel()); sz[0] = 0; full = sz[lab] >= 0.04 * sz.max()
        bbf = _bbox(full)
        bb[v] = (0, m.shape[0] - 1, 0, m.shape[1] - 1) if bbf is None else bbf
        bb[v + "_wh"] = (m.shape[1], m.shape[0])
    rec = {"pass": True, "aspect_error": None, "check": "internal panel consistency"}
    wh = lambda v: bb.get(v + "_wh")
    ratios = {}
    def pair(key, a, b):
        if a and b: ratios[key] = round(abs(math.log(a / b)), 3)
    if wh("front") and wh("back"):
        af = wh("front")[1] / wh("front")[0]; ab = wh("back")[1] / wh("back")[0]
        rec["a_front"], rec["a_back"] = round(af, 3), round(ab, 3); pair("front_back_aspect", af, ab)
        if ratios["front_back_aspect"] > math.log(1.25):
            issues.append(f"front aspect {af:.2f} vs back {ab:.2f} differ by more than 25%"); bad.add("back")
    if wh("front") and wh("right"):
        hf, hs = wh("front")[1], wh("right")[1]; pair("front_right_height", hf, hs)
        rec["side_vs_front_h"] = round(hs / max(hf, 1), 3)
        if max(hf, hs) / max(min(hf, hs), 1) > 1.08:
            issues.append(f"side height {hs}px differs from front {hf}px by more than 8%"); bad.add("right")
    if wh("left") and wh("front"):                     # four-elevation sheet: the left side against the front height / right width
        hf, hl = wh("front")[1], wh("left")[1]; pair("front_left_height", hf, hl)
        if max(hf, hl) / max(min(hf, hl), 1) > 1.08:
            issues.append(f"left side height {hl}px differs from front {hf}px by more than 8%"); bad.add("left")
        if wh("right"):
            pair("right_left_width", wh("right")[0], wh("left")[0])
            if ratios["right_left_width"] > math.log(1.25):
                soft.append(f"left side width {wh('left')[0]}px vs right side width {wh('right')[0]}px differ by more than 25%"); bad.add("left")
    if wh("top"):
        tw, th = wh("top")
        if wh("front"):
            pair("front_top_width", wh("front")[0], tw)
            if ratios["front_top_width"] > math.log(1.25): soft.append(f"top width {tw}px vs front width {wh('front')[0]}px differ by more than 25%"); bad.add("top")
        if wh("right"):
            pair("right_top_depth", wh("right")[0], th)
            if ratios["right_top_depth"] > math.log(1.25): soft.append(f"top depth {th}px vs side width {wh('right')[0]}px differ by more than 25%"); bad.add("top")
    rec["consistency_ln"] = ratios
    # rank on the elevations; the top plan counts only while it is consistent (an inconsistent top is marked bad and
    # dropped from the mesh, so it must not decide between two sheets)
    rank = {k: v for k, v in ratios.items() if not k.endswith(("top_width", "top_depth", "left_width")) or v <= math.log(1.25)}
    rec["aspect_error"] = round(max(rank.values()), 3) if rank else 99.0
    for v in ("front", "right", "back", "left"):
        if v not in M: continue
        h, w = M[v][1]; y0, y1, x0, x1 = bb[v]
        if y0 <= 1 or y1 >= h - 2:
            issues.append(f"{v} silhouette touches the top or bottom of the panel (cropped)"); bad.add(v)
        if x0 <= 1 or x1 >= w - 2:
            issues.append(f"{v} silhouette touches the left or right side of the panel (cropped)"); bad.add(v)
        sw, sh = wh(v); long = max(h, w); subj = max(sh, sw)
        if subj / long > 0.92:
            issues.append(f"{v} silhouette fills {100*subj/long:.0f}% of the panel's long axis (need >=10% margin)"); bad.add(v)
    subjects = {}
    from .context import settings as _settings
    if _settings().single_subject:                     # one subject per panel (the reference's own figure count is the baseline)
        from . import single_subject as SS, sheet_views as SV
        allowed = SS.reference_counts(n)
        for v in ("front", "right", "back", "left"):
            if v not in IM: continue
            c = SV.check_image(IM[v], allowed); subjects[v] = c.get("subjects")
            if c.get("subject_fail"):
                issues.append(f"{v} panel shows several figures ({c['subject_hard'][0]})"); bad.add(v)
    rec["subjects"] = subjects
    if wh("top") and (wh("front") or wh("right")):
        tw, th = wh("top"); top_long = max(tw, th)
        fw = wh("front")[0] if wh("front") else 0; sw = wh("right")[0] if wh("right") else 0
        cap = 1.15 * max(fw, sw, 1)
        rec["top_long"], rec["top_cap"] = int(top_long), round(cap, 1)
        if top_long > cap:
            issues.append(f"top-view largest dim {top_long}px > 1.15 * max(front_w {fw}, side_w {sw})"); bad.add("top"); drop.add("top")
    rec["issues"] = issues + soft; rec["soft_issues"] = soft; rec["bad_views"] = sorted(bad); rec["drop_views"] = sorted(drop)
    rec["pass"] = not issues
    return rec

def geo_checks(prefix):
    from . import ortho_gen
    views = ortho_gen.views_of(prefix)
    M = {v: ortho_carve.mask_of(_p(f"ortho/{prefix}_{v}.png"))[0] for v in views}
    hw = {v: M[v].shape for v in views}; issues, bad = [], set()
    r = lambda a, b: max(a, b)/max(min(a, b), 1)
    Hf, Wf = hw["front"]; Hb, Wb = hw["back"]; Hs, Ws = hw["right"]
    if r(Hs, (Hf+Hb)/2) > 1.12: issues.append(f"side view height {Hs}px differs from front/back {Hf}/{Hb}px"); bad.add("right")
    if r(Hf, Hb) > 1.12: issues.append(f"front height {Hf}px vs back {Hb}px"); bad.add("back")
    if r(Wf, Wb) > 1.12: issues.append(f"front width {Wf}px vs back {Wb}px"); bad.add("back")
    if "top" in M:
        Ht, Wt = hw["top"]
        if r(Wt, (Wf+Wb)/2) > 1.15: issues.append(f"top view width {Wt}px differs from front/back width {Wf}/{Wb}px"); bad.add("top")
        if r(Ws, Ht) > 1.15: issues.append(f"side-view depth {Ws}px does not match top-view depth {Ht}px"); bad.update({"right", "top"} if not bad & {"right", "top"} else set())
    if "left" in M:                                    # four-elevation sheet: the left side is the right side's mirror image
        Hl, Wl = hw["left"]
        if r(Hl, (Hf+Hb)/2) > 1.12: issues.append(f"left side height {Hl}px differs from front/back {Hf}/{Hb}px"); bad.add("left")
        if r(Wl, Ws) > 1.15: issues.append(f"left side width {Wl}px differs from right side width {Ws}px"); bad.add("left")
        lr = resize(M["left"][:, ::-1].astype(float), M["right"].shape, order=1) > .5
        iou_lr = float((lr & M["right"]).sum() / max((lr | M["right"]).sum(), 1))
        if iou_lr < 0.6: issues.append(f"left side silhouette is not the mirror of the right side (IoU {iou_lr:.2f})"); bad.add("left")
    fb = resize(M["back"][:, ::-1].astype(float), M["front"].shape, order=1) > .5
    iou = float((fb & M["front"]).sum() / (fb | M["front"]).sum())
    if iou < 0.75: issues.append(f"back silhouette is not the mirror of the front (IoU {iou:.2f})"); bad.add("back")
    sc = shading_check.check(prefix.rsplit("_", 1)[0], "_" + prefix.rsplit("_", 1)[1])   # flat-albedo check (image only, free)
    issues += sc["issues"]
    n = prefix.rsplit("_", 1)[0]
    fr = framing_check(prefix, n)
    issues += fr["issues"]; bad |= set(fr.get("drop_views") or [])
    # The "back" panel is sometimes drawn as a second top plan; drop it and flag the sheet.
    rec_extra = {}
    if "left" in M: rec_extra["left_right_mirror_iou"] = round(iou_lr, 3)
    iou_bt = 0.0
    if "top" in M:
        bt = resize(M["back"].astype(float), M["top"].shape, order=1) > .5
        denom = float((bt | M["top"]).sum()) or 1.0
        iou_bt = float((bt & M["top"]).sum()) / denom
        rec_extra["back_top_iou"] = round(iou_bt, 3)
    if iou_bt >= 0.60 and iou < 0.75:
        issues.append(f"back panel looks like a second top plan (IoU with top {iou_bt:.2f}), not a rear elevation")
        bad.add("back")
        rec_extra["back_is_top"] = True
    return {"sizes_hw": {v: list(map(int, hw[v])) for v in views}, "front_back_mirror_iou": round(iou, 3), "issues": issues, "bad_views": sorted(bad),
            "shading": {k: sc[k] for k in ("top_vs_front_dL", "shadow_share", "gradient_std", "shaded")},
            "framing": fr, **rec_extra}
