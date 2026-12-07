#!/usr/bin/env python3
"""v14: NB2-only (no Qwen anywhere) pooled hybrid. P14a = round-12 consensus on the NB2-only pool; P14 = + guard G14 (see PREREG.md)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, math
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v14"
sys.path.insert(0, f"{E}/v12"); sys.path.insert(0, f"{E}/v13")
import hybrid12 as H12, hybrid13 as H13
import lib
NEW = ("pagoda", "santorini_chapel", "onion_church", "panda"); POOL = ("o5", "o4", "o4r")   # NO o1
TOL = 0.15
def backend(s): return H13 if s in NEW else H12
def profile_rho(fm, sm):
    def norm(m):
        ys, xs = np.nonzero(m); m = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; h, w = m.shape
        im = Image.fromarray((m * 255).astype(np.uint8)).resize((max(1, round(w * 100 / h)), 100), Image.NEAREST); return np.asarray(im) > 127
    def ext(m): return np.array([ (np.nonzero(r)[0].max() - np.nonzero(r)[0].min() + 1) if r.any() else 0 for r in m], float)
    wf, ws = ext(norm(fm)), ext(norm(sm)); core = (wf >= 0.4 * wf.max()) & (ws > 0)
    return float(np.median(ws[core] / wf[core])) if core.sum() >= 10 else None
def wmedian(vals, ws):
    o = np.argsort(vals); v = np.array(vals)[o]; w = np.array(ws)[o]; c = np.cumsum(w); return float(v[np.searchsorted(c, 0.5 * c[-1])])
def guard(cands, H):
    """-> centre, rho, estimators list [(src, kind, rho, w)], per-source sheets"""
    sides = {}
    for c in [c for c in cands if c["kind"] == "side"]:
        if c["src"] not in sides or c["weight"] > sides[c["src"]]["weight"]: sides[c["src"]] = c
    tops = {c["src"]: c for c in cands if c["kind"] == "top"}; est = []; srcs = set()
    for src, sc in sides.items():
        est.append((src, "side", sc["rho"], sc["weight"])); srcs.add(src)
        fm = H.lib.load_view(f"{H.vdir(src)}/front.png")["mask"]; pr = profile_rho(fm, sc["mask"])
        if pr: est.append((src, "profile", pr, 0.8 * min(1.0, max(0.3, sc["weight"] / max(sc["weight"], 1e-6)))))   # trust folded in below
    # trust for E2/E3: reuse the sheet's top weight/0.8 when a top exists else the side weight at rh=1 (>=0.3)
    trust = {s: (tops[s]["weight"] / 0.8 if s in tops else 1.0) for s in srcs}
    est = [(s, k, r, (0.8 * trust[s] if k == "profile" else w)) for s, k, r, w in est]
    base = [e[2] for e in est if e[1] in ("side", "profile")]
    for src, t in tops.items():
        ref = wmedian(base, [1] * len(base)) if base else t["rho"]
        r = t["rho"] if abs(math.log(t["rho"] / ref)) <= abs(math.log(t["rho_rot"] / ref)) else t["rho_rot"]; rot = r != t["rho"] and t["rho"] != t["rho_rot"]
        est.append((src, "top", r, t["weight"])); srcs.add(src); t["_rot_pick"] = rot
    centre = wmedian([math.log(e[2]) for e in est], [e[3] for e in est]); centre = math.exp(centre)
    mem = [e for e in est if abs(math.log(e[2] / centre)) <= TOL]
    rho = math.exp(sum(e[3] * math.log(e[2]) for e in mem) / sum(e[3] for e in mem))
    return centre, rho, est, mem, sides, tops
def select(subj, guarded=True, pool=POOL):
    H = backend(subj); H11 = H.H11
    if not guarded: return H.select(subj, pool=pool, use_top=False, use_left=False)
    O = lib.load_view(lib.SUBJECTS[subj]["views"]["front"]); ctx = H11.analyse(subj); cands = []; infos = {}
    for o in pool:
        tag = f"{o}_{subj}"
        if tag in H.SPL9 or tag in H.SPL11: c, i = H.sheet_cands(subj, tag, ctx, O); cands += c; infos[tag] = i
    centre, rho, est, mem, sides, tops = guard(cands, H)
    srcs = sorted({e[0] for e in mem}); n_all = len({e[0] for e in est})
    sel = {"low_trust": ctx["low_trust"], "front_flat12": ctx["front_flat"], "rho": round(rho, 3), "centre": round(centre, 3), "n_sheets": n_all, "sheets_in_cluster": srcs,
           "single_sheet": n_all < 2, "estimators": [f"{s}.{k}={r:.2f}(w{w:.2f}){'*' if (s, k, r, w) in mem else ' OUT'}" for s, k, r, w in est], "rejected": {t: i["rejected"] for t, i in infos.items() if i["rejected"]}}
    od = f"{HERE}/views/{subj}"; os.makedirs(od, exist_ok=True); views = {}
    if ctx["low_trust"] and ctx["ref"] == "back": views["front"] = H11._mirror(ctx["cells"]["back"], f"{od}/front_from_back_mirrored.png"); a = ctx["aref"]; sel["front"] = "LOW-TRUST: sheet back elevation mirrored"
    else: views["front"] = lib.SUBJECTS[subj]["views"]["front"]; a = ctx["a0"]; sel["front"] = "user's original front"
    sc = sorted([c for c in cands if c["kind"] == "side"], key=lambda c: (abs(math.log(c["rho"] / rho)), -c["weight"]))
    if sc:
        c = sc[0]; views["right"] = c["path"] if c["view"] == "right" else H11._mirror(c["path"], f"{od}/right_mirrored.png"); off = abs(math.log(c["rho"] / rho))
        sel["right"] = f"{c['src']}.{c['view']} (own extent rho {c['rho']:.2f} vs consensus {rho:.2f}{' CONTAMINATED >25%' if off > math.log(1.25) else ''})"
    else: sel["right"] = "none"
    sel["top"] = "removed (no top carve)"; sel["left"] = "removed (no second-source carve)"
    if not ctx["low_trust"]:
        bk = sorted([c for c in cands if c["kind"] == "back" and c["iou_mirror"] >= 0.85], key=lambda c: -c["iou_mirror"])
        if bk: views["back"] = bk[0]["path"]; sel["back"] = f"{bk[0]['src']} (IoU vs mirrored user front {bk[0]['iou_mirror']:.2f})"
        else: sel["back"] = "none agrees (>=0.85)"
    else: sel["back"] = "became the front"
    return views, a, rho, sel
if __name__ == "__main__":
    out = {}
    for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus") + NEW:
        v, a, r, sel = select(s); print(s, json.dumps(sel)); out[s] = {"views": v, "a": a, "rho": r, "sel": sel}
    json.dump(out, open(f"{HERE}/hybrid_sel.json", "w"), indent=1, default=float)
