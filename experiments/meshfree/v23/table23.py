"""round 23: score table per build and variant from v23/runs/<variant>/ (run19.json, run20.json, valid19.json)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); VARS = sys.argv[1:] or ["base", "A", "B", "AB"]
B = ["st_james", "university_college", "robarts", "mississauga_ss", "castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]
K = ["outline", "colour", "detail", "features", "relief", "sheet"]
print("| build | variant | dims | blocks | " + " | ".join(K) + " |"); print("|---" * (4 + len(K)) + "|")
for s in B:
    for v in VARS:
        R = json.load(open(f"{HERE}/runs/{v}/run19.json")); Q = json.load(open(f"{HERE}/runs/{v}/run20.json")); Vd = json.load(open(f"{HERE}/runs/{v}/valid19.json"))
        r = R.get(f"M18_{s}") or Q.get(f"R20_{s}"); c = (Vd.get(s) if f"M18_{s}" in R else Vd.get(f"{s}_r20")) or {}
        ch = c.get("checks") or {}
        cell = lambda k: "-" if k not in ch else f"{ch[k]['value']:.3f}{'' if ch[k]['pass'] else '*'}"
        print(f"| {s} | {v} | {'x'.join(map(str, r['dims']))} | {r['blocks']:,} | " + " | ".join(cell(k) for k in K) + " |")
