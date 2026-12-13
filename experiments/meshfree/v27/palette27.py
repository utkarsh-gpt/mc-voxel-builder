"""round 27 (v27/PLAN.md stages 1-4): a palette PLAN per build, palette-constrained painting, leak limiting, flat/shaped blocks.
Switches N27_LEAK and N27_PAINT are default ON since 2026-12-10 (Utkarsh chose P_calm_two, pt48u): with no N27_* set the build is
P_calm_two. N27_LEAK=0 N27_PAINT=0 gives A2 byte for byte. N27_SHAPE (D) and N27_A=mottled are opt-in. Rules written here BEFORE any palette27 build was scored.

Switches (env):
  N27_PLAN=1   Stage 1, report only: writes v27/cache/pal_<subject>.json + pal_<subject>.png (swatch strip); the model is unchanged.
  N27_LEAK=1   Stage 3: small parts, mass blocks, features (feat17.place incl. ground repaint, spires, proud input), the roof/island
               pass and frame24's fallback variants may only use the build's palette ("palette_all").
  N27_PAINT=1  Stage 2: the wall/trim/roof/accent cells are painted from per-group ramps (below) instead of one block per material.
  N27_A=calm|mottled (default calm)   option A.   N27_B=two|single (default two)   option B.
  N27_SHAPE=1  Stage 4 / option D: flat blocks (concrete, terracotta, quartz) join the table for trim/roof/accent groups (walls stay
               textured); the caller also exports N24_FRAME=1 (frame24 stairs/slabs on trim/sills/cornices/roofs, r24 code).
  (option E, the list-prompt tweak, is NOT implemented: not approved.)

Stage 1 rules (plan; deterministic, from the cached list + mat19's own pixel assignment, no new list call):
 R1 role per listed material, by name keywords, first match in this order:
      roof:   roof slate shingle dome spire membrane cupola
      accent: timber porch door copper gold metal beam sign penthouse wood frame window
      trim:   trim base course coping steps step sill cornice band quoin plinth string lintel soffit edge chimney cap
      wall:   everything else.
    An accent with drawn share > 0.25 is a wall (a main material, e.g. a timber-framed pagoda). The largest-share non-roof material
    is the MAIN wall (if no wall is left, the largest-share material).
 R2 group: option B=two -> every material is its own group (follow the list). B=single -> every wall- or trim-role material of the
    same kind (mat19 KIND of its named block) as the main wall joins the main wall's group (one wall ramp; force single).
 R3 base block per group: the named block of the group's largest-share material when it is in the allowed table for the role and
    within 100 x dE_OK <= 30 of the listed colour (face: top for roof, side otherwise); else the allowed block of the same kind nearest
    to the listed colour. Groups are processed by share; a block is never in two groups (next nearest).
    Allowed table: the v4b block table (textured, as A2). N27_SHAPE adds flat blocks for trim/roof/accent groups only.
 R4 ramp per group (A=calm: wall/roof 3 blocks, trim/accent 1; A=mottled: wall 5, roof 4, trim 3, accent 2): from the base, add
    neighbours darker then lighter alternately, each from the allowed table with: same kind; not in another group; |noise - base
    noise| <= 2.5 (table27 noise); hue within 30 deg of the base when both chroma >= 0.03, and chroma < 0.06 when the base chroma
    < 0.03 (neutral stays neutral); 100 x dE_OK step from the previous member in [3, 10] and lightness strictly monotone. Choice:
    step closest to 6, minus 1.5 if the pair shares a blocks.json gradient_chain. Evenness: while max/min step > 2, drop the outer
    member with the largest step. Ramps may come out shorter (reported).
 R5 salt (A=calm only; wall/roof groups): the allowed block nearest to the base with 100 x dE_OK <= 6 and |noise diff| <= 2.5, not
    in any ramp; none if no such block.
 R6 checks (flag only; deviation from PLAN: no auto-repair): hue span of non-accent group bases (chroma >= 0.03) <= 90 deg; main
    wall chroma <= 0.08; |L(wall base) - L(trim base)| and |L(wall) - L(roof)| >= 0.08; accent drawn share <= 0.10; caps wall<=5,
    trim<=3, roof<=4, accent<=2 (by construction); non-glass blocks <= 15.
 R7 (amended 00:06 after the first DRY plan printout, before any build or score): (a) every group's base is chosen first (R3 for
    all groups), and ramps/salt never take another group's base (a ramp took Robarts' named smooth_stone from the panel group);
    (b) ramp members and salt exclude decorative/organic blocks unless the list named them: chiseled_*, cracked_*, mossy_*,
    *moss_block, gilded_*; salt may use cracked_* (classic builder variety).
 R7 (amended 00:15, after viewing the first PLAN-cycle swatch, before any PAINT build): (c) "base chroma kept" (PLAN step 4, left
    out of R4 by mistake): ramp members within +-0.03 OKLab chroma of the base (potent_sulfur, bright yellow, entered the sandstone
    ramp); (d) ramp members and salt never share a texture with another member/base (waxed_* copies: invisible seams).
 L-amendment (00:20, AFTER the first LEAK cycle "LEAK" was scored; LEAK v1 stays reported as tried). Its residual leaks were slab
    cells: mass18's writer gives a block without its own slab the nearest-colour slab of ANY family (cobbled_deepslate_slab for
    polished_basalt, mud_brick_slab for packed_mud), and the mass rule above took plan bases that were not allowed without PAINT.
    Fix (general, one change): (1) masses: nearest ALLOWED block to lab_shared (allowed group bases first when painting); no slab
    requirement; (2) at writing, a half cell (slab) whose block has no slab of its own takes the nearest allowed block that has
    one when 100 x dE_OK <= 10, else it is written as a full block of its own block.
    (00:30, after LEAK2: PLAN section 1 says "roof masses -> roof ramp", which the code above had left out; implemented now:
    a roof-type mass (gable/hip/tier roof, cone, dome) takes the nearest block of the roof groups (ramp members when painting,
    mat19's roof block otherwise); LEAK2 is reported as tried.)
    (00:42, after LEAK3 and P_calm_two showed the cathedral's tan stone spires turned slate: PLAN Stage 1 step 1 matches a mass to a
    material by its M-line colour, not by its type. Implemented: a built mass takes the material whose listed colour is nearest to
    the mass's listed colour (listed_lab), and the nearest block (to lab_shared) of that material's group; the type rule above is
    only the fallback for masses without a listed colour. LEAK3 / P_calm_two / P_calm_single are reported as tried.)
 palette_all = with N27_PAINT: all ramp + salt blocks; without: mat19's material blocks (what the build paints).

R3d (round 31 W6 EXPERIMENT, opt-in N31_NAMED_DE=<value>, default unset = 30 as before; written 2026-12-13 before any build
    with it): R3 accepts the list's named block only when it is within <value> (100 x dE_OK) of the listed colour; else R3's own
    fallback (same kind nearest to the listed colour, then R3c, whose trigger stays at 30). Experiment value 15. Reason (W6 trace,
    v31/w6_trace.json): the named block is where Petra (rose -> orange red_sandstone, 19.0), Chichen Itza (andesite / stone /
    light_gray_concrete 16-23, all darker) and the Great Wall (deepslate_tiles 26.5) drift. Known before building: it also
    changes 13 materials in builds the owner approved (cathedral, Mississauga, pagoda, UC, St James, Robarts, Santorini, onion
    church); the owner judges all 20 by eye. Not a default unless the owner picks it.
R3c (round 30 W1, pre-registered 2026-12-11 before any build with it; default ON, N30_HUEKEEP=0 restores R3 as it was). R3's
    fallback "allowed block of the same kind nearest to the listed colour" loses the colour when the named block has no kind (no
    family: kind() defaults to masonry) or its kind has no block of that colour: Santorini's "blue dome" (#0066ac, named
    blue_concrete, flat, so not allowed) got polished_basalt (dark grey) and a basalt/stone_bricks ramp. Rule: when R3 falls back
    (named block missing, far or not allowed) and the same-kind choice is 100 x dE_OK > NAMED_DE (30) from the listed colour, or the
    listed colour is chromatic (chroma >= 0.06) and the choice's hue differs > HUE_TOL (30 deg) or its chroma is < half the listed
    chroma, the base is the allowed block of ANY kind nearest to the listed colour (same face), and the group's ramp/salt use the
    kind of that base (R4 'same kind'). Nothing else changes.
    Criteria: C1 Santorini dome blue again by eye; C2 every build where R3c does not fire is byte-identical; C3 every build where it
    fires is shown before/after and is not worse by eye.

Stage 2 rules (paint), per group g with ramp R (dark -> light) and base position b:
 P1 cells: mat19's per-part material result (same face_samples, same vote/patch steps); small parts keep mat19's choice mapped
    into the palette (nearest palette block, CIELab).
 P2 facing class of a cell = first of front, right, back, left, top whose ray sees it first (as face_samples), else hidden.
    z = percentile rank of the cell's drawn L* (S[...,0]) within (group, facing); cells without samples take the nearest sampled
    cell of the group. z += height term -0.10 x (1 - y/(H-1)) and edge term -0.025 x (n26 - 17) clipped to +-0.15, where n26 =
    solid cells among the 26 neighbours (17 on a flat wall; fewer = convex edge -> lighter, more = concave/reveal -> darker).
 P3 index: calm R=3: t = 0 if z < 0.15, 2 if z > 0.85, else 1. mottled R=5: thresholds 0.08, 0.25, 0.75, 0.92. R=4: 0.10, 0.30,
    0.80 with base at 2... in general thresholds come from the R=5 set by dropping the outer ones not available, base = middle.
    Shorter ramps clip t to the available members around the base.
 P4 smoothing: one 3x3x3 majority on t (mat19._vote); two relax passes so face neighbours in the group differ by <= 1 step; then
    same-t patches of < MIN_PATCH=4 cells (26-connected) take the nearest other cell's t.
 P5 salt (calm only, groups with >= 40 surface cells): anchors = base-level surface cells with hash(x,y,z) % 24 == 0, in hash
    order; clump = anchor + up to 2 base-level surface face neighbours (+y,-y,+x,-x,+z,-z order); stop at 12.5% of the group's
    base-level surface cells.

Stage 3 rules (leak): allowed = palette_all. Small parts and every non-allowed block left by mat19/_si (islands, roof repaint, mass
 blocks) map to the nearest allowed block (CIELab of the block). Masses: the group BASE blocks with a slab first (nearest to the
 mass's lab_shared), else any allowed block with a slab, else mass18's own choice (a leak, counted). feat17.place sees the table
 with non-allowed rows moved far away (so its nearest/contrast rules choose inside the palette); anything still outside after
 place() maps to the nearest allowed block. frame24.variant: same-texture variants as before; the nearest-colour fallback only
 when its base block is allowed. Glass panes (relief19) are their own role and never leaks.
"""
import json, os, sys, hashlib
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import c27
from c27 import rgb_to_ok, ok_to_rgb

