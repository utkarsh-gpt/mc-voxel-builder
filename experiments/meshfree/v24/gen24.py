"""round 24 PAID step: one Nano Banana 2 sheet ($0.08) from the photo for a round-24 subject. Each call is booked in
v24/fal_ledger.jsonl BEFORE it is sent. Refuses when:
  - N24_FAL_CAP is unset or 0 (default: no paid call), or the ledger total + $0.08 would pass it (round cap $0.64);
  - the subject already has a booked sheet (one sheet per build, no redraw, no re-roll; a call that returned no image is
    written as failed and may be retried once, never beyond the cap);
  - the variant does not match N24_PROMPT: <s>_S needs N24_PROMPT=strict, <s>_ST needs strict_tpl, plain <s> (only the new
    cathedral) uses today's new19.photo_prompt.
Output: v19/raw/o5_<subject>.png, so new19 split/build and sheet24 work on it unchanged. FAL_KEY is read from the
environment and never printed or written.      python gen24.py <subject>"""
import os, sys, json, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); E = os.path.dirname(HERE); sys.path.insert(0, f"{E}/v19"); sys.path.insert(0, HERE)
import new19, subj24, prompt24
LEDGER = f"{HERE}/fal_ledger.jsonl"; NB2 = new19.NB2; USD = 0.08
def ledger():
    L = [json.loads(l) for l in open(LEDGER)] if os.path.exists(LEDGER) else []; return L, round(sum(x["usd"] for x in L), 4)      # failed calls count toward the cap too (conservative)
def main(s):
    cap = float(os.environ.get("N24_FAL_CAP") or 0); b, var = subj24.base(s); pv = os.environ.get("N24_PROMPT", "")
    if cap <= 0: raise SystemExit("N24_FAL_CAP not set: no paid call")
    want = {"S": "strict", "ST": "strict_tpl", "V0": ""}[var]
    if pv != want: raise SystemExit(f"{s}: variant {var} needs N24_PROMPT={want!r}, got {pv!r}")
    if var == "V0" and s != "cathedral": raise SystemExit("V0 sheets exist already for the old subjects")
    out = f"{E}/v19/raw/o5_{s}.png"; L, tot = ledger(); mine = [x for x in L if x["subject"] == s]
    if os.path.exists(out): raise SystemExit(f"exists {out}")
    if any(x["status"] in ("sent", "ok") for x in mine): raise SystemExit(f"{s}: a sheet is already booked (no re-roll)")
    if len([x for x in mine if x["status"] == "failed-no-image"]) >= 1 and any(x["status"] == "failed-no-image" for x in mine[-1:]) and len(mine) >= 2: raise SystemExit("one retry only")
    if tot + USD > cap + 1e-9: raise SystemExit(f"CAP: spent {tot:.2f} + {USD} > {cap}")
    h = new19.SUBJ[s][1]; prompt = prompt24.strict_prompt(h, var == "ST") if var != "V0" else new19.photo_prompt(h)
    import fal_client
    cli = fal_client.SyncClient(key=os.environ["FAL_KEY"]); urls = [cli.upload_file(new19.photo(s))]
    if var == "ST": urls.append(cli.upload_file(prompt24.template()))
    tag = f"o5_{s}"; row = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "round": 24, "kind": f"sheet-{var}", "subject": s, "model": NB2, "usd": USD,
                            "cum_usd": round(tot + USD, 4), "tag": tag, "prompt": pv or "photo_prompt", "status": "sent"}
    open(LEDGER, "a").write(json.dumps(row) + "\n")
    def note(**kw):
        L2, _ = ledger(); L2[-1].update(kw); open(LEDGER, "w").write("".join(json.dumps(r) + "\n" for r in L2))
    try:
        hh = cli.submit(NB2, arguments={"prompt": prompt, "image_urls": urls, "aspect_ratio": "1:1", "resolution": "1K", "output_format": "png", "num_images": 1})
        res = hh.get(); im = res["images"][0]; urllib.request.urlretrieve(im["url"], out)
        note(status="ok", request_id=getattr(hh, "request_id", None), out_w=im.get("width"), out_h=im.get("height")); print("OK", s, im.get("width"), im.get("height"), "round-24 fal", ledger()[1], flush=True)
    except Exception as e:
        note(status="failed-no-image" if not os.path.exists(out) else "ok", error=f"{type(e).__name__}: {str(e)[:160]}"); print("FAIL", s, type(e).__name__, str(e)[:200], flush=True)
if __name__ == "__main__":
    for s in sys.argv[1:]: main(s)
