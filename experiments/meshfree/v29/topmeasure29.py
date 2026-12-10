"""round 29 fix 2: plan acceptance / agreement table over every top panel we have (report only, $0).
rho = the subject's consensus depth ratio from the BASE29 default build (v29/runs/BASE29/run19.json); tile sheets: v28 TILE run.json."""
import os, json, glob, math, sys
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); sys.path.insert(0, HERE)
import topfix29 as T
R = json.load(open(f"{HERE}/runs/BASE29/run19.json")); RT = json.load(open(f"{E}/v28/runs/TILE/run.json")); SP = json.load(open(f"{E}/v19/split19_report.json"))
rows = []
for d in sorted(glob.glob(f"{E}/v19/views/o5_*")):
    tag = os.path.basename(d); s = tag[3:]; base = s.rsplit("_", 1)[0] if s.endswith(("_S", "_ST")) else s
    if f"sel_{base}" not in R: continue
    tp = f"{d}/top.png"; drop = SP.get(tag, {}).get("checks", {}).get("dropped", {}).get("top", "")
    if not os.path.exists(tp): rows.append(dict(sheet=tag, note="no top panel", split8=drop)); continue
    _, rep = T.analyse(tp, float(R[f"sel_{base}"]["rho"])); rows.append(dict(sheet=tag, split8=drop or "kept", **rep))
for s in ("st_james", "robarts", "cathedral"):
    _, rep = T.analyse(f"{E}/v28/views/t28_{s}/top.png", float(RT[f"sel_{s}"]["rho"])); rows.append(dict(sheet=f"tile28_{s}", **rep))
json.dump(rows, open(f"{HERE}/cache/topmeasure29.json", "w"), indent=1)
for r in rows: print(r)
