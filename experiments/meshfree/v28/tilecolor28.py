"""round 28c: TILE COLOUR rule ("TILECOL"). The texture tiles at the bottom of the round-28b tile sheets are MUST-HAVE colours (Utkarsh,
pt55u: "get models and colors out of this, read the bottom for must have colors"). $0: no fal, no LLM. Rules written BEFORE any TILECOL
build was made or rendered (only the tile crops and their noise16 from tiles28.json had been seen).

INPUT per subject (st_james, robarts, cathedral): the tile crops of v28/raw/t28_<s>.png exactly as tiles28.cut/tiles cut them (list order =
the cached list's C lines, i.e. the materials of the build), and their noise16 (tiles28.tile_noise).
C1 TILE COLOUR = the tile's DOMINANT OKLab colour, not its mean: the tile area-averaged in linear light to 32 x 32, then table27.mean_shift
   (flat kernel 0.03 OKLab, modes < 0.02 merged; the block table's own `dominant` procedure); the largest cluster's centre.
C2 ANCHOR per material (handled by share, largest first; an anchor is never used twice): face = top for a roof-role material, else side.
   Allowed = palette27's table for the role (blocks27 table of the build, no flat blocks since N27_SHAPE is off, no glass; decor blocks
   chiseled_/cracked_/mossy_/moss_block/gilded_ only if the list named them). Colour-close set = allowed blocks of the named block's KIND
   (mat19.KIND) with 100 x dE_OK(face, tile colour) <= DE_TILE = 6; if empty, any kind within 6; if still empty, the nearest block of the
   named kind ("tile colour not reachable", flagged with its dE).
   Noise is ONLY a tie-break, by RANK: q = the tile's noise16 rank among all 13 tiles of the three sheets (average ranks, 0..1); target =
   the q-quantile of the block noise of the allowed blocks of that kind (>= 12 blocks, else all). Among the colour-close blocks within
   (min dE + 2), the one with the smallest |noise - target|; ties -> smaller dE.
C3 PLAN: palette27.plan (R1-R7, calm, two, unchanged) is called with each material's listed colour replaced by the tile colour and its named
   block replaced by the anchor. R3 then takes the anchor as the group's base (it is within 6 of the colour R3 compares with), and R4/R5 grow
   the calm ramp / salt around it with palette27's own rules. Pixel -> material assignment is NOT changed (it happens before plan(), with the
   list's colours, as in the default).
C4 NAMED BLOCK KEPT where close: if the list's named block is allowed, not in any group's ramp or salt, and 100 x dE(face, tile colour) <= 12,
   it joins its group's ramp: appended when the ramp is shorter than the calm length for the role (wall/roof 3, trim/accent 1 -> becomes 2),
   else it replaces the non-base member nearest to it in OKLab L; the ramp is re-sorted dark -> light, base_pos/ramp_ok/ramp_noise/steps
   and palette_all are updated. Otherwise it is reported as not kept, with the reason.
C5 REPORT: tile colour swatch | anchor | ramp | salt, dE of each to the tile colour; after the build, the number of cells of each anchor block
   in the model (the tile colour must appear: >= 1 cell per measured material, else flagged).
Switch: build28.py variant TILECOL installs this (env N28_TILECOL=1 inside build28 only); nothing changes for any other run.
"""
import os, sys, json
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for v in ("v27", "v19", "v18", "v17", "v16", "v14", "v28"): sys.path.insert(0, f"{E}/{v}")
DE_TILE = 6.0; TIE = 2.0; DE_NAMED = 12.0; SUBJECTS = ["st_james", "robarts", "cathedral"]
RLEN_CALM = {"wall": 3, "roof": 3, "trim": 1, "accent": 1}
def tile_data():
    """-> {s: {material name: dict(dom_ok, dom_share, mean_ok, noise16, q)}} (C1 + ranks)"""
    import tiles28, table27, c27
    out = {}; allv = []
    for s in SUBJECTS:
        names = tiles28.materials(s); a, yb, _ = tiles28.cut(s); tl = tiles28.tiles(a, yb, len(names)); out[s] = {}
        for j, nm in enumerate(names):
            if j >= len(tl): continue
            rgb = tl[j]["rgb"]; lin = table27.lin(rgb.astype(float) / 255)
            r32 = np.stack([np.asarray(Image.fromarray(lin[..., c].astype(np.float32), mode="F").resize((32, 32), Image.BOX)) for c in range(3)], -1).reshape(-1, 3)
            ok = table27.lin_to_ok(np.clip(r32, 0, 1)); u, cnt = np.unique(np.round(ok, 3), axis=0, return_counts=True)
            cen, sh = table27.mean_shift(u, cnt); tn, _ = tiles28.tile_noise(rgb)
            out[s][nm] = dict(dom_ok=[round(float(x), 4) for x in cen[0]], dom_share=round(float(sh[0]), 3), mean_ok=tn["mean_ok"], noise16=tn["noise16"],
                              dom_hex="#%02x%02x%02x" % tuple(int(round(float(x))) for x in np.clip(c27.ok_to_rgb(cen[0]), 0, 255)))
            allv.append((s, nm, tn["noise16"]))
    from scipy.stats import rankdata
    q = (rankdata([v for _, _, v in allv]) - 1) / max(len(allv) - 1, 1)
    for (s, nm, _), qq in zip(allv, q): out[s][nm]["q"] = round(float(qq), 3)
    return out
