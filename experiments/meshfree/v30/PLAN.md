# Round 30 plan (2026-12-11, local machine): 1 fix bugs, 2 fix what rounds 23-29 got wrong, 3 innovate

Base: branch `meshfree-rounds-17-22` at 54bbea8 (rounds 23-29 + Seven Wonders, done by the remote agent).
Cost per build today: $0.08 sheet + $0.045-0.067 list = $0.13-0.15 (target $0.15, cap $0.20). Phases 1 and 2 add **$0** per build
and spend **$0** (offline, cached lists, no fal). Phase 3 items state their own cost and are asked for one at a time.

Reference for "nothing else changed": the 14 default builds in `v29/runs/BASE29` (model.json sha256 table in HANDOFF section 3).
Blocker: that reference, the cathedral, the Wonders data and `v27/cache/blocks27.json` are in the data bundle
`bloxy-meshfree-r23-29-data.tar.gz` (on the remote box). Without it no default build runs here.

## Phase 1: bugs (each fix: default builds byte-identical to BASE29 unless the bug itself changes output)
| # | bug | evidence | fix | proof |
|---|---|---|---|---|
| B1 | `new19._build_env` stacks its wrappers when called twice in one process | Petra IndexError; relief19 proud cells shifted twice (HANDOFF 8) | install guard per module (idempotent) | build A,B,A in one process == three separate processes, byte for byte |
| B2 | `new19.sheet` blocking fal call, no timeout; request id lost on a hang | 2 Wonders sheets hung 16-22 min | port `wonders.sheet_tracked` (submit, note id, poll with a limit, `fetch` later for $0) | dry test with a stub client (no paid call) |
| B3 | list cache keyed by subject + flags, not by the sheet it read | tile-sheet St James reused the old sheet's list (skipped tower roof, darker) | key = subject + flags + sha of the panels sent; existing caches stamped with their current sheet's sha so nothing re-runs | cached builds byte-identical; a changed sheet misses the cache |
| B4 | loose parts: features/relief float off the model | Taj Mahal exports as 4 pieces | drop or attach detached pieces under a size rule after the last stage | pieces count 4 -> 1 on the Taj, every other build identical or listed |
| B5 | scripts default to the remote box (`/workspace/...`, `/tmp`), `N19_PROUD` missing for the cathedral step in older cycles | cycle29.sh line 8 | require `PY`/`MC_BLOCKS` like cycle22, logs under the run folder | cycle runs on Windows Git Bash |
| B6 | `M18_LLM_CAP` (2.6) is below the ledger total (2.8153), so any paid list call is refused | ledger | cap becomes a per-run budget on top of the ledger at start (`M18_LLM_BUDGET`), still logged | unit check, no call |
| B7 | builds overwrite tracked `v19/run19.json`, `run20.json`, `valid19.json` | HANDOFF 7 | write per-run copies under the run folder; untrack the live files | `git status` clean after a cycle |

## Phase 2: what rounds 23-29 got wrong (each needs before/after proof: renders side by side + numbers)
Proof format for every item: same build before and after, rendered from the same angles in one picture; block count, pieces,
build seconds, cost; valid19 numbers reported but the decision is by eye (the colour guard is known to disagree with the eye).
| # | problem | before/after shown on |
|---|---|---|
| W1 | P_calm_two's leak limit strips small-build colour (Santorini blue dome -> purple/grey, tavern roof orange) | the 5 small builds + Santorini crop |
| W2 | University College lost its colour under the new palette (guard .941 -> .667, grey not sandstone) | UC overview + crop |
| W3 | round 23 thresholds were tuned while debugging St James and UC, then frozen (against "no per-subject tuning") | sweep each threshold +-25%: if a build flips, show it; re-derive on the held-out builds (cathedral, Wonders) |
| W4 | dead switches pile up (rejected: N23_B, N24_PROMPT, N26_SHADE/LIT/WIN, N29_SHADE, N29_HUE, MATPATCH=1, CAST=1) in the build path | remove them: 14/14 byte-identical, build seconds before/after, lines removed |
| W5 | volume blow-up and interior fill on blocky subjects (Petra 242k blocks, mostly hidden) | blocks and export size before/after, renders identical outside |
| W6 | colour drift on the Wonders (beige -> red brick, white marble -> grey, pink -> orange) | Wonders overview |
Pending owner decisions that come with phase 2: `N29_MATPATCH=2`, `N29_CAST=2`, `N26_*`, `N24_FRAME/F2`, `N27_SHAPE` (shown as
before/after pictures, you pick).

## Phase 3: innovate (asked one at a time; requirements questions first)
Candidates, from the review list and the Wonders: open courtyards/bowls from top-plan rings (Colosseum); a subject-type switch in the
sheet prompt so the setting is kept when it is the subject (+$0.08 per re-sheet); eave overhangs and 45-degree stair roofs; relief from
the drawn shading on detailed facades; list asked twice and agreeing lines kept (+$0.045 a build -> $0.17-0.19); a trusted by-eye
metric (pinned before/after pairs).

