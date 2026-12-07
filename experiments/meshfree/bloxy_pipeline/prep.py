#!/usr/bin/env python3
"""Prepare the job's reference photo for the pipeline (text-to-image generation lives in text_to_image.py):
refs/NAME.jpg (image), refs/NAME_mask.png (rembg isnet subject mask), refs/NAME_fal_in.png (masked subject on white, 768 square),
refs/NAME_crop.png (loose crop of the ORIGINAL photo around the rembg box, background intact: the ortho-sheet input) and
art/final/meta/NAME_prep.json (boxes, aspects, mask_suspect).
The mask / fal_in stay the colour inputs (scorer.ref_mask, tone_to_ref, auto_cfg); geometry consumers (parts_list, the
ortho sheet) look at the photo / loose crop, because rembg routinely drops pale walls, columns and bases against a bright sky.
"""
from .context import p as _p, PipelineError
import os, numpy as np
from PIL import Image
from scipy import ndimage
DIL = {"left": 0.25, "right": 0.25, "top": 0.25, "bottom": 0.35}   # loose-crop dilation of the rembg box (fraction of box size)

def photo_path(n):
    for ext in (".jpg", ".png", ".jpeg"):
        if os.path.exists(_p(f"refs/{n}{ext}")): return _p(f"refs/{n}{ext}")
    raise PipelineError(f"no reference photo refs/{n}.jpg")

def _bbox(m):
    ys, xs = np.nonzero(m)
    return (int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1) if len(ys) else None

def loose_crop(n, m=None, raw=None, im=None):
    """refs/N_crop.png: the original photo cropped to the rembg box dilated +25% left/right/top and +35% bottom (clamped to
    the image; the background is kept, nothing painted white) so a pale column or the base rembg dropped is still in frame.
    mask_suspect: the mask touches the image border, or a looser threshold on rembg's soft mask (raw > 30 vs > 127)
    grows the box or the area a lot (rembg was unsure about a big region). Works from refs/N_mask.png when called alone ($0)."""
    import json
    im = im or Image.open(photo_path(n)).convert("RGB")
    if m is None: m = np.asarray(Image.open(_p(f"refs/{n}_mask.png")).convert("L")) > 127
    H, W = m.shape; bb = _bbox(m); why = []
    if bb is None: bb = (0, H, 0, W); why.append("empty rembg mask (whole photo used)")
    y0, y1, x0, x1 = bb; bh, bw = y1 - y0, x1 - x0
    cy0 = max(0, int(round(y0 - DIL["top"]*bh))); cy1 = min(H, int(round(y1 + DIL["bottom"]*bh)))
    cx0 = max(0, int(round(x0 - DIL["left"]*bw))); cx1 = min(W, int(round(x1 + DIL["right"]*bw)))
    im.crop((cx0, cy0, cx1, cy1)).save(_p(f"refs/{n}_crop.png"))
    if y0 <= 2 or x0 <= 2 or x1 >= W - 2 or y1 >= H - 2: why.append("mask touches the image border")
    if raw is not None:
        loose = raw > 30
        if loose.any():
            ly0, ly1, lx0, lx1 = _bbox(loose); grow = ((ly1 - ly0)*(lx1 - lx0)) / max(bh*bw, 1)
            area = loose.sum() / max(m.sum(), 1)
            if grow > 1.15: why.append(f"loose threshold grows the box x{grow:.2f}")
            if area > 1.25: why.append(f"loose threshold grows the mask area x{area:.2f}")
    meta = {"image_wh": [W, H], "rembg_box_xyxy": [x0, y0, x1, y1], "crop_box_xyxy": [cx0, cy0, cx1, cy1],
            "rembg_aspect_hw": round(bh / bw, 3), "crop_aspect_hw": round((cy1 - cy0) / (cx1 - cx0), 3),
            "crop_area_frac": round((cy1 - cy0)*(cx1 - cx0) / (H*W), 3), "mask_cover": round(float(m.mean()), 3),
            "mask_suspect": bool(why), "mask_suspect_why": why, "dilation": DIL}
    os.makedirs(_p("art/final/meta"), exist_ok=True); json.dump(meta, open(_p(f"art/final/meta/{n}_prep.json"), "w"), indent=1)
    return meta

