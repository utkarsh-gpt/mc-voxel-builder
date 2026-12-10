"""round 28, REPORT ONLY: measure each material's surface-texture noise on the ortho sheet panels and see which Minecraft blocks that noise
would pick. No builds, no model change, no fal, no LLM. Rules written here BEFORE any noise number was computed (I had only printed the
v27 plans' material lists, the P_calm_two bases and the table's noise distribution 1.4-11, median 5.0).

INPUTS (read only): v27/runs/P_calm_two/plans/pal_<s>.json (materials: listed colour, named block, mat19's drawn centre, role; groups: the
current palette27 base), run19/run20.json of that run (model dims), the panels the build used (photo subjects: v19/views/o5_<s>/front,
right, back, top + their split8 masks; small set: hybrid14.select views + lib.load_view masks), v27/cache/blocks27.json (block noise).
Subjects: st_james, university_college, robarts, mississauga_ss, cathedral; castle, tavern, pagoda, onion_church, santorini_chapel
(the ones with a material list; fox / bus / panda have none).

S1 PIXEL -> MATERIAL (mat19 rule 1 in 2D): panel pixels inside the mask, smoothed once with a 1-px Gaussian (so speckle does not flip
   the assignment), go to the nearest of the plan's drawn centres in CIELab, L* at half weight (mat19.WV). 3D face sampling is not
   reproduced: a panel pixel gets the material a 2D nearest-centre rule gives.
S2 CLEAN PIXELS per (panel, material): the material's region eroded by 2 px (material and silhouette borders), minus FEATURE pixels.
   Feature = gradient magnitude (3 OKLab channels, np.gradient) of the mask-normalised sigma=2 px Gaussian image above the 90th percentile
   of that gradient over the silhouette (eroded 3 px), dilated 1 px: windows, doors, trim edges, drawn joints with strong contrast.
   sigma=2 so speckle does not count as an edge. A (panel, material) with < 400 clean px is not measured; a material with < 1500 clean px in
   all panels together is "too small" (reported, excluded from the pooled ranking and the calibration).
S3 NOISE (OKLab, 100 x mean Euclidean distance, the same unit as the block table's `noise` = mean distance of a texture's pixels from
   its mean). ppb = silhouette bbox height / the model's height in blocks (per panel; the top panel uses the front's); sb = clip(ppb/2, 1.5, 8).
   Low-pass LP_s = mask-normalised Gaussian over the CLEAN pixels of the material only (never mixes materials/features).
     total   = mean || lab - LP_sb ||                 everything finer than ~ one block (comparable to the block `noise`; PRIMARY)
     speckle = mean || lab - LP_1 ||                  1-px scale: generator / compression speckle
     pattern = mean || LP_1 - LP_sb ||                1 px .. 1 block: the mid band, the drawn block pattern (mortar, ashlar, panel joints)
     lum     = total on L only
   A material's value = pixel-weighted mean over its panels. Floor check: the same `speckle` on the blank (outside the mask, eroded) area.
   Cross-panel check: per building, Spearman rho of the materials' `total` between each pair of panels (>= 3 materials with data).
S4 CALIBRATION sheet noise -> block noise. Monotone quantile map: the material's rank q (average ranks, 0..1) among all pooled measured
   materials (all subjects, all roles) -> target block noise = the q-quantile of the block `noise` of the allowed table blocks of the
   material's KIND (kind of the named block, mat19.KIND; non-flat, non-decor, non-glass; < 12 blocks -> all kinds). The map uses
   `total`; `pattern` gives a second target (robustness only).
   PRE-REGISTERED EXPECTATIONS, all on `total` (ranking, not the map):
     E1a  st_james 'sandstone wall' > robarts 'textured brown-grey infill'      E1b  > robarts 'light precast panel'
     E1c  st_james 'sandstone wall' > mississauga 'grey penthouse'             E1d  > mississauga 'white dome membrane'
     E2a  st_james wall > cathedral 'tan limestone'    E2b  cathedral 'tan limestone' > median of {robarts infill, robarts light panel,
          mississauga penthouse, mississauga membrane}        (stone is mid)
     E3   st_james 'copper roof' <= median `total` of all measured wall-role materials  (copper roof smooth-ish; glass is never a listed
          material, so glass is not tested)
   Verdict: PASS = every testable expectation holds; PARTIAL = >= 5/7 of the testable ones; FAIL below that.
   (Amended after the first run, before any verdict was read: an expectation whose material was not measurable, < 1500 clean px, is UNTESTABLE and
   dropped from the count instead of crashing; this hit E1d, mississauga's white dome membrane.) Also reported, same verdict style: the same 7 on `pattern`, and on panel-relative values
   (total / median total of that panel's measured materials). Signal check: median over buildings of the median pairwise cross-panel Spearman
   rho >= 0.5 -> "consistent between panels"; else the numbers are mostly panel-specific (generator) variation. Nothing is tuned to pass.
S5 NOISE-MATCHED BASE per material (palette27 R3 colour criteria): face = top for roof role, else side; listed = the list's colour in OKLab;
   dE = 100 x OKLab distance of the block's face to listed; kind = the named block's kind. Candidates: allowed table blocks (the build's
   v4b table, not flat, not decor unless named, not glass) of that kind, not taken by a larger-share material's proposal.
   NM1 the named block stays when it is a candidate, dE <= 30 (palette27 NAMED_DE) and |noise - target| <= 2.5 (palette27 NOISE_TOL).
   NM2 else the candidate with dE <= 12 minimising |noise - target| / 2.5 + dE / 6, named block -0.5.
   NM3 no candidate within dE 12: keep the current palette27 base, flagged.
   Materials are handled by share, largest first. Compared with the plan's current base (colour pick + named default).
   A swap is "robust" when the `pattern`-based target proposes the same block. Not done here (next step): ramps (R4), roles, salt.
OUTPUTS: v28/noise28.json, v28/renders/noise_<s>.png (per material: sheet crop | |high-pass| map | current block | proposed block) and
overview28.png, v28/NOISE_RESULTS.md (written by hand from the json).   usage: python noise28.py   (about 1 min; MC_BLOCKS must be set)
"""
import os, sys, json, itertools
import numpy as np
from scipy import ndimage
from skimage import color as skc
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for v in ("v27", "v19", "v18", "v17", "v16", "v14"): sys.path.insert(0, f"{E}/{v}")
import c27, table27
from c27 import rgb_to_ok
RUN = f"{E}/v27/runs/P_calm_two"
PHOTO = ["st_james", "university_college", "robarts", "mississauga_ss", "cathedral"]; SMALL = ["castle", "tavern", "pagoda", "onion_church", "santorini_chapel"]
WV = np.array([0.5, 1.0, 1.0]); MIN_PANEL = 400; MIN_TOTAL = 1500; ERODE = 2; GR_PCT = 90; NAMED_DE = 30.0; NOISE_TOL = 2.5; DE_NM = 12.0
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def gmask(x, w, s):
    """mask-normalised Gaussian of x (HxWxC) over weight mask w"""
    w = w.astype(float); den = ndimage.gaussian_filter(w, s, truncate=3, mode="constant")
    num = np.stack([ndimage.gaussian_filter(x[..., c] * w, s, truncate=3, mode="constant") for c in range(x.shape[-1])], -1)
    return num / np.maximum(den, 1e-6)[..., None], den

