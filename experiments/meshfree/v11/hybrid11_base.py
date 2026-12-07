#!/usr/bin/env python3
"""v10 front-anchored hybrid view selection. FREE: reads only v9 outputs + the original front drawing.
 rules (fixed a priori, generic, no per-subject constants):
  1. front = the user's original drawing, always.  W/H = its aspect (anchor).
  2. each generated panel gives an estimate of rho = D/W:
       side panel : width-anchored rho_w = w_side / w_front_in_same_sheet   (valid when the sheet keeps scale),
                    height-anchored rho_h = aspect_side / aspect_origfront (valid when the panel was fit-to-cell: bbox width >= 90% of the cell)
       top panel  : scale-free aspect, both orientations are candidates (generators often draw the plan rotated)
  3. sheet trust t = clip(IoU(gen front vs original front, bbox-normalised), .3, 1)  (o1: 1.0, its front IS the original)
     side weight = t * (1 - min(.5, 1.5|ln rh|))   (rh = panel height / sheet front height); top weight = .8 t
  4. consensus: the rho cluster (+-15% in ln) with the largest total weight (one vote per sheet+kind); D = consensus rho * W
  5. side = highest-weight member of the winning cluster; left = a member from a *different* sheet whose silhouette agrees (IoU>=.85)
     top = member of the winning cluster (rotated 90deg when its orientation hypothesis won); back = a panel whose silhouette agrees with the mirrored original front (IoU >= .85)
"""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, math
import numpy as np
from PIL import Image
E = f"{MFROOT}"; V9 = f"{E}/v9"; V11 = f"{E}/v11"; HERE = f"{E}/v11"
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/scripts")
import lib, lv8; lv8.install()
SPL = json.load(open(f"{V9}/split9_report.json")); SPL.update(json.load(open(f"{V11}/split11_report.json")))
TOL = float(os.environ.get('TOL10', 0.15))
def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))
def nrm(m, sh): return lib.rs(m, sh)
def cell_of(path): return Image.open(path).size
def sheet_info(tag, O):
    """front-in-sheet box, trust"""
    fp = f"{V11 if tag.startswith('o5') else V9}/views/{tag}/front.png"; Vf = lib.load_view(fp); b = Vf["box"]
    t = 1.0 if tag.startswith("o1") else float(np.clip(iou(nrm(Vf["mask"], O["mask"].shape), O["mask"]), 0.3, 1.0))
    return {"fw": b[3] - b[2], "fh": b[1] - b[0], "afr": (b[3] - b[2]) / (b[1] - b[0]), "trust": t, "iou_front": round(iou(nrm(Vf["mask"], O["mask"].shape), O["mask"]), 3)}
def flat(m, tol=0.04):
    """fraction of silhouette columns whose lowest pixel sits on the baseline: ~1 for an orthographic elevation, low for an elevated / 3/4 camera"""
    H, W = m.shape; cols = np.nonzero(m.any(0))[0]; bot = np.array([np.nonzero(m[:, c])[0].max() for c in cols]); return float((bot >= H - 1 - tol * H).mean())
FLAT_MIN = 0.5
def panels(subj, O, filt=True):
    a0 = O["mask"].shape[1] / O["mask"].shape[0]; out = []; info = {}
    for opt in ("o4", "o4r", "o1"):
        tag = f"{opt}_{subj}"
        if tag not in SPL: continue
        si = sheet_info(tag, O); info[tag] = si; views = SPL[tag]["views"]
        for v in ("right", "left", "top", "back"):
            if v not in views: continue
            p = views[v]; V = lib.load_view(p); b = V["box"]; w = b[3] - b[2]; h = b[1] - b[0]; cw, ch = cell_of(p)
            rh = h / si["fh"]
            fl = flat(V["mask"]) if v != "top" else None
            if filt and fl is not None and fl < FLAT_MIN: info.setdefault("rejected_not_elevation", []).append(f"{tag}.{v} flat {fl:.2f}"); continue   # rule 6 (added in iteration 2)
            e = {"flat": fl, "tag": tag, "view": v, "path": p, "mask": V["mask"], "w": w, "h": h, "rh": rh, "trust": si["trust"], "fill_w": w / cw}
            if v in ("right", "left"):
                rw = w / si["fw"]; rhh = (w / h) / a0; fit = e["fill_w"] >= 0.9
                e.update(rho=rhh if fit else rw, rho_w=rw, rho_h=rhh, mode="height-anch (fit-to-cell)" if fit else "width-anch",
                         weight=si["trust"] * (1 - min(0.5, 1.5 * abs(math.log(max(rh, 1e-3))))))
            elif v == "top":
                e.update(rho=h / w, rho_rot=w / h, weight=0.8 * si["trust"])
            if v != "back" or True: out.append(e)
    return a0, out, info
