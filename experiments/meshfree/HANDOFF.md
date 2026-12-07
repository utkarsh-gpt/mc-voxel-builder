# Bloxy mesh-free sheet pipeline — handoff (2026-12-06, America/Toronto)

Branch `meshfree-sheet-pipeline` of utkarsh-gpt/mc-voxel-builder, folder `experiments/meshfree/`.
Written for the next agent / William. History = `NOTES.md` (rounds 1–16, newest last), per-round reports in `v*/metrics.md`, `v14/PREREG.md`, `v15/DIAGNOSIS.md`.

## 1. Goal
Replace the expensive mesh stage (Tripo multiview-to-3D, $0.30/job, ~110 s) by building the Minecraft voxel model **directly from drawings** (silhouette hull + depth + cached/gated LLM parts), keeping quality at or above the Tripo-based builds.
Cost target **$0.10–0.20 per job, hard max $0.30**. Current design: ONE Nano Banana 2 (NB2) sheet (~$0.08) + one LLM parts call (cached in the experiments; est. $0.01–0.10 with Sonnet/Haiku) = about $0.10–0.18/job.
Utkarsh judges by eye and prefers clean, coherent builds (no spiky debris, no fattened edges).

## 2. Decisions (dates America/Toronto; the box clock shows EST)
| Date | Decision |
|---|---|
| 2026-12-06 (round 11, ~1:57 PM) | Single NB2 sheet route (user front pasted in the template, right/back/top generated, 1:1 1K) replaces 4 separate drawings (extra fal calls). |
| 2026-12-06 (round 12) | Re-asks (extra panel calls) dropped: 3 fired in round 11, none moved a metric. Pooled hybrid P12L: a second-source left view is NOT carved. |
| 2026-12-06 4:31 PM (round 14, t27u) | **No Qwen in production.** Pool = NB2 sheets only. P12Ln preferred (carve front + right + back, no top, no second-source carve); P14 = P12Ln with every Qwen input removed. |
| 2026-12-06 (round 14) | Guard G14 (depth consensus guard) **not adopted**: a wash (fixes santorini 32%→10% depth error, breaks onion church 6%→25%). |
| 2026-12-06 5:37 PM (round 16, t29u) | N16 (below) becomes the default sheet-route builder. |
| 2026-12-06 8:07 PM (t30u) | Upload to a git branch on the viewer repo + this handoff. No PR requested. |

## 3. Current best pipeline = N16
N16 = P14 sheet route + three general changes (all in `v16/h16.py`, no per-subject constants):
1. **SC block grid** (replaces "block = ≥50% of its 3×3×3 subvoxels"): per-view block targets = cell coverage ≥ .35, or ≥ .20 inside parts narrower than 3 blocks. Block hull of the targets (opposite views AND if IoU ≥ .85 else OR); keep blocks with fill ≥ .25 inside it; every target cell is completed by the best-filled block on its ray.
2. **TIPS**: fragment removal keeps pieces that are ≥ 80% inside the plain hull and add drawn silhouette cells, re-attached by the shortest bridge inside hull ∩ drawn block silhouettes (never longer than the piece).
3. **ATH** (animals): plain hull overrides the superellipse prior on rays through thin silhouette pixels.
The later rescue stages (thin fill/add-back) stay on: without them the fox loses its tail and the panda gets a stick (variant N16x).

Call chain: `v16/run16.py` → `v14/hybrid14.select(subject)` (picks panels from the NB2 sheets: `v11/views/o5_*`, `v13/views/o5_*`, `v9/views/o4*`) → `v16/h16.score` → `v15/h15.run` (tracing harness that patches the v8 stages) → `v8/build.py` (hull → carve → DA2 depth → parts → blocks → colour). Router: rectilinearity decides building vs animal.

