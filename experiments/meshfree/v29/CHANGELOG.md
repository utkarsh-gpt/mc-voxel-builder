# Round 29 CHANGELOG (fix sprint, 2026-12-10, America/Toronto)

One entry per change. Base env of every cycle (`v29/cycle29.sh`): N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1,
P_calm_two defaults (no N27_* set). Every cycle rebuilds all 14 models (5 photo builds incl. the cathedral, castle, tavern, pagoda,
onion church, Santorini chapel, fox, bus, panda) into `v29/runs/<tag>/`. Scores: `v29/score29.py` (score27's BI and visible-step
rate 'hard', plus valid19 guards). Pictures (git-ignored): `v29/renders/`.
Spend this round so far: **$0** (no fal call, no LLM call; ledger shas unchanged in every cycle: llm 28bbc0be985e, fal19 827a7c5d181a,
fal24 a679569961a7).

## 0. Base check (BASE29)
- With every N29_* unset, all 14 model.json are byte-identical to `v27/runs/DEF27` (the verified P_calm_two cycle). So the hooks
  added to palette27 (`ZHOOK`, `MHOOK`, both None when off) change nothing.

## 1. N29_SHADE: geometry-driven shading of palette27's ramp steps  (default OFF; stays OFF)
- Commit: `bbdaaf1` (pre-registration: v29/shade29.py, the ZHOOK line in v27/palette27.py, v29/cycle29.sh).
- What it changes: palette27 P2 picked each cell's ramp step from the percentile rank of its own drawn lightness. With the switch,
  the step comes from geometry (top faces lighter, back/left slightly darker, -0.40 under eaves/overhangs, -0.30 at the foot,
  +0.25 on the top course, palette27's height and edge terms) plus the sheet's lightness blurred at 3 blocks (weight 0.30).
- Result (cycle SHADE29 vs BASE29): St James visible-step rate 0.148 -> 0.148, BI 0.2965 -> 0.2965; UC 0.140 -> 0.156 (BI 0.282 ->
  0.300); Robarts 0.084 -> 0.081; Mississauga 0.098 -> 0.100 (BI 0.221 -> 0.248); cathedral 0.073 -> 0.072. By eye: no visible
  change on any build (renders/overview29_shade.png, crop_st_james_shade.png).
- Why: `v29/diag29.py` shows St James' visible steps are material boundaries (sandstone|spruce_planks 0.040, sandstone|smooth_stone
  0.025 of all pairs, ...). Ramp steps are 3-10 dE by construction, so they are never 'hard'. The patchiness is not the ramp step.
- Verdict: fails C1-C3, neutral by eye. Stays opt-in (OFF).
- Revert: leave N29_SHADE unset (default), or `git revert bbdaaf1` (also removes cycle29.sh and the ZHOOK line).

## 2. N29_MATPATCH: accent/trim blobs on wall planes -> the surrounding wall material  (default OFF; stays OFF, owner decides)
- Commits: `a744f3f` (pre-registration v1: v29/matpatch29.py, the MHOOK line in palette27, diag29/score29/render29 tools),
  `2544a2e` (amendment v2, pre-registered after v1 was scored).
- What it changes: on each side view, a patch of an accent- or trim-role material that is at least 3x3 somewhere and >= 9 cells is
  relabelled to the wall material around it (v1: wall >= 50% of its labelled border; v2 = `N29_MATPATCH=2`: the patch must be
  enclosed, air on its border counts against, wall >= 75%). Thin frames, beams, bands, sills and window surrounds are never touched.
- v1 (cycle MATP29, N29_MATPATCH=1): St James clearly calmer, but the tavern lost gable timber framing and the pagoda's grey stone
  base turned red-purple (renders/small29_matpatch_zoom.png). Rejected.
