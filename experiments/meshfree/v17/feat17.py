#!/usr/bin/env python3
"""round 17: features list -> deterministic placement on the N16 block model.

1. ask():   ONE LLM call per subject lists every surface feature (window, door, beam, eye, ...) on each CARVED panel as a
            box in that panel's percentage grid, with its colour, the colour around it and its relief. Cached.
2. snap():  each box is snapped to the drawing: the pixels in (and just around) the box that are nearer the feature colour
            than the surround colour. The LLM says WHAT and roughly WHERE; the drawing decides the exact shape.
3. place(): the snapped masks are rasterised onto that view's block grid (a cell is feature where features cover most of
            it, or where a thin one runs through it: one block wide, never fewer than one block per feature) and painted
            on the first block each view ray hits. The drawn surface right around a feature is repainted too when the
            colour stage got it wrong (plaster between beams).
            Optional recess: windows/doors/openings are pushed in one block where that leaves every silhouette unchanged.
            Buildings: the drawing decides colour. Animals: the LLM parts own the masses, so only small details are
            painted and a detail the model already shows keeps the model's own block.
4. check:   every listed feature is reported as landed (painted) / kept (already on the model) / flat (a shade of its
            surround in the drawing, not painted) / mass (animals: too big to be a detail, left to the parts) / missed.
            Nothing is dropped silently.

All rules are general (no per-subject constants). Runs inside the v8 build through the v15/v16 harness (hook after the
colour-island smoothing, before the interior is hollowed)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json, re, time, shutil, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from skimage import color as skc
from skimage.transform import resize
E = MFROOT; HERE = f"{E}/v17"
sys.path.insert(0, f"{E}/v16"); sys.path.insert(0, f"{E}/v14")
import h16
from h16 import h15, lib, B8
from h15 import load, norm_iou, frame_recall
v4b = B8.v4b
h15.HERE = HERE; B8.V8 = HERE

CFG = {"features": False, "recess": False, "relief": False, "proud": False, "spires": False}
CTX = {}                                    # per build: V, flips, dims (from view_masks), feats (list), report
KINDS = ("window", "door", "opening", "beam", "band", "trim", "sign", "light", "wheel", "eye", "nose", "mouth", "marking", "spire", "other")     # spire: round 21 (v19/spire21.py)
RECESS_KINDS = ("window", "door", "opening")
NO_MIRROR = ("door", "sign", "spire", "other")       # a missing left side takes the right side's features, except one-off items
MIN_CONTRAST = 15.0                         # dE in the drawing below which a feature is a shade of its surround, not a colour feature (not painted)
SMALL_SHARE = 0.04                          # animals: only features up to this share of the view silhouette are painted (masses belong to the parts)
MIN_BLOCK_CONTRAST = 10.0                   # dE a painted feature block must keep from the block around it
GROUND_TOL = 15.0                           # dE: drawing pixels this close to the measured surround colour are the surround
THIN_BLOCKS = 1.5                           # a feature narrower than this many blocks is a line (kept one block wide)
GROUND_REPAINT = 12.0                       # dE: a surround block further than this from the drawn surround colour is repainted

# ---------------------------------------------------------------- 1. the list (LLM, cached)
PROMPT = """You are listing the surface FEATURES of ONE object so they can be placed on a Minecraft block model of it.
The model's overall shape is already built from these drawings. Your list decides which details are placed on it:
anything you leave out will be missing from the model.

The panels are orthographic drawings of the same object, each cropped exactly to the object. Each has a magenta
percentage grid: x runs 0-100 left to right, y runs 0-100 top to bottom, with a line every 10. Read every panel with the
Read tool before you answer:
{panels}

List every distinct visible feature on each panel: windows, doors, shutters, beams and timber framing, bands and stripes,
trims, signs, lamps, wheels, eyes, nose, mouth, inner ears, markings and colour patches, held objects. Do NOT list the main
masses themselves (a whole wall, a whole roof, the body): only the things that sit on them and differ in colour or depth.

