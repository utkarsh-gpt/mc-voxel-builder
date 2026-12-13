"""round 31 W7 scoring (read-only, $0): truth29's weighted per-material dE (OKLab x100, k=3 photo clusters matched to the nearest
build cluster, build = every block face exposed to air) for the 12 subjects with a photo cutout, run A (no CAST) vs run B (CAST=2).
Photo builds: v29/runs/<run>/models/m18_<s>; Wonders: v29/runs/<run>/models/w_<s> (photo = wonders/inputs + v30 cutout, as cast29 W7).
Decision (cast29 amendment W7): no build up by > 0.5.  usage: python w7score.py <A_cycle> <A_wonders> <B_cycle> <B_wonders>
-> v31/w7_score.json"""
import os, sys, json, hashlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); MF = os.path.dirname(HERE)
for p in (f"{MF}/v2", f"{MF}/v25", f"{MF}/v27", f"{MF}/v29", HERE): sys.path.insert(0, p)
import truth29 as T
from w7gate import PHOTO, WOND, photo_px

def path(run_c, run_w, s): return f"{MF}/v29/runs/{run_c}/models/m18_{s}/model.json" if s in PHOTO else f"{MF}/v29/runs/{run_w}/models/w_{s}/model.json"
def sha(p): return hashlib.sha1(open(p, "rb").read()).hexdigest()[:10]
def dE(P, p):
    Cp, wp = T.km(P); Cq, _ = T.km(T.build_px(p)); return T.match(Cp, wp, Cq)

if __name__ == "__main__":
    Ac, Aw, Bc, Bw = sys.argv[1:5]; R = {}
    for s in PHOTO + WOND:
        pa, pb = path(Ac, Aw, s), path(Bc, Bw, s); P = photo_px(s)
        same = sha(pa) == sha(pb)
        da, wa = dE(P, pa); db_, wb = (da, wa) if same else dE(P, pb)
        R[s] = dict(identical=same, dE_w_before=wa, dE_w_after=wb, change=round(wb - wa, 2), per_mat_before=da, per_mat_after=db_, passes=wb - wa <= 0.5)
        print(f"{s:20s} {'identical' if same else 'changed  '} dE_w {wa:6.2f} -> {wb:6.2f} ({wb - wa:+.2f}) {'ok' if wb - wa <= 0.5 else 'FAIL'}", flush=True)
    json.dump(R, open(f"{HERE}/w7_score.json", "w"), indent=1)
