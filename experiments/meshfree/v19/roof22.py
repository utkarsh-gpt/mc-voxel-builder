"""Round 22: pitched roofs (gable and hip) from the list's MASS lines.

Why: the outline hull cannot carve a pitched roof when anything else fills the gable's outline in that view (a tower, a
chimney, a lower roof behind it): the hull then has a flat top at ridge height and the roof colour lands on vertical walls.
The list now names pitched roofs (mass18.ROOF_PROMPT: gable_roof, hip_roof, one line per roof per panel). Rules, fixed
before any build was scored:
  1. which panel shows the gable end: the panel whose box has the smaller share of roof-coloured object pixels (an end is
     mostly wall; a porch gable stands in front of a wall, so its outline alone cannot tell). A roof listed in one panel
     only shows its end there when its outline narrows (top-quarter width / bottom-quarter width below TRI) or its roof
     colour share is below SHARE_END. A hip roof has its ridge along the panel where it is wider at the top.
  2. across the ridge (u): the end panel's box gives the span, the ridge sits at the box's apex (the middle of the object
     pixels in its top tenth). Along the ridge (o): the side panel's box, else the hull's extent at the eave row. When both
     panels are drawn, the length is carried on TOWARD THE DRAWN GABLE END ONLY over the hull's columns (within the middle
     half of the span) whose top is about ridge high: a tower in front of the roof in the side panel hides that end.
  2b. (round 22b) a roof drawn only from its sloping side: across the ridge, the hull's run at the eave row nearest that
     panel's viewer (median over the roof's length; a run behind a courtyard is another range), at most 2 x PITCH x rise
     deep (no roof flatter than 30 degrees), its near edge kept. Round 22 took the hull's whole piece at the eave row and
     carried the length on both ways: on University College, whose hull is flat at ridge height everywhere, one gable
     spread over the whole depth and a rear hip cut 14k cells.
     Heights: eave = box bottom, ridge = box top; the side panel's roof colour (mass18.snap_box) refines both when found.
  3. the roof surface: height above the eave rises with the distance from the eave line, in half blocks (slabs at the half
     steps), gable: across the ridge only; hip: also from the two ends, at the same pitch. Watertight like the tier roof
     (a column reaches down to one half step above its lowest neighbour).
  4. carve only, never add over open ground: cells above the surface inside the roof's plan (one block of margin) go;
     the surface is built only on columns where the hull stands at the eave row. A column of the plan that rises more than
     one block above the ridge is something taller standing there (a tower, a chimney): it is left whole. Cells another
     part owns are never touched.
  5. the side panel's roof-coloured pixels claim their rays: hull cells nearer that viewer than the roof's first cell go
     (mass18.explained rule (a), as for domes): the outline of a tower or chimney beside the roof, extruded along the
     roof, is not there when the side drawing shows the roof on those rays.
     5b. the side no drawing gives (left, when only front and right are drawn) is the given side mirrored, for this claim
     only, and the cut never empties a ray of the front outline (see unseen()).
  6. the surface cells are the roof's part (its colour: the roof colour measured on the side panel, else the listed one);
     the cells under it (gable walls, the attic) stay hull and take the drawings' colours.
"""
import os
import numpy as np
from scipy import ndimage

TRI = 0.6          # top/bottom width ratio under which a box shows a triangle (a gable end)
PAD = 1.0          # blocks of margin around the roof's plan in which the hull above the surface is cut
SHARE_END = 0.35   # a gable listed in one panel only shows its end there when less of its box than this has the roof colour
PITCH = 1.732      # 1 / tan(30 deg): a roof's half depth is at most this many times its rise (round 22b)
TALL = 1           # blocks above the ridge from which a column is something else standing there
TYPES = ("gable_roof", "hip_roof")


