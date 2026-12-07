#!/usr/bin/env python3
"""v12 pooled hybrid. FREE: only the round-9 (o1 Qwen, o4/o4r NB2), round-11 (o5 NB2 pasted-front sheet) outputs + the user's original front. No re-ask step.
general rules (no per-subject constants):
 1. anchor: user front (W/H). LOW-TRUST (v11 rule): if its baseline flatness (12% tol) < 0.5 the primary sheet's (o5) flat BACK elevation, mirrored, replaces it and gives W/H.
 2. every pooled sheet (source) gives depth-ratio estimates rho=D/W from its side panel (width-anchored vs the sheet's own scale reference, height-anchored if fit-to-cell) and its top (both orientations).
    side/back panels that are not elevations (flat12 < .5) are rejected; side weight = trust*(1-min(.5, 1.5|ln rh|)); top weight .8*trust; trust = IoU of the sheet's front with the user front (o1/o5: 1).
 3. INDEPENDENT CROSS-SOURCE CHECK: each source (one generator call) votes at most once per cluster (its side, +0.5*its top if the top also agrees). Cluster = estimates within +-15% (ln) of a centre.
    cluster score = sum over sources. depth is `supported` only if >= 2 independent sources are in the winning cluster; confidence = best score / runner-up score. A lone side panel therefore cannot beat a
    cluster that two sources (or one source's side+top) support, and the report states when it was NOT cross-confirmed.
 4. side = best member of the winning cluster, left = member of a different source with IoU>=.85, top = member (rotated if its rotated hypothesis won), back = pooled back whose silhouette IoU vs the mirrored user front >= .85 (flat12>=.5, kept by split8)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, math
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v13"
sys.path.insert(0, f"{E}/v13"); import h11_13 as H11
import lib
from h11_13 import flat, iou, nrm, panel, _mirror, _rot90, FLAT_MIN, TOL
SPL9 = json.load(open(f"{E}/v13/split13_report.json")); SPL11 = H11.SPL
def kept_views(tag): return (SPL11 if tag.startswith("o5") else SPL9)[tag]["views"], (SPL11 if tag.startswith("o5") else SPL9)[tag]["checks"]["dropped"]
def vdir(tag): return f"{E}/v13/views/{tag}"
def sheet_cands(subj, tag, ctx, O):
    """-> (candidates, info) for one pooled sheet"""
    kv, dropped = kept_views(tag); cells = {v: f"{vdir(tag)}/{v}.png" for v in ("front", "right", "left", "back", "top") if os.path.exists(f"{vdir(tag)}/{v}.png")}
    info = {"tag": tag, "rejected": []}; src_front = panel(cells["front"]); fm = lib.load_view(cells["front"])["mask"]
    low = ctx["low_trust"]
    # scale reference panel
    if tag.startswith("o5"):
        refp = src_front if not low else panel(cells["back"]); trust = 1.0
    else:
        refp = src_front
        if tag.startswith("o1"): trust = 1.0
        elif low: trust = 1.0 if flat(fm) >= FLAT_MIN else 0.3
        else: trust = float(np.clip(iou(nrm(fm, O["mask"].shape), O["mask"]), 0.3, 1.0))
    info.update(trust=round(trust, 3), ref_h=int(refp["h"]), ref_w=int(refp["w"]))
    out = []; a_ref = ctx["aref"]
    for v in ("right", "left"):
        if v not in cells or v not in kv: continue
        p = panel(cells[v]); fl = flat(p["mask"])
        if fl < FLAT_MIN: info["rejected"].append(f"{v} flat12 {fl:.2f}"); continue
        rh = p["h"] / refp["h"]; fit = p["fill_w"] >= 0.9; rw = p["w"] / refp["w"]; rhh = (p["w"] / p["h"]) / a_ref
        out.append({"src": tag, "view": v, "kind": "side", "path": cells[v], "mask": p["mask"], "rho": rhh if fit else rw, "mode": "height-anch (fit)" if fit else "width-anch", "rh": rh, "flat": fl, "clipped": p["clipped"],
                    "weight": trust * (1 - min(0.5, 1.5 * abs(math.log(max(rh, 1e-3))))) * (0.5 if p["clipped"] else 1.0)})
    if "top" in cells and "top" in kv:
        p = panel(cells["top"]); out.append({"src": tag, "view": "top", "kind": "top", "path": cells["top"], "mask": p["mask"], "rho": p["h"] / p["w"], "rho_rot": p["w"] / p["h"], "weight": 0.8 * trust, "clipped": p["clipped"]})
    elif "top" in cells: info["rejected"].append("top dropped by split8: " + str(dropped.get("top")))
    if "back" in cells and "back" in kv:
        p = panel(cells["back"]); fl = flat(p["mask"]); ok = fl >= FLAT_MIN
        if not ok: info["rejected"].append(f"back flat12 {fl:.2f}")
        else: out.append({"src": tag, "view": "back", "kind": "back", "path": cells["back"], "mask": p["mask"], "flat": fl, "iou_mirror": None if low else iou(nrm(p["mask"], O["mask"].shape), O["mask"][:, ::-1])})
    return out, info
def consensus(cands):
    sides = {}
    for c in [c for c in cands if c["kind"] == "side"]:
        if c["src"] not in sides or c["weight"] > sides[c["src"]]["weight"]: sides[c["src"]] = c
    tops = {c["src"]: c for c in cands if c["kind"] == "top"}
    ests = [(s["rho"], s["weight"], s, "side", False) for s in sides.values()] + [(t["rho"], t["weight"], t, "top", False) for t in tops.values()] + [(t["rho_rot"], t["weight"], t, "top", True) for t in tops.values()]
    scored = []
    for r0 in {e[0] for e in ests}:
        mem = [e for e in ests if abs(math.log(e[0] / r0)) <= TOL]; per = {}
        for r, w, c, k, rot in mem:
            d = per.setdefault(c["src"], {"side": None, "top": None}); cur = d[k]
            if cur is None or w > cur[1]: d[k] = (r, w, c, rot)
        score = 0; members = []
        for src, d in per.items():
            sw = d["side"][1] if d["side"] else 0; tw = d["top"][1] if d["top"] else 0
            score += (sw + 0.5 * tw) if d["side"] else tw * (1.0 if not d["top"] else 1.0) * 0.5   # a lone top is only half a vote
            members += [m for m in (d["side"], d["top"]) if m]
        scored.append((score, r0, per, members))
    scored.sort(key=lambda x: -x[0]); best = scored[0]; second = next((s for s in scored if all(abs(math.log(s[1] / best[1])) > 2 * TOL for _ in [0])), None)
    return best, second, sides, tops
def select(subj, pool=("o5", "o4", "o4r", "o1"), use_top=True, use_left=True, carve_only=None):
    O = lib.load_view(lib.SUBJECTS[subj]["views"]["front"]); ctx = H11.analyse(subj)   # o5 context: low-trust, aref
    cands = []; infos = {}
    for o in pool:
        tag = f"{o}_{subj}"
        if tag in SPL9 or tag in SPL11:
            c, i = sheet_cands(subj, tag, ctx, O); cands += c; infos[tag] = i
    best, second, sides, tops = consensus(cands)
    score, r0, per, members = best
    rho = math.exp(sum(w * math.log(r) for r, w, _, _ in members) / sum(w for _, w, _, _ in members))
    nsrc = len(per); sel = {"low_trust": ctx["low_trust"], "front_flat12": ctx["front_flat"], "rho": round(rho, 3), "sources_in_cluster": sorted(per), "n_sources": nsrc, "cluster_score": round(score, 2),
                           "runner_up": None if not second else {"rho": round(second[1], 2), "score": round(second[0], 2), "sources": sorted(second[2])},
                           "confidence": None if not second else round(score / max(second[0], 1e-6), 2), "supported_cross_source": nsrc >= 2,
                           "estimates": {f"{c['src']}.{c['view']}": round(c["rho"], 2) for c in cands if c["kind"] == "side"} | {f"{c['src']}.top": f"{c['rho']:.2f}/{c['rho_rot']:.2f}" for c in cands if c["kind"] == "top"}, "rejected": {t: i["rejected"] for t, i in infos.items() if i["rejected"]}}
    od = f"{HERE}/views/{subj}"; os.makedirs(od, exist_ok=True); views = {}
    if ctx["low_trust"] and ctx["ref"] == "back": views["front"] = _mirror(ctx["cells"]["back"], f"{od}/front_from_back_mirrored.png"); a = ctx["aref"]; sel["front"] = "LOW-TRUST: o5 back elevation mirrored"
    else: views["front"] = lib.SUBJECTS[subj]["views"]["front"]; a = ctx["a0"]; sel["front"] = "user's original front"
    sm = sorted([m for m in members if m[2]["kind"] == "side"], key=lambda m: (-m[1], 0 if m[2]["src"].startswith("o5") else 1))
    if carve_only:   # post-hoc round-13 ablation: other-family panels may VOTE on depth but never supply the carving side silhouette while a sheet panel exists
        pref = [m for m in sm if m[2]["src"].split("_")[0] in carve_only] or [c for c in ([(c["rho"], c["weight"], c, False) for c in cands if c["kind"] == "side" and c["src"].split("_")[0] in carve_only])]
        if pref: sm = sorted(pref, key=lambda m: -m[1]); sel["carve_only"] = list(carve_only)
    if sm:
        c = sm[0][2]; views["right"] = c["path"] if c["view"] == "right" else _mirror(c["path"], f"{od}/right_mirrored.png"); sel["right"] = f"{c['src']}.{c['view']} ({c['mode']}, rho {c['rho']:.2f}, w {sm[0][1]:.2f})"
        for m in sm[1:]:
            c2 = m[2]
            if use_left and c2["src"] != c["src"]:
                x, y = nrm(c["mask"], (96, 96)), nrm(c2["mask"], (96, 96)); j = max(iou(x, y), iou(x, y[:, ::-1]))
                if j >= 0.85: views["left"] = c2["path"] if c2["view"] == "left" else _mirror(c2["path"], f"{od}/left_mirrored.png"); sel["left"] = f"{c2['src']}.{c2['view']} (IoU {j:.2f})"; break
    else:
        s0 = max([c for c in cands if c["kind"] == "side"], key=lambda c: c["weight"], default=None)
        if s0: views["right"] = s0["path"] if s0["view"] == "right" else _mirror(s0["path"], f"{od}/right_mirrored.png"); sel["right"] = f"{s0['src']}.{s0['view']} (fallback, not in the winning cluster)"
    tm = sorted([m for m in members if m[2]["kind"] == "top"], key=lambda m: -m[1])
    if use_top and tm:
        r, w, c, rot = tm[0]; views["top"] = c["path"] if not rot else _rot90(c["path"], f"{od}/top_rot_{c['src']}.png"); sel["top"] = f"{c['src']}.top{' rotated' if rot else ''} (rho {r:.2f})"
    else: sel["top"] = "none in the winning cluster" if use_top else "removed (variant)"
    if not ctx["low_trust"]:
        bk = sorted([c for c in cands if c["kind"] == "back" and c["iou_mirror"] >= 0.85], key=lambda c: -c["iou_mirror"])
        if bk: views["back"] = bk[0]["path"]; sel["back"] = f"{bk[0]['src']} (IoU vs mirrored user front {bk[0]['iou_mirror']:.2f})"
        else: sel["back"] = "none agrees (>=0.85)"
    else: sel["back"] = "became the front"
    return views, a, rho, sel
if __name__ == "__main__":
    out = {}
    for s in sys.argv[1:] or ("pagoda", "santorini_chapel", "onion_church", "panda"):
        v, a, r, sel = select(s); print(s, json.dumps(sel)); out[s] = {"views": v, "a": a, "rho": r, "sel": sel}
    json.dump(out, open(f"{HERE}/hybrid_sel.json", "w"), indent=1, default=float)
