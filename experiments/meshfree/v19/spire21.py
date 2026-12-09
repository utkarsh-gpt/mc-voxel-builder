"""round 21: SPIRES. A spire is a thin upright part on top of a roof, dome or tower that ends in the open air (finial, mast,
pinnacle, needle, pole, cross). The hull builds them badly: a part thinner than a block is dropped or comes out as a
ragged zigzag. The list call names them (feature kind `spire`, one line per panel, box from foot to tip); this step
rebuilds each as ONE straight column of blocks that gets thinner toward the tip.

Rules (general, fixed before looking at a build):
  1. where: a spire listed in a front/back panel gives x, one listed in a side panel gives z. Two lines are the same spire
     when their rows overlap (half of the shorter, a shift of up to SHIFT rows allowed) and the model has something to stand
     on at that (x, z). A spire seen in one panel only takes the missing coordinate from its own cells on the model, else
     from the highest point under its foot. A spire stands in the open: a place with blocks above the spire's tip, where
     the model is solid (over SOLID of the 3x3 column) through the spire's rows, or where the ring around that column is
     more than RING full over the spire's upper half (the flank of a dome, not its top) is not a spire's place.
  2. which rows: from the tip down, every row the drawing shows narrower than COLUMN blocks (2.5 on builds up to THIN_MAX
     blocks, 1.5 above) and where the model is not solid around the column (the 3x3 around it at most SOLID full): the
     column ends where it meets what it stands on. Rows drawn wider, and rows inside a mass, stay as built.
  3. what goes in a row: by its drawn width, full block >= 0.75 > wall >= 0.375 > fence >= 0.19 > bars. Mode `taper`
     (default) also ends every spire in the ladder wall, fence, bars (the last three rows; two rows: wall, fence; one row:
     wall). A row is never thinner than a row above it. Mode `tower`: full blocks only.
  4. which block: the full block is the table's nearest to the spire's drawn colour. Wall, fence and bars are the nearest
     block of that shape, taken only within SP_DE of the drawn colour; a shape with no block that close takes the next
     thicker shape's block (a gold finial has no gold fence: it stays thicker rather than turn brown).
  5. the old cells of those rows (inside the drawn span, one block of margin) are removed; the column is carried down to
     the first solid block under it (at most DROP rows). A spire with no block under it within DROP rows is not built
     (nothing floats) and the model is left as it was."""
import os, json
import numpy as np
SOLID = 0.6; RING = 0.35; THIN_MAX = 60; COLUMN = {True: 2.5, False: 1.5}; WIDTH = (0.19, 0.375, 0.75); SP_DE = 30.0; SHIFT = 2; DROP = 3; MIN_W = 0.06
RANK = ("bars", "fence", "wall", "full"); PROPS = {"wall": {"up": "true"}, "fence": {}, "bars": {}}
_S = {}
def shapes():
    """{shape: ([ids], labs)} for wall, fence, bars (no waxed twins)"""
    if not _S:
        E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); t = {}
        for b in json.load(open(f"{E}/data/blocks.json"))["blocks"]:
            if b["shape"] in ("wall", "fence", "bars") and not b["id"].startswith("waxed_"): t.setdefault(b["shape"], []).append((b["id"], b["overall"]["lab"]))
        for k, q in t.items(): _S[k] = ([i for i, _ in q], np.array([l for _, l in q], float))
    return _S

def ladder(lab, full_id):
    """rule 4 -> {rank: (block id, props, dE)}"""
    out = {"full": (full_id, None, 0.0)}; prev = out["full"]
    for r in ("wall", "fence", "bars"):
        ids, labs = shapes().get(r, ([], np.zeros((0, 3))))
        if len(ids):
            d = np.linalg.norm(labs - lab, axis=1); k = int(d.argmin())
            if d[k] <= SP_DE: prev = (ids[k], dict(PROPS[r]), round(float(d[k]), 1))
        out[r] = prev
    return out

