# Bloxy mesh-free sheet pipeline: handoff, rounds 23-29 + Seven Wonders (2026-12-10, America/Toronto)

> **Newer handoff: `HANDOFF_r30-31.md` (2026-12-16).** Its sections 3-5 replace sections 3, 4 and 9 below (defaults, switches, plans).

Folder `experiments/meshfree/` of utkarsh-gpt/mc-voxel-builder, branch **`meshfree-rounds-17-22`** (this checkpoint is fast-forwarded
onto it; the branch started at round 22 `3243a66`). Written so Utkarsh can continue on his own machine. Dec 9 = the day we picked up
from the round 17-22 checkpoint; everything below Dec 9 onward was local-only until this push.

Earlier history is deliberately short here:
- `HANDOFF_r17-22.md` = the previous handoff verbatim (pipeline internals, rounds 17-22 file map, how to run, standing rules).
- `NOTES.md` = lab notebook, rounds 1-27 (rounds 28, 29 and the Wonders live in their own files, see section 5).
- Rounds 1-16: `git show bbf7a67:experiments/meshfree/HANDOFF.md` (branch `meshfree-sheet-pipeline`).
- Every step's rules are pre-registered in its module's docstring (written and committed before anything is scored).

## 1. Goal, cost targets, standing rules
**Goal.** Build a Minecraft model straight from ONE photo with no mesh stage (the Tripo stage costs $0.30 a job):
1. one Nano Banana 2 call (`fal-ai/nano-banana-2/edit`, **$0.08**) turns the photo into a 2x2 sheet of orthographic drawings
   (front | right / back | top plan);
2. one Sonnet "list" call (via the `claude -p` CLI, logged as if paid, **$0.045-0.067**) reads the sheet: size S, materials C,
   mass parts M, features F;
3. free, deterministic steps build the model and export `.litematic` / `.schem`.

**Cost per build (Utkarsh, 2026-12-09): $0.15 preferred, $0.20 hard cap** (earlier: goal $0.10-0.20, max $0.30). Today's chain is
$0.08 + about $0.05-0.07 = $0.13-0.15. State the cost per build in every plan. The photo look check (`look19`, +$0.03) is off.

**Standing rules (verbatim from the project):**
- Never print or commit secrets (FAL_KEY, BLOXY_SUPABASE_SECRET_KEY, any token/.env).
- No push to main, no merges to main; open PRs only when Utkarsh asks. Never run `viewer/sync.sh`; do not deploy to Vercel without the live-manifest check.
- Ask before ANY fal spend and state a cap.
- General fixes only; no per-subject tuning. Pre-register each rule in the module docstring before scoring.
- After ANY added or changed step, rebuild every test build and inspect the renders by eye before judging.
- Keep reference photos, third-party photo credits and Mojang textures/JARs/assets out of git.
- Never `V2_NO_LLM=1`; never `creaking_heart`; window-only glass.

## 2. Decisions on record (Utkarsh unless noted)
| When (ET) | Decision |
|---|---|
| 12-09 | Resume from the `meshfree-rounds-17-22` checkpoint. Tighten cost: $0.15 preferred, $0.20 hard cap per build. |
| 12-09 | Rework the detail module (it only added trapdoors and shelves as frames) to also include slabs, stairs, walls and fences -> round 24 `frame24` (opt-in, see 4). |
| 12-09 | Stricter ortho-sheet prompts (round 24) judged a **failure**: the image model hallucinates more and St James' structure got worse. Direction becomes "check builds against the photo" (round 25). |
| 12-09 | Round 25: if either validation fails, stop and report. The photo-colour step was dropped (calibration failed on University College); shape checks stay report-only. |
| 12-10 01:55 | Round 27: **P_calm_two is the default** ("I dont see much of a difference between p_mot and p_calm. But they seem like the best. If you like calm then let's go with that"). |
| 12-10 | Instead of perfecting one building, test a variety: the New Seven Wonders (Great Wall, Petra, Christ the Redeemer, Machu Picchu, Chichen Itza, Colosseum, Taj Mahal). Paid run approved with a **$1.20 hard cap**. |
| 12-10 | Texture-noise idea (round 28): measure each material's noise on the sheet; then have the image model also draw close-up texture tiles on the same sheet. Paid tile test cut to 3 buildings (St James, Robarts, cathedral instead of the tavern: no photo), cap $0.30, cost $0.24. |
| 12-10 | "just keep our default i think it looks fine in pcalm." Tile colours and tile sheets stay **experimental, off**. Then: review everything done, list pending improvements (review Page), and a fix sprint (round 29) with all approvals, to noon, every change tracked so it can be reverted. Session fal/LLM cap was $2.00; **nothing was spent**. |
| 12-10 | Handoff to Utkarsh's local machine (this file). |

