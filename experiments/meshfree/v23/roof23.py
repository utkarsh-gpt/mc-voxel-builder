"""Round 23, Track A rules 2-4: pitched roofs read from the TOP PLAN when the build uses one (roof22.build, extended).

Why: the elevations cannot show where a ridge runs or where a roof hips; the plan draws every ridge and hip as a line. And
roof22 rule 4 keeps every column that rises above the ridge ("a tower, a chimney"), but on a two-view hull those columns
are often only the outline of a tower or chimney extruded across the roof (St James' tower-wide block at the back;
University College's hull is flat at pavilion height, so its wing gables cut 16 cells and kept 718 tall columns).

Plan reading (only when the build uses the plan, i.e. V has "top"; same registration as the hull: the cropped plan resized
to (D, W), orientation from lib.view_masks' vote):
  - line map: a plan pixel is a drawn line when its Lab colour differs from the median of its neighbourhood (LINE_WIN
    blocks) by more than LINE_DE. Per block: the share of its pixels that are line.
  - faces: plan cells inside the plan outline away from line blocks (line share >= RIDGE_MIN, rule 7, thickened by one
    block so diagonal hip lines do not leak); connected (4-neighbour) faces = the areas between lines (a face taken as
    this roof's gets its one-block rim back).
  - colour per block: the plan colour with line pixels replaced by their neighbourhood median.
Rules (fixed before any build was scored):
  7. ridge from the plan: inside the roof's box (u across the ridge, o along it), the line profile across u (mean line
     share over the middle 60% of the length) is searched within the middle half of the span; its peak u* is the drawn
     ridge when it is at least RIDGE_MIN = RIDGE_K x the plan's typical line strength (90th percentile of the line share
     inside the plan: a one-pixel line covers 1/3 of a block at 3 px per block, 1/5 at 5). The ridge then sits at u* (instead of the end panel's apex or the box middle),
     and each slope keeps the roof's rise over its own half (an off-centre ridge gives two pitches).
     Lines within EAVE_OFF blocks of the plan's outline (its eaves, courtyard edges) are not ridge candidates, and a hip
     roof whose box is within SQUARE of square is a pyramid: no ridge is read for it (round 22's hip is built).
     Orientation: when the profile ALONG the ridge (lines running across u) peaks higher than RIDGE_MIN and more than
     SWAP x the across-profile's peak, the plan says the ridge runs the other way: u and o swap for the surface.
  8. hip or gable from the plan: along the drawn ridge, the run of line blocks (gaps of one block closed) that holds the
     ridge's middle. An end of the roof the run stops more than HIP_GAP blocks short of is hipped (the surface falls from
     the ridge's end to that end of the box), an end it reaches is a gable. This replaces the list's gable/hip type.
     No drawn ridge found: the roof is built as in round 22.
  9. tall columns (roof22 rule 4): a column rising more than TALL above the ridge is kept whole only when the plan draws
     something else there: outside the plan outline, a plan colour more than TALL_DE from the roof's own plan colour (the
     median over its faces), or a face of the plan that is not this roof's. This roof's faces are the plan faces that touch
     the drawn ridge line (rule 7), run along at least half of it, are at least ELONG times longer along the ridge than
     across (a slope face; a square face the ridge line meets is a tower top) and lie at least half inside the roof's box
     (a face that is mostly outside is another roof's, e.g. the nave's face seen from the porch). Without a drawn ridge: as round 22 (kept).
     9b. a tall column on this roof's faces but outside its box (the plan's roof face carries on past the box) is cut
     too, down to the eave row (the surface beyond the box's edge): St James' front chimney outline extruded along the
     tower's depth stood there as a tower-wide block.
 10. truncated hips (guard for tall pavilions): a hip roof listed in BOTH panels whose two outlines are flat-topped
     (top-quarter width / bottom-quarter width >= TRUNC; one trapezoid alone is just a hip seen from its long side) is built flat at the ridge height over that share of its span and its length (the
     smaller ratio, at most TRUNC_MAX), the slopes running from the eaves to the flat top: a mansard-like pavilion as drawn,
     not a pyramid whose slopes read as stepped ramps. This rule does not need the plan.
(Optional items of the brief not done: eave overhang, stairs for 45-degree slopes; see NOTES.md round 23.)"""
import os
import numpy as np
from scipy import ndimage
from skimage import color as skc
from skimage.transform import resize
import roof22
from roof22 import _ratio, _share, _near_run, _apex, TRI, PAD, SHARE_END, PITCH, TALL, TYPES

