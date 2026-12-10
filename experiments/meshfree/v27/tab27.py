"""round 27 table: python tab27.py <tag ...> -> markdown table per building from runs/<tag>/score27.json (A2 from v26/runs/A2)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
from score27 import LARGE, run_dir
C = [("ids_view_max", "ids/elev"), ("ids_building", "ids/bldg"), ("hard", "step rate"), ("sheet_hard", "sheet step"), ("small_per100", "tiny/100"),
     ("needless", "needless"), ("leaks", "leaks"), ("contrast", "wall/trim dL"), ("squint_rho", "squint rho"), ("BI", "BI"),
     ("outline", "outline"), ("colour", "colour"), ("detail", "detail"), ("dims", "dims"), ("blocks", "blocks")]
def load(t):
    p = f"{HERE}/runs/{t}/score27.json"; return json.load(open(p)) if os.path.exists(p) else {}
def main(tags):
    D = {t: load(t) for t in tags}; out = []
    for s in LARGE:
        out.append(f"\n**{s}**\n\n| variant | " + " | ".join(h for _, h in C) + " |\n|" + "---|" * (len(C) + 1))
        for t in tags:
            r = D[t].get(s)
            if not r: continue
            f = lambda v: "x".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v))
            out.append(f"| {t} | " + " | ".join(f(r.get(k)) for k, _ in C) + " |")
    print("\n".join(out))
if __name__ == "__main__": main(sys.argv[1:])