### How to run (everything below is cached/free: no fal, no LLM)
```bash
cd experiments/meshfree
tar xzf /home/box/handoffs/bloxy-meshfree-data.tar.gz -C .      # data bundle, NOT in git (see section 9)
python3 -m pip install numpy scipy scikit-image pillow          # + rembg/onnxruntime only for NEW subjects
cd v16
python3 run16.py P14,N16 tavern fox       # variants: P14 N16 N16x SC TIPS ATH; no subject list = all 8
python3 overview16.py                     # new | P14 | v8 | Tripo overview (needs v8/results + Tripo bases from the bundle)
python3 shapecol16.py                     # fox/tavern shape-vs-colour swap
```
- Results are written to `v16/results/<variant>_<subject>__V8/` and merged into `v16/run16.json`. They reproduce the committed `run16.json` exactly (checked on tavern and fox: thin_fair, match_own, iou, clean, blocks equal).
- Paths are relative to the repo: `MFROOT` = the folder containing `NOTES.md` (override with env `MESHFREE_ROOT`). Input drawings and Tripo bases are read from `<MFROOT>/seed/run/<slug>/…` (from the bundle). `bloxy_pipeline/` here is a snapshot used only for `mc_render.attach_bake` (the real home is williamntlam/bloxy-backend).
- Do not set `V2_NO_LLM=1`. Cached parts are reused via `PARTS_ALIAS`; a brand-new subject needs the `claude` CLI and (for sheets) `FAL_KEY` in the environment.
- `v*/validate.mjs` (run from inside the v-folder) loads exports with `viewer/js/loader.js` of this repo.