- v2 (cycle MATP29v2, N29_MATPATCH=2), vs BASE29:

  | build | visible-step rate (sheet) | BI | colour guard | by eye |
  |---|---|---|---|---|
  | st_james | 0.148 -> 0.130 (0.116) | 0.2965 -> 0.2796 | 0.462 -> 0.443 | brown timber and grey blobs gone from the side and back walls; front porch, gable and big grey front patch unchanged |
  | university_college | 0.140 -> 0.128 (0.135) | 0.2823 -> 0.2727 | 0.667 -> 0.667 | a few tan specks gone; still grey |
  | robarts | 0.084 -> 0.084 (0.163) | 0.2164 -> 0.2170 | 0.848 -> 0.848 | unchanged |
  | mississauga_ss | 0.098 -> 0.098 (0.119) | 0.2212 -> 0.2212 | 0.768 -> 0.768 | unchanged |
  | cathedral | 0.073 -> 0.073 (0.149) | 0.1655 -> 0.1999 | 0.208 -> 0.208 | no visible change; smooth_sandstone trim cells became sandstone (dE < 3, so score27 counts them as 'needless' seams against the cut_sandstone salt) |
  | castle / tavern / pagoda / onion / Santorini | castle 0.133 -> 0.133, tavern 0.301 -> 0.297 | tavern 0.495 -> 0.476 | = | tavern framing and pagoda base kept (renders/small29_matpatch2_zoom.png) |

  Outline, dims and block counts identical on every build.
- Pre-registered verdict: C1 fails (St James 0.130 > the sheet's 0.116), C2 passes (4 of 5 at or below the sheet), C3 fails (BI lower
  on 2 of 5: Robarts +0.0006, Mississauga equal, cathedral +0.034), C4 passes (largest colour drop -0.019), C5 passes by eye. The
  default-on rule needs C1 or (C2 and C3), so it is NOT flipped. By eye it is a clear St James win and neutral elsewhere; the owner may
  turn it on (`N29_MATPATCH=2`).
- Revert: leave N29_MATPATCH unset (default). Code: `git revert 2544a2e a744f3f` (removes the MHOOK line and the v29 tools too).

## Not yet done for "calmer walls"
- The St James FRONT keeps a large grey smooth_stone rectangle and brown porch areas: they touch the porch/roof, so they are not
  enclosed islands. A rule for them would need the feature list (is there a listed trim/timber feature at this box?) rather than shape.

## 3. N29_TOPFIX: top plan registered to the elevations (filled-box removal + 90-degree turn)  (default OFF; stays OFF)
- Commits: `4f57866` (pre-registration: v29/topfix29.py with rules T0-T3 and criteria C1-C3 in its docstring, the one hook line in
  v19/new19.py after r23.accept_top, the tile-sheet demo driver v29/demo29.py, render29b.py, topmeasure29.py). Results commit: see git log.
