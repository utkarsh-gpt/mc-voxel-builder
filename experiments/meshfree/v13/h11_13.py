#!/usr/bin/env python3
"""v11 hybrid on the new NB2 sheet (+ optional single-panel re-ask). Rules = v10 hybrid (consensus depth ratio, flatness, mirror/back checks, rotated top allowed)
plus the approved LOW-TRUST rule: if the user's front is not orthographic (baseline flatness < 0.5) it is NOT the silhouette/scale anchor:
the sheet's own flat BACK elevation (mirrored) becomes the front, W/H and the same-sheet scale reference come from it, and the user's front only seeds nothing else.
offline re-ask triggers (computed here, free): (i) panel dropped by split8, (ii) flat<0.5 (right/back), (iii) panel height vs reference height outside .85-1.15,
(iv) right/top depth-ratio disagreement >15% (a top that agrees after a 90deg rotation is rotated offline, NOT re-asked), (v) back IoU vs mirrored trusted front <0.85."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, os, json, math
import numpy as np
from PIL import Image
E = f"{MFROOT}"; HERE = f"{E}/v13"; V11 = HERE
sys.path.insert(0, f"{E}/v2"); sys.path.insert(0, f"{E}/v8/sheet"); sys.path.insert(0, f"{E}/scripts"); sys.path.append(f"{E}/v7/sheet")
import lib, lv8; lv8.install()
sys.path.insert(0, f"{E}/v8"); import extras
import split8
SPL = json.load(open(f"{V11}/split13_report.json"))
TOL = 0.15; FLAT_MIN = 0.5
def iou(a, b): return float((a & b).sum() / max((a | b).sum(), 1))
def nrm(m, sh): return lib.rs(m, sh)
def flat(m, tol=0.12):
    H, W = m.shape; cols = np.nonzero(m.any(0))[0]; bot = np.array([np.nonzero(m[:, c])[0].max() for c in cols]); return float((bot >= H - 1 - tol * H).mean())
def _mirror(src, dst): Image.open(src).transpose(Image.FLIP_LEFT_RIGHT).save(dst); m = src[:-4] + "_mask.png"; (Image.open(m).transpose(Image.FLIP_LEFT_RIGHT).save(dst[:-4] + "_mask.png") if os.path.exists(m) else None); return dst
def _rot90(src, dst): Image.open(src).transpose(Image.ROTATE_90).save(dst); m = src[:-4] + "_mask.png"; (Image.open(m).transpose(Image.ROTATE_90).save(dst[:-4] + "_mask.png") if os.path.exists(m) else None); return dst
def clean_reask(subj, face, raw):
    """run split8's cell cleaner on a re-asked single image so it gets the same white-normalising + sidecar mask as sheet cells"""
    od = f"{V11}/views/o5re_{subj}"; os.makedirs(od, exist_ok=True); a, bg, notes, om = split8.clean_cell(np.asarray(Image.open(raw).convert("RGB")))
    p = f"{od}/{face}.png"; Image.fromarray(a).save(p); Image.fromarray((om * 255).astype(np.uint8)).save(f"{od}/{face}_mask.png"); return p
def panel(path):
    V = lib.load_view(path); b = V["box"]; cw, ch = Image.open(path).size
    m = max(2, int(0.01 * min(cw, ch))); clipped = bool(b[0] <= m or b[2] <= m or b[1] >= ch - m or b[3] >= cw - m)
    return {"path": path, "mask": V["mask"], "w": b[3] - b[2], "h": b[1] - b[0], "fill_w": (b[3] - b[2]) / cw, "fill_h": (b[1] - b[0]) / ch, "clipped": clipped}
