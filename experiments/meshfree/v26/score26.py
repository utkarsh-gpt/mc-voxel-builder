"""round 26 scoring of a run: valid19 checks (outline, colour, detail, relief) per build, dims / blocks, cam25 photo IoU at the
run's own fit (5 large builds), chroma26 model score (REPORT ONLY: its calibration failed, PLAN 2a) for fits USED after the
tie-break (cache/tie26.json), and which builds differ from base A (sha).   python score26.py <tag> [base dir]"""
import os, sys, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
for p in (HERE, f"{E}/v25"): sys.path.insert(0, p)
LARGE = ("st_james", "university_college", "robarts", "mississauga_ss", "cathedral")
def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:10] if os.path.exists(p) else None
def main(tag, base=f"{HERE}/runs/A2"):
    run = f"{HERE}/runs/{tag}" if tag != "A" else base; val = json.load(open(f"{run}/valid19.json")); tie = json.load(open(f"{HERE}/cache/tie26.json")); out = {}
    for d in sorted(os.listdir(f"{run}/models")):
        mp = f"{run}/models/{d}/model.json"; m = json.load(open(mp)); s = d.split("_", 1)[1]
        v = val.get(s, {}).get("checks", {}) if isinstance(val.get(s), dict) else {}
        r = dict(dims=m["size"], blocks=len(m["voxels"]), same_as_A=sha(mp) == sha(f"{base}/models/{d}/model.json"),
                 **{k: v[k]["value"] for k in ("outline", "colour", "detail", "relief") if k in v})
        if s in LARGE:
            import cam25, photo25, colour26
            M = cam25.Model(mp); f = cam25.fit(M, cam25.canvas(photo25.load_mask(s)), fovs=cam25.photo_fovs(s), sub=cam25.sub_points(M))
            r.update(photo_iou=f["iou"], photo_recall=f["recall"], cam=[f["az"], f["el"], f["fov"]])
            if tie[s]["fit_used"]["used"]: r["chroma26_REPORT_ONLY"] = colour26.model_score(mp, f, s)["score"]
        out[d] = r; print(d, json.dumps(r), flush=True)
    json.dump(out, open(f"{run}/score26.json", "w"), indent=1); return out
if __name__ == "__main__": main(sys.argv[1])