## Phase 1 results (2026-12-11, $0: no fal, no LLM call; ledgers unchanged)
Local setup found on the way: `v27/cache/blocks27.json` regenerated with `table27.py` from the textures in the main checkout
(`MC_BLOCKS=C:/Users/utkar/mc-voxel-builder/mc-blocks`, git-ignored). With it the pre-fix code reproduces BASE29 byte for byte on all
12 builds this machine has data for (4 photo builds + 5 small + fox/bus/panda). The cathedral, st_james_S and the Wonders still need the bundle.
| # | status | proof |
|---|---|---|
| B1 | fixed (`new19._build_env` registers subjects every call, installs wrappers once; raises if the N* switches change in-process) | St James built twice in one process: old code 37,809 then **38,387** blocks (hash 328430e4b702 -> 6c00d6e2d15f); fixed: identical both times |
| B2 | fixed (`new19._submit_wait/_collect/fetch`, `N19_FAL_WAIT` default 480 s; `python new19.py fetch <tag>` collects for $0) | stub client: completes -> image + request id in the ledger; hang -> TIMEOUT after the limit, id kept; real fal ledger sha unchanged |
| B3 | fixed (`mass18._cached_for_sheet`: index `v18/cache/list_sheets.json` maps each cached list to a per-panel pixel sha; old lists stamped on first read; a list of another sheet is refused offline, kept as `<name>__<key>.json` when replaced; `M18_STALE_OK=1` overrides) | St James cached build identical; one changed pixel in the front panel -> refused with "panels changed: front" |
| B4 | fixed (`v30/loose30.py`, default on, `N30_LOOSE=0` off; rules L1-L4 pre-registered in its docstring) | onion church 2 -> 1 piece, 10,107 -> 10,094 blocks (the floating gold bar by the main dome, 13 cells); castle's standing tower kept; `v30/renders/onion_b4.png`. Taj Mahal (C3) waits for the bundle |
| B5 | fixed (cycle26/27/29 require PY and MC_BLOCKS; photo defaults point at `external/...` in the repo; `WONDERS_PHOTOS`; render crops and roof23 debug use the system temp dir) | compiles; cycles not yet run end-to-end through bash here |
| B6 | fixed (`M18_LLM_BUDGET=<usd>`: per-run budget on top of the ledger at the first call; without it the old cumulative cap, now with a hint) | stub: CAP 2.6 refuses (2.8153 logged); BUDGET 0.10 reaches the call; BUDGET 0.05 refuses |
| B7 | fixed (`v19/run19.json`, `run20.json`, `valid19.json` untracked + git-ignored; cycles already copy them into runs/<tag>/) | git status clean after builds |
Regression: 12/12 builds, pre-fix code = BASE29 hashes; fixed code = BASE29 on 11/12, onion church changed only by B4. Build time 51 s for all 12 either way.

## Round-30 budget (Utkarsh 2026-12-11: "add a 2$ more budget")
`v30/budget30.py`: one $2.00 hard cap over every paid call of round 30 (fal sheets/redraws in v19/fal_ledger.jsonl + list calls in
v18/llm_ledger.jsonl), measured from the ledgers as pushed (llm 2.8153, fal19 0.40). Checked before each call in `mass18.ask` and
`new19.book`; the old caps were raised so they never bind first (M18_LLM_CAP default 4.8153, N19_FAL_CAP default 2.40). Spent: $0.

## Phase 2 detailed plan (each item: pre-registered rule in its module docstring, 12-build regression, before/after picture)
| # | what | how | cost |
|---|---|---|---|
| W1 | accent colours lost under P_calm_two | **done**: palette27 R3c (fallback keeps the listed hue). Santorini dome/door/windows blue again (`v30/renders/w1_santorini.png`); 11/12 builds byte-identical. Tavern roof (orange vs brown) checked against its sheet next | $0 |
| W4 | rejected switches still in the build path | unwire and delete N23_B, N26_SHADE/LIT/WIN, N29_SHADE, N29_HUE, MATPATCH=1, CAST=1; proof 12/12 identical + lines removed | $0 |
| W3 | round-23 thresholds tuned on St James/UC | sweep each threshold x0.75 / x1.25, report which builds flip, render the flips | $0 |
| W2a | UC grey: where does the grey come from? | per material: sheet pixels vs listed colour vs chosen block (truth29 numbers + crops) | $0 |
| W2b | list run-to-run variance (noise floor for any list change) | same list asked twice for the 4 photo builds, compare S/C/M lines and the builds | ~$0.20 |
| W2c | UC grey fix on the list side (only if W2a shows the list is the cause) | pre-registered C-line prompt change; re-list every build that uses the prompt (4 photo + 5 small) and rebuild all | ~$0.50-0.60 |
| W5/W6 | Petra volume, Wonders colour drift | need the r23-29 bundle (sheets + lists); rebuild for $0 after W1/W2 | $0 |
| reserve | | | ~$1.20 |