def load_panels(s):
    """-> {panel: (rgb uint8 cropped to the silhouette bbox, mask)}"""
    out = {}
    if s in PHOTO:
        d = f"{E}/v19/views/o5_{s}"
        for n in ("front", "right", "back", "top"):
            if os.path.exists(f"{d}/{n}.png"): out[n] = (np.asarray(Image.open(f"{d}/{n}.png").convert("RGB")), np.asarray(Image.open(f"{d}/{n}_mask.png")) > 0)
    else:
        import hybrid14 as H14, lib
        views, _, _, _ = H14.select(s)
        for n, p in views.items():
            v = lib.load_view(p); out[n] = (np.asarray(v["rgb"]), np.asarray(v["mask"]) > 0)
    res = {}
    for n, (a, m) in out.items():
        if a.shape[:2] != m.shape: continue
        ys, xs = np.nonzero(m)
        if len(ys) < 2000: continue
        sl = (slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)); res[n] = (a[sl], m[sl])
    return res

def measure_panel(rgb, mask, centres, ppb):
    lab_c = skc.rgb2lab(rgb.astype(float) / 255); ok = rgb_to_ok(rgb.astype(float)); mask = mask.astype(bool)
    sb = float(np.clip(ppb / 2, 1.5, 8))
    sm1, _ = gmask(skc.rgb2lab(rgb.astype(float) / 255), mask, 1.0)
    d = np.stack([np.linalg.norm((sm1 - c) * WV, axis=-1) for c in centres], -1); asg = np.where(mask, d.argmin(-1), -1)
    g2, _ = gmask(ok, mask, 2.0); gy = [np.gradient(g2[..., c]) for c in range(3)]
    gm = np.sqrt(sum(a[0] ** 2 + a[1] ** 2 for a in gy)); core = ndimage.binary_erosion(mask, iterations=3)
    thr = np.percentile(gm[core], GR_PCT) if core.sum() > 50 else np.inf; feat = ndimage.binary_dilation(gm > thr, iterations=1)
    res = []; hp_map = np.zeros(mask.shape); clean_all = np.zeros(mask.shape, int) - 1
    for j in range(len(centres)):
        reg = ndimage.binary_erosion(asg == j, iterations=ERODE) & ~feat; n = int(reg.sum())
        if n < MIN_PANEL: res.append(dict(n=n)); continue
        l1, _ = gmask(ok, reg, 1.0); lb, _ = gmask(ok, reg, sb)
        tot = np.linalg.norm(ok - lb, axis=-1); spk = np.linalg.norm(ok - l1, axis=-1); pat = np.linalg.norm(l1 - lb, axis=-1); lum = np.abs(ok[..., 0] - lb[..., 0])
        res.append(dict(n=n, total=100 * float(tot[reg].mean()), speckle=100 * float(spk[reg].mean()), pattern=100 * float(pat[reg].mean()), lum=100 * float(lum[reg].mean())))
        hp_map[reg] = tot[reg]; clean_all[reg] = j
    blank = ndimage.binary_erosion(~ndimage.binary_dilation(mask, iterations=4), iterations=2); floor = None
    if blank.sum() > 2000:
        l1, _ = gmask(ok, blank, 1.0); floor = 100 * float(np.linalg.norm(ok - l1, axis=-1)[blank].mean())
    return dict(ppb=round(float(ppb), 2), sigma_b=round(sb, 2), thr_grad=float(thr), feature_frac=round(float(feat[mask].mean()), 3), mats=res, blank_speckle=floor), (asg, hp_map, clean_all)

