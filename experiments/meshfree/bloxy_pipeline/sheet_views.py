#!/usr/bin/env python3
"""One view per nano-banana call (settings.sheet_mode = "views"): the ortho "sheet" is assembled from four single-view images instead of
asking the model for a multi-panel layout, which it does not follow reliably (7 lanterns in a 4-panel row, a 3x2 grid
asked as a 4x1 column, framed captioned panels, a 3:1 cottage squashed square).

  round 1  FRONT       inputs: the photo crop (+ full photo)            canvas from the photo's aspect
  round 2  RIGHT, BACK inputs: photo + the accepted front drawing        (parallel)
  round 3  LEFT        inputs: photo + front + right drawings

Every image gets a free structural check (check_image): one drawing only, no frame / text / stray marks, not cropped, and
per view: front proportions vs the photo, back = mirror of the front, left = mirror of the right. A view with a hard
problem (several drawings, cropped, wrong proportions, mismatched mirror) is redrawn ONCE with the problem named; soft
problems (a frame, captions, small stray marks) are removed for free by keeping only the main drawing. The accepted views
are scaled to one common height (all four are elevations of one object, so their heights are equal) and assembled into a
1x4 row sheet with its _sheet.json, so splitting, checks, paint, mesh and shape_fit run unchanged.

Cost: 4 x $0.039 + $0.039 per redrawn view (booked in the job ledger by fal_io)."""
import json, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage
from .context import p as _p, cmap, settings, PipelineError
from . import single_subject as SS

ORDER = ("front", "right", "back", "left")
H_OBJ = 512                      # common object height in the assembled sheet (px)
FILL = 0.8                       # object share of its panel along the panel's limiting axis
MAX_PANEL_W = 2048

# ---------------------------------------------------------------- prompts
ONE_SUBJECT = ("Exactly ONE single object: one {hint}. If the photo shows several copies, versions, variants or poses of it, draw only the largest "
               "one and nothing else. No twin, no second version, no duplicate, no mirror image, no reflection, no turnaround or character sheet, "
               "no group, no other figure beside it.")
RULES = ("OUTPUT RULES - every one must hold:\n"
         "1. Exactly ONE drawing of exactly ONE object, centred, filling about 75% of the image. No second view, no copies, no twin or second version of it, "
         "no duplicate, no reflection, no turnaround sheet, no insets, no detail call-outs.\n"
         "2. Pure white background only. No frame, border, box, panel lines, ground line, floor, shadow, text, letters, labels, captions, arrows or dimensions.\n"
         "3. True orthographic projection, viewed {dir}: no perspective, no tilt, no three-quarter angle.\n"
         "4. Real proportions: do not squash, stretch or simplify the object. {prop}\n"
         "5. Every structural part at its true size and position, thin parts included (wires, handles, railings, poles, masts, spires, finials) drawn as thin lines, never left out.\n"
         "6. Flat colours of the real materials, taken from the photo (each material's own colour in neutral daylight, not tinted by "
         "sunset or shade): no shading, gradients, highlights or cast shadows.")
DIRS = {"front": "straight on from the front", "right": "straight on from the object's right-hand side",
        "back": "straight on from behind", "left": "straight on from the object's left-hand side"}

def ratio_words(r_wh):
    return (f"about {r_wh:.1f} times as wide as it is tall" if r_wh >= 1.0 else f"about {1 / r_wh:.1f} times as tall as it is wide")