ROOF_W = ("roof", "slate", "shingle", "dome", "spire", "membrane", "cupola")
ACC_W = ("timber", "porch", "door", "copper", "gold", "metal", "beam", "sign", "penthouse", "wood", "frame", "window")
TRIM_W = ("trim", "base", "course", "coping", "steps", "step", "sill", "cornice", "band", "quoin", "plinth", "string", "lintel", "soffit", "edge", "chimney", "cap")
ACC_MAX_SHARE = 0.25; NAMED_DE = 30.0; NOISE_TOL = 2.5; HUE_TOL = 30.0; STEP = (3.0, 10.0); STEP_PREF = 6.0; CHAIN_BONUS = 1.5; EVEN = 2.0
RLEN = {"calm": {"wall": 3, "roof": 3, "trim": 1, "accent": 1}, "mottled": {"wall": 5, "roof": 4, "trim": 3, "accent": 2}}
SALT_DE = 6.0; SALT_SHARE = 0.125; SALT_MIN = 40; SALT_MOD = 24
TH5 = [0.08, 0.25, 0.75, 0.92]; TH3 = [0.15, 0.85]
H_TERM = 0.10; EDGE_K = 0.025; CLIP = 0.15; MIN_PATCH = 4
CHK = dict(hue_span=90.0, wall_chroma=0.08, sep=0.08, accent=0.10, total=15)
CHROMA_TOL = 0.03; SLAB_DE = 10.0; ROOF_T = ("gable_roof", "hip_roof", "tier_roof", "cone", "dome", "flat_roof", "spire")
def ON30(k): return os.environ.get(k, "1").strip().lower() not in ("0", "false", "off", "no")   # round 30 switches: default ON
def same_tex(a, b):
    B = c27.bj(); ta = ((B.get(a) or {}).get("textures") or {}).get("side"); tb = ((B.get(b) or {}).get("textures") or {}).get("side")
    return a.replace("waxed_", "") == b.replace("waxed_", "") or (ta is not None and ta == tb)