## W2a result (2026-12-11, $0, read-only): University College grey is NOT the list's fault -> W2b/W2c not spent
Proof: `v30/renders/w2a_colour.png` (listed | drawn swatches per material + the build's top blocks).
- The list's colours match the sheet: UC stone wall listed #6e665c = Lab 43.6/1.3/6.8, drawn on the sheet Lab 46.6/0.5/7.2; roof
  listed Lab 44.3/0.8/4.1 vs drawn 45.7/0.0/4.1. A list-prompt change cannot warm a colour the sheet does not have.
- The grey/dark comes from two palette steps: (1) the named block is accepted within NAMED_DE 30 even when its lightness is far
  off (UC roof deepslate_tiles L 33.5 vs listed 52.0; trim sandstone 84.2 vs 64.8), and the roof ramp's darker member is
  blackstone (10,514 cells, y 1-41); (2) Minecraft's textured stone set has no warm mid-grey, so a chroma-0.02 wall lands on
  neutral stone_bricks (chroma 0.001). N29_HUE (round 29) already showed a hue-aware pick cannot fix (2).
- A lightness guard on named blocks (|dL| > 10) was checked read-only on all 12 builds: it would fire on 16 materials in 10 lists,
  including St James' sandstone wall and slate roof that Utkarsh approved by eye in round 27. Too broad: NOT built.
- What is left for UC: N29_CAST=2 (warms the sheet toward the photo before colour; UC dE 8.34 -> 5.13, patchy) - owner decision,
  needs the bundle's v25 photo cutouts to rebuild here.
Tavern roof (handoff: "reddish/orange"): sheet draws Lab 43.5/18.2/25.0 (reddish terracotta); P_calm_two uses
cut_red_sandstone (orange, lighter), A2 used jungle wood. Neither matches well; not a bug in the rules, left as is.

## W3 result (2026-12-11, $0): the round-23 constants only ever act on the two builds they were tuned on
Sweep (`v30/sweep30.py`, rules pre-registered in 81f6c2f; numbers in `v30/sweep30_results.json`; base = default builds byte for byte):
12 constants x0.75 / x1.25 = 24 variants x 9 roofed builds. ROBUST both ways: EAVE_OFF, HIP_GAP, TRUNC. Every SENSITIVE variant
changes ONLY St James and/or University College; castle, tavern, pagoda, onion church, Santorini, Robarts and Mississauga never
change under any variant. Biggest: MAX_STRETCH x0.75 (bound 1.35 -> 1.26) UC -4,180 blocks (its top plan, stretch 1.33, is
rejected: the plan bound passes UC by 0.02); RIDGE_K x1.25 UC -2,964; LINE_DE x1.25 UC +2,683; ELONG x0.75 St James +773.
By eye (`v30/renders/w3_uc.png`, `w3_stj.png`): MAX_STRETCH x0.75 is clearly worse (UC loses its plan: courtyards and roof lines
gone, sandstone patches on the roofs); the other UC variants move roof pieces without a clear winner; the St James ELONG variants
add stray caps/stubs by the tower, base is cleanest.
Verdict per the pre-registration: no constant is flagged for re-derivation (no variant is better on a build it was not tuned on),
BUT the reason is that none of the 7 other builds exercises these rules at all. Round 23 track A is untested outside its tuning
set. The held-out test needs pitched-roof subjects with a usable top plan: the cathedral and the Wonders (data bundle).

## Pending switches, compared on the full local cycle (2026-12-12, $0; data bundle unpacked, base = R30 = BASE29 + B4 + W1)
One cycle29 per switch (13 builds incl. the cathedral), `v30/compare30.py R30 <tag>`, numbers in `v30/switches30_stats.json`,
pictures `v30/renders/sw_*.png` (git-ignored). Ledgers unchanged in every cycle.
| switch | builds changed | biggest change | by eye | my recommendation |
|---|---|---|---|---|
| N29_MATPATCH=2 | 8 (recolour only, 0 added/removed) | cathedral 2,949 cells, UC 2,557, St James 793 | St James side walls lose brown/grey blobs, cathedral side walls slightly calmer; front porch blobs stay | ON |
| N29_CAST=2 | 1 (UC) | 65,605 recoloured, +7,361 / -5,250 blocks | UC walls turn tan sandstone (grey roofs kept); patchy grey spots in the tan | owner's call (only route to a warm UC) |
| N26_B1 | 0 | none | no-op under P_calm_two (palette27 picks the bases itself) | remove (dead) |
| N26_WINC | 9 | UC +2,138 / -739, St James +236 | more window surrounds on St James' nave (grey lancets); UC hardly visible | neutral, leave off |
| N26_PHOTO | 1 (Robarts) | -12,762 / +8,259 blocks | roofline more ragged, side bulges; worse | off (remove?) |
| N24_FRAME + F2 | 8 | pagoda 429, tavern 249 recoloured; onion +20 | barely visible at overview scale (stair/slab edges) | needs close-up crops before deciding |
| + N27_SHAPE | 12 | Robarts 33,707, Mississauga 22,449, castle 5,529 | castle gets red terracotta bands on its walls, Robarts faint rust stripes; Santorini ~same | off |
N29_TOPFIX not re-run: round 29 showed it changes no default build (14/14 identical).
FRAME close-ups (`v30/renders/sw_frame_zoom.png`): tavern gains a fence/bracket band under the eaves (plus); pagoda walls pick up more orange brick patches (mixed); onion church and castle look the same. Verdict: small, owner's call.

## Owner decisions on the switches (Utkarsh 2026-12-12)
| switch | decision | done |
|---|---|---|
| N29_MATPATCH=2 | ON by default | `matpatch29` defaults to v2, `palette27` installs it unless N29_MATPATCH=0 |
| N29_CAST=2 | not yet: "see it on other builds, check it doesn't colour them wildly" | plan item W7 below |
| N26_PHOTO | not yet: "a little bit more proof" | silhouette-vs-photo numbers + 4-view renders (section below) |
| N27_SHAPE | off | unchanged (opt-in) |
| N24_FRAME + N24_F2 | ON by default | `new19` / `old20` / `palette27` / `frame24` default on; N24_FRAME=0 or N24_F2=0 off |
| N26_WINC | off | unchanged (opt-in) |
| N26_B1 | delete | hook removed from new19/old20/colour26; N26_B1 added to REMOVED30 (setting it now raises) |
New default cycle R31 = R30 + MATPATCH=2 + FRAME/F2 (proof section below).

| # | problem | before/after shown on |
|---|---|---|
| W7 | N29_CAST=2 has only ever fired on UC: its gate (photo chroma >= 1.33x sheet chroma) needs a photo cutout (v25 cache/mask_<s>.png), which exists for the 5 photo builds only, and 4 of 5 are gated out. Unproven on anything else | first $0: print the gate value g for every subject with a photo (Wonders, photos_r25) to list where it WOULD fire; cut the masks for them (photo25, $0); build the Wonders + photo builds with and without CAST=2; overview + crops, per-material dE to photo before/after. Decision rule (pre-registered): no build's weighted dE to its photo up by > 0.5 and none judged "wildly" recoloured by eye |

## R31 = new default cycle (2026-12-12, $0; ledgers unchanged, shas 12b424f01df9 / 9eb9ca7252f8 / e018b6da1c29)
`v30/defaults31_stats.json`, picture `v30/renders/r31_defaults.png`. 11 of 13 builds changed vs R30, fox and panda identical;
every changed build's recoloured count = MATPATCH-alone + FRAME-alone exactly (the two switches never touch the same cells):
cathedral 3,003, UC 2,678, St James 793, pagoda 429, tavern 413, Santorini 226, Mississauga 152, Robarts 140, castle 69, onion 68
(+20 FRAME blocks), bus 17. No block count or piece count changed except onion +20 (castle is 2 pieces in R30 too).
New hashes (model.json sha256[:12]): cathedral 2bad47bf63c8, Mississauga 04162d9460f0, Robarts 961140c0450d, St James 93afde205b3b,
UC d2e444a28f6e, bus 214dd760fcac, castle ea0217f05f7d, fox 434e7383b81d, onion 41fba2ec7ce2, pagoda 6e9217f2fe59, panda 9c17f365fd7d,
Santorini 52fd03a84116, tavern 6f31c9f7f2e8.
Note: cycle29's final `mv` hit "Permission denied" on Windows (folder held open); outputs were copied by hand from v24/runs.

## N26_PHOTO, more proof (2026-12-12, $0): cycle P31 = R31 + N26_PHOTO=1
Only Robarts changes (12/13 identical; the others are not eligible for the nudge). Tool `v30/photoproof30.py` (rules in its
docstring, fixed before the numbers): model silhouette vs the photo cutout, `v30/photo31_stats.json`, pictures
`v30/renders/photo_proof_robarts.png` (overlay) and `photo_views.png` (4 views).
| Robarts vs its photo | R31 default | P31 PHOTO |
|---|---|---|
| IoU at the round-26 camera (az 348, el 6) | 0.807 | **0.850** |
| precision (model inside the photo) | 0.826 | **0.862** |
| skyline error, mean / p90 (share of height) | 11.8% / 17.6% | **7.4% / 15.3%** |
| IoU at each build's own best camera | 0.809 | **0.867** |
| blocks | 91,549 | 87,046 |
Where it acts: nothing below y = 50 changes (of 83). Rows 70-89 lose 10,787 cells (the flat crown is cut to the photo's skyline:
the walls between the towers come down, the towers stay); rows 50-69 gain 5,704 and lose 1,975 (the roof is rebuilt on the lower
crown). Top row 82 -> 79.
Caveats: (1) circular: the cut is computed FROM this photo, so a better match to it is expected; there is no second Robarts photo to
check against. (2) The back is cut with the mirrored front skyline (a guess), which is where it looks ragged. (3) It reaches 1 of 13
builds. Verdict revised from "worse" to "mixed": the front now reads as Robarts' stepped towers; the back views look ragged.

## N26_PHOTO forced onto every build with a photo (owner 2026-12-12, $0): `v30/photoforce30.py`, N30_PHOTO_FORCE=1
Diagnostic only, never a default: round 26's hull cut applied without its eligibility gate (frontal, comparable camera).
Wonders masks: photo25.mask unchanged (opencv-python-headless installed in the local venv for it); Great Wall and Machu Picchu
masks include the mountains (`v30/renders/wonder_masks.png`). Sanity: forced Robarts == P31 Robarts byte for byte.
Outline match to the photo (IoU at the same camera; skyline error), default -> forced:
| build | blocks | IoU | skyline err |
|---|---|---|---|
| Robarts (real PHOTO) | 91,549 -> 87,046 | 0.807 -> **0.850** | 11.8% -> **7.4%** |
| cathedral | 87,458 -> 86,927 | 0.911 -> 0.910 | 3.6% -> 3.8% |
| Mississauga | 77,488 -> 78,151 | 0.806 -> 0.802 | 6.7% -> 6.7% |
| St James | 37,809 -> 37,422 | 0.761 -> 0.759 | 5.7% -> 5.8% |
| UC | 96,018 -> 95,220 | 0.657 -> 0.654 | 5.9% -> 6.0% |
| Great Wall | 95,131 -> 94,687 | 0.595 -> 0.597 | 21.1% -> 20.7% |
| Petra | 242,399 -> 235,332 | 0.716 -> 0.719 | 7.5% -> 6.7% |
| Christ the Redeemer | 39,020 -> 38,958 | 0.810 -> 0.809 | 29.5% -> 29.5% |
| Machu Picchu | 95,768 -> 93,489 | 0.713 -> 0.708 | 10.2% -> 12.9% |
| Chichen Itza | 58,512 -> 57,804 | 0.889 -> **0.900** | 3.8% -> 2.9% |
| Colosseum | 112,950 -> 111,845 | 0.877 -> 0.870 | 4.1% -> 4.3% |
| Taj Mahal | 153,536 -> 152,783 | 0.616 -> 0.610 | 18.1% -> 18.4% |
By eye (`photoforce_views.png`, `wonders_photo.png`, `wonders_photo_zoom.png`): cathedral and St James towers get notches; Petra's
flat cliff-top turns stepped; Chichen Itza's top temple a little taller; the rest look the same. Verdict: away from Robarts it does
nothing useful (11 builds: mean IoU change -0.001); the gate is doing its job. PHOTO stays opt-in.

## Seven Wonders on the new defaults (2026-12-12, $0): W_old (MATPATCH=0, FRAME=0) vs W_new, one process per build
Wonders split regenerated locally (the bundle had no split19_report.json): views pixel-identical to the bundle's. W_old block counts
= round 29 RESULTS.md exactly, except the Taj Mahal: 154,034 -> 153,536 and 4 pieces -> 1 (round 30 B4 removed the floating slabs;
B4 C3 closed). New defaults: recolour only, 0 blocks added/removed on all 7: Taj 1,375, Great Wall 1,393, Chichen 1,201, Petra 772,
Colosseum 115, Christ and Machu Picchu identical. By eye (`wonders_defaults_zoom.png`): Great Wall's lower wall loses most of its
pink/orange blotches, Petra's upper face and Chichen's faces slightly calmer, Taj about the same. Nothing worse.
Still open: W5 Petra 242k blocks (unchanged by the defaults), W6 colour drift (Petra orange, Taj/Chichen grey: unchanged).
`v30/wonders31_stats.json`, `v30/photoforce31_stats.json`.

## Owner decisions 2026-12-12 (after the forced-PHOTO test)
N26_PHOTO stays opt-in, off by default. Phase 3 starts. Owner answers: hollow builds with a **2-block** shell, **just empty**
inside (no floors), inside shape decided by **both** an LLM line (hollow / bowl / courtyard / solid) and drawing rules (the bowl's
steps, the courtyard's outline); phase 3 also takes **eaves + 45-degree roofs**, **finishing phase 2** (W5 Petra, W6 Wonders colour,
W7 CAST) and the **subject-type sheet prompt**. Poster problem: the Colosseum (arena filled, arches lead into solid stone).

## Phase 3 plan (round 31). Every item: rules pre-registered in its module docstring, all 20 builds (13 + 7 Wonders) before/after,
## a CUT-AWAY render (half the model removed, so the inside shows) next to the usual views, block counts, cost. One commit per step.
Today: carving keeps every cell inside all drawn outlines, so every build is solid; windows/doors are pushed in one block
(relief19) and end in stone. Nothing hollows a build.

| # | step | rule (draft; fixed in the docstring before any build) | proof | cost |
|---|---|---|---|---|
| H0 | cut-away renderer | compare30 `--cut`: render with the half x > centre removed (and z > centre), same angles | picture of today's solid Colosseum, Petra, St James | $0 |
| H1 | 2-block shell (new `v31/hollow31.py`, last stage before loose30; switch N31_HOLLOW) | outside air = empty cells 6-connected to the grid edge (courtyards count); a solid cell is kept when an outside-air cell lies within Chebyshev distance 2 (26-neighbourhood) or it is on the ground row (the floor); all other solid cells become air. A void is made only when it is >= 3x3x3; Doors / openings / arches (recessed features of kind door, entrance, opening, arch, gate, portal): the cells behind the recessed cell along the wall normal are cleared through to the inside air. Windows: the glass pane stays at depth 1, the inside is air behind it (falls out of the 2-block shell) | 20 builds: blocks before/after, pieces (must stay 1), cut-away renders; outside views must be pixel-identical except where doors now open | $0 |
| W5 | Petra 242k blocks | re-measured after H1 (expected to drop most of its hidden fill); anything left is the plan's own fault | blocks, export size | $0 |
| H2 | inside type from the LLM | one small cached Sonnet call per build on the sheet: "hollow building / open bowl / open courtyard / solid object (statue, pyramid, wall, rock)"; solid -> H1 skipped. A separate call so the existing parts lists stay unchanged (re-asking a list changes masses and features, which would spoil the before/after) | the 20 answers listed; Christ, Chichen Itza, fox/panda/bus must come back solid | ~$0.01-0.02 per build (measured on the first call), ~$0.40 for 20; build cost $0.13-0.15 -> ~$0.15-0.17 (< $0.20 cap) |
| H3 | bowl and courtyard shapes from the drawings | courtyard: the top plan's enclosed open area (plan19 holes) is cut to the ground, its walls get the 2-block shell. Bowl: the arena = the top plan's inner region (colour region enclosed by the ring, plan19); from the inner face of the outer wall's shell down to 1 block above the arena floor, the seating steps down in a straight slope, as stairs facing the arena (frame24 stair rules); arena floor = ground row. Only when H2 says bowl / courtyard | Colosseum before/after (+ cut-away), any other courtyard build; others unchanged | $0 |
| W6 | Wonders colour drift (Petra orange, Taj / Chichen grey) | trace like W2a: list vs sheet vs palette; fix only a general cause | Wonders overview + crops | $0 (a paid list fix only if traced to the list, asked first) |
| W7 | CAST=2 on more builds | as written above | as written above | $0 |
| E1 | eaves + 45-degree roofs | eaves: pitched roofs (roof22 / r23) overhang the walls by 1 block on the eave sides; 45-degree roofs: a roof slope of rise 1 per run 1 is laid as stairs (facing down-slope) instead of full-block steps; other pitches unchanged | tavern, St James, cathedral, pagoda, castle close-ups | $0 |
| P1 | subject-type sheet prompt | the NB2 prompt keeps the setting when it is the subject (terraces, a wall on its ridge) instead of "leave out everything that is not the object"; chosen by H2's call | Machu Picchu + Great Wall re-drawn and rebuilt, before/after | $0.08 per sheet + list ~$0.05 = ~$0.26 for the two (asked before spending) |
Order: H0 -> H1 -> W5 -> H2 -> H3 -> W6 -> W7 -> E1 -> P1. Budget: $2.00 round-30 cap, $0 spent; phase 3 paid total ~$0.70.

## CORRECTION to the phase 3 plan (2026-12-12, found while doing H0)
Builds are NOT solid: v8/build.py `hollow_shell(B, shell=2)` (on since round 7/8, inside the build chain) already removes every
block more than 2 blocks inside the surface (26-connected erosion). Measured: Colosseum, Petra, St James, Robarts, tavern all have
max solid depth 2 and large SEALED air inside (Colosseum 384k cells, Petra 389k). So the 2-block shell the owner chose already
exists, and W5 (Petra 242k) is not hidden fill: it is a 2-block skin over a 100x124x95 cliff block.
The real problem: the inside is sealed. relief19 pushes a door / arch / window one block in (the "niche"); hollow_shell then counts
the niche as outside, so 2 blocks of stone stay behind every door and window and the void is never reached. Cells involved
(R31 + Wonders, recessed): doors ~1,000, openings/arches ~7,400 (Colosseum 4,221, Taj 2,607), windows ~9,000.
H0 done: `compare30.py --cut` (cut-away views), `v30/renders/h0_today.png` (Colosseum and Petra today: hollow and closed).
H1 is replaced by **H1' OPEN**: doors, openings/arches and windows cut through the 2-block shell into the existing hollow (rules in
v31/open31.py, written before any build). W5 becomes: Petra's size is the cliff block itself (left for P1 / H2: a rock-cut facade
is a "solid object" whose back is cliff).

