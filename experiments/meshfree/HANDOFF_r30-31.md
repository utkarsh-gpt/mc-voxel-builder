# Bloxy mesh-free sheet pipeline: handoff, rounds 30-31 (2026-12-16, America/Toronto)

Folder `experiments/meshfree/` of utkarsh-gpt/mc-voxel-builder, branch **`meshfree-rounds-17-22`**, head at the commit that adds this
file (rounds 30-31 = `b4b8ebe` .. `806aec7` plus this file, 47 commits on top of the round 23-29 handoff head `54bbea8`).
Rounds 30-31 were done on Utkarsh's Windows machine (`C:\Users\utkar\mcvb-meshfree`) and are handed back to the remote agent.

Read with:
- `HANDOFF.md` = the round 23-29 handoff (pipeline, data bundle r23-29, setup, spend up to 12-10). Its sections 3, 4 and 9 are
  **superseded** by sections 3-5 below. Older notes that say "HANDOFF section N" mean that file.
- `v30/PLAN.md` = the full lab log of rounds 30-31: every rule, proof, number and owner quote. This file is the summary.
- Every step's rules are pre-registered in its module's docstring (committed before anything was scored).

## 1. Standing rules (unchanged, verbatim)
- Never print or commit secrets (FAL_KEY, BLOXY_SUPABASE_SECRET_KEY, any token/.env).
- No push to main, no merges to main; open PRs only when Utkarsh asks. Never run `viewer/sync.sh`; do not deploy to Vercel without the live-manifest check.
- Ask before ANY fal spend and state a cap.
- General fixes only; no per-subject tuning. Pre-register each rule in the module docstring before scoring.
- After ANY added or changed step, rebuild every test build and inspect the renders by eye before judging.
- Keep reference photos, third-party photo credits and Mojang textures/JARs/assets out of git.
- Never `V2_NO_LLM=1`; never `creaking_heart`; window-only glass.
Also: one commit per fix on this branch, pushed; state the cost per build in every plan; ask requirements (size, cost, scope,
quality bar) before building something new.

## 2. Owner decisions in rounds 30-31 (Utkarsh)
| When | Decision |
|---|---|
| 12-11 | Round 30: fix bugs, then fix what rounds 23-29 got wrong (before/after proof each), then innovate. Extra **$2.00** budget for rounds 30-31. |
| 12-12 | `N29_MATPATCH=2` and `N24_FRAME`+`N24_F2` **default ON**; `N26_B1` deleted; `N26_PHOTO`, `N26_WINC`, `N27_SHAPE` stay off; CAST=2 needs more proof (W7). |
| 12-12 | Phase 3: hollow builds with a **2-block shell, empty inside**, inside type from an LLM line + drawing rules; Colosseum is the poster problem. Then eaves/45-degree roofs, subject-type prompt, finish W5-W7. |
| 12-12 | OPEN amendment: doors and arches open into the hollow, **windows stay closed**. OPEN + KIND **default ON**. |
| 12-13 | BOWL **default ON** ("seats are fine"). R3d (tighter named-block limit) **rejected** ("i dont like the tighter limit"), code removed. |
| 12-14 | CAST=2 **default ON** ("leave it on and move on"); EAVE **default ON** ("keep it from now on"). |
| 12-14 | P1 subject-type redraw run on Great Wall + Machu Picchu (cap $0.50, spent $0.41); then "leave p1": the new sheets are kept, `N31_SITE` stays **opt-in**. |
| 12-14 | Courtyard: new test subject Castel del Monte ($0.15 of a $0.20 limit); COURT **default ON** ("ok make it yes"). |
| 12-14 | "Get ready to implement": never-adopted switches cleaned out; final cost review; resource monitor. |
| 12-16 | Hand back to the remote agent (this file). Next is the production port, not started: **ask Utkarsh before starting it**. |

## 3. Settings: the current default build
Pipeline per subject: photo -> NB2 sheet (`new19.py sheet`, $0.08) -> split8 -> `hybrid14.select` -> Sonnet list (`mass18.ask`,
cached per sheet) -> **kind31** inside-type call (cached) -> v8 build with the wrappers below -> export (`.litematic` / `.schem`).
`to_model_json` wrapper order (outermost last): mass18 -> relief19 -> palette27 (+matpatch29, frame24 hook) -> bowl31 -> eave31 -> court31 -> loose30.