Rules:
- One entry per individual item per panel (five windows = five entries). An item visible in two panels is listed in both.
- "box": [x0, y0, x1, y1] in that panel's percentage grid, tight around the item.
- "colour": the item's main colour as drawn, "#rrggbb". "around": the colour of the surface right around it.
- "kind": one of {kinds}.
- "relief": "recessed" (set into the surface: windows, doors, openings), "proud" (stands out of it) or "flush" (colour only).
- At most 40 entries per panel. If there are more, keep the largest and most recognisable.

Reply with ONLY a JSON object and nothing else:
{{"notes": "<one sentence>", "features": [{{"name": "...", "panel": "front", "kind": "window", "box": [x0, y0, x1, y1], "colour": "#rrggbb", "around": "#rrggbb", "relief": "recessed"}}]}}"""

def _font(n):
    for f in ("arial.ttf", "DejaVuSans.ttf"):
        try: return ImageFont.truetype(f, n)
        except Exception: pass
    return ImageFont.load_default()

def panels(subject, views):
    """one gridded PNG per carved view -> {view: path}. The picture is the view crop load_view gives the carve."""
    od = f"{HERE}/cache/panels/{subject}"; os.makedirs(od, exist_ok=True); out = {}; ft = _font(15)
    for v, p in views.items():
        if v == "top": continue
        rgb = lib.load_view(p)["rgb"]; h, w = rgb.shape[:2]; s = 1100 / max(h, w)
        im = Image.fromarray(rgb.astype(np.uint8)).resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)
        mg = 44; cv = Image.new("RGB", (im.width + mg + 14, im.height + mg + 14), "white"); cv.paste(im, (mg, mg))
        d = ImageDraw.Draw(cv, "RGBA")
        for k in range(0, 101, 10):
            x = mg + k / 100 * im.width; y = mg + k / 100 * im.height; a = 150 if k % 50 == 0 else 80
            d.line([(x, mg - 8), (x, mg + im.height)], fill=(255, 0, 255, a), width=1)
            d.line([(mg - 8, y), (mg + im.width, y)], fill=(255, 0, 255, a), width=1)
            d.text((x - 9, 12), str(k), fill=(0, 0, 0, 255), font=ft); d.text((6, y - 9), str(k), fill=(0, 0, 0, 255), font=ft)
        cv.save(f"{od}/{v}.png"); out[v] = f"{od}/{v}.png"
    return out

def ledger_total():
    p = f"{HERE}/llm_ledger.jsonl"
    return sum(json.loads(l)["usd"] for l in open(p)) if os.path.exists(p) else 0.0

def _claude():
    for c in (os.path.expanduser("~/.local/bin/claude.exe"), shutil.which("claude")):
        if c and os.path.exists(c): return c
    raise RuntimeError("claude CLI not found")

def clean(spec, views):
    """validated feature list (bad entries dropped, boxes clipped)"""
    out = []
    for f in (spec or {}).get("features") or []:
        try:
            b = [float(min(100, max(0, q))) for q in f["box"]]; assert len(b) == 4
            b = [min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3])]
            if f.get("panel") not in views or f["panel"] == "top": continue
            g = dict(name=str(f.get("name") or f.get("kind") or "feature"), panel=f["panel"], kind=f.get("kind") if f.get("kind") in KINDS else "other",
                     box=b, colour=_hex(f.get("colour")), around=_hex(f.get("around")), relief=f.get("relief") if f.get("relief") in ("recessed", "proud", "flush") else "flush")
            out.append(g)
        except Exception: continue
    return out

def _hex(h):
    return h if isinstance(h, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", h) else "#888888"

def ask(subject, views, model="sonnet"):
    """cached features list for the panels this subject is carved from. One `claude` CLI call when not cached."""
    cp = f"{HERE}/cache/features_{subject}.json"
    if os.path.exists(cp): return json.load(open(cp))
    if os.environ.get("F17_OFFLINE"): return None
    cap = float(os.environ.get("F17_LLM_CAP", "1.5")); spent = ledger_total()
    if spent >= cap: raise RuntimeError(f"LLM cap ${cap:.2f} reached (${spent:.2f} spent)")
    pn = panels(subject, views); pdir = os.path.dirname(next(iter(pn.values())))
    prompt = PROMPT.format(panels="\n".join(f"- {v} panel: {os.path.basename(p)}" for v, p in pn.items()), kinds=", ".join(KINDS))
    t0 = time.time()
    r = subprocess.run([_claude(), "-p", "--model", model, "--output-format", "json", "--allowedTools", "Read"], input=prompt,
                       capture_output=True, text=True, encoding="utf-8", timeout=900, cwd=pdir)
    try: env = json.loads(r.stdout)
    except Exception: raise RuntimeError("claude CLI failed: " + (r.stderr or r.stdout or "no output")[-400:])
    txt = env.get("result", "") or ""; usd = float(env.get("total_cost_usd") or 0)
    with open(f"{HERE}/llm_ledger.jsonl", "a") as fh:
        fh.write(json.dumps({"subject": subject, "model": model, "usd": usd, "seconds": round(time.time() - t0, 1), "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    m = re.search(r"\{.*\}", txt, re.S)
    try: spec = json.loads(m.group(0))
    except Exception: raise RuntimeError("unparsable features reply: " + txt[:300])
    out = {"subject": subject, "model": model, "llm_usd": usd, "panels": {v: os.path.relpath(p, E).replace("\\", "/") for v, p in views.items() if v != "top"},
           "notes": spec.get("notes"), "features": clean(spec, views), "n_raw": len(spec.get("features") or [])}
    json.dump(out, open(cp, "w"), indent=1); return out

# ---------------------------------------------------------------- 2. snap a listed box to the drawing
def _lab(h):
    return skc.rgb2lab(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)[None, None] / 255)[0, 0]

def view_lab(V):
    if "lab" not in V: V["lab"] = skc.rgb2lab(np.clip(V["rgb"].astype(float) / 255, 0, 1))
    return V["lab"]

def snap(V, f):
    """-> (mask in panel pixels, feature Lab, drawing contrast dE, 'drawing' | 'box', surround mask, surround Lab)
    The surround is the drawn surface right around the feature (inside the grown box, within GROUND_TOL of its colour)."""
    h, w = V["mask"].shape; x0, y0, x1, y1 = f["box"]; L = view_lab(V)
    bx0, by0 = int(np.floor(x0 / 100 * w)), int(np.floor(y0 / 100 * h))
    bx1, by1 = max(bx0 + 1, int(np.ceil(x1 / 100 * w))), max(by0 + 1, int(np.ceil(y1 / 100 * h)))
    gx = max(int(0.15 * (bx1 - bx0)), int(0.01 * w), 2); gy = max(int(0.15 * (by1 - by0)), int(0.01 * h), 2)
    X0, Y0, X1, Y1 = max(0, bx0 - gx), max(0, by0 - gy), min(w, bx1 + gx), min(h, by1 + gy)
    lab = L[Y0:Y1, X0:X1]; obj = V["mask"][Y0:Y1, X0:X1]
    inner = np.zeros(lab.shape[:2], bool); inner[by0 - Y0:by1 - Y0, bx0 - X0:bx1 - X0] = True
    fc, ac = _lab(f["colour"]), _lab(f["around"])
    def split(): return (np.linalg.norm(lab - fc, axis=2) < np.linalg.norm(lab - ac, axis=2)) & obj
    for _ in range(2):                                       # the LLM's two colours are only seeds: re-measure both on the drawing
        isf = split()
        if (isf & inner).sum() >= 4: fc = np.median(lab[isf & inner], 0)
        if (~isf & obj).sum() >= 4: ac = np.median(lab[~isf & obj], 0)
    isf = split(); lb, _ = ndimage.label(isf); keep = np.unique(lb[inner & isf]); keep = keep[keep > 0]
    if len(keep) > 1:                                        # stray strokes (hatching, outlines) are not the feature
        sz = ndimage.sum(isf, lb, keep); keep = keep[sz >= 0.2 * sz.max()]
    m = np.isin(lb, keep)
    contrast = float(np.linalg.norm(fc - ac)); share = float((m & inner).sum() / max(inner.sum(), 1)); how = "drawing"
    gr = obj & ~isf & (np.linalg.norm(lab - ac, axis=2) < GROUND_TOL)
    if share < 0.08 or contrast < MIN_CONTRAST:              # nothing to follow in the drawing: keep the listed box
        m = inner & obj; how = "box"; gr = np.zeros_like(m)
    full = np.zeros((h, w), bool); full[Y0:Y1, X0:X1] = m; ground = np.zeros((h, w), bool); ground[Y0:Y1, X0:X1] = gr
    if full.any():                                           # colour from the half of its pixels most like the listed colour:
        px = L[full]; d = np.linalg.norm(px - _lab(f["colour"]), axis=1)   # outlines and anti-aliased edges do not grey it
        col = np.median(px[d <= np.median(d)], 0)
    else: col = fc
    return full, col, contrast, how, ground, ac

# ---------------------------------------------------------------- 3. rasterise + paint
KSUB = 8
def coverage(mask, shape):
    """exact share of each block cell covered by a panel mask (no blur: a thin line keeps its peak)"""
    m = resize(mask.astype(float), (shape[0] * KSUB, shape[1] * KSUB), order=0, anti_aliasing=False) > 0.5
    return m.reshape(shape[0], KSUB, shape[1], KSUB).mean((1, 3))

def ridge(c, lo=0.2):
    """cells a line thinner than a block runs through: coverage >= lo and a local maximum across the line. One block wide,
    so a thin beam is kept without fattening it and the surface between two beams stays visible."""
    p = np.pad(c, 1); L, Rr, U, Dn = p[1:-1, :-2], p[1:-1, 2:], p[:-2, 1:-1], p[2:, 1:-1]
    return (c >= lo) & (((c >= L) & (c > Rr)) | ((c >= U) & (c > Dn)))

def is_line(mask, ppb):
    """a line: narrower than THIN_BLOCKS blocks and at least three times longer than wide (beam, band, slit, whisker)"""
    if not mask.any(): return False
    th = 4 * ndimage.distance_transform_edt(mask)[mask].mean() / ppb; ys, xs = np.nonzero(mask)
    return bool(th < THIN_BLOCKS and max(np.ptp(ys), np.ptp(xs)) / ppb >= 3 * max(th, 0.25))

def rasterise(cov, thin):
    """feature cells of one view from the features' coverage maps [n, H, cols]. A feature claims the cells it covers most of;
    a LINE (narrower than ~1.5 blocks and elongated: beam, band, slit) also claims the cells its line runs through, one
    block wide. A cell goes to the claiming feature that covers most of it. A listed feature never ends up with no cell."""
    claim = np.stack([(c >= 0.5) | (ridge(c) if t else False) for c, t in zip(cov, thin)])
    win = np.where(claim, cov, -1.0).argmax(0); out = []
    for i in range(len(cov)):
        g = claim[i] & (win == i)
        if not g.any() and cov[i].max() > 0.01: g = np.zeros(cov[i].shape, bool); g[np.unravel_index(cov[i].argmax(), cov[i].shape)] = True
        out.append(g)
    return out

def surface(B, v):
    """first block each ray of view v hits: (hit, depth index). front/back: arrays [x, y]; right/left: arrays [y, z]"""
    ax = 2 if v in ("front", "back") else 0; n = B.shape[ax]; idx = np.arange(n).reshape([-1 if a == ax else 1 for a in range(3)])
    s = np.where(B, idx, -1).max(ax) if v in ("front", "right") else np.where(B, idx, n).min(ax)
    return B.any(ax), s

def to_object(tg, v, flips):
    """image cells (H rows top first, cols) -> (y, u) object cells, u = x for front/back and z for right/left"""
    H = tg.shape[0]; g = tg[H - 1 - np.arange(H)]
    if v == "right" or (v == "back" and not flips.get("back_flipped")) or (v == "left" and flips.get("left_flipped")): g = g[:, ::-1]
    return g

def spots(B, v, g):
    """block positions the cells g of view v show (cells whose ray hits nothing are skipped)"""
    hit, s = surface(B, v); ys, us = np.nonzero(g)
    if v in ("front", "back"): return [(int(u), int(y), int(s[u, y])) for y, u in zip(ys, us) if hit[u, y]]
    return [(int(s[y, u]), int(y), int(u)) for y, u in zip(ys, us) if hit[y, u]]

def place(B, blk, ids):
    """paint every listed feature on the block model (B, blk are modified in place) -> report list"""
    V, flips, feats = CTX["V"], CTX["flips"], CTX.get("feats") or []
    W, H, D = B.shape; ids_t, labs = v4b.block_table(); assert list(ids_t) == list(ids)
    if CFG.get("spires"):                                                # round 21 (v19/spire21.py): listed spires become one tapering column, before anything is painted
        import spire21; spire21.build(B, blk, ids, labs, V, flips, feats, CTX, sys.modules[__name__])
    jobs = []
    for v in V:
        if v == "top": continue
        idx = [i for i, f in enumerate(feats) if f["panel"] == v and not (CFG.get("spires") and f["kind"] == "spire")]
        if not idx: continue
        shape = (H, W if v in ("front", "back") else D); sn = [snap(V[v], feats[i]) for i in idx]; ppb = V[v]["mask"].shape[0] / H
        thin = [is_line(q[0], ppb) for q in sn]
        G = rasterise(np.stack([to_object(coverage(q[0], shape), v, flips) for q in sn]), thin)
        for i, (mask, col, contrast, how, ground, acol), g, t in zip(idx, sn, G, thin):
            gg = to_object(coverage(ground, shape) >= 0.5, v, flips)
            jobs.append(dict(i=i, view=v, g=g, gg=gg, col=col, acol=acol, contrast=contrast, how=how, thin=t, mirrored=False))
            if v == "right" and "left" not in V and feats[i]["kind"] not in NO_MIRROR:
                jobs.append(dict(i=i, view="left", g=g, gg=gg, col=col, acol=acol, contrast=contrast, how=how, thin=t, mirrored=True))
    jobs.sort(key=lambda j: -int(j["g"].sum()))                          # big first: small features end up on top
    own = np.full(B.shape, -1, int); rep = []; figure = {}; blk0 = blk.copy(); organic = bool(CTX.get("organic"))
    sil = {v: max(int(surface(B, v)[0].sum()), 1) for v in ("front", "back", "right", "left")}
    for j in jobs: figure[j["view"]] = figure.get(j["view"], False) | j["g"]
    dE = lambda b, c: float(np.linalg.norm(labs[b] - c))
    # who decides colour. Buildings: the drawing (their colour stage has no parts for most surfaces), so every feature with
    # real contrast is painted with its backdrop. Animals: the LLM parts own the masses (body, limbs, big markings), so only
    # small details are painted, without a backdrop, and a detail the model already shows keeps the model's block (its
    # cells look like the feature AND the surface around looks like the surround: the drawing's own test, on the blocks).
    for j in jobs:
        v = j["view"]; j["P"] = spots(B, v, j["g"]); j["Pg"] = spots(B, v, j["gg"] & ~figure[v])
        ring = spots(B, v, ndimage.binary_dilation(j["g"], np.ones((3, 3), bool)) & ~figure[v])
        fg = [blk0[p] for p in j["P"] if blk0[p] >= 0]; bg = [blk0[p] for p in (j["Pg"] or ring) if blk0[p] >= 0]
        like = [b for b in fg if dE(b, j["col"]) < dE(b, j["acol"])]
        bg_ok = np.mean([dE(b, j["acol"]) < dE(b, j["col"]) for b in bg]) if bg else 1.0
        j["skip"] = "low contrast" if j["contrast"] < MIN_CONTRAST else ("mass" if organic and j["g"].sum() > SMALL_SHARE * sil[v] else None)
        j["present"] = bool(organic and not j["skip"] and fg and len(like) >= 0.5 * len(fg) and bg_ok >= 0.5)
        j["keep_block"] = int(np.bincount(like).argmax()) if j["present"] else -1
        j["sb"] = int(np.bincount(bg).argmax()) if bg else -1
    # a missing feature carries its backdrop: where the drawn surface around it is far from the block the colour stage put
    # there (plaster between beams painted as wood), that surface takes the drawn colour. Figures are painted afterwards.
    for j in jobs:
        j["ground"] = 0
        if j["present"] or j["skip"] or organic: continue
        gb = int(np.linalg.norm(labs - j["acol"], axis=1).argmin())
        for p in j["Pg"]:
            if blk[p] >= 0 and dE(blk[p], j["acol"]) >= GROUND_REPAINT: blk[p] = gb; j["ground"] += 1
    for k, j in enumerate(jobs):
        if j["skip"]:
            j.update(k=k, wanted=int(j["g"].sum()), placed=0, block=None, around_block=None, bi=-1); continue
        if j["present"]: bi = j["keep_block"]; sb = j["sb"]
        else:
            ring = [blk[p] for p in spots(B, j["view"], ndimage.binary_dilation(j["g"], np.ones((3, 3), bool)) & ~figure[j["view"]]) if blk[p] >= 0]
            sb = int(np.bincount(ring).argmax()) if ring else -1
            d = np.linalg.norm(labs - j["col"], axis=1)
            if sb >= 0:                                                  # a drawn colour feature must stay visible on the model
                d = np.where(np.linalg.norm(labs - labs[sb], axis=1) >= MIN_BLOCK_CONTRAST, d, np.inf)
            bi = int(d.argmin())
        for p in j["P"]: blk[p] = bi; own[p] = k
        j.update(k=k, wanted=int(j["g"].sum()), placed=len(j["P"]), block=ids[bi], around_block=ids[sb] if sb >= 0 else None, bi=bi)
    if CFG.get("relief"):                                                # round 20 (v19/relief19.py): one block in, glass panes in windows
        import relief19; relief19.recess(B, blk, own, jobs, feats, CTX)
        if CFG.get("proud"): relief19.proud(B, blk, own, jobs, feats, ids, CTX)
    # optional recess: a window / door / opening goes one block in, whole or not at all, and only if no silhouette changes
    elif CFG["recess"]:
        step = {"front": (0, 0, -1), "back": (0, 0, 1), "right": (-1, 0, 0), "left": (1, 0, 0)}
        for j in jobs:
            f = feats[j["i"]]; j["recessed"] = 0
            if j["skip"] or f["relief"] != "recessed" or f["kind"] not in RECESS_KINDS: continue
            cand = [tuple(int(a) for a in p) for p in np.argwhere(own == j["k"])]; dx = step[j["view"]]
            go = [(p, tuple(int(a) for a in np.add(p, dx))) for p in cand]
            if not go or not all(all(0 <= q[a] < B.shape[a] for a in range(3)) and B[q] for _, q in go): continue
            B2 = B.copy()
            for p, _ in go: B2[p] = False
            if not all(B2[p[0], p[1], :].any() and B2[:, p[1], p[2]].any() and B2[p[0], :, p[2]].any() for p, _ in go): continue
            for p, q in go: B[p] = False; own[p] = -1; blk[q] = j["bi"]; own[q] = j["k"]; j["recessed"] += 1
    # 4. check: what does each view actually show
    for j in jobs:
        vis = sum(int(own[p] == j["k"]) for p in spots(B, j["view"], j["g"])); f = feats[j["i"]]
        status = ("flat" if j["skip"] == "low contrast" else "mass") if j["skip"] else ("missed" if vis == 0 else ("kept" if j["present"] else "landed"))
        rep.append(dict(name=f["name"], kind=f["kind"], panel=f["panel"], on=j["view"], mirrored=j["mirrored"], snap=j["how"], thin=bool(j["thin"]),
                        drawing_contrast=round(j["contrast"], 1), cells=j["wanted"], placed=j["placed"], visible=vis, block=j["block"],
                        around=j["around_block"], ground_repainted=j["ground"], recessed=j.get("recessed", 0), proud=j.get("proud", 0), status=status))
    return rep

# ---------------------------------------------------------------- hooks into the build
_vm = lib.view_masks
def _view_masks(V, W, H, D, R_):
    out = _vm(V, W, H, D, R_); CTX.update(V=V, flips=out[1], dims=(W, H, D)); return out
lib.view_masks = _view_masks
_bd = lib.block_dims
def _block_dims(V, organic):
    CTX["organic"] = bool(organic); return _bd(V, organic)
lib.block_dims = _block_dims
_si = B8.smooth_islands
def _smooth_islands(B, blk, ids, bpid, parts, max_island=2):
    out, ch = _si(B, blk, ids, bpid, parts, max_island)
    CTX["report"] = place(B, out, ids) if (CFG["features"] and CTX.get("feats")) else []
    return out, ch
B8.smooth_islands = _smooth_islands

def overlay(subject, views, feats):
    """debug picture per panel: listed boxes (magenta) and what they snapped to (green)"""
    od = f"{HERE}/cache/panels/{subject}"; os.makedirs(od, exist_ok=True)
    for v, p in views.items():
        if v == "top": continue
        V = lib.load_view(p); rgb = V["rgb"].astype(float).copy(); h, w = V["mask"].shape; boxes = []
        for f in feats:
            if f["panel"] != v: continue
            m, _, _, how, _, _ = snap(V, f); rgb[m] = 0.45 * rgb[m] + 0.55 * np.array([0, 230, 0] if how == "drawing" else [255, 160, 0])
            boxes.append(f["box"])
        im = Image.fromarray(rgb.astype(np.uint8)); d = ImageDraw.Draw(im)
        for b in boxes: d.rectangle([b[0] / 100 * w, b[1] / 100 * h, b[2] / 100 * w, b[3] / 100 * h], outline=(255, 0, 255))
        im.save(f"{od}/{v}_overlay.png")

def score(name, s, views, a0=None, rho=None, feats=None):
    CTX.clear(); CTX["feats"] = feats
    rep, stages, final, V, tr, st = h15.run(name, s, views, a0, rho); od = f"{HERE}/results/{name}__V8"
    A, _, _, _ = load(lib.SUBJECTS[s]["base"]); Bm, _, _, _ = load(f"{od}/model.json"); cl = rep["cleanliness"]; fr = CTX.get("report") or []
    json.dump(fr, open(f"{od}/features.json", "w"), indent=1)
    n = lambda k: sum(1 for x in fr if x["status"] == k)
    CTX.pop("V", None)
    return dict(dims=rep["dims"], thin_fair=frame_recall(V, st["clean"], rep["dims"])[0], match_own=final["thin"]["match"], iou=round(norm_iou(A, Bm)[0], 3),
                clean=cl["score"], blocks=rep["audit"]["blocks"], palette=rep["audit"]["palette"], glass=rep["audit"]["glass"], creaking=rep["audit"]["creaking_heart"],
                route=rep["route"]["route"], listed=len(feats or []), placements=len(fr), landed=n("landed"), kept=n("kept"), flat=n("flat"), mass=n("mass"), missed=n("missed"),
                recessed_blocks=sum(x["recessed"] for x in fr), model=os.path.relpath(f"{od}/model.json", E).replace("\\", "/"))
