"""debug: build photo subjects like new19.build (no run19.json write) and print the roof part reports.  python dbg_roofs.py <subjects>"""
import sys, os, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "v19"))
import new19
new19.HERE_RUN = None
_mp = f"{new19.HERE}/run19.json"; keep = open(_mp).read()
try:
    new19.build(sys.argv[1:])
finally:
    open(_mp, "w").write(keep)
import mass18
for r in mass18.CTX.get("mass_report") or []: print("ROOF", json.dumps({k: v for k, v in r.items() if k not in ("lab", "listed_lab", "lab_shared")}, default=str))
R = mass18.CTX
try:
    import roof23
    for q in roof23.LOG: print("R23", json.dumps(q, default=str))
except Exception as e: print("no roof23", e)