**Base env every run sets** (the cycles and `wonders.py` runners do; a production port must set or hard-code these):
```
N23_A=1  N24_STATE=1  N19_PROUD=1
```
plus `M18_OFFLINE=1 N31_KIND_OFFLINE=1` for $0 cache-only rebuilds (drop them only for a paid new subject, ask first).

**Default ON with no env set** (turn one off with `=0`):
| switch | step | module | since |
|---|---|---|---|
| `N27_LEAK`, `N27_PAINT` (`N27_A=calm`, `N27_B=two`) | P_calm_two palette | v27/palette27.py | r27 |
| `N30_HUEKEEP` | palette R3c: base-block fallback keeps the listed hue (Santorini blue back) | v27/palette27.py | r30 W1 |
| `N29_MATPATCH` (=2) | accent/trim blobs enclosed in walls -> wall material | v29/matpatch29.py | r30 |
| `N24_FRAME`, `N24_F2` | frame shapes: stairs/slabs/walls/fences on sills, lintels, cornices, buttresses | v24/frame24.py | r30 |
| `N30_LOOSE` | drop/attach floating pieces (Taj 4 pieces -> 1) | v30/loose30.py | r30 B4 |
| `N31_OPEN` | doors + arches cut through the 2-block shell into the hollow (windows stay closed) | v31/open31.py | r31 |
| `N31_KIND` | one Sonnet call: hollow / bowl / courtyard / solid (~$0.02, cached per sheet); solid -> OPEN skipped | v31/kind31.py | r31 |
| `N31_BOWL` | bowl subjects: seating slope as stairs facing the arena, arena floor | v31/bowl31.py | r31 |
| `N29_CAST` (=2) | sheet colours pulled toward the photo when the sheet is clearly duller (gate g >= 1.33; only UC changes much) | v29/cast29.py | r31 |
| `N31_EAVE` | 45-degree roof slopes laid as stairs; 1-block eave on walls under gable/hip/tier roofs | v31/eave31.py | r31 |
| `N31_COURT` | courtyard / hollow kinds: enclosed empty yard (>= 9 columns) gets its ground row | v31/court31.py | r31 |

**Opt-in (off unless set):** `N31_SITE=1` (P1: for a NEW sheet, a "site" subject such as a wall run or terraces keeps its setting
in the NB2 prompt; one Sonnet decision ~$0.01, cached; `N31_SITE_OFFLINE=1` = cache only) · `N27_A=mottled`, `N27_B=single` ·
`N27_PLAN=1` (report only).
**Test knobs (keep):** `N19_NOMAT`, `N21_NOSPIRE`, `N22_NOROOF` (the fox/bus/panda regression runs use all three), `N19_FLAT`,
`N19_NOTOP`, `N19_DEPTH`, `N19_VARIANTS`, `N24_FRAME_RULES`, `N23_DEBUG`, `N25_*` photo checks (report only).
**Money / bookkeeping:** `M18_OFFLINE` (cached lists only), `M18_LLM_BUDGET=<usd>` (per-run LLM budget on top of the ledger; new in r30),
`M18_LLM_CAP` (cumulative ledger cap; cycles 2.6, Wonders 4.8153), `M18_STALE_OK=1` (reuse a list across sheets knowingly),
`N19_FAL_CAP`, `N19_FAL_WAIT` (fal poll limit, default 480 s), `wonders.py CAP = 1.56` (its own spend ledger), `v30/budget30.py`
(the round 30-31 $2.00 cap).
**Removed and guarded** (setting any of them stops the build with a message; `REMOVED30` in v19/new19.py): `N23_B`, `N23_B2*`,
`N26_SHADE`, `N26_LIT`, `N26_WIN`, `N26_B1`, `N29_SHADE`, `N29_HUE`, and since the r31 cleanup `N26_WINC`, `N26_PHOTO`,
`N30_PHOTO_FORCE`, `N29_TOPFIX`, `N27_SHAPE`, `N31_EAVE_DEBUG` (their modules are deleted: v26/detail26.py, v26/photo26.py,
v29/topfix29.py, v30/photoforce30.py, v29/demo29.py, render29b.py, topmeasure29.py; `git show 64450ae^:<path>` restores one).