DECOR = ("chiseled_", "cracked_", "mossy_", "moss_block", "gilded_")
decor = lambda i: any(i.startswith(d) or d in i for d in DECOR)
FLAT = lambda i: (i.endswith("_concrete") or i == "terracotta" or (i.endswith("_terracotta") and "glazed" not in i) or i in ("quartz_block", "smooth_quartz"))

# 2026-12-10 01:55 EST (pt48u): Utkarsh chose P_calm_two = N27_LEAK=1 N27_PAINT=1 N27_A=calm N27_B=two (N27_SHAPE/D off) as the new default.
# So N27_LEAK and N27_PAINT are DEFAULT ON; N27_LEAK=0 / N27_PAINT=0 turn them off (both 0 = A2 byte for byte, unless N27_PLAN=1 reports).
# N27_A=mottled and N27_SHAPE=1 stay opt-in. Before this change any non-empty value counted as on, so "0" was on.
OFF_VALUES = ("", "0", "false", "off", "no")
def ON(k, default=False):
    v = os.environ.get(k)
    if v is None: return default
    return v.strip().lower() not in OFF_VALUES
def opts():
    return dict(plan=ON("N27_PLAN") or ON("N27_LEAK", True) or ON("N27_PAINT", True), leak=ON("N27_LEAK", True), paint=ON("N27_PAINT", True),
                shape=ON("N27_SHAPE"), A=os.environ.get("N27_A", "calm"), B=os.environ.get("N27_B", "two"))
CUR = {}          # subject of the build in progress, its plan, allowed table indices
MHOOK = None      # round 29: N29_MATPATCH installs v29/matpatch29.mhook here (accent/trim blobs on walls); None = unchanged

def role_of(name):
    n = (name or "").lower().replace("_", " ")
    for r, W in (("roof", ROOF_W), ("accent", ACC_W), ("trim", TRIM_W)):
        if any(w in n.split() or (w + "s") in n.split() or (len(w) > 4 and w in n) for w in W): return r
    return "wall"
def chroma(o): return float(np.hypot(o[1], o[2]))
def hue(o): return float(np.degrees(np.arctan2(o[2], o[1])))
def hdiff(a, b): d = abs(hue(a) - hue(b)) % 360; return min(d, 360 - d)
def _chains():
    if "ch" not in CUR:
        d = json.load(open(f"{E}/data/blocks.json")); CUR["ch"] = [set(c["blocks"]) for c in d.get("gradient_chains", [])]
    return CUR["ch"]
def in_chain(a, b): return any(a in c and b in c for c in _chains())

