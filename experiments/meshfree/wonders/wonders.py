#!/usr/bin/env python3
"""Seven Wonders test set (round 29 "wonders", 2026-12-10): the CURRENT default photo pipeline (v19/new19.py, P_calm_two)
run unchanged on 7 new photo subjects, with every output under experiments/meshfree/wonders/ instead of v19/.

    python wonders.py all  [subjects]   sheet -> split -> build -> show -> export, one subject after the other
    python wonders.py sheet|split|build|show|export [subjects]
    python wonders.py spend             print the spend ledger

Nothing in the pipeline is tuned per subject. The only per-subject input is the one-line description that every new19
subject has (SUBJ), written from what the photo shows, before any sheet was seen.

Spend (Utkarsh, 2026-12-10): HARD CAP $1.20 for fal + LLM together, retries included.
  wonders/spend_ledger.jsonl gets one row per paid call BEFORE it is sent (status "booked", est_usd); after the call the row
  is updated with the actual cost (fal: $0.08 list price; LLM: the claude CLI's total_cost_usd). A call is refused when
  sum(actual or estimate over all rows) + its estimate > CAP. new19's own fal ledger (wonders/fal_ledger.jsonl, also booked
  before the request) and mass18's llm ledger (v18/llm_ledger.jsonl, written after the call) are kept as well.
  M18_LLM_CAP is mass18's cumulative bookkeeping cap over the whole v18 ledger (2.32 already spent before this round); it is
  raised to cover this round only, the real cap is the spend ledger here.
Photos come from /workspace/meshfree-r22-data/photos_wonders/<s>/<s>_ref.jpg (outside git) and are copied to wonders/inputs
(git-ignored). The isnet cutout of those photos is NOT an input of the build: NB2 gets the whole photo and is told to drop
everything that is not the object."""
import os, sys, json, time, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE)
os.environ.setdefault("MESHFREE_ROOT", E)
for k, v in dict(N23_A="1", N24_STATE="1", N19_PROUD="1", PYTHONIOENCODING="utf-8", N19_FAL_CAP="0.56").items(): os.environ.setdefault(k, v)
os.environ.setdefault("M18_LLM_CAP", "3.20")
sys.path[:0] = [f"{E}/v19", E]
import new19
CAP = 1.56; EST = {"fal": 0.08, "llm": 0.10}   # round 31: 1.20 -> 1.48 for P1 (Great Wall + Machu Picchu, owner 2026-12-14), -> 1.56 for ONE courtyard test subject (castel_del_monte, limit $0.20, owner 2026-12-14)
PHOTOS = os.environ.get("WONDERS_PHOTOS", os.path.join(os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")), "external", "photos_wonders"))   # round 30 B5: was the remote box path
WONDERS = {
    "great_wall": "a section of the Great Wall of China at Mutianyu: a crenellated grey stone wall with a walkway on top, and a square two-storey brick watchtower with arched openings and a small tiled roof standing on the wall",
    "petra": "the rock-cut facade of Al-Khazneh (the Treasury) at Petra, Jordan: a two-storey classical temple front carved into a pink sandstone cliff, with six columns and a pediment below and a round tholos between two half-pediments above",
    "christ_redeemer": "the Christ the Redeemer statue in Rio de Janeiro: a tall pale grey soapstone statue of a robed standing figure with both arms stretched out horizontally, on a dark square pedestal",
    "machu_picchu": "the Inca citadel of Machu Picchu: grey granite stone houses with steep gable walls standing on grassy stepped terraces, with the steep mountain Huayna Picchu behind it",
    "chichen_itza": "El Castillo (the Temple of Kukulcan) at Chichen Itza: a stepped grey limestone pyramid of nine terraces with a staircase up the middle of each of its four sides and a square temple on top",
    "colosseum": "the Colosseum in Rome: an oval travertine and brick amphitheatre with three tiers of arches and a solid top storey; its outer ring is complete on one side and broken down to a lower height on the other",
    "taj_mahal": "the Taj Mahal: a white marble mausoleum with a large central onion dome, four small domed kiosks and tall arched iwans, on a square plinth with four tall minarets at its corners",
}
ORDER = list(WONDERS)
# ---- point new19 at wonders/
new19.HERE = HERE; new19.LEDGER = f"{HERE}/fal_ledger.jsonl"; new19.SH = f"{HERE}/sheets"; new19.CAP = float(os.environ["N19_FAL_CAP"])
for d in ("inputs", "raw", "sheets", "views", "renders", "models", "export"): os.makedirs(f"{HERE}/{d}", exist_ok=True)
EXTRA = {   # round 31 courtyard test subject (owner 2026-12-14: "go ahead with new for courtyard"); not in ORDER (the 7 Wonders)
    "castel_del_monte": "Castel del Monte in Apulia: an octagonal pale limestone castle of two storeys with an octagonal tower at each of its eight corners, built around an open octagonal courtyard that is open to the sky, with a pointed-arch marble portal on its main face",
}
for s, h in {**WONDERS, **EXTRA}.items(): new19.SUBJ[s] = (f"{s}.jpg", h)
SL = f"{HERE}/spend_ledger.jsonl"
def rows(): return [json.loads(l) for l in open(SL)] if os.path.exists(SL) else []
def spent(R=None): return round(sum((r["usd"] if r.get("usd") is not None else r["est_usd"]) for r in (R or rows())), 4)
def book(kind, s, tag):
    R = rows(); tot = spent(R)
    if tot + EST[kind] > CAP + 1e-9: raise SystemExit(f"HARD CAP ${CAP:.2f}: {tot:.4f} booked + {EST[kind]} for {kind} {s} -> STOP")
    R.append({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "subject": s, "tag": tag, "est_usd": EST[kind], "usd": None, "status": "booked", "cum_est": round(tot + EST[kind], 4)})
    open(SL, "w").write("".join(json.dumps(r) + "\n" for r in R)); return len(R) - 1
def settle(i, usd, status):
    R = rows(); R[i].update(usd=usd, status=status); open(SL, "w").write("".join(json.dumps(r) + "\n" for r in R))
def photo_in(s):
    dst = f"{HERE}/inputs/{s}.jpg"
    if not os.path.exists(dst): shutil.copy(f"{PHOTOS}/{s}/{s}_ref.jpg", dst)
    if not os.path.exists(f"{HERE}/inputs/{s}_photo.jpg"): new19.photo(s)
def sheet(s):
    photo_in(s); out = f"{HERE}/raw/o5_{s}.png"
    if os.path.exists(out): print("sheet exists", out); return out
    i = book("fal", s, f"o5_{s}"); r = sheet_tracked(s, i)
    ok = bool(r) and os.path.exists(out); settle(i, new19.NB2_USD, "ok" if ok else rows()[i].get("status", "failed") + " (charged at list price, to be safe)"); return r
WAIT = float(os.environ.get("WONDERS_FAL_WAIT", "480"))
def _note_row(i, **kw):
    R = rows(); R[i].update(kw); open(SL, "w").write("".join(json.dumps(r) + "\n" for r in R))
def sheet_tracked(s, i):
    """new19.sheet with the SAME upload, prompt and arguments, but the request id is written to both ledgers right after the
    submit, and the queue is polled with a time limit (two sheets hung > 20 min with new19's blocking h.get(), and their ids
    were lost). On a time-out the request is left in fal's queue; `python wonders.py fetch <s>` collects it later for $0."""
    import fal_client, urllib.request
    tag = f"o5_{s}"; out = f"{HERE}/raw/{tag}.png"; cli = fal_client.SyncClient(key=os.environ["FAL_KEY"])
    url = cli.upload_file(new19.photo(s)); new19.book(s, tag)
    h = cli.submit(new19.NB2, arguments={"prompt": new19.photo_prompt(new19.SUBJ[s][1]), "image_urls": [url], "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1})
    rid = getattr(h, "request_id", None); new19.note(tag, request_id=rid); _note_row(i, request_id=rid); print("submitted", tag, rid, flush=True)
    return _collect(cli, s, rid, i, WAIT)
def _collect(cli, s, rid, i, wait):
    import fal_client, urllib.request
    tag = f"o5_{s}"; out = f"{HERE}/raw/{tag}.png"; t0 = time.time(); last = None
    while time.time() - t0 < wait:
        st = cli.status(new19.NB2, rid); name = type(st).__name__
        if name != last: print("  status", tag, name, round(time.time() - t0), "s", flush=True); last = name
        if isinstance(st, fal_client.Completed):
            try: res = cli.result(new19.NB2, rid)
            except Exception as e:
                new19.note(tag, status=f"fail {type(e).__name__}: {str(e)[:160]}"); _note_row(i, status=f"fail {type(e).__name__}"); print("FAIL", tag, str(e)[:200], flush=True); return None
            im = res["images"][0]; urllib.request.urlretrieve(im["url"], out); new19.note(tag, status="ok", out_w=im.get("width"), out_h=im.get("height")); _note_row(i, status="ok")
            print("OK", tag, im.get("width"), im.get("height"), round(time.time() - t0), "s", flush=True); return out
        time.sleep(5)
    new19.note(tag, status=f"timeout {wait:.0f}s, last status {last}"); _note_row(i, status=f"timeout {wait:.0f}s ({last})"); print("TIMEOUT", tag, last, flush=True); return None
def fetch(s):
    """$0: collect a timed-out sheet from fal's queue by its saved request id"""
    import fal_client
    R = rows(); i = max(k for k, r in enumerate(R) if r["subject"] == s and r["kind"] == "fal" and r.get("request_id"))
    return _collect(fal_client.SyncClient(key=os.environ["FAL_KEY"]), s, R[i]["request_id"], i, 30)
_orig_list = new19.the_list
def the_list(mass18, s, views, model="sonnet"):
    """the same call as new19.the_list; booked in the spend ledger first when it is not cached"""
    cp = f"{mass18.HERE}/cache/list_{model}_{s}_s{'' if os.environ.get('N19_NOMAT') else '_m'}{'' if os.environ.get('N21_NOSPIRE') else '_p'}{'' if os.environ.get('N22_NOROOF') else '_r'}.json"
    if os.path.exists(cp) or os.environ.get("M18_OFFLINE"): return _orig_list(mass18, s, views, model)
    i = book("llm", s, os.path.basename(cp))
    try: out = _orig_list(mass18, s, views, model)
    except BaseException as e: settle(i, EST["llm"], f"failed {type(e).__name__} (charged at the estimate)"); raise
    settle(i, round(float((out or {}).get("usd") or 0), 5), "ok"); return out
new19.the_list = the_list
def build(s):
    new19.build([s])
    R = json.load(open(f"{HERE}/run19.json")); r = R[f"M18_{s}"]; src = os.path.dirname(f"{E}/{r['model']}")
    dst = f"{HERE}/models/{s}"; shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst); return r
def export(s):
    sys.path.insert(0, f"{E}/v24"); from bloxy_pipeline import mc_render; import state24
    p = f"{HERE}/models/{s}/model.json"; mc_render.export(p, f"{HERE}/export/{s}"); c = state24.check(p)
    res = {k: (v.get("exact") if isinstance(v, dict) else v) for k, v in c.items()}; print("export", s, res, flush=True)
    cp = f"{HERE}/export/check.json"; allc = json.load(open(cp)) if os.path.exists(cp) else {}; allc[s] = res; json.dump(allc, open(cp, "w"), indent=1)
def one(s):
    print(f"===== {s}  (spent so far ${spent():.4f} of ${CAP:.2f})", flush=True)
    if not sheet(s): print("NO SHEET", s, flush=True); return
    new19.split([s]); build(s); new19.show([s]); export(s)
    print(f"===== {s} done (spent ${spent():.4f})", flush=True)
def run_all(subs):
    """one fresh process per subject: new19._build_env installs its wrappers (relief19, palette27, mat19, ...) on mass18 every
    time it is called, so a second build in the same process stacks them (relief19's proud cells were appended and shifted
    twice -> voxels outside the model's size; seen on petra after great_wall). `new19.py build a b c` calls it once."""
    import subprocess
    for s in subs:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "one", s])
        if r.returncode: print(f"===== {s} FAILED (exit {r.returncode}); spent ${spent():.4f}", flush=True)
if __name__ == "__main__":
    op = sys.argv[1]; subs = sys.argv[2:] or ORDER
    if op == "all": run_all(subs)
    elif op == "one": one(subs[0])
    elif op == "fetch": [fetch(s) for s in subs]
    elif op == "sheet": [sheet(s) for s in subs]
    elif op == "split": [photo_in(s) for s in subs]; new19.split(subs)
    elif op == "build": [build(s) for s in subs]
    elif op == "show": new19.show(subs)
    elif op == "export": [export(s) for s in subs]
    elif op == "spend": [print(r) for r in rows()]; print("total", spent(), "cap", CAP)