## H1' OPEN result (2026-12-12, $0; ledgers unchanged): cycle O31 + W_open vs R31 + W_new, N31_OPEN=1
`v31/open31_stats.json`, `v31/inside31_*.json`; pictures `v31/renders/open_cycle.png`, `open_wonders.png`, `open_zoom.png` (git-ignored).
Inside air reachable from outside: **0% before on every build -> 95-100% after** on 16 of 20 (cathedral 99.8%, Colosseum 100%,
Taj 99.8%, St James 100%, tavern 99.9%, onion church 95.1%). Unchanged (0%): fox, panda, Christ (no doors; Christ's 132 opening
cells were all given back by the outline guard O3), castle (its 38 cleared window cells did not reach a sealed void).
Blocks removed: Colosseum 7,580 (arches), cathedral 2,891, Robarts 2,730, Taj 1,482, St James 810; pieces unchanged everywhere;
no block added; 0-116 cells recoloured (palette rounding).
By eye: tavern front door is now an open doorway into the room; Colosseum's lower arcade arches open into the ring; St James' porch
door opens; cathedral rose window turns from a dark disc into glass you see the inside through (dark look lost: mixed).
Known: Chichen Itza (a pyramid, should stay solid) gets its temple doors opened -> H2's "solid object" answer must switch OPEN off.
OPEN amendment 1 (owner 2026-12-12: doors stay open doorways, windows NOT opened), cycles O31b + W_openb: inside reachable is the
same as with windows (doors and arches alone reach it: 16/20 builds 95-100%), far fewer blocks removed (cathedral 331 instead of
2,891; Colosseum 7,502 arch cells). `v31/renders/open_amend1.png`: cathedral rose window dark again, tavern door still open.