def plan(s, mats, share, drawn, tb_names, ids, o, masses=None):
    """-> plan dict (rules R1-R6). mats: kept list materials; share/drawn: mat19's; tb_names: mat19's picks; ids: table ids"""
    import mat19
    T = c27.t27(); fam = mat19.families(); kind = lambda b: mat19.KIND.get(fam.get(b), "masonry")
    flat_ok = {r: o["shape"] and r != "wall" for r in ("wall", "trim", "roof", "accent")}
    def allowed(role): return [i for i in ids if i in T and (not FLAT(i) or flat_ok[role])]
    roles = [role_of(m["name"]) for m in mats]
    for j in range(len(mats)):
        if roles[j] == "accent" and share[j] > ACC_MAX_SHARE: roles[j] = "wall"
    nonroof = [j for j in range(len(mats)) if roles[j] != "roof"] or list(range(len(mats)))
    main = max(nonroof, key=lambda j: share[j]); roles[main] = "wall" if roles[main] != "roof" else roles[main]
    gm = list(range(len(mats)))
    if o["B"] == "single":
        for j in range(len(mats)):
            if j != main and roles[j] in ("wall", "trim") and kind(mats[j].get("block")) == kind(mats[main].get("block")): gm[j] = main
    gids = sorted(set(gm), key=lambda g: -sum(share[j] for j in range(len(mats)) if gm[j] == g))
    used = set(); groups = []; bases = {}; KIND30 = {}
    for g in gids:                                                       # R3 for every group first (R7a)
        mem = [j for j in range(len(mats)) if gm[j] == g]; lead = max(mem, key=lambda j: share[j]); role = roles[g]
        face = "top" if role == "roof" else "side"; listed = rgb_to_ok([int(mats[lead]["colour"][q:q + 2], 16) for q in (1, 3, 5)])
        cand = [i for i in allowed(role) if i not in used]; nb = mats[lead].get("block"); k = kind(nb); why = "named"
        if nb in cand and 100 * np.linalg.norm(np.array(T[nb]["ok_" + face]) - listed) <= float(os.environ.get("N31_NAMED_DE") or NAMED_DE): base = nb   # R3d (round 31 W6 experiment)
        else:
            same = [i for i in cand if kind(i) == k] or cand
            base = min(same, key=lambda i: np.linalg.norm(np.array(T[i]["ok_" + face]) - listed)); why = "named missing/far" if nb in T else "named not in table"
            if ON30("N30_HUEKEEP"):                                      # R3c (round 30 W1): the fallback keeps the listed colour
                ob_ = np.array(T[base]["ok_" + face]); cl = chroma(listed)
                if 100 * np.linalg.norm(ob_ - listed) > NAMED_DE or (cl >= 0.06 and (hdiff(ob_, listed) > HUE_TOL or chroma(ob_) < 0.5 * cl)):
                    b2 = min(cand, key=lambda i: np.linalg.norm(np.array(T[i]["ok_" + face]) - listed))
                    if b2 != base: base = b2; why += " -> R3c any kind"; KIND30[g] = kind(base)
        used.add(base); bases[g] = (base, why)
    for g in gids:
        mem = [j for j in range(len(mats)) if gm[j] == g]; lead = max(mem, key=lambda j: share[j]); role = roles[g]
        face = "top" if role == "roof" else "side"; cand = [i for i in allowed(role) if not decor(i) or i == mats[lead].get("block")]
        nb = mats[lead].get("block"); k = KIND30.get(g, kind(nb)); base, why = bases[g]
        okc = lambda i: np.array(T[i]["ok_" + face], float)
        n = RLEN[o["A"]][role]; ramp = [base]; nz = T[base]["noise"]; ob = okc(base); cb = chroma(ob)
        def fits(i):
            oi = okc(i)
            if i in used or i in ramp or kind(i) != k or abs(T[i]["noise"] - nz) > NOISE_TOL: return False
            if abs(chroma(oi) - cb) > CHROMA_TOL or any(same_tex(i, r) for r in ramp): return False
            if cb >= 0.03 and chroma(oi) >= 0.03 and hdiff(oi, ob) > HUE_TOL: return False
            if cb < 0.03 and chroma(oi) >= 0.06: return False
            if cb >= 0.03 and chroma(oi) < 0.03 and hdiff(oi, ob) > HUE_TOL and chroma(oi) > 0.015: return False
            return True
        side = 0
        while len(ramp) < n:
            grown = False
            for dirn in ((-1, 1) if side == 0 else (1, -1)):
                if len(ramp) >= n: break
                end = ramp[0] if dirn < 0 else ramp[-1]; oe = okc(end); best = None
                for i in cand:
                    if not fits(i): continue
                    oi = okc(i); st = 100 * np.linalg.norm(oi - oe)
                    if not (STEP[0] <= st <= STEP[1]) or (oi[0] - oe[0]) * dirn <= 0: continue
                    sc = abs(st - STEP_PREF) - (CHAIN_BONUS if in_chain(i, end) else 0)
                    if best is None or sc < best[0]: best = (sc, i)
                if best: ramp = [best[1]] + ramp if dirn < 0 else ramp + [best[1]]; grown = True
            side ^= 1
            if not grown: break
        while len(ramp) > 2:
            st = [100 * np.linalg.norm(okc(a) - okc(b)) for a, b in zip(ramp, ramp[1:])]
            if max(st) / max(min(st), 1e-6) <= EVEN: break
            ramp = ramp[1:] if st[0] >= st[-1] else ramp[:-1]
            if base not in ramp: ramp = [base]; break
        for i in ramp: used.add(i)
        salt = None
        if o["A"] == "calm" and role in ("wall", "roof"):
            sc = [(100 * np.linalg.norm(okc(i) - ob), i) for i in allowed(role) if (not decor(i) or i.startswith("cracked_")) and i not in used and kind(i) == k and abs(T[i]["noise"] - nz) <= NOISE_TOL]
            sc = [q for q in sc if q[0] <= SALT_DE and abs(chroma(okc(q[1])) - cb) <= CHROMA_TOL and not any(same_tex(q[1], r) for r in ramp)]
            if sc: salt = min(sc)[1]; used.add(salt)
        groups.append(dict(role=role, members=[mats[j]["name"] for j in mem], member_idx=mem, base=base, base_why=why, ramp=ramp,
                           base_pos=ramp.index(base), salt=salt, share=round(float(sum(share[j] for j in mem)), 3), face=face,
                           listed=mats[lead]["colour"], named=nb, mat19_block=tb_names[lead] if lead < len(tb_names) else None,
                           ramp_ok=[[round(float(x), 4) for x in okc(i)] for i in ramp], ramp_noise=[T[i]["noise"] for i in ramp],
                           steps=[round(100 * float(np.linalg.norm(okc(a) - okc(b))), 1) for a, b in zip(ramp, ramp[1:])]))
    # checks (R6)
    okb = {g["base"]: np.array(T[g["base"]]["ok_" + g["face"]]) for g in groups}
    wall = next(g for g in groups if main in g["member_idx"])
    na = [okb[g["base"]] for g in groups if g["role"] != "accent" and chroma(okb[g["base"]]) >= 0.03]
    span = 0.0
    if len(na) > 1:
        hs = sorted(hue(x) % 360 for x in na); gaps = [b - a for a, b in zip(hs, hs[1:])] + [hs[0] + 360 - hs[-1]]; span = 360 - max(gaps)
    flags = []
    if span > CHK["hue_span"]: flags.append(f"hue span {span:.0f} > 90")
    if chroma(okb[wall["base"]]) > CHK["wall_chroma"]: flags.append("wall chroma > 0.08")
    for g in groups:
        if g is wall: continue
        if g["role"] in ("trim", "roof") and abs(okb[g["base"]][0] - okb[wall["base"]][0]) < CHK["sep"]: flags.append(f"wall/{g['role']} L sep < 0.08 ({g['base']})")
        if g["role"] == "accent" and g["share"] > CHK["accent"]: flags.append(f"accent share {g['share']} > 0.10 ({g['members'][0]})")
    pal_paint = sorted({i for g in groups for i in g["ramp"] + ([g["salt"]] if g["salt"] else [])})
    if len(pal_paint) > CHK["total"]: flags.append(f"{len(pal_paint)} blocks > 15")
    return dict(subject=s, opts={k: o[k] for k in ("A", "B", "shape", "paint", "leak")}, roles=roles, main=main, groups=groups, flags=flags,
                hue_span=round(span, 1), mat19_blocks=list(tb_names), listed_lab=[[float(x) for x in mat19._hexlab(m["colour"])] for m in mats], ramp_palette=pal_paint,
                palette_all=pal_paint if o["paint"] else sorted(set(tb_names)),
                materials=[dict(name=m["name"], listed=m["colour"], named=m.get("block"), share=round(float(share[j]), 3), role=roles[j],
                                drawn_lab=[round(float(x), 1) for x in drawn[j]]) for j, m in enumerate(mats)])