- What it does: before the accept/reject decision, a top panel whose mask fills >= 95% of its bbox has the box colour removed (object =
  pixels > 40 RGB from the box's border colour, kept if it covers 15-90% of the box; otherwise the plan is rejected as a filled box with
  no structure); then the plan is turned 90 degrees when that fits the elevations' W/D clearly better (a90 + ln 1.25 < a0). A plan it
  changed is used iff its final aspect error <= 1.35 (plan23's bound); a plan it did not change keeps today's decision. Mirroring and
  90 vs 270 stay with lib.view_masks' existing flip vote (270 = 90 + its 180 flip).
- Acceptance / agreement over every top panel we have (v29/cache/topmeasure29.json; err = |ln| aspect error vs the elevations):
  15 panels (12 round-19/24 sheets incl. _S/_ST + 3 round-28 tile sheets). Sideways: 1 (tile cathedral, a0 1.09 -> a90 0.49).
  Filled box: 1 (the same panel; box removed, object covers 0.645). All 14 others: unchanged (err 0.007-0.43, none turned).
  Default builds: plan used 5/5 before and 5/5 after (cathedral x1.29, UC x1.40 by this measure but accepted by split8/plan23's own
  1.33, St James x1.20, Robarts x1.02, Mississauga x1.13). Note: the round-24 strict cathedral plan (o5_cathedral_S) is NOT sideways
  (err x1.19 vs the default rho); split8 dropped it only for "footprint aspect off (0.69x)".
- Full cycle TOPFIX29 (N29_TOPFIX=1, all 14 builds: 5 photo + st_james_S + 8 small/regression) vs BASE29: every model.json
  byte-identical (C1 passes; no default plan is touched). Ledgers unchanged. $0.
- Tile-sheet cathedral (v28 TILE variant, round 28 built it with the plan removed), pre-registered bound: plan recovered (box removed,
  turned) but its aspect error is x1.63 (plan 2.2:1 long, elevations say 1.35) > 1.35 -> NOT used; model byte-identical to v28 TILE
  (v29/demo/PREREG). C2 FAILS.
- Post-hoc, NOT pre-registered (N29_TOPFIX_STRETCH=1.7, demo driver only, v29/demo/POSTHOC): plan used. By eye
  (renders/topfix29_POSTHOC.png, before row = v28 TILE): the footprint gets the polygonal apse and buttress rhythm along the nave and the
  nave roof becomes one continuous slate surface (before: plain box with broken roof strips); but the gaps between buttresses read as
  dark holes and the back wall gets more dark blotches. No transept either way (the drawn plan has none; the list's cross_roof and
  apse_roof are skipped in both because they sit on the back panel, which hybrid14 dropped: "none agrees"). Dims 83x114x112 both,
  blocks 90240 -> 89830. Plans side by side: renders/topfix29_plans.png.
- Verdict: works as a mechanism (the one sideways/filled-box plan is detected and correctly turned), but it changes no default build and
  the pre-registered bound rejects the one plan it recovers. NOT flipped to default. Possible next step (owner's call): accept a
  recovered plan up to x1.7 when it is the only plan, or trust the plan's proportions for depth (it and the default plan both say the
  cathedral is ~2:1 long, the side elevation says 1.35-1.57).
- Revert: leave N29_TOPFIX unset (default). Code: `git revert 4f57866` (removes the hook line in new19 and the v29 tools).

## 4. N29_CAST: per-sheet colour correction toward the photo  (default OFF; v2 is an opt-in UC win, owner decides)
- Commits: `39d119e` (pre-registration v1: v29/cast29.py rules + criteria, the hook line at the end of new19._build_env wrapping
  lib.load_view, v29/truth29.py), `0a86636` (amendment v2, written after v1 was scored, flagged post-hoc). Results commit: see git log.
- Colour truth first (truth29, OKLab x100, photo = v25 photo inside the v25 cutout, k=3 photo "materials" matched to the nearest
  sheet/build cluster; cache/truth29_BASE29.json):

  | build | photo C | sheet C | sheet dL | sheet dE_w | build C | build dE_w |
  |---|---|---|---|---|---|---|
  | university_college | 0.033 | 0.016 | -0.045 | 3.2 | 0.006 | 8.3 |
  | robarts | 0.013 | 0.015 | +0.037 | 2.7 | 0.001 | 7.1 |
  | cathedral | 0.054 | 0.052 | +0.208 | 6.0 | 0.044 | 10.2 |
  | mississauga_ss | 0.012 | 0.036 | +0.161 | 12.6 | 0.031 | 12.9 |
  | st_james | 0.030 | 0.041 | +0.307 | 9.5 | 0.048 | 14.0 |

  Not one global cast: sheets drift in different directions (UC duller than its photo; St James and Mississauga lighter and more
  saturated). UC's sheet is close to its photo (dE 3.2); most of UC's grey comes after the sheet (list materials stone_bricks /
  cobbled_deepslate / deepslate_tiles / blackstone, build chroma 0.006). Caveats: St James' photo is the round-25 daylight shot, not its
  sheet's input; photo lighting differs from sheet lighting everywhere.
- v1 (N29_CAST=1, cycle CAST29; correction on all 5 photo builds): UC warmer (build C 0.006 -> 0.026, dE_w 8.34 -> 5.13), but St James
  turned grey (dE_w 13.97 -> 15.60) and the Mississauga dome went from white to mid-grey (block count 77488 -> 71596: colour also moves
  feature/relief geometry); Robarts dE_w 7.08 -> 8.25. C2 fails (Robarts +1.17), C3 fails (cathedral guard 0.208 -> 0.155). Rejected.
  renders/overview29_cast.png.
- v2 (N29_CAST=2, cycle CAST29v2; only sheets clearly duller than the photo, g >= 1.25, never darken): applies to UC only (g 1.754,
  da +0.0044, db -0.0016, dL +0.034). Every other build (4 photo + st_james_S + 8 small/regression) byte-identical to BASE29.
  UC: build chroma 0.0058 -> 0.0264, L 0.421 -> 0.579, weighted per-material dE to photo 8.34 -> 5.13 (per material 3.6/17.7/5.6 ->
  3.7/9.4/2.7); score27 colour guard (vs the UNcorrected sheet) 0.667 -> 0.366, BI 0.282 -> 0.341, visible-step 0.140 -> 0.186,
  outline 0.951 -> 0.959, blocks 96018 -> 98129. By eye: clearly warm tan instead of grey at overview scale, but close up the tan
  sandstone sits in patches against dark grey deepslate (blotchier) and is yellower than the real brownstone.
  renders/overview29_cast2_uc.png, renders/crop_university_college_cast2.png.
- Pre-registered verdict for v2: C1 passes (dE -3.2, C 0.026), C2 passes (byte-identical), C3 FAILS (UC colour guard -0.30; that guard
  scores the build against the uncorrected sheet, so a correction lowers it by construction, but the rule was fixed before scoring).
  NOT flipped to default. Opt-in: `N29_CAST=2`.
- Revert: leave N29_CAST unset (default). Code: `git revert 0a86636 39d119e` (removes the hook line and v29/cast29.py, truth29.py).
- Next for UC (not done): the remaining grey is block choice (list call picks stone_bricks/cobbled_deepslate/blackstone for a warm grey
  wall); a hue-aware block pick (warm grey -> e.g. tuff/granite family) and calmer two-tone walls would address it and the blotchiness.

## 5. N29_HUE: hue/chroma-aware base-block choice in palette27  (default OFF; REJECTED)
- Commits: `733f216` (pre-registration: v29/hue29.py rules + criteria, the BHOOK line in palette27 R3 + its install). Results: see git log.
- Rule: per group, target = listed L + the more chromatic (a, b) of listed / drawn; when target chroma >= 0.015, cost = dE + 2 * w *
  chroma-plane error (w = min(1, C/0.03)) over palette27's same-kind candidates; named kept iff within 2.0 of the best.
- Cycle HUE29 (N29_HUE=1, all 14 builds) vs BASE29. Base swaps: UC stone_bricks -> chiseled_tuff_bricks, sandstone trim -> andesite;
  St James sandstone wall -> smooth_stone, smooth_stone -> diorite, deepslate_tiles roof -> deepslate; cathedral roof deepslate_tiles ->
  cracked_stone_bricks, sandstone -> sulfur_bricks, smooth_sandstone -> packed_mud; small builds also changed (castle, tavern, pagoda,
  onion, Santorini).

  | build | build dE_w to photo | build chroma | score27 colour | BI | visible-step |
  |---|---|---|---|---|---|
  | university_college | 8.34 -> 11.19 | 0.0058 -> 0.0067 | 0.667 -> 0.691 | 0.282 -> 0.233 | 0.140 -> 0.093 |
  | st_james | 13.97 -> 16.13 | 0.048 -> 0.016 | 0.462 -> 0.744 | 0.297 -> 0.207 | 0.148 -> 0.116 |
  | robarts | 7.08 -> 6.96 | 0.0008 -> 0.0012 | 0.848 -> 0.864 | 0.216 -> 0.232 | 0.084 -> 0.106 |
  | mississauga_ss | 12.86 -> 12.65 | 0.031 -> 0.033 | 0.768 -> 0.774 | 0.221 -> 0.219 | 0.098 -> 0.093 |
  | cathedral | 10.15 -> 11.73 | 0.044 -> 0.057 | 0.208 -> 0.667 | 0.166 -> 0.231 | 0.073 -> 0.154 |

- Verdict: C1 FAILS (UC dE to photo up 2.85, chroma ~unchanged: the listed / drawn targets are themselves near-neutral, C ~0.02, so the
  chroma term mostly swaps one grey for another), C2 FAILS (St James +2.16 and the sandstone walls go grey; cathedral +1.58 with a
  stone-brick roof). The calmer score27 numbers on St James / UC come from flatter, greyer palettes, not better colour. Rejected; the
  with-CAST run follows.
- With N29_CAST=2 (cycle HUECAST29): UC dE to photo 8.34 -> 8.58, chroma 0.0058 -> 0.0049 (CAST2 alone: 5.13 / 0.0264): the hue
  rule swaps the warm sandstone group to andesite and stone_bricks to tuff, undoing CAST's warmth. Other builds as HUE29.
  Renders: renders/overview29_hue.png, renders/crop_university_college_hue.png, renders/small29_hue.png.
- Revert: leave N29_HUE unset (default). Code: `git revert 733f216`.

## Round 29 summary (2026-12-10; total spend $0, no fal / LLM calls, all ledgers unchanged; local commits only)
Base env for every cycle: N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1, P_calm_two defaults. Default = every switch unset.

| switch | what | default | status | commits | revert |
|---|---|---|---|---|---|
| N29_SHADE | geometry-driven shading of palette ramps (v29/shade29.py, ZHOOK) | OFF | neutral (St James patchiness is material seams, not ramp steps) | bbdaaf1 | leave unset; `git revert bbdaaf1` (after the MATPATCH reverts, which touch the same palette27 lines) |
| N29_MATPATCH | accent/trim blobs on walls -> wall material (v29/matpatch29.py, MHOOK); =2 = enclosed-only v2 | OFF | v1 rejected; v2 opt-in (St James calmer by eye, misses its rule) | a744f3f, 2544a2e | leave unset; `git revert 2544a2e a744f3f` |
| N29_TOPFIX | top plan: filled-box removal + 90-degree turn (v29/topfix29.py, new19 hook) | OFF | no default build changes; tile cathedral plan recovered but rejected (x1.63 > 1.35) | 4f57866 | leave unset; `git revert 4f57866` |
| N29_CAST | per-sheet colour correction toward the photo (v29/cast29.py, lib.load_view wrap); =2 = only clearly dull sheets | OFF | v1 rejected; v2 opt-in (UC warm, dE to photo 8.34 -> 5.13, misses colour-guard rule) | 39d119e, 0a86636 | leave unset; `git revert 0a86636 39d119e` |
| N29_HUE | hue/chroma term in palette27 base choice (v29/hue29.py, BHOOK) | OFF | rejected (UC 8.34 -> 11.19, St James and cathedral worse) | 733f216 | leave unset; `git revert 733f216` |

Tools (report only): diag29, score29, render29, render29b, truth29, topmeasure29, demo29, cycle29. Runs in v29/runs/<tag> (BASE29,
SHADE29, MATP29, MATP29v2, TOPFIX29, CAST29, CAST29v2, HUE29, HUECAST29), renders in v29/renders (git-ignored).
With every switch unset the builds are byte-identical to BASE29 (= v27/runs/DEF27): the hooks are no-ops when off.