## H2 result (2026-12-12): kind31 inside type, 20 calls, $0.4694 (owner cap $0.50; every call $0.018-0.029, none above $0.03)
Answers (`v31/cache/kind31_*.json`, check `v31/kind31_check.json`): hollow = bus, castle, cathedral, Mississauga, onion church,
pagoda, Robarts, Santorini, St James, Taj Mahal, tavern, UC; bowl = Colosseum; solid = Chichen Itza, Christ, fox, Great Wall,
Machu Picchu, panda, Petra. All 20 look right by the pre-registered definitions.
Builds K31 + W_kind (N31_OPEN=1 N31_KIND=1): every solid build is byte-identical to its no-OPEN build, every hollow / bowl build
byte-identical to its OPEN build (amendment 2 works as written). Picture `v31/renders/kind31.png`.
Round-30/31 spend: $0.4693 of $2.00 (budget30). Per-build cost with H2: list ~$0.05 + sheet $0.08 + kind ~$0.023 = ~$0.15-0.17.

### OPEN + KIND made default (owner 2026-12-12)
N31_OPEN and N31_KIND are now default ON (N31_OPEN=0 / N31_KIND=0 turn them off; v19/new19.py, v19/old20.py, the modules'
on()). Check: all 20 builds rebuilt with NO round-31 switches (cycle D31 + Wonders W_def, kind answers from cache, $0) are
byte-identical to the tested OPEN+KIND builds (K31 / W_kind): 20 / 20 (v31/defaults31_check.json). Per new build: + ~$0.023
(the kind call), so ~$0.15-0.17 a build.

