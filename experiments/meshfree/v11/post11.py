import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while MFROOT != "/" and not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")): MFROOT = _os.path.dirname(MFROOT)   # experiments/meshfree (override: MESHFREE_ROOT)
import sys, json
sys.path.insert(0, f"{MFROOT}/v11")
import hybrid11 as H, numpy as np
RE = {"tavern": {"top": "raw/o5re_tavern_top.png"}, "fox": {"top": "raw/o5re_fox_top.png"}, "bus": {"right": "raw/o5re_bus_right.png"}}
for s, d in RE.items():
    c = H.analyse(s, {f: f"{H.HERE}/{p}" for f, p in d.items()}); tr, notes = H.triggers(c)
    for f in d:
        p = c["P"][f]; print(s, f, {k: (round(float(v), 3) if isinstance(v, (float, np.floating)) else v) for k, v in p.items() if k not in ("mask", "path")})
    print("  triggers after re-ask:", tr, notes)