def spearman(a, b):
    from scipy.stats import spearmanr
    return float(spearmanr(a, b)[0])

def run():
    T = c27.t27(); import mass18, mat19
    ids, _ = mass18.v4b.block_table(); ids = list(ids); fam = mat19.families(); kind = lambda b: mat19.KIND.get(fam.get(b), "masonry")
    decor = lambda i: any(i.startswith(d) or d in i for d in ("chiseled_", "cracked_", "mossy_", "moss_block", "gilded_"))
    FLAT = lambda i: (i.endswith("_concrete") or i == "terracotta" or (i.endswith("_terracotta") and "glazed" not in i) or i in ("quartz_block", "smooth_quartz"))
    allowed = [i for i in ids if i in T and not FLAT(i) and "glass" not in i]
    r19 = json.load(open(f"{RUN}/run19.json")); r20 = json.load(open(f"{RUN}/run20.json"))
    out = {"rules": "see noise28.py docstring", "subjects": {}}; maps = {}
    for s in PHOTO + SMALL:
        plan = json.load(open(f"{RUN}/plans/pal_{s}.json")); r = r19.get(f"M18_{s}") or r20.get(f"R20_{s}"); Wd, Hd, Dd = r["dims"]
        panels = load_panels(s); centres = [np.array(m["drawn_lab"], float) for m in plan["materials"]]
        pr = {}; front_ppb = None
        for n in ("front", "right", "back", "top"):
            if n not in panels: continue
            a, m = panels[n]; ppb = a.shape[0] / Hd if n != "top" else (front_ppb or a.shape[0] / Hd)
            if n == "front": front_ppb = ppb
            if n == "top": ppb = front_ppb or ppb
            pr[n], maps[(s, n)] = measure_panel(a, m, centres, ppb)
        mats = []
        for j, m in enumerate(plan["materials"]):
            per = {n: pr[n]["mats"][j] for n in pr if pr[n]["mats"][j].get("n", 0) >= MIN_PANEL}; tot_n = sum(v["n"] for v in per.values()); row = dict(idx=j, name=m["name"], role=m["role"], listed=m["listed"], named=m["named"], share=m["share"], n_clean=tot_n, per_panel=per)
            if tot_n >= MIN_TOTAL:
                for k in ("total", "speckle", "pattern", "lum"): row[k] = round(sum(v[k] * v["n"] for v in per.values()) / tot_n, 3)
                med = {n: np.median([x["total"] for x in (pr[n]["mats"][q] for q in range(len(plan["materials"]))) if x.get("n", 0) >= MIN_PANEL]) for n in per}
                row["rel_total"] = round(sum(v["total"] / med[n] * v["n"] for n, v in per.items()) / tot_n, 3)
                row["rel_pattern"] = round(sum(v["pattern"] / med[n] * v["n"] for n, v in per.items()) / tot_n, 3) if all(med[n] > 0 for n in per) else None
            else: row["too_small"] = True
            g = [g for g in plan["groups"] if j in g["member_idx"]][0]; row.update(cur_base=g["base"], cur_why=g["base_why"], mat19_block=g["mat19_block"], cur_noise=T[g["base"]]["noise"], face=g["face"])
            mats.append(row)
        cons = []
        for a_, b_ in itertools.combinations(pr, 2):
            idx = [j for j in range(len(mats)) if pr[a_]["mats"][j].get("n", 0) >= MIN_PANEL and pr[b_]["mats"][j].get("n", 0) >= MIN_PANEL]
            if len(idx) >= 3: cons.append(dict(pair=f"{a_}/{b_}", n=len(idx), rho=round(spearman([pr[a_]["mats"][j]["total"] for j in idx], [pr[b_]["mats"][j]["total"] for j in idx]), 3)))
        out["subjects"][s] = dict(dims=[Wd, Hd, Dd], panels={n: {k: v for k, v in pr[n].items() if k != "mats"} for n in pr}, materials=mats, cross_panel=cons)
    # ---- S4 calibration
    pool = [(s, m) for s, d in out["subjects"].items() for m in d["materials"] if "total" in m]
    def ranks(key):
        v = np.array([m[key] for s, m in pool], float); from scipy.stats import rankdata
        return (rankdata(v) - 1) / max(len(v) - 1, 1)
    q_tot, q_pat = ranks("total"), ranks("pattern")
    def kind_noise(k):
        v = np.array([T[i]["noise"] for i in allowed if kind(i) == k]); return v if len(v) >= 12 else np.array([T[i]["noise"] for i in allowed])
    for (s, m), qt, qp in zip(pool, q_tot, q_pat):
        k = kind(m["named"]); m["kind"] = k; m["q_total"] = round(float(qt), 3); m["q_pattern"] = round(float(qp), 3)
        m["target"] = round(float(np.quantile(kind_noise(k), qt)), 2); m["target_pattern"] = round(float(np.quantile(kind_noise(k), qp)), 2)
    get = lambda s, name, key="total": next((m.get(key) for m in out["subjects"][s]["materials"] if m["name"] == name and key in m), None)
    def expectations(key):
        sj = get("st_james", "sandstone wall", key); inf = get("robarts", "textured brown-grey infill", key); lp = get("robarts", "light precast panel", key)
        pe = get("mississauga_ss", "grey penthouse", key); me = get("mississauga_ss", "white dome membrane", key); cat = get("cathedral", "tan limestone", key); cu = get("st_james", "copper roof", key)
        smooth = [x for x in (inf, lp, pe, me) if x is not None]
        walls = [m[key] for s, m in pool if m["role"] == "wall" and m.get(key) is not None]
        def cmp(a, b, op): return None if a is None or b is None else bool(op(a, b))
        md = float(np.median(smooth)); mw = float(np.median(walls))
        ex = {"E1a": (sj, inf, cmp(sj, inf, lambda a, b: a > b)), "E1b": (sj, lp, cmp(sj, lp, lambda a, b: a > b)), "E1c": (sj, pe, cmp(sj, pe, lambda a, b: a > b)), "E1d": (sj, me, cmp(sj, me, lambda a, b: a > b)),
              "E2a": (sj, cat, cmp(sj, cat, lambda a, b: a > b)), "E2b": (cat, md, cmp(cat, md, lambda a, b: a > b)), "E3": (cu, mw, cmp(cu, mw, lambda a, b: a <= b))}
        testable = {k: v for k, v in ex.items() if v[2] is not None}; n = sum(v[2] for v in testable.values()); frac = n / max(len(testable), 1)
        f = lambda x: None if x is None else round(float(x), 3)
        return dict(results={k: dict(a=f(v[0]), b=f(v[1]), ok=v[2]) for k, v in ex.items()}, passed=n, testable=len(testable), verdict="PASS" if n == len(testable) else "PARTIAL" if frac >= 5 / 7 - 1e-9 else "FAIL")
    for s_, m in pool:                       # POST-HOC robustness (added after the first verdict, reported separately): side panels only, no top panel
        ps = {n: v for n, v in m["per_panel"].items() if n != "top"}; nn = sum(v["n"] for v in ps.values())
        if nn >= MIN_TOTAL: m["total_sides"] = round(sum(v["total"] * v["n"] for v in ps.values()) / nn, 3)
    out["calibration"] = {k: expectations(k) for k in ("total", "pattern", "rel_total", "total_sides")}
    cs = [np.median([c["rho"] for c in d["cross_panel"]]) for d in out["subjects"].values() if d["cross_panel"]]
    out["calibration"]["cross_panel_median_rho"] = round(float(np.median(cs)), 3) if cs else None; out["calibration"]["cross_panel_by_subject"] = {s: [c["rho"] for c in d["cross_panel"]] for s, d in out["subjects"].items()}
    out["calibration"]["blank_speckle_floor"] = {s: {n: p["blank_speckle"] for n, p in d["panels"].items()} for s, d in out["subjects"].items()}
    out["calibration"]["speckle_share_median"] = round(float(np.median([m["speckle"] / m["total"] for s, m in pool])), 3)
    out["calibration"]["pool_n"] = len(pool)
    # ---- S5 proposals
    for s, d in out["subjects"].items():
        used = set(); plan = json.load(open(f"{RUN}/plans/pal_{s}.json"))
        for m in sorted([x for x in d["materials"] if "total" in x], key=lambda x: -x["share"]):
            for key, tgt_key in (("prop", "target"), ("prop_pattern", "target_pattern")):
                tgt = m[tgt_key]; face = "top" if m["role"] == "roof" else "side"; listed = rgb_to_ok([int(m["listed"][q:q + 2], 16) for q in (1, 3, 5)]); k = m["kind"]
                dE = lambda i: 100 * float(np.linalg.norm(np.array(T[i]["ok_" + face]) - listed))
                taken = used if key == "prop" else set()
                cand = [i for i in allowed if kind(i) == k and i not in taken and (not decor(i) or i == m["named"])]
                nb = m["named"]
                if nb in cand and dE(nb) <= NAMED_DE and abs(T[nb]["noise"] - tgt) <= NOISE_TOL: pick, why = nb, "NM1 named fits noise"
                else:
                    near = [i for i in cand if dE(i) <= DE_NM]
                    if near: pick = min(near, key=lambda i: abs(T[i]["noise"] - tgt) / NOISE_TOL + dE(i) / 6 - (0.5 if i == nb else 0)); why = "NM2"
                    else: pick, why = m["cur_base"], "NM3 no candidate within dE 12: kept current"
                if key == "prop": used.add(pick); m.update(prop=pick, prop_why=why, prop_noise=T[pick]["noise"], prop_dE=round(dE(pick), 1), cur_dE=round(dE(m["cur_base"]), 1))
                else: m["prop_pattern"] = pick
            m["swap"] = m["prop"] != m["cur_base"]; m["swap_robust"] = bool(m["swap"] and m["prop"] == m["prop_pattern"])
    json.dump(out, open(f"{HERE}/noise28.json", "w"), indent=1, default=float)
    return out, maps