## 4. What was added (rounds 30-31, all on this branch)
**Round 30 phase 1, bugs (`b4b8ebe`, $0)**
- B1 `new19._build_env` idempotent (wrappers installed once per process; raises if N* switches change in-process).
- B2 fal sheet call with a timeout: `new19._submit_wait/_collect`, `python new19.py fetch <tag>` collects a late result for $0.
- B3 list cache keyed by the sheet's panel pixels (`v18/cache/list_sheets.json`); a list from another sheet is refused offline.
- B4 `v30/loose30.py` floating-piece cleanup (default on).
- B5 scripts need `PY` / `MC_BLOCKS`; no `/workspace` defaults left (`WONDERS_PHOTOS` for the Wonders photos).
- B6 `M18_LLM_BUDGET`. B7 `v19/run19.json`, `run20.json`, `valid19.json` untracked (cycles copy them into the run folder).
**Round 30 phase 2**
- W1 palette R3c hue-keeping fallback (`c40c577`, default on). W4 rejected round 23-29 switches removed (`fe8c982`).
- W2a UC grey traced (not the list's fault; named-block acceptance + no warm mid-grey blocks). W3 round-23 constant sweep: only
  St James and UC ever react (`v30/sweep30.py`). Switch comparison on the full cycle (`v30/compare30.py`, `--cut` cut-away views).
- `v30/photoproof30.py` (silhouette vs photo; measure only).
**Round 31 (phase 3)**
- H0 correction: builds were already a 2-block hollow shell (v8 `hollow_shell`), just sealed. H1' **OPEN** (`v31/open31.py`):
  inside reachable 0% -> 95-100% on 16/20 builds.
- H2 **KIND** (`v31/kind31.py`): 21 answers cached in `v31/cache/kind31_*.json` (hollow 12, solid 7, bowl = Colosseum, courtyard = Castel del Monte).
- H3 **BOWL** (`v31/bowl31.py`): Colosseum seating 7,468 stairs, arena floor; others identical.
- W6 Wonders colour trace (`v31/w6trace.py`): drift comes from the named-block step (Petra/Chichen/Great Wall) or the drawing itself
  (Taj/Christ/Machu). R3d tried and rejected.
- W7 **CAST=2** gate extended to the Wonders (`v29/cast29.py` amendment W7; `v31/w7gate.py`, `w7score.py`): passes on all 12 photo builds.
- E1 **EAVE** (`v31/eave31.py`): stairs on tavern 293, St James 507, UC 391, Great Wall 389; eaves rarely fire (roofs already overhang).
- P1 **SITE** (`v31/site31.py`, `v31/p1run.sh`): Great Wall + Machu Picchu redrawn. Great Wall colour dE 9.83 -> 4.50 but still a square
  block (NB2 drew wall stubs in the side view too, so split8 drops the plan); Machu Picchu now reads as houses on terraces. Old sheets in `v31/cache/p1_backup/`.
- New subject **castel_del_monte** (`wonders.EXTRA` in wonders/wonders.py; not in the 7-Wonder order) + **COURT** (`v31/court31.py`):
  1,176 yard floor cells there, 1,464 on UC.
- Cleanup (`64450ae`), `v31/gallery31.py` (all builds on one sheet), `v31/res31.py` resource monitor (`806aec7`).
Each default change was proven with a full rebuild: the builds with no switches byte-identical to the tested builds (20/20, later 21/21).

## 5. Reference builds (current defaults; runs `v29/runs/K31` + `v29/runs/W_def6`, both in the delta bundle)
Cost = NB2 sheet $0.08 + the subject's last list call + its kind31 call (v18/llm_ledger.jsonl). Time / memory = local build step only
(`v31/res31_log.jsonl`, one process per build, cached inputs, this PC: 12 cores, 31 GB).
| build | kind | size (x,y,z) | blocks | model.json sha256[:12] | cost | build s | peak MB |
|---|---|---|---|---|---|---|---|
| m18_cathedral | hollow | 71x110x113 | 87,156 | 088e1fd1f777 | $0.168 | 11.5 | 845 |
| m18_mississauga_ss | hollow | 111x39x107 | 77,254 | f6e28c940105 | $0.151 | 7.1 | 507 |
| m18_robarts | hollow | 110x83x98 | 91,194 | 2d38a8203bc8 | $0.174 | 11.6 | 818 |
| m18_st_james | hollow | 63x80x80 | 37,476 | 527a85b69939 | $0.148 | 7.7 | 475 |
| m18_university_college | hollow | 130x84x77 | 99,305 | 02bb1dc3a5ec | $0.159 | 11.5 | 810 |
| r20_bus | hollow | 15x21x42 | 5,361 | 524b4c6c424f | $0.110 | 4.2 | 192 |
| r20_castle | hollow | 38x31x40 | 14,283 | ea0217f05f7d | $0.153 | 6.0 | 238 |
| r20_fox | solid | 20x32x32 | 3,800 | 434e7383b81d | $0.103 | 3.0 | 174 |
| r20_onion_church | hollow | 40x35x36 | 10,106 | b6bb1108b37a | $0.179 | 5.1 | 213 |
| r20_pagoda | hollow | 37x64x36 | 13,810 | cd0ff2ad41df | $0.138 | 4.1 | 211 |
| r20_panda | solid | 30x42x32 | 9,341 | 9c17f365fd7d | $0.111 | 3.9 | 201 |
| r20_santorini_chapel | hollow | 36x30x40 | 8,985 | 5657ebdd4063 | $0.144 | 3.6 | 208 |
| r20_tavern | hollow | 42x37x35 | 11,715 | 1a6f0e267e21 | $0.167 | 4.2 | 194 |
| w_castel_del_monte | courtyard | 110x53x111 | 101,665 | f53e83b26b90 | $0.151 | 8.0 | 615 |
| w_chichen_itza | solid | 102x61x100 | 58,346 | 8f266dae1665 | $0.180 | 9.7 | 586 |
| w_christ_redeemer | solid | 102x126x78 | 39,020 | b26d4b9e3e26 | $0.138 | 7.9 | 876 |
| w_colosseum | bowl | 120x75x130 | 102,170 | d8c8b7cf88be | $0.165 | 13.4 | 1,035 |
| w_great_wall | solid | 121x72x111 | 95,554 | 083dc806a4ae | $0.145 | 10.4 | 853 |
| w_machu_picchu | solid | 110x49x75 | 56,432 | 0e1fe45fe115 | $0.148 | 6.8 | 443 |
| w_petra | solid | 102x124x95 | 242,399 | 7a023f71f02c | $0.161 | 17.0 | 1,111 |
| w_taj_mahal | hollow | 122x91x117 | 150,298 | c50a88e3ca81 | $0.175 | 15.3 | 1,142 |

**Cost per new photo build: mean $0.151, range $0.103-0.180** (goal below $0.40-0.50; older cap $0.20 also met). The bus / fox / panda
list rows ($0.003-0.007) look under-counted; with a normal list they would be ~$0.14-0.16. A redraw (manual only) adds $0.08 + $0.01.
**Resources:** single-threaded (one core ~90-99% busy), 3-17 s, 174 MB-1.14 GB peak; memory follows grid volume. Size a worker at
~1 core + 1.5 GB per concurrent build. Not measured: wall time of the paid calls (list 8-33 s and kind ~2 s from the ledger; NB2 unmeasured).
Monitor any build: `python v31/res31.py <label> <log.jsonl> -- <build command>`.
Gallery of all 21: `python v31/gallery31.py K31 W_def6 v31/renders/gallery31.png` (renders need the main checkout's textures, see HANDOFF.md 7).

## 6. Spend (exact, from the ledgers)
Rounds 30-31: LLM $0.7943 (38 calls: 21 kind31 ~$0.49, 12 site31 decisions $0.12, 3 lists ~$0.14 + their kind calls) + fal $0.24
(3 NB2 sheets: Great Wall, Machu Picchu, Castel del Monte) = **$1.03 of the $2.00** round budget.
Ledger totals now: `v18/llm_ledger.jsonl` 103 rows $3.6096; `v19/fal_ledger.jsonl` 5 rows $0.40; `wonders/fal_ledger.jsonl` 12 rows
$0.96; `wonders/spend_ledger.jsonl` 22 rows $1.4922 (cap 1.56). `budget30` counts only the v18 + v19 ledgers (the Wonders fal ledger is separate).
FAL_KEY: not in git. On Utkarsh's machine it is read from a local `.env` inside `v31/p1run.sh` only. On the remote box use your own env; ask before any fal call.

## 7. Data: delta bundle r30-31 (git-ignored files; kept out of git)
`bloxy-meshfree-r30-31-delta.tar.gz` (92,857,984 bytes, sha256 `6dc30e2e7c59995678f77c5b3df7e8a092f278cd7d9329b0d66c5f61594efa9b`;
also `.part00`-`.part03` < 24 MB: `cat bloxy-meshfree-r30-31-delta.tar.gz.part* > bloxy-meshfree-r30-31-delta.tar.gz`), on Utkarsh's
machine in `C:\Users\utkar\Downloads\`. 395 files, paths relative to the repo root; unpack **on top of** the r23-29 bundle:
- `wonders/{inputs,raw,sheets,views}`: Castel del Monte (photo + CREDITS.txt, keep out of git) and the new P1 Great Wall / Machu Picchu sheets
- `v17/cache` (panels), `v18/cache` (lists incl. the 3 new ones + `list_sheets.json`), `v2/cache` (cutout/depth), `v14/views`, `v19/views`
- `v27/cache`, `v29/cache`, `v30/cache` (photo masks of the Wonders for CAST), `v31/cache` (kind31/site31 answers, logs, `p1_backup` = old sheets)
- reference runs `v29/runs/K31` and `v29/runs/W_def6` (model.json, features.json)
Not in it: Mojang assets/textures, `v2/models`, other runs/renders/exports (rebuild with the commands below).

## 8. How to run (after `git pull` + both bundles unpacked)
```bash
export PY=$(which python) MC_BLOCKS=$PWD/mc-blocks PYTHONIOENCODING=utf-8 N19_FAL_CAP=0 FAL_KEY= M18_OFFLINE=1 N31_KIND_OFFLINE=1
cd experiments/meshfree/v29 && N24_EXTRA=cathedral bash cycle29.sh MYTAG   # the 13 cycle builds; on Windows copy v24/runs/r25_r29_MYTAG by hand if the final mv fails
cd ../wonders && N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=4.8153 $PY wonders.py build castel_del_monte   # one process per subject; then git checkout -- wonders/run19.json
```
The cycle's `models/` also gets stale copies `m18_<wonder>` of the last Wonders runs: ignore or delete them. Check: every model.json
sha matches section 5 (the 21 builds were reproduced 21/21 on 12-14 after the cleanup; ledgers unchanged by $0 runs).
Paid path for a NEW subject (ask first): drop `M18_OFFLINE` / `N31_KIND_OFFLINE`, give `FAL_KEY`, `M18_LLM_BUDGET=0.15`; ~$0.15.

## 9. Known issues (still open)
- Robarts, Petra and the Great Wall still read as big boxes (Petra = 2-block skin over the cliff block, 242k blocks; Great Wall's
  split drops the plan because NB2 draws wall stubs in the side view).
- The cathedral front has dark blotches; Colosseum seats carry radial colour streaks (owner: fine); UC still partly grey.
- Wonders colour drift is mostly in the drawing's lightness (Taj / Christ / Machu); CAST never darkens by design.
- Eaves rarely fire (most roofs already overhang or sit behind parapets): EAVE is small at full-build scale.
- The list call varies run to run; metrics disagree with the eye (decisions are by eye).

## 10. Next (asked one at a time; nothing started)
1. **Production port** into `williamntlam/bloxy-backend` (`bloxy_pipeline`): the experiment monkeypatches v8 through env switches;
   the backend needs the default chain of section 3 as real functions (no switches), the kind31 call, the sheet timeout (B2), the
   sheet-keyed list cache (B3), and per-job resource logging like res31. List calls via API instead of the claude CLI are untried.
2. Great Wall: accept the site plan when the side view is the wall's end (split8 aspect rule) - $0.
3. Lightness drift in drawings (a darkening rule that keeps marble white) - $0, needs a pre-registered rule.