## 4. Results
Eight subjects: castle, tavern, fox, bus, pagoda, santorini_chapel, onion_church, panda. Tripo-based builds are the reference for IoU.
Vs the ORIGINAL drawings (v8's own inputs; v14/baseline14.json) — means over 8:
| builder | outline match | thin recall | IoU vs Tripo | cleanliness (lower = cleaner) |
|---|---|---|---|---|
| v8 (4 original drawings, no sheet) | .899 | .816 | .531 | 3.16 |
| P14 (NB2 sheets only, round 14) | .840 | .615 | .552 | 1.31 |
| **N16** (round 16) | .844 | .600 | .546 | 1.55 |
Fair metric (round 15): thin recall in the pipeline frame vs the panels each model was built from (v8 on its own drawings = .787): **P14 .842 → N16 .883**; outline match vs own panels .941 → .958. Biggest N16 gains: santorini .807→.896, panda .746→.840, pagoda .858→.905, castle .785→.825, tavern .968→.991. Variant attribution: SC grid gives nearly all of it (.881); TIPS +.003; ATH ≈ 0.
Four-subject view (castle, tavern, fox, bus) incl. the Qwen-assisted round-12 build: v8 match .916 / thin .810 / IoU .566; P12L match .852 / IoU .593 (castle IoU .716 best); P14 .830 / .546 / .550; N16 .828 / .575 / .544.
Checks on all 8 N16 builds: glass 0, creaking_heart 0, footprints within 40 (animals 32), N16 dims equal v8 on castle, pagoda and panda (±1) and within ~17% on the rest; fox is far off (see issues).
Visuals: `images/v16_overview_N16_vs_P14_vs_v8_vs_Tripo.png` (earlier rounds: `images/v14_*`, `images/v15_*`, strips `images/v15_strips_*`).

## 5. Diagnosis findings (round 15–16)
- The sheets are NOT the main cause of lost thin parts; the process is. Scored against its own panels P14 keeps thin features as well as v8 does on its own drawings. NB2 panels cover only ~40% of the originals' thin pixels, which explains the old "gap" vs original drawings.
- Process losses: (1) 50% block quantisation erodes tips (base grid thin recall ~.57), (2) the superellipse prior on animals, (3) fragment removal dropped hull-supported tips (castle towers), (4) view disagreement (AND of silhouettes). The DA2 depth carve is not a culprit.
- Silhouette-only ceiling: perfect Tripo orthographic renders through the same pipeline give thin .88, IoU .53; the 4-view hull IoU bound is .70 (.77 with a top view). More IoU vs Tripo needs depth/interior information, not better thin handling.
- Metric caveats: the repo thin metric crops the projection to its bbox (artefact up to .15) and is dominated by tips/corners; use the frame metric against the built-from panels for the sheet route.
- Shape vs colour (fox, tavern; `v16/shapecol/`, `images/v16_*_shape_x_colour.png`): fox gap vs v8 is **shape** (side views from the sheet are stretched; colour swap changes error ≤ 1.9 dE). Tavern: colour error vs the drawing is equal/better in P14 (front dE 16.3 vs 22.7) but the two colourings look ~21 dE apart (P14 ~6 L* darker), so most of the visible tavern gap is palette/brightness choice, the rest side shape.

## 6. Known issues
- Fox: the NB2 side view draws a long animal / stretched tail (D/W ~2.0 vs ~1.1), so the build is squat and wrong-pose (sheet issue; a second NB2 sheet agrees, shared bias). Dims 20×32×32 vs v8 28×44×31.
- Tavern: palette comes out dark/muddy vs v8; side shape differs (match .84 vs .95).
- Santorini: a dark one-block ledge at the back base (ground-shadow pixels pass the .20 coverage bar). Same as round-15 thin20.
- Pagoda: spire colour flips white in N16 (red in the other variants): colour-cluster instability, not shape.
- Castle: two tower tips blunter than the drawings; Onion church still the weakest on thin (.846).
- Sheet failures seen earlier: copied/wrong-face panels, labels, elevated 3/4 shots (castle front). Handled by `v8/sheet/split8.py` + `v14/hybrid14.py` checks, but not perfect.

## 7. Spend (fal, exact from `fal_ledger.jsonl`) and cost per job
| Round | What | fal calls | USD |
|---|---|---|---|
| 1–6 | free (network disabled) | 0 | 0.00 (LLM via claude CLI ≈ $3.75 total across rounds 1–4 per NOTES: R1 ~0.25, R2 2.38, R3 0.528, R4 0.596) |
| 7 | six-view sheet test, nano-banana/edit (`v7/sheet/fal_ledger.jsonl`) | 11 | 0.4378 |
| 8 | free | 0 | 0.00 |
| 9 | options 1–4: Qwen 12, NB 8, Seedream 4, NB2 6 (`v9/fal_ledger.jsonl`) | 30 | 1.3988 |
| 10 | free | 0 | 0.00 |
| 11 | NB2 sheets 4 + NB2 top re-asks 2 + Qwen 1 (`v11/fal_ledger.jsonl`) | 7 | 0.5167 |
| 12 | free | 0 | 0.00 |
| 13 | generalisation: NB2 sheets 4 + Qwen 4 (`v13/fal_ledger.jsonl`) | 8 | 0.4668 |
| 14–16 | free (cached parts, no Qwen, no fal) | 0 | 0.00 |
| **Total fal** | | **56** | **$2.8201** |
LLM since round 4: $0. (The separate gallery-seeding budget in bloxy-handoff.md, $4.5428, is not part of this.)
Per job (estimate): 1 NB2 sheet $0.08 + parts LLM $0.01–0.10 (Sonnet ~$0.01–0.03 per call, ~$0.10/subject in the heaviest case) = **~$0.10–0.18**, versus $0.30 for the Tripo mesh stage alone. One extra NB2 re-ask would add $0.08 (stays under the $0.30 max).

## 8. Recommended next steps
1. **Free colour-stage fixes** (largest visible win left): brightness/shade normalisation (75th-percentile L* rule, shading flatten), stable palette assignment so thin parts keep their colour (pagoda spire), tavern darkness.
2. **Free**: make low-coverage thin-cell targets ignore ground-shadow strips (darkness/colour test on cov .20–.35 cells) → removes the santorini ledge.
3. **Free**: add the top view back into the carve (hull IoU bound .70 → .77), only when the top panel passes the plan-view checks.
4. **Fox**: single right-side panel redraw ≈ $0.08 (one NB2 call; needs Utkarsh's OK because re-asks were dropped). Optionally second independent NB2 sheets for fox/santorini/onion (3 × $0.08) to test shared bias — total $0.32 with the fox panel. Ask before any fal spend and set a cap.
5. **Productionise** into williamntlam/bloxy-backend (`bloxy_pipeline`): port the three N16 pieces (`to_blocks_sc`, `rf16`/`geo_path`, `hull16`) from `v16/h16.py` into the backend's block-quantisation / hull / fragment stages (the experiment monkeypatches v8; the backend needs real functions), keep the router, add the sheet split + panel checks (`v8/sheet/split8.py`, `v14/hybrid14.py`) as the input stage, and add per-job cost cap/ledger (the P1 branches below already do the cap).
6. Re-score on fresh subjects before adopting (8 subjects only so far; no per-subject tuning).

## 9. Data bundle (not in git)
The repo keeps only code, small JSON/Markdown and a few key images. The inputs needed to rerun are in **`/home/box/handoffs/bloxy-meshfree-data.tar.gz`** (≈ 40 MB, on the box only). It holds, relative to `experiments/meshfree/`:
`seed/run/<slug>/{ortho,output}` (original 4-view drawings and Tripo base models for the 8 subjects) and `seed/fd-work/onion-church/job/…`, the NB2 panels `v9/views`, `v11/views`, `v13/views`, `v14/views`, the DA2 depth / rembg caches in `v2/cache` (so no model download for the 8 subjects), cached LLM parts in `v2/cache`/`v4/cache`, `data/blocks.json` (block table: derived colour statistics, no Mojang textures; the repo's `mc-blocks/blocks.json` is a different, narrower snapshot), and v8 baseline models for the overview.
It contains the user's own input drawings, so it is deliberately not committed. Without it the code imports fine but cannot run; to point at data elsewhere extract it anywhere containing `NOTES.md` or set `MESHFREE_ROOT`.
Excluded from git: caches, venvs, meshes/GLBs, per-round `results/`, `export/`, `compare/`, `renders/`, `raw/` fal outputs, sheets and the overview images of rounds 9–13 (they embed the input drawings), `runs/`, `out-compare/`.

## 10. Standing rules
- Never print or commit secrets (FAL_KEY, BLOXY_SUPABASE_SECRET_KEY, any token/.env).
- No push to main, no merges; open PRs only when Utkarsh asks. Never run `viewer/sync.sh`; do not deploy to Vercel without the live-manifest check (see bloxy-handoff.md).
- Ask before any fal spend and state a cap (rounds ran with caps $0.50–$1.40). Target $0.10–0.20/job, max $0.30.
- 40-block footprint (32 for animals); window-only glass; never `creaking_heart`; never `V2_NO_LLM=1`.
- General fixes only; no per-subject tuning; rules pre-registered before scoring (see `v14/PREREG.md`).
- Production does not use Qwen.
- Keep /home/box/reference photos, third-party photo credits (see bloxy-handoff.md) and Mojang textures/JARs/assets out of git.
- Inspect renders by eye every round (round-7 lesson: metrics can pass while the model shows spiky debris or fattened edges).

## 11. File map (`experiments/meshfree/`)
- `NOTES.md` — full lab notebook, rounds 1–16. `HANDOFF.md` — this file. `.gitignore` — keeps data out.
- `v2/` lib (hull, carve, depth, blocks, `view_masks`, subjects table), evaluate; `v3`–`v8` successive builders (`v8/build.py` is the production-candidate builder), `v8/sheet/` sheet splitting (`split8.py`, `lv8.py`).
- `v9` gen (fal) + split; `v10` hybrid panel selection; `v11` sheet generation (prompt in `v10/PROMPT_DRAFT.md` + `gen11.py`), `hybrid11/12`; `v12` pooled hybrid; `v13` generalisation (gen13, split13, hybrid13); `v14` P14 (`hybrid14.py`, `PREREG.md`, `baseline14.json`).
- `v15/` diagnosis harness `h15.py` (stage tracing), `DIAGNOSIS.md`, ablations `ablate_*.json`.
- `v16/` **N16**: `h16.py` (SC grid, TIPS, ATH), `run16.py`, `run16.json`, `metrics.md`, `shapecol16.py`, `colgap16.py`, `overview16.py`, `shapecol/`.
- `scripts/` compare/run_exp helpers; `bloxy_pipeline/` backend snapshot (needed for `mc_render`); `images/` key pictures.
- Fal ledgers: `v7/sheet/fal_ledger.jsonl`, `v9/…`, `v11/…`, `v13/…`.

## 12. Pointers
- BLO-6 P1 work (cost caps, lifecycle, ops, DB) exists only as **local, unpushed branches** in `/workspace/bloxy-p1` (`be/`: p1-be-cost, p1-be-lifecycle, p1-be-ops; `fe/`: p1-db-1, p1-db-2-contract, p1-fe-lifecycle, p1-fe-security). Log: `/workspace/bloxy-p1/PROGRESS.md`. Not part of this branch.
- General Bloxy context: `/home/box/handoffs/bloxy-handoff.md` (gallery, backend, open PR items).