def _ratio(V, box):
    """object width in the top quarter of the box's rows / in its bottom quarter (1 = rectangle, ~0.25 = triangle)"""
    m = V["mask"]; h, w = m.shape; x0, y0, x1, y1 = box
    a, b = int(x0 / 100 * w), max(int(x0 / 100 * w) + 1, int(np.ceil(x1 / 100 * w))); r0, r1 = int(y0 / 100 * h), max(int(y0 / 100 * h) + 4, int(np.ceil(y1 / 100 * h)))
    sub = m[r0:r1, a:b]; n = sub.shape[0]; q = max(1, n // 4)
    top, bot = sub[:q].sum(1).mean(), sub[-q:].sum(1).mean()
    return float(top / max(bot, 1.0)), sub


def _share(M, V, ln):
    """share of the object pixels in the line's box that have the roof's colour (a gable end is mostly wall)"""
    m = V["mask"]; h, w = m.shape; x0, y0, x1, y1 = ln["box"]
    a, b, r0, r1 = int(x0 / 100 * w), max(int(x0 / 100 * w) + 1, int(np.ceil(x1 / 100 * w))), int(y0 / 100 * h), max(int(y0 / 100 * h) + 1, int(np.ceil(y1 / 100 * h)))
    mk, _, _ = M.part_mask(V, ln["box"], ln["colour"], 0.0)
    return float(mk[r0:r1, a:b].sum() / max(m[r0:r1, a:b].sum(), 1))


def _near_run(col, hi):
    """(start, end) of the run of True in a 1-D column nearest its high end (hi) or its low end, else None"""
    idx = np.nonzero(col)[0]
    if not len(idx): return None
    cuts = np.nonzero(np.diff(idx) > 1)[0]; starts = np.r_[idx[0], idx[cuts + 1]]; ends = np.r_[idx[cuts], idx[-1]] + 1
    j = -1 if hi else 0
    return float(starts[j]), float(ends[j])


def _apex(V, box):
    """the box's apex column as a share of the panel width: middle of the object pixels in the top tenth of its rows"""
    r, sub = _ratio(V, box); n = max(1, sub.shape[0] // 10); cols = np.nonzero(sub[:n].any(0))[0]
    x0, x1 = box[0], box[2]
    if not len(cols): return (x0 + x1) / 2
    return x0 + (cols.min() + cols.max() + 1) / 2 / sub.shape[1] * (x1 - x0)


def build(M, B, own, sh, k, it, V, flips):
    """M: the mass18 module. -> stats dict (with lab, how, other) or a string saying why not"""
    lines = [q for q in (it["prim"], it["side"]) if q is not None and q["panel"] in V]
    if not lines: return "panel not used"
    rat = {q["panel"]: _ratio(V[q["panel"]], q["box"])[0] for q in lines}
    hip = it["type"] == "hip_roof"
    shr = {q["panel"]: _share(M, V[q["panel"]], q) for q in lines}
    if len(lines) == 2:                                           # rule 1
        a, b = lines; end = (a if rat[a["panel"]] > rat[b["panel"]] else b) if hip else (a if shr[a["panel"]] < shr[b["panel"]] else b)
        side = b if end is a else a
    elif rat[lines[0]["panel"]] < TRI or (not hip and shr[lines[0]["panel"]] < SHARE_END): end, side = lines[0], None
    else: end, side = None, lines[0]
    ref = end or side; along_x = ref["panel"] in ("front", "back")
    if end is None: along_x = not along_x                         # u runs across the ridge: along the end panel
    A, O, S = (B, own, sh) if along_x else (B.transpose(2, 1, 0), own.transpose(2, 1, 0), sh.transpose(2, 1, 0))
    N, H, No = A.shape

    def span(ln, n):                                              # a line's box along its own panel, in object blocks
        a, b = ln["box"][0] / 100 * n, ln["box"][2] / 100 * n
        return (n - b, n - a) if M.flipped(ln["panel"], flips) else (a, b)

    def rows(ln): return H * (1 - ln["box"][3] / 100), H * (1 - ln["box"][1] / 100)
    ye_f, yr_f = rows(ref); lab, how = M.F17._lab(ref["colour"]), "listed"
    if side is not None:                                          # rule 2: the roof colour on the sloping side refines the heights
        sb, lab, how = M.snap_box(V[side["panel"]], side)
        if how == "colour": ye_f, yr_f = H * (1 - sb[3] / 100), H * (1 - sb[1] / 100)
    ye = int(np.floor(ye_f)); yr = float(yr_f)
    if yr - ye < 1.5 or ye < 1: return "too small on the grid"
    if end is not None:
        ua, ub = span(end, N); ap = _apex(V[end["panel"]], end["box"]) / 100 * N; uc = N - ap if M.flipped(end["panel"], flips) else ap
    else: ua = ub = uc = None
    if side is not None: oa, ob = span(side, No); other = f"{side['panel']} panel"
    else: oa = ob = None; other = "hull extent"
    eave = A[:, ye, :]                                            # the hull at the eave row gives what the panels do not
    U, Oo = np.meshgrid(np.arange(N) + 0.5, np.arange(No) + 0.5, indexing="ij")
    capped = False
    if ua is None:                                                # rule 2b (round 22b): only the sloping side is drawn
        hi = side["panel"] in ("front", "right")                  # that side's viewer looks from the high end of u
        runs = []
        for o in range(max(0, int(oa)), min(No, int(np.ceil(ob)))):
            r = _near_run(eave[:, o], hi)
            if r: runs.append(r)
        if not runs: return "no hull at the eave row"
        ua, ub = float(np.median([r[0] for r in runs])), float(np.median([r[1] for r in runs]))
        deep = 2 * PITCH * (yr - ye)                              # no roof is flatter than 30 degrees: deeper runs are other parts
        if ub - ua > deep: capped = True; ua, ub = (ub - deep, ub) if hi else (ua, ua + deep)
        uc = (ua + ub) / 2
    if oa is None:
        win = (U > ua - PAD) & (U < ub + PAD)
        c = M._centre_comp(eave & win, (ua + ub) / 2, No / 2)
        if c is None: return "no hull at the eave row"
        io = np.nonzero(c.any(0))[0]; oa, ob = float(io.min()), float(io.max() + 1)
    hu = max(uc - ua, ub - uc)
    top = np.full((N, No), -1)                                    # the hull's highest cell per column
    has = A.any(1); top[has] = H - 1 - np.argmax(A[:, ::-1, :], axis=1)[has]
    ext = (top >= yr - 1.5) & (top <= yr + TALL) & (np.abs(U - uc) <= hu / 2)   # rule 2: the ridge runs on where the hull is about ridge high
    lb, n = ndimage.label(ext); o0, o1 = oa, ob
    if end is not None and side is not None:                      # only toward the drawn gable end: the side panel may hide that end behind a tower
        to_hi = end["panel"] in ("front", "right")
        for i in set(np.unique(lb[ext & (Oo > oa) & (Oo < ob)])) - {0}:
            io = np.nonzero((lb == i).any(0))[0]
            if to_hi: ob = max(ob, float(io.max() + 1))
            else: oa = min(oa, float(io.min()))
    ho = (ob - oa) / 2; oc = (oa + ob) / 2
    if side is not None and how == "colour":                      # the sloping side's roof colour: what stands nearer that viewer than the roof is not there
        mk, _, _ = M.part_mask(V[side["panel"]], side["box"], side["colour"], 0.0); px = M.CTX.setdefault("roof_px", {})
        px[side["panel"]] = px.get(side["panel"], np.zeros_like(mk)) | mk
    if hu < 1.5 or ob - oa < 2: return "too small on the grid"
    du, do = np.abs(U - uc), np.abs(Oo - oc)
    plan = (U > ua - PAD) & (U < ub + PAD) & (Oo > oa - PAD) & (Oo < ob + PAD)
    s0 = 2 * ye; R2 = int(round(2 * (yr - ye)))                   # rule 3, in half blocks
    f = np.clip((hu - du) / hu, 0, 1)
    if hip: f = np.minimum(f, np.clip((ho - do) / hu, 0, 1))
    hh = s0 + np.clip(np.floor(f * R2), 0, R2 - 1).astype(int)
    tall = top > yr + TALL
    if tall.any():                                                # rule 4: a taller thing standing in the plan keeps its column (and a ring of one)
        tall = ndimage.binary_dilation(tall & plan, iterations=1)
    free = O < 0; cut = 0
    keep = plan & ~tall
    for y in range(ye, H):
        gone = A[:, y, :] & keep & free[:, y, :] & (2 * y > hh)  # the whole cell above the surface (a half cell becomes a slab below)
        cut += int(gone.sum()); A[:, y, :] &= ~gone
    sheet = keep & eave & (U > ua) & (U < ub) & (Oo > oa) & (Oo < ob)
    if not sheet.any(): return "no hull under the roof"
    big = np.where(sheet, hh, 10 ** 6); pad = np.pad(big, 1, constant_values=10 ** 6)
    nb = np.minimum.reduce([pad[:-2, 1:-1], pad[2:, 1:-1], pad[1:-1, :-2], pad[1:-1, 2:]]); low = np.minimum(hh, np.where(nb < 10 ** 6, nb + 1, hh))
    add = slabs = 0
    for u, o in zip(*np.nonzero(sheet)):
        hs = set(range(int(low[u, o]), int(hh[u, o]) + 1))
        for y in sorted({q // 2 for q in hs}):
            if y >= H or O[u, y, o] >= 0: continue
            lo, hi = 2 * y in hs, 2 * y + 1 in hs
            A[u, y, o] = True; O[u, y, o] = k; S[u, y, o] = 0 if (lo and hi) else (1 if lo else 2); add += 1; slabs += int(not (lo and hi))
    return dict(rows=[int(ye), int(np.ceil(yr)) - 1], ridge="along z" if along_x else "along x", span_u=[round(float(ua), 1), round(float(ub), 1)],
                span_o=[round(float(oa), 1), round(float(ob), 1)], capped=capped, drawn_o=[round(float(o0), 1), round(float(o1), 1)], ends={q["panel"]: [round(rat[q["panel"]], 2), round(shr[q["panel"]], 2)] for q in lines}, end=end["panel"] if end else None,
                hull_cut=cut, cells=add, slabs=slabs, tall_cols=int(tall.sum()), other=other, lab=lab, how=how)


def unseen(M, B, own, cm, flips):
    """rule 5b: a side panel no drawing gives is the opposite side's drawing mirrored (as mirror_unseen does for colour), for
    the roof claim only: cells nearer that viewer than the roof's first cell go, except where that would empty a ray of
    the front / back outline (the given drawings' outlines are never broken)"""
    px = M.CTX.get("roof_px") or {}; out = np.zeros_like(B)
    if not ({"front", "back"} & set(cm)): return out
    owned = own >= 0; W, H, D = B.shape
    for seen, v in (("right", "left"), ("left", "right")):
        if v in cm or seen not in px: continue
        g = M.claim_grid(px[seen][:, ::-1], v, dict(flips, left_flipped=False), D, H) >= 0.5   # mirrored: the unseen side as an unflipped panel
        cc = np.broadcast_to(g.T[None, :, :], B.shape); a = owned if v == "left" else owned[::-1]
        before = (np.cumsum(a, 0) - a) > 0; before = before if v == "left" else before[::-1]
        out |= B & ~owned & cc & ~before & owned.any(0, keepdims=True)
    if out.any():                                                 # the front / back outline: a ray (x, y) the cut would empty keeps its cells
        empty = B.any(2) & ~(B & ~out).any(2); out &= ~empty[:, :, None]
    M.CTX["roof_unseen"] = int(out.sum()); return out


def install(M):
    """route the two pitched-roof types to build(); every other type keeps mass18.build_tier"""
    if getattr(M, "_roof22", False): return
    bt = M.build_tier
    def build_tier(B, own, sh, k, it, V, flips):
        if it["type"] not in TYPES: return bt(B, own, sh, k, it, V, flips)
        return "roof step off (N22_NOBUILD)" if os.environ.get("N22_NOBUILD") else build(M, B, own, sh, k, it, V, flips)
    am, ex = M.apply_masses, M.explained
    def apply_masses(B):
        M.CTX["roof_px"] = {}; return am(B)
    def explained(B, own, cm, flips, rounds=(), caps=None):
        caps = dict(caps or {})
        for v, m in (M.CTX.get("roof_px") or {}).items():
            if v in cm: caps[v] = (caps[v] | m) if v in caps else m
        kill = ex(B, own, cm, flips, rounds, caps)
        if os.environ.get("N22_NOBUILD"): return kill
        return kill | unseen(M, B & ~kill, own, cm, flips)
    M.build_tier, M.apply_masses, M.explained = build_tier, apply_masses, explained; M._roof22 = True
