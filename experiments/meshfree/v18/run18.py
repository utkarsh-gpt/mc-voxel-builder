"""round 18 runner:  python run18.py M18,F18 sonnet [subjects...]      (variants: N16 F18 M18; list model: sonnet | haiku)
N16 = round-16 default.   F18 = N16 + the new list's features painted (round 17 placement).   M18 = F18 + mass parts built.
The list is one cached lean LLM call per subject and model (v18/cache/list_<model>_<subject>.json). M18_OFFLINE=1 forbids new
calls, M18_LLM_CAP=<usd> sets the spend cap (default 1.5, summed over v18/llm_ledger.jsonl), M18_EFFORT sets the effort."""
import os as _os
MFROOT = _os.environ.get("MESHFREE_ROOT") or _os.path.abspath(__file__)
while not _os.path.isfile(_os.path.join(MFROOT, "NOTES.md")) and _os.path.dirname(MFROOT) != MFROOT: MFROOT = _os.path.dirname(MFROOT)
import sys, os, json
sys.path.insert(0, f"{MFROOT}/v18"); sys.path.insert(0, f"{MFROOT}/v17"); sys.path.insert(0, f"{MFROOT}/v16"); sys.path.insert(0, f"{MFROOT}/v14")
import mass18, feat17, h16, hybrid14 as H14
N16 = dict(grid="sc", tips=True, animal_thin=True, rescue=True)
VAR = {"N16": dict(features=False, mass=False), "F18": dict(features=True, mass=False), "M18": dict(features=True, mass=True)}
vs = sys.argv[1].split(","); model = sys.argv[2]
subs = sys.argv[3:] or ("castle", "tavern", "fox", "bus", "pagoda", "santorini_chapel", "onion_church", "panda")
effort = os.environ.get("M18_EFFORT") or {"sonnet": "low", "haiku": "medium"}[model]
mp = f"{MFROOT}/v18/run18.json"; out = json.load(open(mp)) if os.path.exists(mp) else {}
for s in subs:
    views, a0, rho, _ = H14.select(s)
    lst = mass18.ask(s, views, model, effort)
    if lst: print("list", model, s, {k: lst[k] for k in ("usd", "usd_plain", "tokens_in", "tokens_out", "tokens_thinking", "seconds", "bad_lines")},
                  "masses", len(lst["masses"]), "features", len(lst["features"]), flush=True)
    for v in vs:
        h16.CFG.update(N16); feat17.CFG.update(features=VAR[v]["features"], recess=False); mass18.CFG.update(mass=VAR[v]["mass"])
        name = f"{v.lower()}{model[0]}_{s}" if v != "N16" else f"n16_{s}"
        r = mass18.score(name, s, views, a0, rho, lst if v != "N16" else None)
        out[f"{v}_{model}_{s}" if v != "N16" else f"N16_{s}"] = r; print(v, s, {k: x for k, x in r.items() if k != "model"}, flush=True)
        json.dump(out, open(mp, "w"), indent=1, default=float)