LINE_DE = 15.0     # plan pixel differs from its neighbourhood median by more than this: a drawn line
LINE_WIN = 2.0     # neighbourhood window, in blocks
RIDGE_K = 0.5      # a ridge candidate needs a mean line share of RIDGE_K x the plan's typical line strength (p90 of the share inside it)
SWAP = 1.5         # lines along u must beat lines along o by this factor to turn the ridge
EAVE_OFF = 1.5     # blocks: lines this near the plan's outline are its eaves, not ridges
SQUARE = 1.3       # a hip roof whose box is within this aspect of square is a pyramid (no ridge read from the plan)
ELONG = 2.0        # a roof slope face runs along its ridge at least this many times its extent across
HIP_GAP = 2.0      # blocks: a drawn ridge stopping this far short of an end hips that end
TALL_DE = 20.0     # plan colour this far from the roof's plan colour = something else stands there
TRUNC = 0.4        # hip outlines at least this flat-topped are truncated hips
TRUNC_MAX = 0.7
LOG = []
_PC = {}


def plan_maps(V, flips, W, D):
    """-> (line share, Lab colour, inside-outline) on the [z, x] block grid of the hull, or None"""
    t = V.get("top")
    if t is None: return None
    key = (id(t), W, D, (flips or {}).get("top_orient", 0))
    if key in _PC: return _PC[key]
    m = t["mask"]; lab = skc.rgb2lab(np.clip(t["rgb"][..., :3].astype(float) / 255, 0, 1)); h, w = m.shape
    win = max(3, int(round(LINE_WIN * 0.5 * (w / W + h / D))) | 1)
    med = np.stack([ndimage.median_filter(lab[..., c], size=win, mode="nearest") for c in range(3)], -1)
    line = m & (np.linalg.norm(lab - med, axis=-1) > LINE_DE)
    clean = np.where(line[..., None], med, lab)
    share = resize(line.astype(float), (D, W), order=1, anti_aliasing=True)
    col = resize(clean, (D, W, 3), order=1, anti_aliasing=True)
    ins = resize(m.astype(float), (D, W), order=1, anti_aliasing=True) >= 0.5
    k = (flips or {}).get("top_orient", 0); f = lambda a: (a, a[::-1], a[:, ::-1], a[::-1, ::-1])[k]
    _PC[key] = (f(share), f(col), f(ins)); return _PC[key]


