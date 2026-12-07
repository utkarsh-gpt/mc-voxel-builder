import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np
E=f"{MFROOT}"; sys.path.insert(0,f"{E}/v2"); sys.path.insert(0,f"{E}/v8/sheet"); sys.path.insert(0,f"{E}/scripts")
import lib, lv8; lv8.install()
SPL=json.load(open(f"{E}/v9/split9_report.json"))
def flat(m, tol=0.04):
    H,W=m.shape; cols=np.nonzero(m.any(0))[0]; bot=np.array([np.nonzero(m[:,c])[0].max() for c in cols]); return float((bot>=H-1-tol*H).mean())
for s in ("castle","tavern","fox","bus"):
    O=lib.load_view(lib.SUBJECTS[s]["views"]["front"]); print(s,"orig front",round(flat(O["mask"]),2))
    for opt in ("o1","o4","o4r"):
        t=f"{opt}_{s}"
        if t not in SPL: continue
        print("  ",t,{v:round(flat(lib.load_view(p)["mask"]),2) for v,p in SPL[t]["views"].items() if v!="top"})
