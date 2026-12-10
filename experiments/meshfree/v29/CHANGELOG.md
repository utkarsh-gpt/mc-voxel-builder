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