def build(M, B, own, sh, k, it, V, flips):
    """roof22.build with rules 7-10. M: the mass18 module."""
    lines = [q for q in (it["prim"], it["side"]) if q is not None and q["panel"] in V and q["panel"] != "top"]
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
    if end is None: along_x = not along_x
    A, O, S = (B, own, sh) if along_x else (B.transpose(2, 1, 0), own.transpose(2, 1, 0), sh.transpose(2, 1, 0))
    N, H, No = A.shape

    def span(ln, n):
        a, b = ln["box"][0] / 100 * n, ln["box"][2] / 100 * n
        return (n - b, n - a) if M.flipped(ln["panel"], flips) else (a, b)

    def rows(ln): return H * (1 - ln["box"][3] / 100), H * (1 - ln["box"][1] / 100)
    ye_f, yr_f = rows(ref); lab, how = M.F17._lab(ref["colour"]), "listed"
    if side is not None:
        sb, lab, how = M.snap_box(V[side["panel"]], side)
        if how == "colour": ye_f, yr_f = H * (1 - sb[3] / 100), H * (1 - sb[1] / 100)
    ye = int(np.floor(ye_f)); yr = float(yr_f)
    if yr - ye < 1.5 or ye < 1: return "too small on the grid"
    if end is not None:
        ua, ub = span(end, N); ap = _apex(V[end["panel"]], end["box"]) / 100 * N; uc = N - ap if M.flipped(end["panel"], flips) else ap
    else: ua = ub = uc = None
    if side is not None: oa, ob = span(side, No); other = f"{side['panel']} panel"
    else: oa = ob = None; other = "hull extent"
    eave = A[:, ye, :]
    U, Oo = np.meshgrid(np.arange(N) + 0.5, np.arange(No) + 0.5, indexing="ij")
    capped = False
    if ua is None:
        hi = side["panel"] in ("front", "right")
        runs = []
        for o in range(max(0, int(oa)), min(No, int(np.ceil(ob)))):
            r = _near_run(eave[:, o], hi)
            if r: runs.append(r)
        if not runs: return "no hull at the eave row"
        ua, ub = float(np.median([r[0] for r in runs])), float(np.median([r[1] for r in runs]))
        deep = 2 * PITCH * (yr - ye)
        if ub - ua > deep: capped = True; ua, ub = (ub - deep, ub) if hi else (ua, ua + deep)
        uc = (ua + ub) / 2
    if oa is None:
        win = (U > ua - PAD) & (U < ub + PAD)
        c = M._centre_comp(eave & win, (ua + ub) / 2, No / 2)
        if c is None: return "no hull at the eave row"
        io = np.nonzero(c.any(0))[0]; oa, ob = float(io.min()), float(io.max() + 1)
    hu = max(uc - ua, ub - uc)
    top = np.full((N, No), -1)
    has = A.any(1); top[has] = H - 1 - np.argmax(A[:, ::-1, :], axis=1)[has]
    ext = (top >= yr - 1.5) & (top <= yr + TALL) & (np.abs(U - uc) <= hu / 2)
    lb, n = ndimage.label(ext); o0, o1 = oa, ob
    if end is not None and side is not None:
        to_hi = end["panel"] in ("front", "right")
        for i in set(np.unique(lb[ext & (Oo > oa) & (Oo < ob)])) - {0}:
            io = np.nonzero((lb == i).any(0))[0]
            if to_hi: ob = max(ob, float(io.max() + 1))
            else: oa = min(oa, float(io.min()))
    ho = (ob - oa) / 2; oc = (oa + ob) / 2
    if side is not None and how == "colour":
        mk, _, _ = M.part_mask(V[side["panel"]], side["box"], side["colour"], 0.0); px = M.CTX.setdefault("roof_px", {})
        px[side["panel"]] = px.get(side["panel"], np.zeros_like(mk)) | mk
    if hu < 1.5 or ob - oa < 2: return "too small on the grid"
    plan = (U > ua - PAD) & (U < ub + PAD) & (Oo > oa - PAD) & (Oo < ob + PAD)
    s0 = 2 * ye; R2 = int(round(2 * (yr - ye)))
    tall = top > yr + TALL

    # ---- round 23 rules 7-10
    info = dict(plan="not used")
    W_, _, D_ = B.shape; pm = plan_maps(V, flips, W_, D_) if os.environ.get("N23_A") else None
    across, along = U, Oo; a0, a1, cc, l0, l1 = ua, ub, uc, oa, ob          # surface frame: 'across' the ridge, 'along' it
    hip_lo = hip_hi = hip                                                     # round 22: a hip falls at both ends
    ridge_mask = None
    if pm is not None:
        share, pcol, ins = [np.swapaxes(g, 0, 1) if along_x else g for g in (pm[0], pm[1], pm[2])]    # -> [u, o]
        info = dict(plan="used"); RIDGE_MIN = RIDGE_K * float(np.percentile(share[ins], 90)) if ins.any() else 1.0; info["ridge_min"] = round(RIDGE_MIN, 3)
        ia0, ia1 = max(0, int(np.floor(uc - hu / 2))), min(N, int(np.ceil(uc + hu / 2)))
        ib0, ib1 = max(0, int(oa + 0.2 * (ob - oa))), min(No, int(np.ceil(ob - 0.2 * (ob - oa))))
        ja0, ja1 = max(0, int(np.floor(oc - ho / 2))), min(No, int(np.ceil(oc + ho / 2)))
        jb0, jb1 = max(0, int(ua + 0.2 * (ub - ua))), min(N, int(np.ceil(ub - 0.2 * (ub - ua))))
        sr = share * (ndimage.distance_transform_edt(ins) > EAVE_OFF)              # the plan's outline is the eave, not a ridge
        square = hip and 1 / SQUARE <= (ob - oa) / max(ub - ua, 1e-6) <= SQUARE      # a square hip is a pyramid: no ridge line to read
        P = sr[ia0:ia1, ib0:ib1].mean(1) if ia1 > ia0 and ib1 > ib0 else np.zeros(0)
        Q = sr[jb0:jb1, ja0:ja1].mean(0) if ja1 > ja0 and jb1 > jb0 else np.zeros(0)
        pk = float(P.max()) if len(P) else 0.0; qk = float(Q.max()) if len(Q) else 0.0
        info.update(ridge_peak=round(pk, 2), cross_peak=round(qk, 2))
        if square: pk = qk = 0.0; info["square_hip"] = True
        turn = qk >= RIDGE_MIN and qk > SWAP * pk
        if turn:                                                              # rule 7: the plan's ridge runs along u
            across, along = Oo, U; a0, a1, l0, l1 = oa, ob, ua, ub; cc = ja0 + int(Q.argmax()) + 0.5; info["turned"] = True
            band = share[max(0, int(l0)):int(np.ceil(l1)), max(0, int(cc) - 1):int(cc) + 2].max(1); r_off = max(0, int(l0))
        elif pk >= RIDGE_MIN:
            cc = ia0 + int(P.argmax()) + 0.5
            band = share[max(0, int(cc) - 1):int(cc) + 2, max(0, int(l0)):int(np.ceil(l1))].max(0); r_off = max(0, int(l0))
        else: band = None
        if band is not None:                                                  # rule 8: hip or gable from the drawn ridge's run
            on = ndimage.binary_closing(band >= RIDGE_MIN, np.ones(3)) | (band >= RIDGE_MIN)
            mid = int(np.clip((l0 + l1) / 2 - r_off, 0, len(on) - 1))
            lbr, _ = ndimage.label(on); j = lbr[mid] if lbr[mid] else (lbr[np.nonzero(on)[0][np.argmin(np.abs(np.nonzero(on)[0] - mid))]] if on.any() else 0)
            if j:
                idx = np.nonzero(lbr == j)[0]; ra, rb = r_off + idx.min(), r_off + idx.max() + 1
                hip_lo, hip_hi = ra - l0 > HIP_GAP, l1 - rb > HIP_GAP; info.update(ridge=round(float(cc), 1), ridge_run=[int(ra), int(rb)], hip_ends=[bool(hip_lo), bool(hip_hi)])
                ra_, rb_ = ra, rb
                # rule 9: this roof's faces touch the drawn ridge and run along half of it; tall columns on them are cut
                lines_ = ndimage.binary_dilation(share >= RIDGE_MIN, np.ones((3, 3)))     # lines thickened by a block: no leaks through diagonal gaps
                face = ins & ~lines_; fl, nf = ndimage.label(face)
                rl = np.zeros_like(face)
                if turn: rl[max(0, int(ra)):int(rb), max(0, int(cc) - 1):int(cc) + 2] = True
                else: rl[max(0, int(cc) - 1):int(cc) + 2, max(0, int(ra)):int(rb)] = True
                near = ndimage.binary_dilation(rl, iterations=2)
                mine = np.zeros_like(face)
                for f_ in set(np.unique(fl[near & face])) - {0}:
                    g = fl == f_; ext_ = np.nonzero(g.any(1 if turn else 0))[0]; exa = np.nonzero(g.any(0 if turn else 1))[0]
                    lo_, ac_ = (ext_.max() + 1 - ext_.min(), exa.max() + 1 - exa.min()) if len(ext_) else (0, 1)
                    if lo_ >= 0.5 * (rb - ra) and lo_ >= ELONG * ac_ and (g & plan).sum() >= 0.5 * g.sum(): mine |= g
                info["faces"] = [[int(f_), int((fl == f_).sum()), int(((fl == f_) & plan).sum())] for f_ in sorted(set(np.unique(fl[near & face])) - {0})][:8]
                if os.environ.get("N23_DEBUG"): np.savez(f"{__import__('tempfile').gettempdir()}/r23_{it.get('id')}_f.npz", share=share, ins=ins, fl=fl, plan=plan, tall=tall, rl=rl, mine=mine)
                if mine.any():
                    mine = ndimage.binary_dilation(mine, iterations=1) & ins & ~(fl > 0) | mine        # give back the thickened line's block
                    rc = np.median(pcol[mine & plan], 0) if (mine & plan).any() else np.median(pcol[mine], 0)
                    other_c = np.linalg.norm(pcol - rc, axis=-1) > TALL_DE
                    keep_tall = tall & (~ins | other_c | ~mine)
                    ext_cut = tall & mine & ~other_c & ~plan                  # rule 9b: the same faces outside the box (cut to the eave)
                    plan = plan | ext_cut; info["tall_cut_outside"] = int(ext_cut.sum())
                    info.update(tall_cut=int((tall & plan & ~keep_tall).sum()), tall_kept=int((keep_tall & plan).sum())); tall = keep_tall
                    if os.environ.get("N23_DEBUG"): np.savez(f"{__import__('tempfile').gettempdir()}/r23_{it.get('id')}.npz", share=share, ins=ins, tall=tall, keep=keep_tall, mine=mine, plan=plan, fl=fl, other=other_c, top=top)
                ridge_mask = True
            else: info["ridge"] = "no run"
        else: info["ridge"] = "none drawn"
    # rule 3 surface, with rules 7/8/10: per-slope half spans, hip ends from the plan, truncated hips
    left, right = max(cc - a0, 0.5), max(a1 - cc, 0.5)
    d = across - cc; f = np.clip(np.where(d < 0, 1 + d / left, 1 - d / right), 0, 1)
    trunc = None
    if hip:
        tr = [rat[q["panel"]] for q in lines]
        if len(tr) == 2 and min(tr) >= TRUNC: trunc = min(min(tr), TRUNC_MAX)
    if trunc: f = np.clip(f / (1 - trunc), 0, 1)
    if ridge_mask:                                                           # hip ends where the drawn ridge stops short
        if hip_lo: f = np.minimum(f, np.clip((along - l0) / max(ra_ - l0, 0.5), 0, 1))
        if hip_hi: f = np.minimum(f, np.clip((l1 - along) / max(l1 - rb_, 0.5), 0, 1))
    elif hip:
        hl = (l1 - l0) / 2; lc = (l0 + l1) / 2; fo = np.clip((hl - np.abs(along - lc)) / max(max(left, right), 0.5), 0, 1)
        if trunc: fo = np.clip(fo / (1 - trunc), 0, 1)
        f = np.minimum(f, fo)
    hh = s0 + np.clip(np.floor(f * R2), 0, R2 - 1).astype(int)
    if tall.any(): tall = ndimage.binary_dilation(tall & plan, iterations=1)
    free = O < 0; cut = 0
    keep = plan & ~tall
    for y in range(ye, H):
        gone = A[:, y, :] & keep & free[:, y, :] & (2 * y > hh)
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
            lo, hi_ = 2 * y in hs, 2 * y + 1 in hs
            A[u, y, o] = True; O[u, y, o] = k; S[u, y, o] = 0 if (lo and hi_) else (1 if lo else 2); add += 1; slabs += int(not (lo and hi_))
    if trunc: info["truncated"] = round(float(trunc), 2)
    r = dict(rows=[int(ye), int(np.ceil(yr)) - 1], ridge="along z" if along_x else "along x", span_u=[round(float(ua), 1), round(float(ub), 1)],
             span_o=[round(float(oa), 1), round(float(ob), 1)], capped=capped, drawn_o=[round(float(o0), 1), round(float(o1), 1)], ends={q["panel"]: [round(rat[q["panel"]], 2), round(shr[q["panel"]], 2)] for q in lines}, end=end["panel"] if end else None,
             hull_cut=cut, cells=add, slabs=slabs, tall_cols=int(tall.sum()), other=other, lab=lab, how=how, r23=info)
    LOG.append(dict(id=it.get("id"), **{q: v for q, v in r.items() if q != "lab"})); return r


def install(roof22_mod):
    """roof22.install's build_tier looks build() up in roof22 at call time"""
    if getattr(roof22_mod, "_r23", False): return
    roof22_mod.build = build; roof22_mod._r23 = True