def make_prompt(view, hint, spec="", parts="", photo_wh=None, fix=""):
    if view == "front":
        head = (f"Draw the FRONT ELEVATION of the {hint} in the photo: the face that points toward the camera in the photo, seen straight on.")
        prop = (f"In the photo its outline is {ratio_words(photo_wh)} (a straight-on front view is a little narrower when the photo shows it at an angle)."
                if photo_wh else "Keep the proportions seen in the photo.")
    elif view == "left":
        head = (f"The last two images are the FRONT ELEVATION and the RIGHT SIDE ELEVATION of this {hint}, already drawn from the photo. "
                "Draw its LEFT SIDE ELEVATION: the same object seen straight on from its left-hand side.")
        prop = ("Same height, base line, drawing style and parts at the same heights as the two drawings; the same width as the right side "
                "elevation, and its outline is the left-right mirror image of the right side's outline unless the photo shows the left side differs.")
    else:
        what = {"right": "RIGHT SIDE ELEVATION: the same object turned 90 degrees, seen straight on from its right-hand side",
                "back": "BACK ELEVATION: the same object seen straight on from behind"}[view]
        head = (f"The last image is the FRONT ELEVATION of this {hint}, already drawn from the photo. Draw its {what}.")
        prop = ("Same height, base line, drawing style and parts at the same heights as the front elevation; the width of this view is the "
                "object's depth from front to back." if view == "right" else
                "Same height and same width as the front elevation, and its outline is the left-right mirror image of the front's outline; "
                "show the back face's own doors and windows as the photo and the parts suggest.")
    p = head + "\n" + ONE_SUBJECT.format(hint=hint) + "\n" + RULES.format(dir=DIRS[view], prop=prop)
    if spec: p += "\n" + spec
    if parts: p += "\n" + parts
    if fix: p += "\nTHE PREVIOUS ATTEMPT WAS REJECTED: " + fix + " Fix this."
    return p + "\nRemember: one single drawing of ONE object on plain white, no frame, no text, no second figure."

def canvas_for(r_wh):
    """the fal aspect closest to the object's width:height with room for a margin"""
    from . import ortho_gen
    want = r_wh * 1.15 if r_wh >= 1 else r_wh / 1.15
    return min(ortho_gen.FAL_ASPECTS, key=lambda k: abs(np.log(ortho_gen.FAL_ASPECTS[k] / want)))

# ---------------------------------------------------------------- structural check (image only, free)
def strokes(a):
    """non-white or coloured pixels of a drawing on white, lightly closed (no hole filling yet)"""
    a = a.astype(int); nw = (a.min(-1) < 235) | ((a.max(-1) - a.min(-1)) > 30)
    return ndimage.binary_closing(nw, np.ones((3, 3)), iterations=2)

def frames_of(st):
    """thin enclosing outlines (panel frames / borders): a stroke component spanning >= 80% of both image sides with a
    sparse fill. Found before hole filling, which would otherwise turn a frame and everything inside it into one blob."""
    H, W = st.shape; lab, k = ndimage.label(st); fr = np.zeros_like(st)
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if not (h >= 0.8 * H and w >= 0.8 * W): continue
        m = lab[sl] == i; px = int(m.sum())
        if px >= 0.15 * h * w: continue
        b = max(3, int(0.03 * min(h, w)))                         # a frame's pixels hug its own box border; sails / a bail do not
        ring = np.zeros_like(m); ring[:b] = True; ring[-b:] = True; ring[:, :b] = True; ring[:, -b:] = True
        if (m & ring).sum() >= 0.8 * px: fr[sl] |= m
    return fr

def fg_mask(a):
    """object pixels: strokes minus frames, holes filled (white walls inside outlines count)"""
    st = strokes(a); return ndimage.binary_fill_holes(st & ~frames_of(st))

def _bbox(m):
    ys, xs = np.nonzero(m)
    return (int(ys.min()), int(ys.max()) + 1, int(xs.min()), int(xs.max()) + 1) if len(ys) else None