## 3. Current default build (what you get with no `N27_*`/`N29_*` set)
Pipeline per subject: photo -> `new19.py sheet` -> `split` (split8) -> `hybrid14.select` -> list call (`mass18.ask`, cached) ->
`mat19` / `mass18` / `feat17` / `frame24` (frame24 only if enabled) -> **`palette27` (P_calm_two)** -> export.
Details of the early stages are in `HANDOFF_r17-22.md` section 3.

Base env (what every cycle script exports):
```
N23_A=1  N24_STATE=1  N19_PROUD=1  M18_LLM_CAP=2.6  M18_OFFLINE=1
```
plus P_calm_two = `N27_LEAK` on, `N27_PAINT` on, `N27_A=calm`, `N27_B=two`, `N27_SHAPE` off (these are the code defaults). `M18_OFFLINE=1` uses the
cached lists (no LLM call); drop it only when you want a fresh list (about $0.05 each, ask first).

Reference results of the default (all 14 test builds are in `v29/runs/BASE29`, byte-identical to `v27/runs/DEF27`):
| build | dims (x,y,z) | blocks | model.json sha256 (first 12) |
|---|---|---|---|
| st_james | 63x80x80 | 37,809 (26 block kinds) | cf758733d651 |
| university_college | 130x84x78 | 96,018 | 1839f7e12697 |
| robarts | 110x83x98 | 91,549 | d4ba501f434a |
| mississauga_ss | 111x39x107 | 77,488 | d11152904544 |
| cathedral | 71x110x113 | 87,458 | 2b3360d675dc |
| castle / tavern / pagoda / onion_church / santorini_chapel | 38x31x40 / 42x37x35 / 37x64x36 / 40x35x34 / 36x30x40 | 14,283 / 11,820 / 13,848 / 10,107 / 9,057 | 12e786e132d7 / 88c6214019d9 / a9f9786b2e9e / ea3609f6ed3e / 8dff1387b17c |
| fox / bus / panda (regression) | 20x32x32 / 15x21x42 / 30x42x32 | 3,800 / 5,453 / 9,341 | 434e7383b81d / 96e1e2ba0646 / 9c17f365fd7d |
(St James S variant `st_james_S` 84x111x113, 83,173 blocks is the round-24 strict-prompt sheet, kept as a regression only.)
Scores of the default (valid19 guards, `v29/runs/BASE29/cycle.txt`): St James outline .944 / colour .462 / detail .477; UC .951 / .667 / -.088;
Robarts .969 / .848 / .187; Mississauga .880 / .768 / .478; cathedral .911 / .208 / .311. The colour guard disagrees with the eye on several
builds (see 8, "metrics").