def analyse(subj, reask=None, force_trust=False):
    """-> context dict. reask = {face: raw png path} replaces that panel."""
    O = lib.load_view(lib.SUBJECTS[subj]["views"]["front"]); a0 = O["mask"].shape[1] / O["mask"].shape[0]; ff = flat(O["mask"])
    tag = f"o5_{subj}"; cells = {v: f"{V11}/views/{tag}/{v}.png" for v in ("front", "right", "back", "top")}; kept = SPL[tag]["views"]; dropped = SPL[tag]["checks"]["dropped"]
    for face, raw in (reask or {}).items(): cells[face] = clean_reask(subj, face, raw); kept = {**kept, face: cells[face]}; dropped = {k: v for k, v in dropped.items() if k != face}
    P = {v: panel(p) for v, p in cells.items() if os.path.exists(p)}
    for face in (reask or {}): P[face]["single"] = True   # a single re-asked image has its own scale: no sheet-scale (rh / width-anchored) checks
    for v in ("right", "back"): P[v]["flat"] = flat(P[v]["mask"]) if v in P else None
    low = (ff < FLAT_MIN) and not force_trust
    # reference (scale) panel: the pasted user front when trusted; else the sheet's own flat back elevation (else right)
    ref = "front" if not low else ("back" if "back" in P and P["back"]["flat"] >= FLAT_MIN else "right")
    R = P[ref]; Hs, Ws = R["h"], R["w"]; aref = Ws / Hs if low else a0
    ctx = {"subj": subj, "a0": a0, "front_flat": round(ff, 3), "low_trust": low, "ref": ref, "aref": aref, "P": P, "kept": kept, "dropped": dropped, "cells": cells, "O": O}
    for v in ("right", "back", "top"):
        if v in P: P[v]["rh"] = P[v]["h"] / Hs
    if "right" in P:
        r = P["right"]; r["rho_w"] = r["w"] / Ws; r["rho_h"] = (r["w"] / r["h"]) / aref; fit = r["fill_w"] >= 0.9 or r.get("single", False); r["rho"] = r["rho_h"] if fit else r["rho_w"]; r["mode"] = "height-anch (fit-to-cell)" if fit else "width-anch"
    if "top" in P:
        t = P["top"]; t["rho"] = t["h"] / t["w"]; t["rho_rot"] = t["w"] / t["h"]
    if "back" in P and not low: P["back"]["iou_mirror"] = iou(nrm(P["back"]["mask"], O["mask"].shape), O["mask"][:, ::-1])
    return ctx
def triggers(c):
    """list of (face, reason) in the order the offline rules find them; plus notes"""
    P = c["P"]; out = []; notes = []
    for f in ("right", "back", "top"):
        if f not in P: out.append((f, "missing")); continue
        if f in c["dropped"] and not (f == "back" and c["low_trust"]): out.append((f, f"split8 dropped: {c['dropped'][f]}"))
        if P[f]["clipped"] and not (f == "top" and not P[f].get("single")): out.append((f, "clipped at the image border"))
        if f in ("right", "back") and P[f]["flat"] < FLAT_MIN: out.append((f, f"not an elevation: baseline flatness {P[f]['flat']:.2f} < 0.5"))
        if f != c["ref"] and "rh" in P[f] and not P[f].get("single") and not (0.85 <= P[f]["rh"] <= 1.15) and f != "top": out.append((f, f"height {P[f]['rh']:.2f} of reference outside 0.85-1.15"))
    if "back" in P and not c["low_trust"] and P["back"]["iou_mirror"] < 0.85 and not any(x[0] == "back" for x in out): out.append(("back", f"silhouette IoU vs mirrored user front {P['back']['iou_mirror']:.2f} < 0.85"))
    if "right" in P and "top" in P:
        rr, tt = P["right"]["rho"], P["top"]
        d = abs(math.log(tt["rho"] / rr)); dr = abs(math.log(tt["rho_rot"] / rr))
        if d > TOL:
            if dr <= TOL: notes.append(f"top is rotated 90deg (rho {tt['rho']:.2f} vs right {rr:.2f}; rotated {tt['rho_rot']:.2f} agrees): rotated offline, no re-ask")
            else: out.append(("top", f"depth ratio disagrees with right: top {tt['rho']:.2f}/{tt['rho_rot']:.2f} vs right {rr:.2f}"))
    return out, notes