def check_image(a, allowed=(1, 1)):
    """-> dict: main (bool mask of the main drawing), bbox, w_h, n_drawings, frame, stray_share, cropped, hard / soft issue lists,
    subjects (the figure counts), subject_fail / subject_hard (the single-subject guard's verdict).
    `allowed` = (joined, twins): how many figures the reference itself shows (single_subject.reference_counts, >= 1 each)."""
    H, W = a.shape[:2]; st = strokes(a); fr = frames_of(st); fg = ndimage.binary_fill_holes(st & ~fr)
    frame = bool(fr.any())
    lab, k = ndimage.label(ndimage.binary_dilation(fg, iterations=4))       # strokes a few px apart are one drawing
    if k == 0: return {"main": fg, "bbox": None, "hard": ["the image is empty"], "soft": [], "n_drawings": 0, "subject_fail": False, "subject_hard": []}
    px = ndimage.sum(fg, lab, range(1, k + 1)); sl = ndimage.find_objects(lab)
    cand = list(range(k))
    mi = max(cand, key=lambda i: px[i]); main = (lab == mi + 1) & fg; bb = _bbox(main)
    def overlap(i):
        y0, y1, x0, x1 = bb; s = sl[i]
        oy = max(0, min(y1, s[0].stop) - max(y0, s[0].start)); ox = max(0, min(x1, s[1].stop) - max(x0, s[1].start))
        return oy * ox / max(1, (s[0].stop - s[0].start) * (s[1].stop - s[1].start))
    copies = [i for i in cand if i != mi and px[i] >= SS.SIG_VIEW * px[mi] and overlap(i) < 0.3]
    stray = float(sum(px[i] for i in range(k) if i != mi)) / max(1.0, float(px[mi]))
    subj = {"joined": 1 + len(copies), "twins": None, "allowed": list(allowed)}
    if not copies:                                     # one blob: are two similar figures only touching (quill tips, hands, a shared base line)?
        tw = SS.analyse(fg, "twins"); subj["twins"] = tw["n"]; subj["twin_shares"] = tw["shares"]
        if tw["n"] > max(1, allowed[1]):
            main = tw["labels"] == tw["main"]; bb = _bbox(main)                     # keep the largest figure (with its own thin parts)
            copies = list(range(tw["n"] - 1)); subj["touching"] = True
    y0, y1, x0, x1 = bb
    cropped = y0 <= 2 or x0 <= 2 or y1 >= H - 2 or x1 >= W - 2
    hard, soft = [], []
    sh = []
    if len(copies) + 1 > max(1, allowed[0] if not subj.get("touching") else allowed[1]):
        sh.append(f"the image shows {len(copies) + 1} separate drawings; draw exactly one" if not subj.get("touching") else
                  f"the image shows {len(copies) + 1} figures (a second copy of the object standing against the first); draw exactly ONE object, alone")
    hard += sh
    if cropped: hard.append("the drawing touches the edge of the image (cropped); leave a white margin all round")
    if frame: soft.append("a frame or border was drawn around the object")
    if stray > 0.01 and not copies: soft.append(f"stray marks outside the drawing (text, labels or loose pieces, {100 * stray:.0f}% of its area)")
    return {"main": main, "bbox": bb, "w_h": (x1 - x0) / max(1, y1 - y0), "n_drawings": 1 + len(copies), "frame": frame,
            "stray_share": round(stray, 3), "cropped": cropped, "hard": hard, "soft": soft, "subjects": subj,
            "subject_fail": bool(sh), "subject_hard": sh}

def _norm_mask(m, bb, S=128):
    y0, y1, x0, x1 = bb
    return np.asarray(Image.fromarray(m[y0:y1, x0:x1].astype(np.uint8) * 255).resize((S, S), Image.BILINEAR)) > 127

def mirror_iou(ca, cb):
    """IoU of a's silhouette with b's mirror, both scaled to the same box (heights equal by construction)"""
    A = _norm_mask(ca["main"], ca["bbox"]); B = _norm_mask(cb["main"], cb["bbox"])[:, ::-1]
    return float((A & B).sum()) / max(1, int((A | B).sum()))

def width_profile(c, S=64):
    """per row (top -> bottom, height-normalised) the outline's width as a share of the box width; thin parts count in full
    (a bail handle seen face-on spans the lantern, edge-on it is one line) where an area overlap hardly notices them"""
    m = _norm_mask(c["main"], c["bbox"], S); has = m.any(1)
    L = m.argmax(1); R = S - 1 - m[:, ::-1].argmax(1)
    return np.where(has, (R - L + 1) / S, 0.0)