### H3 result: the Colosseum bowl (v31/bowl31.py, switch N31_BOWL=1, default off while testing; $0)
Rules B1-B7 pre-registered and committed (b581506) before any bowl build. There is no top view for the Colosseum, so the arena
comes from the build's own footprint (deepest 40% by distance to the edge), not from plan19. Two fixes made after the first build:
(a) code: blocks.json calls a cube "full_block", so the first run placed 0 stairs; (b) AMENDMENT 1 (by eye): the arena had a
ragged hole to the void where the old build had no ground row; the arena's ground row is now filled with its most common block.
Courtyard: no rule (none of the 20 builds is a courtyard).
| | before (W_def) | after (W_bowlb) |
|---|---|---|
| blocks | 105,448 | 102,130 |
| pieces | 1 | 1 |
| seating columns / arena columns | - | 9,105 / 2,122 (dmax 59, arena from d >= 35.4) |
| stairs (seat rows facing the arena) | 0 | 7,468 (958 kept full: block has no stairs form) |
| arena floor cells added | - | 1,038 |
| outline IoU front / right / top vs before | - | 0.998 / 0.980 / 1.000 |
The other 19 builds: byte-identical (H31 vs D31, W_bowlb vs W_def; v31/bowl31_stats.json). Renders: v31/renders/bowl31.png
(cut-aways), bowl31_top.png (high angle + top-down), bowl31_close.png (stairs close-up).
Open: the seating keeps the colour stage's colours, and those are projections of the outer wall's arches through the solid
(dark radial streaks of deepslate / mangrove roots on the seats). Not changed in H3 (colours unchanged was rule B6); a seat colour
rule would be new and is asked first. Small: a few seating columns at the arena edge that were empty in the old build stay empty.

### BOWL made default (owner 2026-12-13: "make it default ... seats are fine")
N31_BOWL default ON (N31_BOWL=0 off). Check: all 20 builds with no switches (E31 + W_def2, $0) byte-identical to the tested
bowl builds (H31 + W_bowlb): 20 / 20. Seat colours left as they are (owner).
Defaults now: P_calm_two, MATPATCH=2, FRAME+F2, loose30, OPEN, KIND (paid ~$0.023, cached), BOWL. Opt-in: PHOTO, SHAPE, WINC, CAST.