def pick(subj, O):
    a0, cands, info = panels(subj, O)
    sides = [c for c in cands if c["view"] in ("right", "left")]; tops = [c for c in cands if c["view"] == "top"]
    # one vote per sheet for the side (right and left of one sheet are copies of the same drawing): keep the right, else the left
    seen = {}; sv = []
    for c in sides:
        if c["tag"] not in seen or (c["view"] == "right"): seen[c["tag"]] = c
    sv = list(seen.values())
    ests = [(c["rho"], c["weight"], c, False) for c in sv] + [(c["rho"], c["weight"], c, False) for c in tops] + [(c["rho_rot"], c["weight"], c, True) for c in tops]
    best = None
    for r0, _, _, _ in ests:
        mem = {}; 
        for r, w, c, rot in ests:
            if abs(math.log(r / r0)) <= TOL:
                key = (c["tag"], c["view"] == "top")
                if key not in mem or w > mem[key][1]: mem[key] = (r, w, c, rot)
        tot = sum(w for _, w, _, _ in mem.values())
        if best is None or tot > best[0]: best = (tot, list(mem.values()))
    tot, mem = best
    rho = math.exp(sum(w * math.log(r) for r, w, _, _ in mem) / sum(w for _, w, _, _ in mem))
    side_m = sorted([m for m in mem if m[2]["view"] in ("right", "left")], key=lambda m: -m[1])
    top_m = sorted([m for m in mem if m[2]["view"] == "top"], key=lambda m: -m[1])
    supported = len(mem) >= 2
    if not side_m:   # no side panel in the winning cluster -> best side overall, flagged
        side_m = sorted([(c["rho"], c["weight"], c, False) for c in sv], key=lambda m: -m[1]); supported = False
    sel = {"supported": supported, "rho": round(rho, 3), "cluster": [f"{c['tag']}.{c['view']}{'(rot)' if rot else ''}:{r:.2f}" for r, _, c, rot in mem], "cluster_weight": round(tot, 2)}
    views = {}; os.makedirs(f"{HERE}/views/{subj}", exist_ok=True)
    views["front"] = lib.SUBJECTS[subj]["views"]["front"]
    # side
    if side_m:
        c = side_m[0][2]; views["right"] = c["path"]; sel["right"] = f"{c['tag']}.{c['view']} ({c['mode']}, rh {c['rh']:.2f}, w {side_m[0][1]:.2f})"
        # the pipeline treats 'right' as right; a left-view source is mirrored into it (a side view's silhouette is the same mirrored)
        if c["view"] == "left": views["right"] = _mirror(c["path"], f"{HERE}/views/{subj}/right_mirrored.png")
        for m in side_m[1:]:
            c2 = m[2]
            if c2["tag"] != c["tag"]:
                a, b = nrm(c["mask"], (96, 96)), nrm(c2["mask"], (96, 96)); j = max(iou(a, b), iou(a, b[:, ::-1]))
                if j >= 0.85: views["left"] = c2["path"] if c2["view"] == "left" else _mirror(c2["path"], f"{HERE}/views/{subj}/left_mirrored.png"); sel["left"] = f"{c2['tag']}.{c2['view']} (IoU {j:.2f} with right)"; break
                else: sel.setdefault("left_rejected", []).append(f"{c2['tag']}.{c2['view']} IoU {j:.2f}")
    # top
    if top_m:
        r, w, c, rot = top_m[0]; p = c["path"]
        if rot: p = _rot90(c["path"], f"{HERE}/views/{subj}/top_rot.png")
        views["top"] = p; sel["top"] = f"{c['tag']}.top{' rotated' if rot else ''} (rho {r:.2f})"
    else:
        sel["top"] = "dropped: no top agrees with the consensus depth ratio (" + ", ".join(f"{c['tag']} {c['rho']:.2f}/{c['rho_rot']:.2f}" for c in tops) + ")"
    # back: must agree with the mirrored original front
    bk = []
    for opt in ("o1", "o4", "o4r"):
        tag = f"{opt}_{subj}"
        if tag in SPL and "back" in SPL[tag]["views"]:
            V = lib.load_view(SPL[tag]["views"]["back"]); j = iou(nrm(V["mask"], O["mask"].shape), O["mask"][:, ::-1]); bk.append((j, tag, SPL[tag]["views"]["back"]))
    sel["back_candidates"] = [f"{t}:{j:.2f}" for j, t, _ in bk]
    ok = [b for b in bk if b[0] >= 0.85 and b[1:2] and any(c["tag"] == b[1] and c["view"] == "back" for c in cands)]
    if ok: j, t, p = max(ok); views["back"] = p; sel["back"] = f"{t} (IoU vs mirrored original front {j:.2f})"
    else: sel["back"] = "dropped: no back panel agrees with the original front (>=0.85)"
    return a0, rho, views, sel, info
def _mirror(src, dst): Image.open(src).transpose(Image.FLIP_LEFT_RIGHT).save(dst); return dst
def _rot90(src, dst): Image.open(src).transpose(Image.ROTATE_90).save(dst); return dst
def front_only_variant(subj, tag, O):
    """(a) alone: the sheet's own kept panels, front swapped for the original, dims anchored by the same rule applied to that sheet's side"""
    a0, cands, info = panels(subj, O, filt=False); views = dict(SPL[tag]["views"]); views["front"] = lib.SUBJECTS[subj]["views"]["front"]
    sd = [c for c in cands if c["tag"] == tag and c["view"] in ("right", "left")]
    c = sd[0]; return a0, c["rho"], views, {"side": f"{c['tag']}.{c['view']} {c['mode']} rho {c['rho']:.2f}"}
if __name__ == "__main__":
    out = {}
    for s in ("castle", "tavern", "fox", "bus"):
        O = lib.load_view(lib.SUBJECTS[s]["views"]["front"]); a0, rho, views, sel, info = pick(s, O)
        out[s] = {"a0": round(a0, 3), "rho": rho, "views": views, "sel": sel, "sheet_info": info}
        print(s, "a0", round(a0, 2), "rho", round(rho, 2), json.dumps(sel))
    json.dump(out, open(f"{HERE}/hybrid_sel{os.environ.get('SUF','')}.json", "w"), indent=1, default=float)