def swatch(p, path):
    """swatch strip per group (texture tiles, 4x), mat19's block for comparison on the left"""
    from PIL import Image, ImageDraw
    import table27
    B = c27.bj(); S = 56; rows = p["groups"]; W = 900; img = Image.new("RGB", (W, 40 + 78 * len(rows)), (250, 250, 250)); dr = ImageDraw.Draw(img)
    dr.text((8, 8), f"{p['subject']}  A={p['opts']['A']} B={p['opts']['B']} D={'on' if p['opts']['shape'] else 'off'}   flags: {'; '.join(p['flags']) or 'none'}", fill=(0, 0, 0))
    def tile(bid, face):
        t = (B.get(bid) or {}).get("textures") or {}; nm = t.get(face) or t.get("side") or t.get("all") or [f"minecraft:block/{bid}"]
        nm = nm[0] if isinstance(nm, list) else nm; _, f0 = table27.tex_pixels(nm)
        if f0 is None: return Image.new("RGB", (S, S), (255, 0, 255))
        return Image.fromarray(f0[:16, :16, :3].astype(np.uint8)).resize((S, S), Image.NEAREST)
    for r, g in enumerate(rows):
        y = 34 + 78 * r; dr.text((8, y), f"{g['role']}: {', '.join(g['members'])[:40]}", fill=(0, 0, 0)); dr.text((8, y + 14), f"listed {g['listed']} share {g['share']}", fill=(60, 60, 60))
        if g.get("mat19_block"): img.paste(tile(g["mat19_block"], g["face"]), (8, y + 30 - 8)); dr.text((70, y + 40), "A2:" + g["mat19_block"][:14], fill=(120, 0, 0))
        x = 250
        for k, bid in enumerate(g["ramp"] + ([g["salt"]] if g["salt"] else [])):
            img.paste(tile(bid, g["face"]), (x, y + 4)); lab = ("*" if bid == g["base"] else "") + ("salt " if bid == g["salt"] else "") + bid
            dr.text((x, y + 62), lab[:20], fill=(0, 0, 0)); x += S + 70
        dr.text((x, y + 20), "steps " + ",".join(str(s) for s in g["steps"]), fill=(60, 60, 60))
    img.save(path)

# ---------------------------------------------------------------- build hooks
def _remap(blk, mask, ids, labs, allow):
    """cells in mask whose block is not allowed -> nearest allowed block (CIELab of the block)"""
    if not allow: return 0
    al = np.array(sorted(allow)); bad = mask & (blk >= 0) & ~np.isin(blk, al)
    if not bad.any(): return 0
    for b in np.unique(blk[bad]): blk[bad & (blk == b)] = al[int(np.linalg.norm(labs[al] - labs[b], axis=1).argmin())]
    return int(bad.sum())

