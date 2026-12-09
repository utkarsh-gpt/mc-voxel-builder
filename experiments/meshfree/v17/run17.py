"""round 17 runner:  python run17.py F17,F17r [subjects...]      (variants: N16 F17 F17r; no subject list = all 8)
N16  = round-16 default, no features.   F17 = N16 + features painted.   F17r = F17 + windows/doors/openings recessed one block.
The features list is one cached LLM call per subject (v17/cache/features_<subject>.json). Set F17_OFFLINE=1 to forbid new calls,
F17_LLM_CAP=<usd> to change the spend cap (default 1.5, summed over v17/llm_ledger.jsonl)."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
sys.path.insert(0, f"{MFROOT}/v17"); sys.path.insert(0, f"{MFROOT}/v16"); sys.path.insert(0, f"{MFROOT}/v14")
import feat17, h16, hybrid14 as H14
N16 = dict(grid="sc", tips=True, animal_thin=True, rescue=True)
VAR = {"N16": dict(features=False, recess=False), "F17": dict(features=True, recess=False), "F17r": dict(features=True, recess=True)}
vs = sys.argv[1].split(","); subs = sys.argv[2:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda")
mp = f"{MFROOT}/v17/run17.json"; out = json.load(open(mp)) if os.path.exists(mp) else {}
for s in subs:
    views, a0, rho, _ = H14.select(s)
    a = feat17.ask(s, views); feats = (a or {}).get("features") or []
    if feats: feat17.overlay(s, views, feats)
    for v in vs:
        h16.CFG.update(N16); feat17.CFG.update(VAR[v]); r = feat17.score(f"{v.lower()}_{s}", s, views, a0, rho, feats)
        out[f"{v}_{s}"] = r; print(v, s, {k: x for k, x in r.items() if k != "model"}, flush=True)
        json.dump(out, open(mp, "w"), indent=1, default=float)