# ------------------------------------------------------------------ renders
def tex(bid, face, S=64):
    B = c27.bj(); b = c27.base_of(bid); t = (B.get(b) or B.get(bid) or {}).get("textures") or {}; nm = t.get(face) or t.get("side") or t.get("all") or [f"minecraft:block/{b}"]
    nm = nm[0] if isinstance(nm, list) else nm; _, f0 = table27.tex_pixels(nm)
    if f0 is None: return Image.new("RGB", (S, S), (255, 0, 255))
    t16 = Image.fromarray(f0[:16, :16, :3].astype(np.uint8)); big = Image.new("RGB", (32, 32)); [big.paste(t16, (x, y)) for x in (0, 16) for y in (0, 16)]; return big.resize((S, S), Image.NEAREST)
def best_crop(s, j, maps, panels, W=88):
    best = None
    for n in panels:
        asg, hp, cl = maps[(s, n)]; m = (cl == j).astype(float)
        if m.sum() < 50: continue
        c = ndimage.uniform_filter(m, W)[W // 2:-(W // 2) or None, W // 2:-(W // 2) or None] if min(m.shape) > W else None
        if c is None: continue
        y, x = np.unravel_index(c.argmax(), c.shape)
        if best is None or c.max() > best[0]: best = (c.max(), n, y, x)
    return best
def render(out, maps):
    f = ImageFont.truetype(FONT, 11); fb = ImageFont.truetype(FONT, 12); C = 150; tiles = {}
    for s, d in out["subjects"].items():
        panels = load_panels(s); rows = [m for m in d["materials"]]; H = 28 + 190 * len(rows); img = Image.new("RGB", (4 * (C + 10) + 270, H), (248, 248, 248)); dr = ImageDraw.Draw(img)
        dr.text((6, 4), f"{s}  sheet noise vs block noise  (OKLab x100; total = fine detail below ~1 block, speckle = 1 px, pattern = 1 px..1 block)", fill=(0, 0, 0), font=fb)
        for r, m in enumerate(rows):
            y = 26 + 190 * r; hd = f"{m['name']} [{m['role']}]  share {m['share']}"; dr.text((6, y), hd, fill=(0, 0, 0), font=fb)
            for q, t in enumerate(("sheet crop", "|high-pass| (clean px)", "current: " + m["cur_base"], "proposed: " + m.get("prop", "-"))): dr.text((6 + q * (C + 10), y + 14), t[:26], fill=(70, 70, 70), font=f)
            if "total" in m:
                bc = best_crop(s, m["idx"], maps, panels)
                if bc:
                    _, n, yy, xx = bc; a = panels[n][0]; W = 88; crop = Image.fromarray(a[yy:yy + W, xx:xx + W]).resize((C, C), Image.NEAREST); img.paste(crop, (6, y + 28))
                    hp = maps[(s, n)][1][yy:yy + W, xx:xx + W]; cl = maps[(s, n)][2][yy:yy + W, xx:xx + W] == m["idx"]; v = np.clip(hp / 0.06, 0, 1) * 255; g = np.stack([v, v, v], -1); g[~cl] = (40, 40, 90)
                    img.paste(Image.fromarray(g.astype(np.uint8)).resize((C, C), Image.NEAREST), (6 + C + 10, y + 28)); dr.text((6, y + 28 + C - 12), f"panel {n}", fill=(255, 0, 0), font=f)
                face = m["face"]; img.paste(tex(m["cur_base"], face, C), (6 + 2 * (C + 10), y + 28)); img.paste(tex(m["prop"], face, C), (6 + 3 * (C + 10), y + 28))
                x0 = 4 * (C + 10) + 14; L = [f"sheet total {m['total']:.2f}  (q {m['q_total']:.2f})", f"  speckle {m['speckle']:.2f}  pattern {m['pattern']:.2f}", f"  clean px {m['n_clean']}",
                    f"target block noise {m['target']:.1f}", f"current {m['cur_base']}", f"  noise {m['cur_noise']:.2f} dE {m['cur_dE']}", f"proposed {m['prop']}", f"  noise {m['prop_noise']:.2f} dE {m['prop_dE']}", f"  {m['prop_why'][:34]}",
                    ("SWAP" + (" (robust)" if m["swap_robust"] else "")) if m["swap"] else "same block"]
                for q, t in enumerate(L): dr.text((x0, y + 28 + q * 14), t, fill=(0, 0, 0) if q != 9 else (160, 0, 0), font=f)
                tiles[(s, m["name"])] = (m, crop if bc else None)
            else: dr.text((6, y + 40), f"too small / not measured ({m['n_clean']} clean px)", fill=(160, 0, 0), font=f)
        img.save(f"{HERE}/renders/noise_{s}.png")
    # overview: all measured materials sorted by sheet noise
    items = sorted(tiles.items(), key=lambda kv: kv[1][0]["total"]); cols = 6; cw, ch = 290, 120; rows_n = (len(items) + cols - 1) // cols
    ov = Image.new("RGB", (cols * cw, 40 + rows_n * ch), (248, 248, 248)); dr = ImageDraw.Draw(ov)
    dr.text((6, 6), f"materials sorted by sheet noise (total, OKLab x100), smoothest first.  each tile: sheet crop | current block | proposed block.  n={len(items)}", fill=(0, 0, 0), font=fb)
    for k, ((s, nm), (m, crop)) in enumerate(items):
        x = (k % cols) * cw + 4; y = 30 + (k // cols) * ch
        if crop is not None: ov.paste(crop.resize((72, 72), Image.NEAREST), (x, y))
        ov.paste(tex(m["cur_base"], m["face"], 72), (x + 78, y)); ov.paste(tex(m["prop"], m["face"], 72), (x + 156, y))
        dr.text((x, y + 74), f"{s[:12]}: {nm[:22]}", fill=(0, 0, 0), font=f); dr.text((x, y + 87), f"sheet {m['total']:.2f} (spk {m['speckle']:.2f} pat {m['pattern']:.2f}) -> {m['target']:.1f}", fill=(0, 0, 90), font=f)
        dr.text((x, y + 100), f"{m['cur_base'][:12]} {m['cur_noise']:.1f} > {m['prop'][:12]} {m['prop_noise']:.1f}", fill=(160, 0, 0) if m["swap"] else (60, 60, 60), font=f)
    ov.save(f"{HERE}/renders/overview28.png")
if __name__ == "__main__":
    o, m = run(); render(o, m)
    print(json.dumps(o["calibration"], default=float)[:3000])