def _job(F17, Vv, v, f, H, N, flips):
    h, w = Vv["mask"].shape; x0, y0, x1, y1 = f["box"]; box = np.zeros((h, w), bool)
    box[int(np.floor(y0 / 100 * h)):max(int(np.ceil(y1 / 100 * h)), int(np.floor(y0 / 100 * h)) + 1), int(np.floor(x0 / 100 * w)):max(int(np.ceil(x1 / 100 * w)), int(np.floor(x0 / 100 * w)) + 1)] = True
    mask, col, contrast, how, _, _ = F17.snap(Vv, f); m = mask & box
    if m.sum() < 0.3 * (Vv["mask"] & box).sum(): m = Vv["mask"] & box            # same colour as what it stands on: the outline inside the box
    if not m.any(): return None
    cov = F17.to_object(F17.coverage(m, (H, N)), v, flips); wd = cov.sum(1); ys = np.nonzero(wd >= MIN_W)[0]
    if not len(ys): return None
    cen = [float((cov[y] * np.arange(N)).sum() / wd[y]) for y in ys]; rows = {}
    for y in ys: c = np.nonzero(cov[y] > 0)[0]; rows[int(y)] = (float(wd[y]), int(c.min()), int(c.max()))
    return dict(v=v, axis="x" if v in ("front", "back") else "z", rows=rows, u0=int(np.clip(round(float(np.median(cen))), 0, N - 1)), lab=np.asarray(col, float), name=f["name"])

def _overlap(a, b):
    ra, rb = set(a["rows"]), set(b["rows"])
    return max(len(ra & {y + s for y in rb}) for s in range(-SHIFT, SHIFT + 1)) / max(1, min(len(ra), len(rb)))