def anchors(s, mats, share, ids, td):
    """C2 -> {material index: dict(anchor, ...)}"""
    import c27, mat19, palette27 as P
    T = c27.t27(); fam = mat19.families(); kind = lambda b: mat19.KIND.get(fam.get(b), "masonry")
    allowed = lambda role: [i for i in ids if i in T and not P.FLAT(i) and "glass" not in i]
    used = set(); res = {}
    for j in sorted(range(len(mats)), key=lambda j: -share[j]):
        m = mats[j]; t = td.get(m["name"])
        if t is None: continue
        role = P.role_of(m["name"]); face = "top" if role == "roof" else "side"; nb = m.get("block"); k = kind(nb); col = np.array(t["dom_ok"])
        dE = lambda i: 100 * float(np.linalg.norm(np.array(T[i]["ok_" + face]) - col))
        al = [i for i in allowed(role) if i not in used and (not P.decor(i) or i == nb)]
        kn = np.array([T[i]["noise"] for i in al if kind(i) == k]); kn = kn if len(kn) >= 12 else np.array([T[i]["noise"] for i in al])
        tgt = float(np.quantile(kn, t["q"])); close = [i for i in al if kind(i) == k and dE(i) <= DE_TILE]; how = "same kind within 6"
        if not close: close = [i for i in al if dE(i) <= DE_TILE]; how = "any kind within 6"
        if close:
            mn = min(dE(i) for i in close); tie = [i for i in close if dE(i) <= mn + TIE]
            a = min(tie, key=lambda i: (abs(T[i]["noise"] - tgt), dE(i)))
        else:
            same = [i for i in al if kind(i) == k] or al; a = min(same, key=dE); how = f"tile colour not reachable (nearest {dE(a):.1f})"
        used.add(a); res[j] = dict(name=m["name"], role=role, face=face, tile_hex=t["dom_hex"], tile_ok=t["dom_ok"], anchor=a, anchor_dE=round(dE(a), 1), how=how,
                                   noise_target=round(tgt, 2), anchor_noise=T[a]["noise"], n_close=len(close), named=nb)
    return res
def install():
    """C3/C4: wrap palette27.plan (called by palette27's colour hook)"""
    import palette27 as P, c27, mat19
    td_all = tile_data(); plan0 = P.plan; P.CUR["tilecol_log"] = {}
    def plan(s, mats, share, drawn, tb_names, ids, o, masses=None):
        td = td_all.get(s)
        if not td: return plan0(s, mats, share, drawn, tb_names, ids, o, masses)
        A = anchors(s, mats, share, ids, td); T = c27.t27()
        hexs = {j: "#%02x%02x%02x" % tuple(int(round(float(x))) for x in np.clip(c27.ok_to_rgb(np.array(A[j]["tile_ok"])), 0, 255)) for j in A}
        mats2 = [dict(m, colour=hexs[j], block=A[j]["anchor"]) if j in A else m for j, m in enumerate(mats)]
        p = plan0(s, mats2, share, drawn, tb_names, ids, o, masses)
        taken = {i for g in p["groups"] for i in g["ramp"] + ([g["salt"]] if g["salt"] else [])}; kept = []
        for g in p["groups"]:
            j = g["member_idx"][0]
            if j not in A: continue
            a = A[j]; nb = mats[j].get("block"); face = g["face"]; col = np.array(a["tile_ok"]); g["tile_hex"] = a["tile_hex"]; g["anchor"] = a["anchor"]; g["named_orig"] = nb
            g["listed"] = mats[j]["colour"]; g["named"] = nb
            okc = lambda i: np.array(T[i]["ok_" + face], float); dE = lambda i: 100 * float(np.linalg.norm(okc(i) - col))
            if g["base"] != a["anchor"]: a["warn"] = f"R3 base {g['base']} != anchor"
            if nb in T and not P.FLAT(nb) and nb not in taken and dE(nb) <= DE_NAMED and nb in ids:
                r = list(g["ramp"]); n = max(RLEN_CALM.get(g["role"], 1), 1)
                if len(r) < max(n, 2) and (len(r) < n or n == 1): r.append(nb)
                else:
                    cand = [x for x in r if x != g["base"]]
                    if cand: r[r.index(min(cand, key=lambda x: abs(okc(x)[0] - okc(nb)[0])))] = nb
                    else: r.append(nb)
                r = sorted(r, key=lambda x: okc(x)[0]); g["ramp"] = r; g["base_pos"] = r.index(g["base"]); taken.add(nb)
                g["ramp_ok"] = [[round(float(x), 4) for x in okc(i)] for i in r]; g["ramp_noise"] = [T[i]["noise"] for i in r]
                g["steps"] = [round(100 * float(np.linalg.norm(okc(x) - okc(y))), 1) for x, y in zip(r, r[1:])]; a["named_kept"] = f"kept (dE {dE(nb):.1f})"
            else:
                why = "not in table" if nb not in T else "already in a ramp" if nb in taken else f"dE {dE(nb):.1f} > 12" if dE(nb) > DE_NAMED else "not allowed"
                a["named_kept"] = ("in ramp already" if nb in g["ramp"] else "not kept: " + why)
            a["ramp"] = g["ramp"]; a["salt"] = g["salt"]; a["ramp_dE"] = [round(dE(i), 1) for i in g["ramp"]]
        pal = sorted({i for g in p["groups"] for i in g["ramp"] + ([g["salt"]] if g["salt"] else [])}); p["ramp_palette"] = pal
        if o["paint"]: p["palette_all"] = pal
        p["tilecol"] = {str(j): v for j, v in A.items()}; P.CUR["tilecol_log"][s] = p["tilecol"]; return p
    P.plan = plan
    return td_all
if __name__ == "__main__":
    os.environ.setdefault("MC_BLOCKS", "/workspace/meshfree-r22/mc-blocks")
    print(json.dumps(tile_data(), indent=1))