BACK_TOL, LEFT_TOL = 0.10, 0.12   # width tolerance, inside ortho_verify.geo_checks' drop limits (12% back, 15% left): a back
                                  # accepted here at 14% was dropped later (rapunzel) instead of being redrawn
PROFILE_MAX = 0.10      # mean row-width difference: matching mirror pairs 0.002-0.035, a handle face-on vs edge-on 0.25

def pair_issues(view, c, ref, ref_name, tol_w=0.15, min_iou=0.7):
    """back vs front / left vs right: the same width:height, a mirrored outline, and the same row-by-row widths"""
    out = []
    if ref is None or ref.get("bbox") is None or c.get("bbox") is None: return out
    r = c["w_h"] / ref["w_h"]
    if abs(np.log(r)) > np.log(1 + tol_w):
        out.append(f"its width:height is {c['w_h']:.2f} but the {ref_name}'s is {ref['w_h']:.2f}; it must be as wide as the {ref_name} at the same height")
    iou = mirror_iou(c, ref)
    if iou < min_iou: out.append(f"its outline is not the mirror image of the {ref_name}'s outline (overlap {iou:.2f})")
    d = np.abs(width_profile(c) - width_profile(ref)); S = len(d)
    if d.mean() > PROFILE_MAX:
        where = ("top", "middle", "bottom")[int(np.argmax([d[:S // 3].mean(), d[S // 3:2 * S // 3].mean(), d[2 * S // 3:].mean()]))]
        out.append(f"row by row its outline is not as wide as the {ref_name}'s (they differ most in the {where} third): every part must be drawn "
                   f"the same way as in the {ref_name}, mirrored; a thin part (handle, wire, rail, mast) seen edge-on there must be edge-on here too")
    return out

def front_issues(c, photo_wh, lo=0.6, hi=1.6):
    if not photo_wh or c.get("bbox") is None: return []
    r = c["w_h"] / photo_wh
    if r < lo: return [f"the object is drawn {ratio_words(c['w_h'])} but in the photo it is {ratio_words(photo_wh)}: it was squashed narrower"]
    if r > hi: return [f"the object is drawn {ratio_words(c['w_h'])} but in the photo it is {ratio_words(photo_wh)}: it was stretched wider"]
    return []

# ---------------------------------------------------------------- assembly
def clean_crop(a, c):
    """the main drawing only (frames, captions and stray marks become white), cropped to its box"""
    y0, y1, x0, x1 = c["bbox"]; keep = ndimage.binary_dilation(c["main"], iterations=2)
    out = np.where(keep[..., None], a, 255).astype(np.uint8)
    return out[y0:y1, x0:x1]

def pad_white(c, frac=0.15):
    """a crop framed with white: `frac` of its larger side on every side"""
    m = int(round(frac * max(c.shape[:2]))); return np.pad(c, ((m, m), (m, m), (0, 0)), constant_values=255)

def assemble(crops):
    """scale every view to one object height and centre it in equal panels of a 1x4 row -> (sheet image, panel w, panel h)"""
    hobj = H_OBJ
    wmax = max(c.shape[1] * hobj / c.shape[0] for c in crops.values())
    if wmax / FILL > MAX_PANEL_W: hobj = int(hobj * MAX_PANEL_W * FILL / wmax); wmax = MAX_PANEL_W * FILL
    pw = int(np.ceil(max(wmax, hobj * 0.5) / FILL)); ph = int(np.ceil(hobj / FILL))
    sheet = Image.new("RGB", (pw * len(ORDER), ph), "white")
    for i, v in enumerate(ORDER):
        c = crops[v]; w = max(1, int(round(c.shape[1] * hobj / c.shape[0])))
        im = Image.fromarray(c).resize((w, hobj), Image.LANCZOS)
        sheet.paste(im, (i * pw + (pw - w) // 2, (ph - hobj) // 2))
    return sheet, pw, ph

# ---------------------------------------------------------------- generation
def photo_wh(n):
    from . import ortho_gen
    a = max(ortho_gen.cutout_aspect(n), 1e-3)                # height / width of the photo cut-out
    return 1.0 / a

def generate(n, tag):
    """four single-view calls -> ortho/N_TAG_sheet.png (+ _sheet.json, split views); report in out/v2/N_TAG_views.json"""
    from . import fal_io, ortho_gen, ortho_verify, parts_list, stages
    hint, spec = ortho_verify.get_spec(n); parts = parts_list.prompt_for(n) or ""
    imgs = ortho_gen.input_images(n, None); _up = {}
    def up(p):                                                   # uploads only when a paid call needs them (a resume is offline)
        if p not in _up: _up[p] = fal_io.upload(p)
        return _up[p]
    allowed = SS.reference_counts(n) if settings().single_subject else (99, 99)   # figures the reference itself shows (prep: one after its cut)
    pwh = photo_wh(n); fc = canvas_for(pwh)
    side_canvas = fc if pwh < 0.75 else "1:1"
    canvases = {"front": fc, "back": fc, "right": side_canvas, "left": side_canvas}
    rep = {"name": n, "tag": tag, "photo_w_h": round(pwh, 3), "canvases": canvases, "views": {},
           "single_subject": {"enabled": bool(settings().single_subject), "reference_allows": {"joined": allowed[0], "twins": allowed[1]},
                              "max_redraws": int(settings().single_subject_redraws), "strict": bool(settings().single_subject_strict), "thresholds": SS.THRESHOLDS}}
    acc = {}; new_calls = []                                     # view -> (array, check); paid calls made in this run
    os.makedirs(_p("ortho"), exist_ok=True); os.makedirs(_p("out/v2"), exist_ok=True)

    def call(view, extra_urls, fix="", k=1, drop_spec=False):
        # a redraw after a several-figures failure leaves out the photo summary (it may itself say "two versions side by side")
        prompt = make_prompt(view, hint, "" if drop_spec else spec, parts, pwh if view == "front" else None, fix)
        res = fal_io.call(settings().sheet_model, {"prompt": prompt, "image_urls": [up(q) for q in imgs + extra_urls], "aspect_ratio": canvases[view],
                                                   "output_format": "png", "num_images": 1}, f"sheet-view {n}{tag} {view}")
        p = fal_io.download(res["images"][0]["url"], _p(f"ortho/{n}{tag}_{view}_gen{k}.png"))
        open(_p(f"out/v2/{n}{tag}_{view}_gen{k}_prompt.txt"), "w", encoding="utf-8").write(prompt)
        return np.asarray(Image.open(p).convert("RGB")), p

    def judge(view, a):
        c = check_image(a, allowed); hard = list(c["hard"])
        if c.get("bbox") is not None:
            if view == "front": hard += front_issues(c, pwh)
            if view == "back" and "front" in acc: hard += pair_issues(view, c, acc["front"][1], "front elevation", tol_w=BACK_TOL)
            if view == "left" and "right" in acc: hard += pair_issues(view, c, acc["right"][1], "right side elevation", tol_w=LEFT_TOL, min_iou=0.6)
        return c, hard

    def run_view(view, extra_urls):
        tries = []
        extra = max(1, int(settings().single_subject_redraws)) if settings().single_subject else 1
        for k in range(1, 2 + extra):                             # resume: drawings already on disk are judged first, for free
            p = _p(f"ortho/{n}{tag}_{view}_gen{k}.png")
            if os.path.exists(p):
                a = np.asarray(Image.open(p).convert("RGB")); c, hard = judge(view, a); tries.append((a, c, hard, p))
        if not tries:
            a, p = call(view, extra_urls); c, hard = judge(view, a); tries.append((a, c, hard, p)); new_calls.append(view)
        while tries[-1][2]:                                        # redraw with the problems named: once, or up to single_subject_redraws times while it shows several figures
            cap = 1 + (extra if tries[-1][1].get("subject_fail") else 1)
            if len(tries) >= cap: break
            a, p = call(view, extra_urls, " ".join(h.rstrip(".") + "." for h in tries[-1][2]), k=len(tries) + 1,
                        drop_spec=bool(tries[-1][1].get("subject_fail"))); c, h2 = judge(view, a); tries.append((a, c, h2, p))
            new_calls.append(view)
        a, c, hard, p = min(tries, key=lambda t: (len(t[2]), len(t[1]["soft"])))
        fallback = None
        if c.get("subject_fail"):                                 # still several figures after the redraws: fail clearly, or keep the largest one
            if settings().single_subject_strict:
                raise PipelineError(f"{n}{tag}: the {view} drawing still shows several figures after {len(tries)} attempts ({c['subject_hard'][0]})")
            hard = [h for h in hard if h not in c["subject_hard"]]; fallback = "kept_largest_figure"   # c["main"] is the largest figure only: clean_crop drops the rest
        mirrored = False
        right_ok = "right" in acc and not rep["views"].get("right", {}).get("hard_left")
        if view == "left" and hard and right_ok:          # the prompt defines the left as the right's mirror counterpart:
            a = np.ascontiguousarray(acc["right"][0][:, ::-1]); c = check_image(a); hard = []; mirrored = True   # nano-banana kept
            p = _p(f"ortho/{n}{tag}_left_mirrored.png"); Image.fromarray(a).save(p)   # drawing a lantern bail face-on after being told twice
        rep["views"][view] = {"attempts": [{"file": t[3], "hard": t[2], "soft": t[1]["soft"], "n_drawings": t[1].get("n_drawings"),
                                            "w_h": round(float(t[1].get("w_h") or 0), 3), "stray_share": t[1].get("stray_share")} for t in tries],
                              "chosen": p, "hard_left": hard, "mirrored_from_right": mirrored,
                              "subjects": {"attempts": [t[1].get("subjects") for t in tries], "redraws": len(tries) - 1, "fallback": fallback}}
        if c.get("bbox") is None:
            raise PipelineError(f"{n}{tag}: no usable {view} drawing after {len(tries)} attempts ({hard})")
        return view, a, c

    def save_clean(view):
        """the accepted drawing as a model input: cleaned and framed with a white margin (a tight crop made nano-banana
        draw the next views edge to edge: every conditioned view of the first test touched the image border)"""
        a, c = acc[view]; p = _p(f"out/v2/{n}{tag}_{view}_clean.png"); Image.fromarray(pad_white(clean_crop(a, c))).save(p); return p

    v, a, c = run_view("front", []); acc["front"] = (a, c); front_png = save_clean("front")
    with ThreadPoolExecutor(2) as ex:
        for v, a, c in cmap(ex, lambda vw: run_view(vw, [front_png]), ("right", "back")): acc[v] = (a, c)
    right_png = save_clean("right")
    v, a, c = run_view("left", [front_png, right_png]); acc["left"] = (a, c)

    crops = {v: clean_crop(*acc[v]) for v in ORDER}
    sheet, pw, ph = assemble(crops); out = _p(f"ortho/{n}{tag}_sheet.png"); sheet.save(out)
    layout = {"layout_name": "row", "rows": 1, "cols": 4, "canvas_aspect": canvas_for(sheet.size[0] / sheet.size[1]),
              "panel_hw": round(ph / pw, 3), "order": list(ORDER)}
    ortho_gen.save_sheet_json(out, layout, assembled_from_views=True, photo_w_h=round(pwh, 3), inputs=[os.path.basename(p) for p in imgs])
    stages.split(n, tag)
    rep["n_drawings"] = sum(len(r["attempts"]) for r in rep["views"].values()); rep["new_calls"] = len(new_calls)
    rep["usd"] = round(fal_io.price(settings().sheet_model) * len(new_calls), 3)   # this run's spend (resumed drawings are free)
    json.dump(rep, open(_p(f"out/v2/{n}{tag}_views.json"), "w"), indent=1)
    print(n, tag, "views", {v: {"tries": len(r["attempts"]), "hard_left": r["hard_left"]} for v, r in rep["views"].items()}, f"usd={rep['usd']}")
    return rep