def _facing(B):
    def first(ax, rev):
        b = np.flip(B, ax) if rev else B; c = np.cumsum(b, ax); f = b & (c == 1); return np.flip(f, ax) if rev else f
    F = np.full(B.shape, 5, int)
    for k, m in reversed(list(enumerate([first(2, True), first(0, True), first(2, False), first(0, False), first(1, True)]))): F[m] = k
    return F

def paint(B, out, K, gmap, groups, tix, S, N, o):
    """Stage 2 rules P2-P5 -> blk (table indices) for the material cells (out < K); other cells -1"""
    W, H, D = B.shape; blk = np.full(B.shape, -1, int); F = _facing(B); surf = F < 5
    n26 = ndimage.convolve(B.astype(np.int16), np.ones((3, 3, 3), np.int16), mode="constant") - B
    y = np.broadcast_to(np.arange(H)[None, :, None], B.shape)
    extra = -H_TERM * (1 - y / max(H - 1, 1)) + np.clip(-EDGE_K * (n26 - 17.0), -CLIP, CLIP)
    L = S[..., 0]; stats = []
    for gi, g in enumerate(groups):
        G = B & (out >= 0) & (out < K) & np.isin(out, [m for m, q in enumerate(gmap) if q == gi])
        if not G.any(): continue
        R = len(g["ramp"]); b = g["base_pos"]; shown = G & (N > 0)
        Lg = np.where(shown, L, np.nan)
        if shown.any() and (G & ~shown).any():
            _, ind = ndimage.distance_transform_edt(~shown, return_indices=True); Lg = np.where(G, L[tuple(ind)], np.nan)
        z = np.zeros(B.shape)
        for f in range(6):
            m = G & (F == f)
            if m.sum() > 1:
                v = Lg[m]; r = np.argsort(np.argsort(v, kind="stable"), kind="stable"); z[m] = r / (len(v) - 1)
            elif m.any(): z[m] = 0.5
        z = np.clip(z + extra, 0, 1)
        th = TH3 if (o["A"] == "calm" and R <= 3) else TH5; nlev = len(th) + 1; mid = nlev // 2
        lev = np.searchsorted(np.array(th), z, side="right")            # 0..nlev-1, base level = mid
        t = np.clip(lev - mid + b, 0, R - 1); t = np.where(G, t, -1)
        import mat19
        t = mat19._vote(t, G, R); t = np.where(G, t, -1)
        for _ in range(2):
            hi = ndimage.grey_dilation(np.where(G, t, -99), footprint=ndimage.generate_binary_structure(3, 1), mode="constant", cval=-99)
            lo = ndimage.grey_erosion(np.where(G, t, 99), footprint=ndimage.generate_binary_structure(3, 1), mode="constant", cval=99)
            t = np.where(G & (t - lo >= 2), t - 1, np.where(G & (hi - t >= 2), t + 1, t))
        bad = np.zeros_like(G); s3 = np.ones((3, 3, 3), bool)
        for v in range(R):
            lb, n = ndimage.label(G & (t == v), s3)
            if n < 2 and (G & (t == v)).sum() >= MIN_PATCH: continue
            sz = ndimage.sum(G & surf, lb, np.arange(1, n + 1)); tiny = np.nonzero(sz < MIN_PATCH)[0] + 1
            if len(tiny) and (G & ~np.isin(lb, tiny)).any(): bad |= np.isin(lb, tiny) & (lb > 0)
        if bad.any() and (G & ~bad).any():
            tmp = np.where(G & ~bad, t, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); t = np.where(G, tmp[tuple(ind)], -1)
        idx = np.array([tix[i] for i in g["ramp"]]); blk[G] = idx[t[G]]
        nsalt = 0
        if g["salt"] and (G & surf).sum() >= SALT_MIN:
            baseS = G & surf & (t == b); cap = int(SALT_SHARE * baseS.sum()); si = tix[g["salt"]]
            pts = np.argwhere(baseS); hs = np.array([int(hashlib.md5(f"{x},{yy},{zz}".encode()).hexdigest()[:8], 16) for x, yy, zz in pts]) if len(pts) else np.zeros(0)
            for k in np.argsort(hs[hs % SALT_MOD == 0] if len(hs) else []):
                p = pts[hs % SALT_MOD == 0][k]; cl = [tuple(p)]
                for dv in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
                    q = tuple(np.add(p, dv))
                    if len(cl) >= 3: break
                    if all(0 <= q[a] < B.shape[a] for a in range(3)) and baseS[q] and blk[q] != si: cl.append(q)
                if nsalt + len(cl) > cap: break
                for q in cl: blk[q] = si
                nsalt += len(cl)
        stats.append(dict(group=gi, cells=int(G.sum()), surface=int((G & surf).sum()), levels=[int(((t == v) & G & surf).sum()) for v in range(R)], salt=nsalt))
    return blk, stats

