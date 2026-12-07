import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json, numpy as np, glob, os
E=f"{MFROOT}"; sys.path.insert(0,f"{E}/v2"); sys.path.insert(0,f"{E}/v8/sheet"); sys.path.insert(0,f"{E}/scripts")
import lib, lv8; lv8.install()
def flat(m, tol):
    H,W=m.shape; cols=np.nonzero(m.any(0))[0]; bot=np.array([np.nonzero(m[:,c])[0].max() for c in cols]); return float((bot>=H-1-tol*H).mean())
SP9=json.load(open(f"{E}/v9/split9_report.json")); SP11=json.load(open("split11_report.json"))
rows=[]
for s in ("castle","tavern","fox","bus"):
    O=lib.load_view(lib.SUBJECTS[s]["views"]["front"]); rows.append((f"orig front {s}", flat(O["mask"],.04), flat(O["mask"],.12)))
    for tag,R in ((f"o1_{s}",SP9),(f"o4_{s}",SP9),(f"o5_{s}",SP11)):
        if tag not in R: continue
        for v in ("front","right","left","back"):
            p=f"{E}/{'v11' if tag.startswith('o5') else 'v9'}/views/{tag}/{v}.png"
            if os.path.exists(p): m=lib.load_view(p)["mask"]; rows.append((f"{tag}.{v}", flat(m,.04), flat(m,.12)))
for r in rows: print(f"{r[0]:22s} tol.04={r[1]:.2f} tol.12={r[2]:.2f}")