## Next steps after H3 (planned 2026-12-13; order W6 -> W7 -> E1 -> P1, each its own proof + commit)
| # | what | how (rules pre-registered in the module docstring before any build) | proof | cost |
|---|---|---|---|---|
| W6 | Wonders colour drift: Petra all orange, Taj Mahal and Chichen Itza grey, Great Wall red brick | trace first, read-only (like W2a): per listed material, 4 colours side by side: photo (v30/cache masks) / sheet drawing / list hex / chosen block, with dE between each step. The step where dE jumps is the cause. Fix only if the cause is general (a palette step that also acts on other builds) | swatch table per Wonder + verdict; if a fix: 20-build before/after | $0 |
| W7 | N29_CAST=2 (pulls the sheet's colours toward the photo before colouring) on more builds | if W6 shows the drift is already in the drawing, CAST is the existing tool for it. Print the gate value for the 7 Wonders + 5 photo builds, build with and without CAST=2, per-material dE to the photo. Pre-registered rule (already in PLAN): no build's dE to its photo up by > 0.5, none recoloured "wildly" by eye | overview + crops of every build it fires on | $0 |
| E1 | eaves + 45-degree roofs | eaves: pitched roofs overhang the walls by 1 block on the eave sides (stairs, half=top under the edge); 45-degree slopes (rise 1 per run 1) laid as stairs facing down-slope instead of full-block steps; other pitches unchanged | tavern, St James, cathedral, pagoda, castle close-ups; 20-build hash check (others identical) | $0 |
| P1 | subject-type sheet prompt | Great Wall is built as one watchtower and Machu Picchu loses its terraces because the sheet prompt says "leave out everything that is not the object". When H2 says "solid" and the subject's one-line description names a site (wall, terraces, ruins), the prompt keeps the setting. Re-draw + re-list those 2 only | before/after of both; others untouched | ~$0.26 (2 sheets $0.16 + 2 lists ~$0.10); asked before spending |
| later | courtyard rule (H3 left it out: no test build) | needs one courtyard subject (e.g. a cloister or palazzo) | | ~$0.15 for one new build, asked first |

## W6 result (2026-12-13, $0)
Trace (v31/w6trace.py, method pre-registered in its docstring; v31/w6_trace.json, v31/renders/w6_trace.png): per Wonder the
chain photo -> sheet -> drawn -> listed -> named block -> build, CIEDE2000 per step.
| Wonder | biggest step (dE00) | what happens |
|---|---|---|
| Petra | listed -> named 21.5 | listed rose #e2a391 -> named red_sandstone (orange, L -18, hue +17) |
| Chichen Itza | listed -> named 13.2 | named andesite / stone / light_gray_concrete, 16-23 lightness darker than listed |
| Great Wall | listed -> named 15.9 | named deepslate_tiles roof (L -27), brown_terracotta trim (L -22) |
| Taj Mahal / Christ / Machu Picchu | photo -> sheet 22.6 / 31.9 / 29.8 | already in the drawing -> W7 (CAST) |
| Colosseum | none >= 10 | - |
Cause: palette27 R3 takes the list's named block when within NAMED_DE 30 (100 x OKLab), which accepts nearly every name.
Read-only check on all 68 materials of the 20 builds: no named-distance threshold separates the Wonders from approved builds
(Petra rose 19.0 sits between cathedral slate roof 20.7, pagoda roof 19.8, UC trim 19.6 and St James sandstone wall 16.4).
Experiment R3d (opt-in N31_NAMED_DE=15, pre-registered in palette27): 9 builds change (v31/renders/w6_nd_wonders.png,
w6_nd_cycle.png). By eye: Petra becomes pink but out of cherry_planks + stripped_cherry_wood (wood, via R3c any kind); Chichen
lighter and flatter; Great Wall roof lighter grey; St James sandstone wall -> grey stone, UC loses its sandstone, cathedral gets
gold/tan patches (all worse on builds the owner approved); pagoda roofs grey instead of black. Recommendation: reject R3d.

### R3d rejected (owner, 2026-12-13)
Owner: "i dont like the tighter limit". N31_NAMED_DE removed: v27/palette27.py is byte-identical to its version before 631899f
(the default path never changed, so no rebuild is needed). The W6 trace (v31/w6trace.py, w6_trace.json) stays as the record.

### W7 result (2026-12-13, $0): CAST=2 on the 7 Wonders + 5 photo builds
Pre-registered in v29/cast29.py (amendment W7, commit 26394f7) before building. Runs: C31 (cycle, N29_CAST=2) + W_cast (Wonders)
vs E31 + W_def2 (current defaults). Score: v31/w7score.py -> v31/w7_score.json (truth29 weighted per-material dE to photo).

| build | fires (g) | blocks recoloured | dE to photo before -> after | by eye |
|---|---|---|---|---|
| university_college | yes (1.75) | 65,855 | 8.35 -> 5.13 (-3.22) | walls turn tan sandstone, grey patches stay (as round 29) |
| chichen_itza | yes (1.80) | 9,838 | 7.82 -> 7.73 (-0.09) | andesite/stone -> smooth_stone; barely visible |
| taj_mahal | yes (1.80) | 46,181 | 7.86 -> 7.96 (+0.10) | calcite -> quartz_bricks: walls a touch warmer/whiter; drawing's grey patches stay |
| machu_picchu | yes (1.80) | 2,090 | 14.92 -> 14.92 (0.00) | no visible change |
| colosseum | yes (1.38) | 36,335 | 11.07 -> 11.00 (-0.07) | smooth_sandstone -> sandstone texture, a few cinnabar specks; same colours |
| other 15 builds | no | 0 | identical (byte) | - |

Decision rule: no build up by > 0.5 (max +0.10, Taj) and none recoloured wildly by eye -> PASSES on all 12.
But it does not fix the W6 targets: Taj / Machu move by <= 0.1 and Christ does not fire (g 1.18). Their drawing drift is mostly
LIGHTNESS (sheet L 0.85 / 0.72 / 0.84 vs photo 0.66 / 0.46 / 0.52) and v2 never darkens by design (photo L carries shade and
lighting; darkening white marble toward a shaded photo is not a safe general rule). So CAST=2 is safe but only matters for UC.
Owner decision: CAST=2 default on (only UC really changes) or leave it opt-in. Renders: v31/renders/w7_cast.png, w7_taj_zoom.png,
w7_colosseum_zoom.png.

### CAST=2 default ON (owner, 2026-12-14: "sure leave it on and move on")
N29_CAST unset now = 2 (v19/new19.py, v29/cast29.py); N29_CAST=0 turns it off. Proof: runs F31 + W_def3 built with no switches
are byte-identical to the tested C31 + W_cast builds, 20 / 20.
Defaults now: P_calm_two, MATPATCH=2, FRAME+F2, loose30, OPEN, KIND, BOWL, CAST=2. Opt-in: PHOTO, SHAPE, WINC.

### E1 result (2026-12-14, $0): eaves + 45-degree stairs (N31_EAVE=1, rules v31/eave31.py, pre-registered 8a4b7e9 + amendment 1 ffb7dbd)
Runs V31 + W_eave vs F31 + W_def3 (current defaults). 15 / 20 byte-identical (no pitched roof touched, or the change fell on a
floating piece loose30 removes: Taj, 4 cells on a 282-cell loose roof piece). Stats: v31/eave31_stats.json.

| build | stairs placed | kept full (block on top) | eaves (stairs / slab) |
|---|---|---|---|
| tavern | 293 | 13 | 2 / 3 |
| St James | 507 | 14 | 32 / 0 |
| University College | 391 | 0 | 72 / 19 |
| cathedral | 0 | 0 | 25 / 4 |
| Great Wall | 389 | 7 | 0 / 0 |

By eye (v31/renders/e1_closeups.png, e1_side.png, e1_<build>.png): the stairs work as meant: 45-degree steps on St James' and the
tavern's gables now read as stair profiles (smaller steps on the silhouette) and the roof faces get a finer tiled line pattern;
nothing broken, no holes. But the change is SMALL: at full-build scale it is hard to see. Eaves almost never fire: these roofs
already overhang their walls (tavern, pagoda skirts), or stand behind a parapet / timber band (St James, cathedral), so E2's
"roof sits on a wall" condition holds only along a few runs. Pagoda (tier roofs, slab pitches) and castle (cones) unchanged.
Owner decision: default on (small, safe improvement) or drop.

### E1 default ON (owner, 2026-12-14: "keep it from now on")
N31_EAVE unset = on (v31/eave31.py); N31_EAVE=0 off. Proof: G31 + W_def4 (no switches) byte-identical to the tested V31 + W_eave, 20 / 20.
Defaults now: P_calm_two, MATPATCH=2, FRAME+F2, loose30, OPEN, KIND, BOWL, CAST=2, EAVE. Opt-in: PHOTO, SHAPE, WINC.

### P1 status (2026-12-14)
Rules + decisions committed (e6ee3c9): site = Great Wall, Machu Picchu; object = the other 10 ($0.12 for the 12 decisions).
site31 wired into v19/new19.py (default OFF; it only changes the prompt of a NEW sheet, cached sheets and every build are
untouched). wonders.py CAP 1.20 -> 1.30 (one Great Wall redraw + list). Blocked: no FAL_KEY in this environment (rounds 30-31
made no fal calls); the owner's key is needed for the one $0.08 sheet. The Great Wall's caches were moved to v31/cache/p1_backup
for the redraw and restored when it could not run. Run when the key is there:
  N31_SITE=1 N19_FAL_CAP=0.80 FAL_KEY=... python wonders.py one great_wall   (after moving the 12 great_wall cache paths aside, see p1_backup)
Machu Picchu: ~$0.14 more (P1 total ~$0.42 > the $0.36 cap) -> owner's call; its current sheet already draws the terraces.

### P1 result (2026-12-14, paid $0.41 of the $0.50 P1 cap; owner: "redraw on all, come up with the limit")
FAL_KEY is in /c/Users/utkar/mcvb-stamping/.env (read inside v31/p1run.sh, never printed). Run: v31/p1run.sh great_wall machu_picchu
(N31_SITE=1). Spend: decisions $0.12 + Great Wall $0.08 sheet + $0.042 list + $0.024 kind + Machu Picchu $0.08 + $0.047 + $0.021
= $0.413. Round 30/31 total ~$0.88 of $2.00 (budget30 counts $0.72: the Wonders' fal ledger is separate, +$0.16).
Old caches in v31/cache/p1_backup/ (restore = copy back); the Wonders caches now hold the NEW sheets for these two.

| build | old sheet -> new sheet | build (W_def4 -> W_site) | dE to photo |
|---|---|---|---|
| Great Wall | watchtower alone -> wall stretch through the tower (front + plan) | single red-brick tower -> square grey stone block with a tan tower; NOT a wall run: the split drops the new top plan ("footprint aspect off 2.53x") because NB2 also drew wall stubs in the SIDE view, so front x side is a square | 9.83 -> 4.50 |
| Machu Picchu | terraces + houses -> cleaner: gabled houses on green stepped terraces | big grey cliff block -> readable gabled houses on terraces; 95,766 -> 56,432 blocks | 14.90 -> 15.58 |

Owner decision: keep the new sheets (and N31_SITE default on for new subjects) or restore the old ones.

### Courtyard result (2026-12-14; new test subject castel_del_monte, paid $0.15 of the $0.20 limit; court31 $0)
Subject: Castel del Monte (owner: "go ahead with new for courtyard"); photo = Wikimedia Commons CC BY-SA 4.0 drone shot, kept out
of git (credit in wonders/inputs/CREDITS.txt, ignored). Registered as wonders.EXTRA (not in the 7-Wonder ORDER). Baseline
(W_court): kind31 = courtyard; the pipeline already opens the yard from the top plan, but the yard had no ground (hole to the void).
court31 (pre-registered 87b3ed1, N31_COURT=1): enclosed empty footprint columns (>= 3x3) get their ground row, block = most common
ground block around the yard; only kind courtyard / hollow. Runs Y31 + W_courtY vs G31 + W_def4 / W_site / W_court:
| build | yards | floor cells | block |
|---|---|---|---|
| castel_del_monte | 1 | 1,176 | calcite |
| university_college | 2 | 1,464 | polished_tuff, stone_bricks |
All other 19 byte-identical (Great Wall / Machu Picchu equal to their new-sheet W_site builds). By eye (v31/renders/court31.png):
both yards now have a floor; nothing else moves. Owner decision: default on or not.
PLAN status: every planned item of round 31 is done (W6, W7, E1, P1, courtyard). Round 30/31 spend ~$1.03 of $2.00
(P1 $0.41 + courtyard subject $0.15 + earlier $0.47).

### COURT default ON (owner, 2026-12-14: "ok make it yes")
N31_COURT unset = on; N31_COURT=0 off. Proof: Z31 + W_def5 (no switches) byte-identical to the tested Y31 + W_courtY, 21 / 21
(the cycle folder's m18_castel_del_monte is a stale copy of the previous Wonders run, not a cycle build).

### Round 31 cleanup + final review (2026-12-14, owner: "clean out any unused features ... make it ready")
Removed (opt-in, never adopted): N26_WINC (v26/detail26.py), N26_PHOTO + N30_PHOTO_FORCE (v26/photo26.py, v30/photoforce30.py),
N29_TOPFIX (v29/topfix29.py + its demo/measure/render tools), N27_SHAPE (palette27 option D), N31_EAVE_DEBUG (eave31 dump).
All six names joined the REMOVED30 guard: setting one now stops the build instead of being ignored.
Kept: test knobs (N19_NOMAT, N21_NOSPIRE, N22_NOROOF, N19_FLAT, N19_NOTOP, N19_DEPTH, N19_VARIANTS, N24_FRAME_RULES, N23_DEBUG),
N27_A/N27_B options, offline flags, SITE (opt-in, owner "leave p1"), and every default-off switch (=0) of an adopted step.
Proof: K31 + W_def6 (no switches) byte-identical to Z31 + W_def5, 21 / 21.

Defaults ON (production chain): P_calm_two (N27_LEAK, N27_PAINT), MATPATCH v2, FRAME + F2, loose30, OPEN, KIND, BOWL, CAST=2,
EAVE, COURT. Every run also sets N23_A=1 N24_STATE=1 N19_PROUD=1 (port must carry these three).

Cost per new photo build = NB2 sheet $0.08 + Sonnet list + kind31 call (v18/llm_ledger.jsonl, last call per subject):
mean $0.151 over the 21 test builds, range $0.103 (fox) to $0.180 (chichen_itza); kind31 is ~$0.018-0.029 of that.
bus / fox / panda list rows ($0.003-0.007) look under-counted; with a typical list ($0.04-0.06) they would be ~$0.14-0.16.
Worst case seen: $0.18, inside the $0.40-0.50 goal. A redraw (only by hand, P1/SITE off) adds $0.08 + $0.01.
Gallery: v31/gallery31.py -> v31/renders/gallery31.png (git-ignored).

### Resource use per build (2026-12-14, v31/res31.py -> v31/res31_log.jsonl; this PC, 12 cores, 31 GB; lists/sheets cached)
Local build step only (python start to model.json), each build in its own process, sampled every 0.1 s:
single-threaded (avg 86-99 % of ONE core, peak ~100 %), 3-17 s wall, peak memory 174 MB (fox) to 1,142 MB (taj_mahal);
small builds 174-238 MB / 3-6 s, large photo builds and Wonders 443-1,142 MB / 7-17 s. Memory follows grid volume.
The first pass had one-off 25 s idle stalls on bus and robarts (CPU idle, not repeated on rerun; rerun values kept,
first wall time kept as first_run_wall_s). Not measured here: the paid calls (NB2 sheet, Sonnet list 8-33 s, kind ~2 s), which wait on the network.
Monitor any build: python v31/res31.py <label> <log.jsonl> -- <build command>   (outputs unchanged, 21/21 verified).
