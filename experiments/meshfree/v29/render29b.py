"""round 29 fix 2 pictures: cathedral (round-28 tile sheet) before (v28 TILE, no top plan) | after (top plan registered by N29_TOPFIX).
  python render29b.py <after_model.json> <name>  -> renders/topfix29_<name>.png  (camera, behind, above); model renders only"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (f"{E}/v26", f"{E}/v25", f"{E}/v24"): sys.path.insert(0, p)
import view24
from render26 import lab, fit_h, row, col, cam
B = f"{E}/v28/runs/TILE/models/m18_cathedral/model.json"; A = sys.argv[1]; az, el = cam("cathedral")
rows = [row([lab(fit_h(view24.render(m, z, e, 560), 320), f"cathedral {t} az{z} el{e}") for z, e in ((az, el), ((az + 180) % 360, el), (az, 75))]) for m, t in ((B, "BEFORE v28 TILE (no plan)"), (A, "AFTER " + sys.argv[2]))]
os.makedirs(f"{HERE}/renders", exist_ok=True); col(rows).save(f"{HERE}/renders/topfix29_{sys.argv[2]}.png"); print("ok")