## 4. Env switches and their status
All `N26_*`, `N24_FRAME/F2`, `N27_SHAPE`, `N29_*` are **off by default**. `0/false/off/no/""` mean off.
| switch | what | status |
|---|---|---|
| `N19_PROUD=1` | proud (popped-out) framing, one block | on in every cycle. Caution: `cycle22.sh` exports it only in its own shell; export it yourself for the cathedral step |
| `N23_A=1` | round 23 track A: roofs from the top plan, plan accepted up to stretch 1.35, ridge/hip rules | **on** (shipped r23, in cycles since r24) |
| `N23_B`, `N23_B2*` | round 23 track B colour (B1 named block wins, B2 ink/mean/patch/smoothing) | dropped (Robarts detail .549 -> .481). B1 alone lives on as `N26_B1` |
| `N24_STATE=1` | export keeps block properties (`[prop=value]`) in `.litematic`/`.schem`; read-back 100% exact | **on** (shipped r24, in cycles since r25) |
| `N24_FRAME=1`, `N24_F2=1` | frame24 relief shapes (sill, lintel, cornice, buttress, parapet, column, steps; slabs/stairs/walls/fences as well as trapdoors); F2 takes the shape from the old trapdoor's own stem | opt-in; best score gain +0.002; by eye onion steps a clear win, castle corbels a small plus. Utkarsh to decide |
| `N24_PROMPT` / `gen24.py` / `sheet24.py` | strict sheet prompt S / template ST | dropped (judged a failure) |
| `N25_*` (`photo25`, `cam25`, `shape25`, `score25`) | photo checks: cutout chain, camera fitter, outline IoU | report only. `N25_STJ_PHOTO`, `N25_STJ_EXIF` point at the daylight St James photo |
| `N26_PHOTO=1` | front/back tie-break + photo nudge (hull cut) | opt-in; only Robarts nudged; outline fell .969 -> .883 (fails its allowance), by eye mild plus |
| `N26_B1=1` | named block wins when within a*b* 12 of the listed colour and 0-25 L* lighter | opt-in; by eye tan cathedral, cream St James; colour guard fails |
| `N26_WINC=1` | feat17 MIN_CONTRAST 15 -> 8 (more windows survive) | opt-in; UC features 29 -> 64, glass 273 -> 680, a by-eye plus; scores flat |
| `N26_SHADE`, `N26_LIT`, `N26_WIN` | tier shade, lit-side lightness, detected windows | dropped/harmless (see NOTES r26) |
| `N27_LEAK` | palette leak limit | **on by default since 12-10**; `N27_LEAK=0` off |
| `N27_PAINT` | palette painting from per-material ramps | **on by default since 12-10**; `N27_PAINT=0` off |
| `N27_A=calm\|mottled` | wall ramp style | default calm |
| `N27_B=two\|single` | two = each listed material keeps its group | default two |
| `N27_SHAPE=1` | option D: flat blocks + frame24 stairs on trim/roofs (needs `N24_FRAME=1`) | opt-in; Santorini blue dome back, Robarts gets rust stripes |
| `N27_PLAN=1` | report only: writes the palette plan + swatch (needs `N27_LEAK=0 N27_PAINT=0`) | report |
| `N28_TILECOL` (`tilecolor28.py`) | tile dominant colour as a must-have anchor | failed by eye (hue drifts yellow/red); experimental, off |
| `N29_SHADE=1` | geometry-driven ramp shading in palette27 | neutral, off |
| **`N29_MATPATCH=2`** | enclosed accent/trim blobs on walls -> the surrounding wall material | **opt-in, decision pending** (clear St James win by eye; misses its pre-registered default rule). `=1` rejected |
| `N29_TOPFIX=1` | register top plan to the elevations: remove filled-box, turn 90 deg | no effect on default builds; off |
| **`N29_CAST=2`** | per-sheet colour correction toward the photo, only clearly duller sheets | **opt-in, decision pending** (UC only: dE to photo 8.34 -> 5.13, warm tan, but patchy). `=1` rejected |
| `N29_HUE=1` | hue/chroma term in palette27 base choice | **rejected** (greyer; UC 8.34 -> 11.19) |
| `M18_OFFLINE`, `M18_LLM_CAP`, `N19_FAL_CAP`, `N24_FAL_CAP`, `N28_FAL_CAP` | bookkeeping caps/ledger guards | keep |
The N29 hooks (`ZHOOK`, `MHOOK`, `BHOOK` in palette27, one line in new19) are no-ops when their switch is unset: with none set the builds match BASE29 byte for byte.

## 5. Per-round summary (commits are on this branch; all `$0` unless stated)
Files: round notes in `NOTES.md` (r23-27), `v28/*_RESULTS.md`, `v29/CHANGELOG.md`, `wonders/RESULTS.md`; plans/logs in `vNN/PLAN.md`, `PROGRESS.md`.
- **r23 roofs/top plan (A) vs colour (B)** (`027e104`, 12-09, $0). A shipped (St James outline/colour/detail .814/.677/.493 -> .944/.905/.628,
  41,676 -> 37,809 blocks); B dropped. Caveat on record: thresholds were tuned while debugging St James and UC, then frozen.
- **r24 frame shapes, strict prompt, export states** (`668da5e`, 12-09, **fal $0.64 = 8 sheets, lists $0.1013**). Export fix `N24_STATE` shipped
  (St James' 1,231 lost top slabs now exact). `frame24` (the detail-module rework) opt-in. Strict prompt S/ST **failed** (St James detail .628 -> .249;
  UC_S true sandstone failed the colour gate while dark grey passed). New subject: cathedral V0 (71x110x112, 87,458 blocks, $0.142 for the sheet + list).
- **r25 check against the photo** (`5774b01`, `35476e6`, `8ac031b`, 12-09). Cutout chain accepted 5/5; camera fitter synthetic validation 24/25 within 5 deg.
  `colour25` calibration **failed** (the UC photo itself is dull grey-brown, Lab 45/2/11) -> stopped per the stop rule, resumed as shape-only; photo colour dropped.
  Mask rule v2 (vegetation/ground). 2b sheet-vs-photo: **no subject eligible** (UC and Robarts front/back fits ambiguous, margins .018 / .004). Photo IoU: St James .761, Mississauga .809, cathedral .909.
