"""round 24 score table from v24/runs/<tag>/ (run19.json, run20.json, valid19.json, frame24_log.json).
    python table24.py <tag> ...   [SUBJ=a,b,...]     (* = fails the valid19 check)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TAGS = sys.argv[1:] or ["A", "F"]
B = [q for q in os.environ.get("SUBJ", "").split(",") if q] or ["st_james", "university_college", "robarts", "mississauga_ss", "castle", "tavern", "pagoda", "onion_church", "santorini_chapel", "fox", "bus", "panda"]
K = ["outline", "colour", "detail", "features", "relief", "sheet"]
def frame(t, s):
    p = f"{HERE}/runs/{t}/frame24_log.json"
    if not os.path.exists(p): return ""
    L = json.load(open(p)); q = L.get(f"m18_{s}") or L.get(f"r20_{s}") or {}
    c = {k: v for k, v in (q.get("cells") or {}).items() if not k.endswith(":full")}
    return ", ".join(f"{k} {v}" for k, v in sorted(c.items())) or ("0" if q else "")
print("| build | run | dims | blocks | " + " | ".join(K) + " | frame24 cells |"); print("|---" * (5 + len(K)) + "|")
for s in B:
    for t in TAGS:
        try:
            R = json.load(open(f"{HERE}/runs/{t}/run19.json")); Q = json.load(open(f"{HERE}/runs/{t}/run20.json")); Vd = json.load(open(f"{HERE}/runs/{t}/valid19.json"))
        except FileNotFoundError: continue
        r = R.get(f"M18_{s}") or Q.get(f"R20_{s}")
        if not r: continue
        c = (Vd.get(s) if f"M18_{s}" in R else Vd.get(f"{s}_r20")) or {}; ch = c.get("checks") or {}
        cell = lambda k: "-" if k not in ch else f"{ch[k]['value']:.3f}{'' if ch[k]['pass'] else '*'}"
        print(f"| {s} | {t} | {'x'.join(map(str, r['dims']))} | {r['blocks']:,} | " + " | ".join(cell(k) for k in K) + f" | {frame(t, s)} |")