def single_figure(n, im, raw, m):
    """one subject per job: when the photo shows several separate figures (two designs of one character side by side, a row of
    identical houses) keep only the largest, cut out of the photo with the others painted over in the photo's own background
    colour. The original is kept as refs/N_multi_orig.jpg. -> (im, raw, m, record). Everything downstream (parts list, ortho
    prompts, mesh) then sees one subject, and `record["ref_counts"]` is the figure count the drawings are held to.
    Figures are counted on rembg's mask joined with a plain-background mask (rembg loses flat illustrations). Separate blobs are
    always split; figures that only touch (twins of one shape) are split only when a one-call Haiku count says two subjects, so
    a building with a pair of towers joined by a bridge is never cut. See single_subject.py for the thresholds."""
    from . import single_subject as SS
    alt = SS.background_mask(im); U = (m | alt) if alt is not None else m
    info = SS.analyse(U, "joined", SS.SIG_INPUT); how = "separate blobs"
    rec = {"n_figures": int(info["n"]), "shares": info["shares"], "mask": "rembg + background" if alt is not None else "rembg", "thresholds": SS.THRESHOLDS}
    if info["n"] <= 1:
        t = SS.analyse(U, "twins")
        if t["n"] >= 2:
            v = SS.vision_count(photo_path(n)); rec["touching_twins"] = {"geometry": t["shares"], "vision_subjects": v}
            if v is not None and v >= 2: info, how = t, f"touching figures, vision count {v}"
    if info["n"] <= 1:
        rec["ref_counts"] = {"joined": 1, "twins": max(1, SS.analyse(U, "twins")["n"])}
        return im, raw, m, rec
    keep = SS.largest_only(U, info); a = np.asarray(im).copy(); H, W = m.shape
    border = np.concatenate([a[:3].reshape(-1, 3), a[-3:].reshape(-1, 3), a[:, :3].reshape(-1, 3), a[:, -3:].reshape(-1, 3)])
    bg = np.median(border, 0).astype(np.uint8)                                    # the photo's own background colour
    other = ndimage.binary_dilation(U & ~keep, iterations=max(2, int(0.006 * max(H, W))))
    a[other & ~ndimage.binary_dilation(keep, iterations=1)] = bg
    y0, y1, x0, x1 = _bbox(keep); pad = int(round(0.06 * max(y1 - y0, x1 - x0)))
    cy0, cy1, cx0, cx1 = max(0, y0 - pad), min(H, y1 + pad), max(0, x0 - pad), min(W, x1 + pad)
    orig = _p(f"refs/{n}_multi_orig.jpg")
    if not os.path.exists(orig): im.save(orig, quality=95)
    new = Image.fromarray(a[cy0:cy1, cx0:cx1]); new.save(photo_path(n), quality=95)
    kept = keep[cy0:cy1, cx0:cx1]
    rec.update({"n_figures": int(info["n"]), "kept": "largest", "split_by": how, "original": os.path.basename(orig), "crop_box_xyxy": [int(cx0), int(cy0), int(cx1), int(cy1)],
                "figure_boxes_yxyx": info["boxes"], "areas": info["areas"],
                "ref_counts": {"joined": 1, "twins": max(1, SS.analyse(kept, "twins")["n"])}})
    print(n, f"photo shows {info['n']} figures (area shares {info['shares']}; {how}): kept the largest, original in {os.path.basename(orig)}")
    return new.convert("RGB"), raw[cy0:cy1, cx0:cx1], kept, rec

def prep(n):
    from rembg import remove
    from .common import rembg_session
    from .context import settings
    im = Image.open(photo_path(n)).convert("RGB")
    raw = np.asarray(remove(im, session=rembg_session(), only_mask=True))
    m = raw > 127
    if not m.any(): m = np.ones_like(m)          # rembg found nothing: keep the whole photo rather than crash
    m = ndimage.binary_fill_holes(ndimage.binary_opening(m, iterations=2)); lab, k = ndimage.label(m)
    if k: sz = np.bincount(lab.ravel()); sz[0] = 0; m = sz[lab] >= 0.05*sz.max()
    subj = {"n_figures": 1, "enabled": bool(settings().single_subject)}
    if settings().single_subject:
        im, raw, m, rec = single_figure(n, im, raw, m); subj.update(rec)
    Image.fromarray((m*255).astype(np.uint8)).save(_p(f"refs/{n}_mask.png"))
    a = np.asarray(im).copy(); a[~m] = 255; ys, xs = np.nonzero(m); a = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
    s = int(round(max(a.shape[:2]) / 0.70)); c = Image.new("RGB", (s, s), "white"); c.paste(Image.fromarray(a), ((s-a.shape[1])//2, (s-a.shape[0])//2))  # long axis fills ~70% (was 91%)
    c.resize((768, 768), Image.LANCZOS).save(_p(f"refs/{n}_fal_in.png"))
    meta = loose_crop(n, m, raw, im); meta["subjects"] = subj
    import json; json.dump(meta, open(_p(f"art/final/meta/{n}_prep.json"), "w"), indent=1)
    print(n, "mask cover", meta["mask_cover"], "crop", meta["crop_box_xyxy"], "suspect", meta["mask_suspect_why"] or False)