- **r26 tie-break, colour, detail** (`d35c617`, `6e0e608`, 12-09). Nothing ships. Cathedral difference explained (N19_PROUD not exported in the r25 cycle). Opt-ins awaiting decision: `N26_B1`, `N26_WINC`, `N26_PHOTO`
  (EYE variant = B1+WINC+PHOTO, built only so Utkarsh can judge: `v26/renders/overview26.png`). `chroma26` calibration also failed.
- **r27 palette** (`41018c5`, `4401a6c`, 12-10, $0). palette27 with plan / leak / paint / flat blocks; 9 variants compared. No switch met its pre-registered criteria; **Utkarsh chose P_calm_two by eye -> default**.
  Verified 14/14 byte-identical to `v27/runs/P_calm_two`. Effect on guards: St James colour .905 -> .462, UC .941 -> .667, cathedral .726 -> .208 (cathedral turns a clean pale sandstone by eye).
  Also: palette-picker research and a YouTube playlist summary (20 videos, Gneiss Name's playlist; `v27/PLAYLIST_FINDINGS.md`, `PALETTE_PROPOSAL.md`; ramps of 3-5 blocks, OKLab distance, texture noise matters).
- **Review + improvement list** (12-10, Page "Meshfree pipeline review", canvas `90ef33aa-9537-4567-8861-449b80a4269e`; **does not yet cover round 29**). The 12-item list is section 9.
- **r28 noise and tile sheets** (`fc8152a`, `f1ab6cc`, `f35cc33`, `77b5cea`, `8afeae3`, 12-10; **fal $0.24 = 3 tile sheets**, no LLM). (a) sheet noise per material vs block noise: calibration **FAIL 2/6**
  (drawn line art / hatching leaks into the measure). (b) texture-tile sheets (St James, Robarts, cathedral): tile noise **PARTIAL 6/7**, but the elevations lose 7-15% resolution and two panels get dropped by split8.
  (c) models from the tile sheets: TILE and TILE+TILECOL; TILECOL **fails** (dE <= 6 is dominated by lightness, hue drifts yellow/red). **The tile-sheet cathedral was the best of three by eye.** Experimental, off.
- **Seven Wonders** (local branch `wonders-r29`, originally `2bb63af`, merged here as `2173e18`; 12-10, **fal $0.72 = 9 sheets, lists $0.3934, total $1.1134 of the $1.20 cap**). See `wonders/RESULTS.md`: Chichen Itza best, Taj Mahal good, Colosseum good silhouette/wrong section,
  Great Wall = a tower only, Machu Picchu = terraced block, Christ the Redeemer = silhouette without figure, Petra = a cube (worst, 242k blocks). Weak spots listed in section 8.
- **r29 fix sprint** (`088a70d` ... `cd9e26c`, 12-10, **$0**, ledgers unchanged). Switch table with revert commits is in `v29/CHANGELOG.md`:
  | fix | commits | result |
  |---|---|---|
  | `N29_SHADE` | 088a70d | neutral: St James' patchiness is material seams, not ramp steps |
  | `N29_MATPATCH=2` | 5264344, fafb470 (v2 amendment) | opt-in; St James visible-step rate .148 -> .130 (sheet .116), side/back walls calmer; tavern framing kept. v1 rejected (lost tavern framing, pagoda base) |
  | `N29_TOPFIX` | 7b0274c | mechanism works (tile cathedral plan recovered) but 14/14 default builds byte-identical; recovered plan rejected by the 1.35 bound (x1.63) |
  | `N29_CAST=2` | 5177be3, 31031b4 | opt-in, UC only: dE 8.34 -> 5.13, warm tan, but blotchier vs grey deepslate. v1 rejected (greyed St James and the Mississauga dome) |
  | `N29_HUE` | 4e39901 | rejected (UC 8.34 -> 11.19, St James/cathedral worse) |
  Also in this sprint: `truth29` photo/sheet/build colour-truth tool, `diag29`, `score29`, `render29(b)`, `demo29`.
- Handoff commits (this branch): merge `bca2cf6` (wonders-r29), `58f661b` (ledgers + small result JSONs), plus the HANDOFF commit on top.

## 6. Spend ledger (exact, from the ledger files)
**fal** (sum of `usd` per ledger; hung Wonders sheets counted as charged):
| ledger | calls | usd |
|---|---|---|
| v7/sheet | 11 | 0.4378 |
| v9 | 30 | 1.3988 |
| v11 | 7 | 0.5167 |
| v13 | 8 | 0.4668 |
| v19 (r19-22) | 5 | 0.4000 |
| v24 | 8 | 0.6400 |
| v28 | 3 | 0.2400 |
| wonders | 9 | 0.7200 |
| **total** | **81** | **4.8201** |
Through round 28 it was $4.1001 over 72 calls. Two Wonders sheets hung (Christ the Redeemer 22 min, Colosseum 16 min) and were retried; they are counted at $0.08 each "to be safe", fal may not have billed them.
**LLM** (Sonnet via CLI, logged as if paid): `v17/llm_ledger.jsonl` 8 rows $1.0641; `v18/llm_ledger.jsonl` 65 rows **$2.8153** (58 rows $2.4219 through round 28, the 7 Wonders list calls add $0.3934). Plus early CLI spend in neither ledger: about $0.25 (r1), $0.528 (r3), $0.596 (r4).
`wonders/spend_ledger.jsonl` is the booked-before-call ledger (16 rows: 9 NB2, 7 lists, total $1.1134 incl. the 2 hung sheets).
Round 25, 26, 27, 29: $0. Round 23: $0. The $2.00 session cap of 12-10 was not used.
Ledger sha (before r29): llm 28bbc0be985e (58-line version), fal19 827a7c5d181a, fal24 a679569961a7. The committed `v18/llm_ledger.jsonl` now has 65 rows, so its sha differs from those.

## 7. Where things are, and how to set up locally
**Git** (no data in git): code, notes, results markdown, ledgers, small result JSONs. Git-ignored on purpose: photos, sheets, panels, cached lists, runs, renders, models, exports, the block table `data/blocks.json`.
**Data bundle** (kept out of git): `bloxy-meshfree-r23-29-data.tar.gz` (235,610,188 bytes, sha256 `59b88bf20689ede9b824cbc6ad1b5b47f8b584a7bd76f89b9edb81c50df040e9`; also split into `.part00`-`.part10` < 24 MB:
`cat bloxy-meshfree-r23-29-data.tar.gz.part* > bloxy-meshfree-r23-29-data.tar.gz`). Optional second bundle `bloxy-meshfree-r23-29-wonders-refs.tar.gz` (104 MB, the 7 full-resolution Wonders reference photos; only needed to re-send a photo to the sheet call).
The bundle holds (paths relative to the repo root): `experiments/meshfree/{data,seed,v2/cache(rembg+depth caches),v17/cache,v18/cache (lists incl. the 7 Wonders),v19/{inputs,raw,sheets,views},v24/inputs,v25/cache,v26/cache,v27/cache,v27/playlist,v28/{raw,sheets,views,tb,renders,export28},v29/{cache,tb28,demo,renders,runs/BASE29},v26|v27 renders+export,v24..v28 export*,wonders/{inputs(_photo only),raw,sheets,views,renders,export}}` and `external/photos_r25/st_james/` (daylight St James photo + CREDITS), `external/photos_wonders/` (CREDITS, cutout stats, contact sheet). `BUNDLE_MANIFEST.txt` lists every file.
It does NOT hold: Mojang JARs/textures, `mc-blocks/assets`, `v2/models/da2s.onnx`, the other `runs/` (rebuild with the cycles), v18/results, v2/models.
Desktop copy `C:\Users\utkar\mcvb-meshfree` only has the round 17-22 data: unpack this bundle on top of it (or into a fresh clone).

**Mojang assets.** `mc-blocks/blocks.json|csv` (derived colour tables) are tracked and are all that builds need; `mc-blocks/assets` (extracted client textures) must stay out of git. `experiments/meshfree/data/blocks.json` is the same kind of derived table plus the round-21 bars/glass entries (measurements only, no pixel data; `data/NOTICE.md`). To regenerate it or the textures yourself:
fetch the 26.3 client jar for personal use from Mojang's piston-meta manifest (SHA-1 `e877b6a07acd633fb3bb475002175cec036e7b87`), `python mc-blocks/block_colors.py --jar client-26.3.jar`, extract assets to `mc-blocks/assets/`, then `v19/add_blocks21.py` (re-adds bars/glass). Only `v27/table27.py` and picture rendering with real textures need the assets.

**Setup steps**
```bash
git clone https://github.com/utkarsh-gpt/mc-voxel-builder.git && cd mc-voxel-builder && git checkout meshfree-rounds-17-22
tar xzf /path/to/bloxy-meshfree-r23-29-data.tar.gz            # at the repo root
python -m venv .venv && . .venv/bin/activate                  # Python 3.12 used so far
pip install numpy scipy scikit-image pillow onnxruntime rembg opencv-python litemapy nbtlib requests fal_client
#  - rembg downloads its isnet model on first use (v2/cache has the cutouts already cached for every image we have)
#  - new (never seen) images need the Depth Anything V2 small ONNX at experiments/meshfree/v2/models/da2s.onnx; all current images are covered by v2/cache/da2_*.npy
#  - list calls (without M18_OFFLINE=1) need the `claude` CLI logged in; sheets need FAL_KEY (ask first, $0.08 each). Offline builds need neither.
export MC_BLOCKS=$PWD/mc-blocks PY=$(which python) PYTHONIOENCODING=utf-8
export N25_STJ_PHOTO=$PWD/external/photos_r25/st_james/st_james_daylight_A_upright.jpg N25_STJ_EXIF=$PWD/external/photos_r25/st_james/st_james_daylight_A_exif_source.jpg
```
Scripts are bash (use WSL or Git Bash on Windows). Hard-coded Linux paths remain only as defaults: `PY`/`MC_BLOCKS` in `v26|v27|v29/cycle*.sh` (set both), `PHOTOS` in `wonders/wonders.py` (point it at `external/photos_wonders` after unpacking the refs bundle).
Run before the first build (rewrites the git-ignored report with your local paths; free, no fal):
`cd experiments/meshfree/v19 && $PY new19.py split robarts university_college mississauga_ss st_james cathedral`.

**Run commands (default build, offline, $0)**
```bash
cd experiments/meshfree/v19
export N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1
$PY new19.py build st_james && $PY new19.py show st_james          # model in v18/results/m18_st_james__V8/model.json
bash ../v29/cycle29.sh MYTAG                                       # all 14 builds into v29/runs/MYTAG (sequential: cycles share v19/run19.json); add N29_*=.. to try a switch
cd ../v29 && $PY score29.py MYTAG                                # score a cycle (tags are folders in v29/runs)
cd ../wonders && $PY wonders.py spend                              # Wonders spend ledger; `all` is paid, do not run without approval
```
Verified on a fresh clone (see 11): this build gives 63x80x80, 37,809 blocks, model.json sha256 starting cf758733d651 = `v29/runs/BASE29`.
Opt-in examples: `N29_MATPATCH=2`, `N29_CAST=2`, `N26_B1=1 N26_WINC=1 N26_PHOTO=1` (the EYE variant), `N27_LEAK=0 N27_PAINT=0` (old base A2), `N24_FRAME=1 N24_F2=1`.
Note: `cycle*.sh` and `new19.py build` overwrite the tracked `v19/run19.json`, `run20.json`, `valid19.json` (they hold the last cycle's numbers): do not commit them unless you mean to.

## 8. Known issues
- **St James walls patchy** (cream with grey/brown patches): the cause is material seams from wrong material assignment, not ramp steps (N29_SHADE neutral). The front keeps a large grey `smooth_stone` rectangle and brown porch blobs that touch the porch/roof, so MATPATCH=2 can't take them (needs the feature list: is there a listed trim/timber feature at that box?).
- **University College stays grey** (should be sandstone). The sheet is only 3.2 dE off its photo; most grey arrives after the sheet (the list names stone_bricks/cobbled_deepslate/deepslate_tiles/blackstone for a warm grey wall; build chroma 0.006). The UC photo itself is shadowed and dull, so photo-based colour measures cannot prefer the sandstone sheet (colour25, chroma26 failed calibration).
- **The metrics disagree with the eye.** valid19's colour guard punished the by-eye better cathedral (.726 -> .208) and ranks the calibration pair the wrong way round; the blotch index mostly rewards using few blocks; `look19` last ran in round 20 (3-4 of 10). Rounds currently end with by-eye decisions.
- **The list call varies run to run** (Robarts size 120 -> 110, UC 120 -> 130) and moves results more than some steps. A list read from an old sheet is reused on a new sheet (the tile-sheet St James got a skipped tower roof and got darker and patchier).
- **Small builds lose colour under the leak limit** (Santorini blue dome -> purple/dark grey, tavern roof reddish/orange; D (`N27_SHAPE`) brings the dome back). Castle walls are plank-coloured (old parts list) with a teal finial; onion church gate dome floats over the front.
- **UC pavilion hips read as stepped ramps**, eaves don't overhang, spire crosses lose their arms.
- **Front/back near-symmetric facades** give tiny camera-fit margins (Robarts .004, UC .018), so the photo check never acts.
- **Tile sheets** cost the elevations 7-15% resolution and cause split8 drops; tile noise scale does not match block noise (tile 0.36-6.9, median 2.2 vs block 1.4-11, median 5.0, so an identity map drifts to smooth blocks); the Robarts ribbed shaft reads 1.02 at 16x16 but 7.0 at full resolution.
- **Wonders / organic shapes** (`wonders/RESULTS.md`):
  1. NB2 drops or boxes the surroundings (the prompt says draw only the object, wrong when the setting is the subject): Great Wall = one tower, Machu Picchu = a block, Petra's cliff facade = a free-standing box.
  2. Curves seen from the side become steps or solid fill; intersecting silhouettes cannot make a concave bowl or overhang (the Colosseum arena is filled; the top-plan ring is read as colour, not a cavity).
  3. Statues become flat extrusions (Christ the Redeemer: slab arms, box head, thin side panel = a flat plank); no relief on detailed facades (Petra, Taj, Christ: relief = none).
  4. Nothing checks for panels drawn in perspective (Machu Picchu front/back).
  5. Colour drift: beige -> red brick, pink sandstone -> orange, white marble -> grey.
  6. Loose parts: floating slabs on the Taj Mahal (exports as 4 pieces); volume blow-up on blocky subjects (Petra 242k blocks, mostly interior).
  7. isnet cutout fails on landscape subjects (Great Wall 1.37%, Machu Picchu 0.78%; Petra 65% includes the cliff, Taj 13% partial). It only feeds the photo checks, not the build.
- **Upstream bug: `new19._build_env` installs its wrappers (relief19, palette27, mat19, roof22, ...) on every call**, so a second subject built in the same process stacks them (relief19's proud cells shifted twice; IndexError on Petra). Work-around in `wonders.py`: one fresh process per subject. Fix = make `_build_env` idempotent. `new19.py build a b c` calls `_build_env` once, so the cycles are not affected; it bites when `build()` is called repeatedly in one process.
- **new19's blocking fal call has no timeout**: two Wonders sheets hung 16-22 min. `wonders.py` has `sheet_tracked` (writes the request id, polls with `WONDERS_FAL_WAIT`, default 480 s; `python wonders.py fetch <slug>` collects a late result for $0). Port it into `new19.sheet`.
- The v18 LLM ledger is shared and cumulative; `M18_LLM_CAP` is bookkeeping (cycles use 2.6; the Wonders runner raised it to 3.20 — the real limit was its own $1.20 spend ledger). With 2.8153 logged, a paid list call needs a higher `M18_LLM_CAP`.

## 9. Plans moving forward (prioritised; from the review Page + round 29, nothing invented)
Ranked by expected visual impact against cost; `$0` items need no fal and no list call.
**A. Decisions needed from Utkarsh (all $0)**
1. Turn `N29_MATPATCH=2` on by default? (clear St James win by eye, neutral elsewhere; misses its pre-registered default rule C1/C3.)
2. Turn `N29_CAST=2` on by default? (UC only: grey -> warm tan, dE 8.34 -> 5.13; patchy against deepslate, yellower than the real brownstone; misses C3.)
3. Round 26 by-eye opt-ins: `N26_B1` (tan cathedral, cream St James; guard fails, the default's pale cathedral partly overlaps it), `N26_WINC` (UC windows read), `N26_PHOTO` (Robarts nudge fails its allowance). Also `N24_FRAME/F2` and `N27_SHAPE`.
**B. Free work, in rough order**
4. **Calmer walls** (St James): handle the front's grey rectangle and brown porch areas using the feature list; scale min patch with build size.
5. **UC grey / warm colour**: fix at block choice. Idea from the sprint: have the list call name warm stone (needs a list re-run, $0.045-0.067 per building, ask first); a hue-aware pick failed in `N29_HUE` because the targets themselves are near-neutral, so the fix must come from the list/prompt side.
6. **Top plans**: accept a recovered plan up to x1.7 when it is the only plan, or trust the plan's proportions for depth (the tile cathedral drew its plan sideways on a filled box; recovered x1.63 vs bound 1.35; by eye the post-hoc 1.7 demo mixed: better apse/nave roof, but dark holes between buttresses).
7. **Fresh list per sheet**: key the list cache by sheet; optionally ask twice and keep agreeing lines (+$0.045: $0.17-0.19 a build, over the $0.15 target, under the cap).
8. **Hue-aware tile matching / rank map** on the round-28 data ($0): quantile map tile noise -> block noise, measure in the texel band, replace the dE limit by hue/chroma limits (|dC| <= 0.02, hue within 15 deg for chroma >= 0.03) or CIEDE2000, let noise choose only within the palette27 ramp. Needs item 7 before it can be judged on a build.
9. **Roofs, round 2**: more of the plan's ridge lines, a mansard type, a one-block eave overhang, stairs at 45 deg pitch, fence/bar cross arms.
10. **Front/back tie-break** from front-only sheet features measured on the unflattened drawing.
11. **Metrics we can trust**: lit-side colour guard, a larger set of pinned by-eye pairs, re-score `look19` (about $0.03 a build) after roofs/palette.
12. **Cutout for landscape subjects**: GrabCut chain with the sky model, or skip the photo check when there is no clean cutout.
13. **Wonders weaknesses** (in order of reach): a subject-type switch in the sheet prompt (keep the setting when it is the subject: wall run, mountain, cliff); a perspective-view check on panels; a cavity/hollow rule for top-plan rings (bowl, courtyard); a statue/organic primitive or relief from the side panels; colour-drift guard; stop loose parts / floating slabs; volume cap for blocky subjects.
14. **Hygiene**: make `new19._build_env` idempotent; port `sheet_tracked` timeouts into `new19.sheet`; refresh the review Page to cover round 29 and the Wonders.
**C. Bigger / paid (ask first, state a cap)**
15. Tile sheets as an experimental path (tile-sheet cathedral was best by eye); needs a tavern photo to test busy roofs and timber.
16. Re-run the Wonders after fixes (each is $0.13-0.22 a subject).
17. **Productionise** into `williamntlam/bloxy-backend` (`bloxy_pipeline`; the experiment monkeypatches v8, the backend needs real functions; PR #2 there carries the v2 pipeline; list calls via API instead of the CLI is untried).

## 10. Other Bloxy work, only pointers (not in this branch, nothing pushed)
- **P1 security/billing fixes (BLO-6)**: local branches only, still waiting on the PR question. Clones at `/workspace/bloxy-p1/{fe,be}` (log: `/workspace/bloxy-p1/PROGRESS.md`, plan `PLAN.md`). Frontend: `p1-fe-security` 3d9f7d0, `p1-db-1` e653153, `p1-fe-lifecycle` c0fb2e9, `p1-db-2-contract` 06f1a6f (on bloxy-frontend main 1b06db7). Backend: `p1-be-lifecycle` c99fc07, `p1-be-cost` fa40975, `p1-be-ops` 040ab27 (on bloxy-backend main 10b1bb4). Never pushed; open PRs only when Utkarsh asks. Needs William for the second Railway worker service and `BLOXY_API_TOKEN`.
- **Onion castle, 100-block production build (12-08)**: the production `bloxy_pipeline` on the saved Tripo mesh, footprint 100, no fal, LLM $0.0369. Files: `/workspace/onion100/deliver/onion_castle_100.litematic`, log `/workspace/onion100/run100.log`.

## 11. Verification of this handoff (2026-12-10)
- Secret scan of the pushed diff (FAL_KEY, BLOXY_SUPABASE_SECRET_KEY, tokens, `.env`, keys): clean. No reference photos, photo credits, JARs or textures in git (see the commit message of the handoff commit for the exact checks).
- Fresh clone of the branch + this bundle + `new19.py split ...` + the default offline St James build: 63x80x80, 37,809 blocks, model.json sha256 cf758733d651..., identical to `v29/runs/BASE29`; ledgers unchanged; no fal/LLM call, no `viewer/sync.sh`, no Vercel.

## 12. Commit hashes: one history rewrite
The local rounds 23-29 commits were rewritten once before pushing (`git filter-branch` over `origin/meshfree-rounds-17-22..`), only to remove a third-party
photo credit line (NOTES round 25, the photo25 docstring) and a photographer-named filename default in `cam25.py` from git, per the standing rule.
Trees are otherwise identical. Hashes quoted in older notes, in chat or in the local branches `meshfree-rounds-17-22-local` / `wonders-r29` (still the old ones, on the box)
map to the pushed ones as below; the `.md` files in this branch were already updated to the new hashes. `027e104` (r23) and `668da5e` (r24) did not change.
| old | pushed |
|---|---|
| `bce04aa` | `5774b01` |
| `626a863` | `35476e6` |
| `061867f` | `8ac031b` |
| `fa93507` | `d35c617` |
| `eebd01e` | `6e0e608` |
| `45bf771` | `41018c5` |
| `71c71fb` | `4401a6c` |
| `4280e12` | `fc8152a` |
| `4ca309f` | `f1ab6cc` |
| `b548704` | `f35cc33` |
| `d2eb350` | `77b5cea` |
| `fc8b2cc` | `8afeae3` |
| `bbdaaf1` | `088a70d` |
| `a744f3f` | `5264344` |
| `2544a2e` | `fafb470` |
| `d1b592b` | `aaf14f5` |
| `b3836bb` | `6f01d7a` |
| `4f57866` | `7b0274c` |
| `11534c0` | `3dbbf0a` |
| `39d119e` | `5177be3` |
| `0a86636` | `31031b4` |
| `2bb63af` | `2173e18` |
| `3b20084` | `0fcc838` |
| `733f216` | `4e39901` |
| `0113f99` | `cf7cb95` |
| `b66786b` | `cd9e26c` |
| `e8f389b` | `bca2cf6` |
| `28af77a` | `58f661b` |