def _other(B, j):
    """the coordinate a single panel cannot give: the middle of the spire's own cells on the model, else of the highest
    point under its foot (rule 1)"""
    ys = sorted(j["rows"]); top = ys[len(ys) // 2:]; pts = []
    for y in top:
        _, lo, hi = j["rows"][y]; sl = B[lo:hi + 1, y, :] if j["axis"] == "x" else B[:, y, lo:hi + 1]
        pts += list(np.nonzero(sl.any(0) if j["axis"] == "x" else sl.any(1))[0])
    if pts: return int(round(float(np.median(pts))))
    col = B[j["u0"], :ys[0], :] if j["axis"] == "x" else B[:, :ys[0], j["u0"]].T      # [y, other]
    if not col.any(): return None
    tops = np.where(col.any(0), col.shape[0] - 1 - col[::-1].argmax(0), -1); best = np.nonzero(tops == tops.max())[0]
    return int(round(float(np.median(best))))

def find(B, V, flips, feats, F17):
    W, H, D = B.shape; jobs = []
    for v in V:
        if v == "top": continue
        for f in feats:
            if f["panel"] == v and f["kind"] == "spire":
                j = _job(F17, V[v], v, f, H, W if v in ("front", "back") else D, flips)
                if j: jobs.append(j)
    X = [j for j in jobs if j["axis"] == "x"]; Z = [j for j in jobs if j["axis"] == "z"]; cand = []; used = set()
    def stands(x, z, rows):
        y0, y1 = min(rows), max(rows); win = B[max(x - 1, 0):x + 2, :, max(z - 1, 0):z + 2]
        if win[:, y1 + 1:, :].any() or win[:, y0:y1 + 1, :].mean() > SOLID: return False
        up = slice((y0 + y1 + 1) // 2, y1 + 1); big = B[max(x - 2, 0):x + 3, up, max(z - 2, 0):z + 3]; n = big.size - win[:, up, :].size
        if n > 0 and (big.sum() - win[:, up, :].sum()) / n > RING: return False
        return y0 == 0 or bool(win[:, max(y0 - 2, 0):y1 + 1, :].any())
    for a in X:
        for b in Z:
            if _overlap(a, b) >= 0.5 and stands(a["u0"], b["u0"], set(a["rows"]) | set(b["rows"])): cand.append((a, b)); used |= {id(a), id(b)}
    for j in jobs:
        if id(j) not in used: cand.append((j, None) if j["axis"] == "x" else (None, j))
    out = []
    for a, b in cand:
        x = a["u0"] if a else _other(B, b); z = b["u0"] if b else _other(B, a)
        if x is None or z is None: continue
        x, z = int(np.clip(x, 0, W - 1)), int(np.clip(z, 0, D - 1))
        if not stands(x, z, set(a["rows"] if a else ()) | set(b["rows"] if b else ())): continue
        ys = sorted(set(a["rows"] if a else ()) | set(b["rows"] if b else ())); rows = {}
        for y in range(ys[0], ys[-1] + 1):
            q = [j["rows"][y] for j in (a, b) if j and y in j["rows"]]
            rows[y] = (float(np.mean([w for w, _, _ in q])) if q else None, (a["rows"][y][1:] if a and y in a["rows"] else None), (b["rows"][y][1:] if b and y in b["rows"] else None))
        for y in sorted(rows):                                           # a row no panel measured takes its neighbour's width
            if rows[y][0] is None: rows[y] = (next(rows[q][0] for q in sorted(rows, key=lambda q: abs(q - y)) if rows[q][0] is not None),) + rows[y][1:]
        if any(abs(s["x"] - x) <= 1 and abs(s["z"] - z) <= 1 and set(s["rows"]) & set(rows) for s in out): continue
        src = a or b; out.append(dict(name=src["name"], x=x, z=z, rows=rows, lab=np.mean([j["lab"] for j in (a, b) if j], 0), panels=[j["v"] for j in (a, b) if j]))
    return out

def build(B, blk, ids, labs, V, flips, feats, CTX, F17):
    """called at the start of v17 place(): B and blk are changed in place, thin cells go to CTX["cell"] {cell: (id, props)}"""
    W, H, D = B.shape; small = max(W, D) <= THIN_MAX; cmax = COLUMN[small]; mode = os.environ.get("N21_SPIRE", "taper")
    cell = CTX.setdefault("cell", {}); cell.clear(); rep = []; CTX["spires"] = rep
    if mode == "off": return rep
    for s in find(B, V, flips, feats, F17):
        ys = sorted(s["rows"], reverse=True); colrows = []
        for y in ys:                                                     # rule 2: from the tip down
            if s["rows"][y][0] >= cmax or B[max(s["x"] - 1, 0):s["x"] + 2, y, max(s["z"] - 1, 0):s["z"] + 2].mean() > SOLID: break
            colrows.append(y)
        if not colrows: rep.append(dict(name=s["name"], status="too wide", x=s["x"], z=s["z"])); continue
        n = len(colrows); rk = [int(np.searchsorted(WIDTH, s["rows"][y][0], side="right")) for y in colrows]      # 0 bars .. 3 full, tip first
        if mode == "tower": rk = [3] * n
        else:
            tip = {1: [2], 2: [1, 2]}.get(n, [0, 1, 2]); rk = [min(r, tip[i]) if i < len(tip) else r for i, r in enumerate(rk)]
            for i in range(1, n): rk[i] = max(rk[i], rk[i - 1])
        fb = int(np.linalg.norm(labs - s["lab"], axis=1).argmin()); lad = ladder(s["lab"], ids[fb]); x, z = s["x"], s["z"]; removed = 0
        y = min(colrows) - 1; extra = []
        while y >= 0 and not B[x, y, z] and len(extra) < DROP: extra.append(y); y -= 1
        if y >= 0 and not B[x, y, z]: rep.append(dict(name=s["name"], status="nothing under it", x=x, z=z)); continue
        for y in colrows:                                                # rule 5
            _, xs, zs = s["rows"][y]; x0, x1 = (xs[0] - 1, xs[1] + 1) if xs else (x - 1, x + 1); z0, z1 = (zs[0] - 1, zs[1] + 1) if zs else (z - 1, z + 1)
            sl = B[max(x0, 0):x1 + 1, y, max(z0, 0):z1 + 1]; removed += int(sl.sum()); sl[:] = False
        for y, r in list(zip(colrows, rk)) + [(q, 3) for q in extra]:
            B[x, y, z] = True; blk[x, y, z] = fb; bid, props, _ = lad[RANK[r]]
            if props is not None: cell[(x, y, z)] = (bid, props)
            else: cell.pop((x, y, z), None)
        rep.append(dict(name=s["name"], status="built", x=x, z=z, y0=min(colrows + extra), y1=max(colrows), panels=s["panels"], removed=removed, carried_down=len(extra),
                        ranks="".join("bfwF"[r] for r in rk[::-1]), blocks={k: lad[k][0] for k in RANK[::-1]}, dE={k: lad[k][2] for k in RANK[::-1]}))
    CTX["spires"] = rep
    return rep