def pick_reask(c, trig):
    """max one re-ask per subject; priority right > back (only when it is the low-trust front) > top > back"""
    if not trig: return None
    pr = {"right": 0, "back": 1 if c["low_trust"] else 3, "top": 2}
    face, why = sorted(trig, key=lambda x: pr[x[0]])[0]
    model = "nb2" if (face == "top" or c["front_flat"] < FLAT_MIN) else "qwen"   # elevated user front -> Qwen would inherit the elevated camera (round 9)
    return {"face": face, "why": why, "model": model}
def select(c):
    """-> views dict for the build, dims anchor (a, rho), selection log"""
    P = c["P"]; sel = {"low_trust": c["low_trust"], "front_flat": c["front_flat"], "ref": c["ref"]}; views = {}; od = f"{V11}/views/{c['subj']}"; os.makedirs(od, exist_ok=True)
    if c["low_trust"] and c["ref"] == "back":
        views["front"] = _mirror(c["cells"]["back"], f"{od}/front_from_back_mirrored.png"); sel["front"] = "LOW-TRUST: user front is elevated (flat %.2f) -> sheet back elevation mirrored becomes the front" % c["front_flat"]; a = c["aref"]
    else:
        views["front"] = lib.SUBJECTS[c["subj"]]["views"]["front"]; sel["front"] = "user's original front"; a = c["a0"]
        if c["low_trust"]: sel["front"] += " (low-trust but no usable back elevation: kept)"
    rho = None
    if "right" in P and (P["right"]["flat"] >= FLAT_MIN or c["ref"] == "right"):
        views["right"] = c["cells"]["right"]; rho = P["right"]["rho"]; sel["right"] = f"{P['right']['mode']} rho {rho:.2f}, rh {P['right']['rh']:.2f}, flat {P['right']['flat']:.2f}"
    top_use = None
    if "top" in P:
        t = P["top"]
        if rho is None: rho = t["rho"]; top_use = (c["cells"]["top"], False); sel["right"] = "none usable: rho from top"
        else:
            for r, rot in ((t["rho"], False), (t["rho_rot"], True)):
                if abs(math.log(r / rho)) <= TOL: top_use = (c["cells"]["top"] if not rot else _rot90(c["cells"]["top"], f"{od}/top_rot.png"), rot); rho = math.exp((math.log(rho) + 0.8 * math.log(r)) / 1.8); break
        if top_use: views["top"] = top_use[0]; sel["top"] = f"used{' (rotated 90deg)' if top_use[1] else ''}"
        else: sel["top"] = f"dropped: rho {t['rho']:.2f}/{t['rho_rot']:.2f} disagrees with right {rho:.2f}"
    if rho is None: rho = 1.0; sel["rho"] = "no panel gave a depth: 1.0 (!)"
    if "back" in P and not c["low_trust"] and "back" not in c["dropped"] and P["back"]["flat"] >= FLAT_MIN and P["back"]["iou_mirror"] >= 0.85:
        views["back"] = c["cells"]["back"]; sel["back"] = f"used (IoU vs mirrored user front {P['back']['iou_mirror']:.2f})"
    else: sel["back"] = "not used" + ("" if not c["low_trust"] else " (became the front)")
    sel["rho"] = round(rho, 3); return views, a, rho, sel
if __name__ == "__main__":
    for s in sys.argv[1:] or ("castle", "tavern", "fox", "bus"):
        c = analyse(s); tr, notes = triggers(c); rk = pick_reask(c, tr)
        print(s, "low_trust", c["low_trust"], "front_flat", c["front_flat"], "ref", c["ref"])
        for f, p in c["P"].items(): print("  ", f, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.items() if k not in ("mask", "path")})
        print("   triggers", tr, "| notes", notes, "| reask", rk)