def install(mat19, mass18, relief19=None):
    o = opts()
    if not o["plan"] or CUR.get("installed"): return
    CUR["installed"] = True; v4b = mass18.v4b; CTX = mass18.CTX; F17 = mass18.F17
    if ON("N29_MATPATCH", True):                                         # round 29 fix 1b v2, default ON since round 30 (owner 2026-12-12; N29_MATPATCH=0 off)
        sys.path.insert(0, f"{E}/v29"); import matpatch29; matpatch29.install(sys.modules[__name__])
    if o["shape"]:                                                        # option D: flat blocks join the table (trim/roof/accent only, R3)
        ids0, labs0 = v4b.block_table(); B = c27.bj(); T = c27.t27()
        add = [i for i in T if FLAT(i) and i not in ids0 and i in B]
        v4b._T["t"] = (list(ids0) + add, np.vstack([labs0, np.array([B[i]["overall"]["lab"] for i in add], float)]))
    sc0 = mass18.score
    def score(name, s, *a, **k):
        CUR.update(s=s, name=name, plan=None, allow=None); return sc0(name, s, *a, **k)
    mass18.score = score
    cmp0 = mass18._cmp
    def colour(B, bpid, parts, V, T, W, H, D, rep):
        mats = CTX.get("materials") or []
        if len(mats) < 2 or not CUR.get("s"): return cmp0(B, bpid, parts, V, T, W, H, D, rep)
        S, N, (PI, PL) = v4b.face_samples(B, V, T, W, H, D); ok = (N > 0) & B; ids, labs = v4b.block_table(); ids = list(ids)
        cent = np.array([mat19._hexlab(m["colour"]) for m in mats]); listed = cent.copy(); alive = np.ones(len(mats), bool)
        for _ in range(2):
            lp = mat19._nearest(PL, np.where(alive[:, None], cent, 1e6))
            for j in range(len(mats)):
                q = PL[lp == j]
                if len(q) < 0.002 * len(PL): alive[j] = False
                else: cent[j] = np.median(q, 0)
        keep = np.nonzero(alive)[0]; cent = cent[keep]; K = len(keep); lp = mat19._nearest(PL, cent)
        share = [float((lp == i).mean()) for i in range(K)]
        tb = mat19.pick_blocks([mats[j] for j in keep], listed[keep], share, ids, labs)
        km = [mats[j] for j in keep]; p = plan(CUR["s"], km, share, cent, [ids[i] for i in tb], ids, o)
        CUR["plan"] = p; tix = {i: n for n, i in enumerate(ids)}
        CUR["allow"] = {tix[i] for i in p["palette_all"] if i in tix}
        os.makedirs(f"{HERE}/cache", exist_ok=True); json.dump(p, open(f"{HERE}/cache/pal_{CUR['s']}.json", "w"), indent=1)
        try: swatch(p, f"{HERE}/cache/pal_{CUR['s']}.png")
        except Exception as e: print("swatch failed:", e, flush=True)
        if not o["paint"]:
            blk, ids2 = cmp0(B, bpid, parts, V, T, W, H, D, rep)
            if o["leak"]: n = _remap(blk, B, ids, labs, CUR["allow"]); rep["colour"]["n27_small_remapped"] = n
            return blk, ids2
        # mat19 rule 3-4 assignment (copied, unchanged) -> out = material index per cell
        key = PI * K + lp; u, c = np.unique(key, return_counts=True); bb, pp = u // K, u % K
        o_ = np.lexsort((c, bb)); bb, pp = bb[o_], pp[o_]; last = np.r_[bb[1:] != bb[:-1], True]
        reg = np.full(B.size, -1, int); reg[bb[last]] = pp[last]; reg = reg.reshape(B.shape); reg[~ok] = -1
        out = np.full(B.shape, -1, int); s3 = np.ones((3, 3, 3), bool); small_blk = {}
        info = {"mode": "materials+n27paint", "materials": [dict(name=mats[j]["name"], listed=mats[j]["colour"], block=ids[tb[i]], named=mats[j].get("block"),
                drawn_lab=[round(float(x), 1) for x in cent[i]], share=round(share[i], 3)) for i, j in enumerate(keep)],
                "dropped": [mats[j]["name"] for j in range(len(mats)) if not alive[j]], "parts_llm_kept": 0, "parts_drawn": 0, "patches_merged": 0}
        for i in np.unique(bpid[B]):
            pm = B & (bpid == i); sm = pm & (reg >= 0)
            small = i < 0 or sm.sum() < (30 if parts[i].get("role") in ("window", "door") else 12)
            if small and i >= 0:
                small_blk[i] = int(np.linalg.norm(labs - mat19._hexlab(parts[i].get("colour", "#888888")), axis=1).argmin()); out[pm] = K + i; info["parts_llm_kept"] += 1; continue
            if not sm.any(): out[pm] = int(np.bincount(reg[reg >= 0]).argmax()) if (reg >= 0).any() else 0; continue
            info["parts_drawn"] += 1
            tmp = np.where(sm, reg, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); r_ = np.where(pm, tmp[tuple(ind)], -1)
            for _ in range(mat19.PASSES): r_ = mat19._vote(r_, pm, K)
            bad = np.zeros_like(pm)
            for t in np.unique(r_[pm]):
                lb, n = ndimage.label(r_ == t, s3)
                if n < 2: continue
                shown = ndimage.sum(sm, lb, np.arange(1, n + 1)); tiny = np.nonzero(shown < mat19.MIN_PATCH)[0] + 1
                if len(tiny) and len(tiny) < n: bad |= np.isin(lb, tiny); info["patches_merged"] += int(len(tiny))
            if bad.any() and (pm & ~bad).any():
                tmp = np.where(pm & ~bad, r_, -1); _, ind = ndimage.distance_transform_edt(tmp < 0, return_indices=True); r_ = np.where(pm, tmp[tuple(ind)], -1)
            out[pm] = r_[pm]
        if MHOOK is not None: out = MHOOK(B, out, K, p)                     # round 29 N29_MATPATCH (v29/matpatch29.py); None = unchanged
        gmap = [next(gi for gi, g in enumerate(p["groups"]) if m in g["member_idx"]) for m in range(K)]
        blk, stats = paint(B, out, K, gmap, p["groups"], tix, S, N, o)
        al = np.array(sorted(CUR["allow"]))
        for i, b in small_blk.items():
            m = B & (out == K + i); blk[m] = al[int(np.linalg.norm(labs[al] - labs[b], axis=1).argmin())]
        rest = B & (blk < 0)
        if rest.any(): blk[rest] = tix[p["groups"][0]["base"]]
        info["n27_paint"] = stats; info["palette_blocks"] = int(len(set(blk[B].tolist()))); rep["colour"] = info; CTX["colour_info"] = info
        return blk, ids
    mass18._cmp = colour
    if not o["leak"]: return
    si0 = F17._si
    def si(B, blk, ids, bpid, parts, max_island=2):
        out, ch = si0(B, blk, ids, bpid, parts, max_island)
        if CUR.get("allow") is None: return out, ch
        _, labs = v4b.block_table(); allow = CUR["allow"]; own = CTX.get("own"); p = CUR["plan"]; tix = {i: n for n, i in enumerate(ids)}
        if own is not None and CTX.get("mass_report"):
            def blocks_of(g): return [tix[i] for i in (g["ramp"] if o["paint"] else [g["mat19_block"]]) if i in tix and tix[i] in allow]
            roofb = [b for g in p["groups"] if g["role"] == "roof" for b in blocks_of(g)]
            bases = [tix[g["base"]] for g in p["groups"] if g["base"] in tix and tix[g["base"]] in allow] if o["paint"] else []
            for r in CTX["mass_report"]:
                if r["status"] != "built": continue
                bi0 = ids.index(r["block"]) if r.get("block") in ids else -1
                if bi0 in allow: continue
                c1 = None
                if r.get("listed_lab") is not None and p.get("listed_lab"):          # PLAN: the mass's M colour picks its material
                    j = int(np.argmin([np.linalg.norm(np.array(q) - np.array(r["listed_lab"])) for q in p["listed_lab"]]))
                    g = next((g for g in p["groups"] if j in g["member_idx"]), None); c1 = blocks_of(g) if g else None
                c1 = c1 or (roofb if r.get("type") in ROOF_T and roofb else None) or bases or sorted(allow)
                bi = min(c1, key=lambda b: np.linalg.norm(labs[b] - np.array(r["lab_shared"])))
                m = (own == r["k"]) & B; out[m] = bi; r["block"] = ids[bi]; r["n27"] = "palette"
        n = _remap(out, B, ids, labs, allow); CTX["n27_si_remapped"] = n
        return out, ch
    F17._si = si
    pl0 = F17.place
    def place(B, blk, ids):
        if CUR.get("allow") is None: return pl0(B, blk, ids)
        bt0 = v4b.block_table; ids_t, labs = bt0(); allow = np.array(sorted(CUR["allow"]))
        far = labs.copy(); m = np.ones(len(labs), bool); m[allow] = False; far[m] = 1e4
        v4b.block_table = lambda: (ids_t, far)
        before = blk.copy()
        try: rep = pl0(B, blk, ids)
        finally: v4b.block_table = bt0
        ch = B & (blk != before); n = _remap(blk, ch, ids, labs, CUR["allow"]); CTX["n27_feat_remapped"] = n
        return rep
    F17.place = place
    tmj0 = mass18.lib.to_model_json
    def to_model_json(B, blk, ids, name):
        sh = CTX.get("sh")
        if CUR.get("allow") is None or sh is None or sh.shape != B.shape: return tmj0(B, blk, ids, name)
        sid, _ = mass18.slab_table(); own_slab = {ids.index(b) for q in sid for b in [mass18.slab_base(q, ids)] if b is not None}
        T = c27.t27(); al = [b for b in sorted(CUR["allow"]) if b in own_slab]; half = B & (sh > 0); n_sw = n_full = 0
        for u in np.unique(blk[half]):
            if u < 0 or u in own_slab: continue
            m = half & (blk == u); ou = T.get(ids[u]); best = None
            if ou is not None:
                for b in al:
                    ob = T.get(ids[b])
                    if ob is None: continue
                    d = 100 * np.linalg.norm(np.array(ob["ok_side"]) - np.array(ou["ok_side"]))
                    if d <= SLAB_DE and (best is None or d < best[0]): best = (d, b)
            if best: blk[m] = best[1]; n_sw += int(m.sum())
            else: sh[m] = 0; n_full += int(m.sum())
        CTX["n27_slab"] = dict(swapped=n_sw, full=n_full)
        return tmj0(B, blk, ids, name)
    mass18.lib.to_model_json = to_model_json
    if o["shape"] or ON("N24_FRAME", True):                       # round 30: FRAME default ON
        try:
            sys.path.insert(0, f"{E}/v24"); import frame24
            v0 = frame24.variant
            def variant(base, shape, kinds_of):
                r = v0(base, shape, kinds_of)
                if r is None or CUR.get("plan") is None: return r
                T = frame24.table(); b = T["info"].get(base)
                if b is not None and (b["shape"] == shape or T["by"].get(T["tk"](b), {}).get(shape)): return r
                return r if c27.base_of(r) in CUR["plan"]["palette_all"] else None
            frame24.variant = variant
        except Exception as e: print("n27 frame24 hook failed:", e, flush=True)
