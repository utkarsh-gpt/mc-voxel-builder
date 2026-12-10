# Round 25 PLAN (planning only, 2026-12-09). Nothing here has been run for the build: no fal, no LLM call, no pipeline change.
Direction (Utkarsh): the stricter ortho prompts (r24 S/ST) made NB2 hallucinate more and St James got worse, so they are dropped; today's sheet prompt (V0) stays. New idea: CHECK AGAINST THE PHOTO, before the build (is the sheet right?) and after it (does the model look like the photo?).
Base for every build: round 23 track A on (`N23_A=1`) and the export fix on (`N24_STATE=1`). All new code is behind switches that are OFF by default.

## 0. Facts found while planning ($0: code read, plus one local rembg run on the 5 photos, nothing written into the pipeline)
- The build never sees the photo after the sheet. Photo -> NB2 sheet (new19.photo) -> split8 panels -> hybrid14 select -> mass18 list (reads the PANELS, cached by subject name) -> h15/v8 build -> mat19 colours (from the panels' pixels). Only look19 (an LLM) and the r24 colour gate (sheet24, rembg L*) ever read the photo again.
- Cutouts today (rembg isnet-general-use, 800 px): cathedral good (34% of the image). University College fair (14.5%: tower and centre, right wing partly missing). Robarts partial (12.4%: tall tower and left half, right half missing). Mississauga partial (33%: school ok, dome only half). St James: 0.7% = no mask (dusk, trees in front). So the cutout is reliable on 1 of 5 and the plan needs a fallback and a sanity test (section 2a).
- Photos are not orthographic fronts. Cutout width/height against the sheet's front panel: UC 1.39 vs 1.59 (near-frontal, low angle), Robarts 0.94 vs 1.32 (near-frontal, looking up), Mississauga 2.19 vs 2.95 (3/4, from above), cathedral 1.08 vs 0.62 (3/4, nave and west front in one picture), St James 3/4 with a dusk sky. A direct "sheet front vs photo outline" check is therefore valid only for UC and Robarts; for the other three the check has to be done by rendering the MODEL from the photo's own angle (section 2).
- Precedents in the code: valid19 TRUST = front 3, right 2, left 2, back 1 (the photo shows the least of the back); r11/12 "low-trust front" rule replaced a bad front by the mirrored back. So "trust one source over another panel" already exists, but never with the photo as the source.
- Renderers: mc_render / render21 / view24 are ORTHOGRAPHIC (azim, elev). There is no perspective renderer; stage 2 needs a small one (a silhouette-and-colour projector over the voxel grid, about 100 lines).

## 1. What earlier rounds learned about comparing with the photo
- look19 (r20, Sonnet, about $0.028-0.030 a build, cached in v19/look19.json): scores Q = 3 Robarts, 3 Mississauga, 4 UC at EVERY stage of r19-r21, flat. Its useful lines were P| (a panel contradicts the photo: e.g. UC's top plan invents two courtyards and wings the photo does not show; Robarts' plan vs side elevation disagree on tower projection; Mississauga's right view draws the dome down to the ground while the plan shows brick) and M| (massing first: Robarts' centre tower, school entrance block, UC pavilion roofs; colour was never the top item). It is advisory only and has not been rerun on any r22-r24 model (the cached looks are of old models).
- v12/v13 (generalisation): a second SOURCE helps only when it is independent: depth was trusted only with at least 2 different model families; the NB2 sheets repeat the same mistake (fox tail 2.0 vs 1.1, school back 62% still wrong after a redraw), so asking the same generator again does not correct itself. The photo is the one source that is not generated: that is why it should outvote a panel.
- r24 colour gate (sheet24): sheet elevation L* median vs the rembg photo-building L* median, gap <= 8. It failed three ways: (1) no mask on St James (0.7%) so n/a; (2) UC_S drew the true sandstone and FAILED (+8.3) while V0's dark grey PASSED (-5.7); (3) cathedral photo L* 39 for a tan model (shaded side, grey background pulled into the mask), and St James and Mississauga both read exactly 35.7 from masks of very different size. Lesson: a raw L* median on a partial mask, with no light correction, ranks colour wrongly. It is replaced in section 2.
- r24 verdict: V0 sheets are not the problem to fix with wording; check them against the photo and correct the model where they disagree.

## 2. The two checks (all free, local, deterministic; new files v25/photo25.py, v25/cam25.py, v25/colour25.py)
### 2a. Photo cutout with a fallback chain (`photo25.mask(s)`)
Chain: rembg isnet -> GrabCut seeded from isnet (probable foreground) plus the sheet's front silhouette as a prior (rectangle if isnet gave < 2%) plus a sky/border colour model -> n/a. A mask is ACCEPTED only if: area 5-85%, one main component holding >= 85% of it, and (near-frontal photos) IoU with the sheet front silhouette, after the best scale and shift, >= 0.50. St James: expected to end n/a or "recall-only" (trees in front: the model silhouette must cover the mask; precision is not scored). Rejected masks are reported, never used.
### 2b. Before the build: sheet vs photo (switch `N25_PHOTO`; read-only report always written to v25/photo25.json)
- Only for photos whose estimated azimuth (2c, from the existing A model) is within 20 degrees of a panel axis: UC, Robarts. The other three get "not comparable" and rely on 2c-2d.
- Measures, all as fractions of the cutout's bounding box so scale and moderate perspective cancel: aspect (height/width); skyline profile (top edge per column, 64 columns); peaks on the skyline (towers, spires: x position and height); and the spire/tower count. Disagreement = aspect off > 15%, a peak x off > 0.06 of the width, a peak height off > 0.15 of the height, or a missing/extra peak.
- Perspective: a camera looking up (Robarts) stretches the top; the check allows the 3/4 and look-up cases by using the estimated elevation to undo the vertical foreshortening (height / cos elevation) before comparing; if that estimate is not stable (2c gate) the comparison is skipped.
- "Trust the photo" changes, only on a disagreement, only inside what the sheet already built, and never adds mass the cutout cannot see (cutouts miss parts): (a) height: the model's height scale follows the photo's aspect (dims come from the list's foot size and the panel aspect today); (b) tower/spire positions: list box x% and the spire x of the front/back panels are moved by one monotone piecewise-linear map that puts the sheet's peaks on the photo's; (c) hull: front-silhouette columns above the photo's skyline are cut, only where that column of the cutout reaches down at least 30% of the height (a partial mask never cuts a wing). The map is applied AFTER the cached list is read, so the subject name and the list cache stay (no new list call). Exact insertion points (mass18 hull, spire21 x, feature boxes) are read from the code in step 1 of the work, before any edit.
### 2c. After the build: camera from the photo (switch `N25_CAM`, read-only)
- Model: pinhole camera looking at the model's centre: azimuth 0-355 (5 deg), elevation 0-45 (5 deg), vertical field of view {ortho, 25, 40, 60} (EXIF focal length used when the file has it). Rendered as a silhouette from the voxel grid at 160 px; each candidate gets the best scale and shift (centroid + bounding box), score = IoU with the accepted cutout. Coarse grid (about 1,900 candidates), then a local refine of 1 deg.
- Free validation of the fitter BEFORE it touches a photo: render each A model at a known random camera, add a 10% edge noise, fit, and require az and el within 5 degrees on at least 4 of 5 models and 20 of 25 trials. If it fails, 2c-2e stop.
- Report: best az/el/fov, IoU, and the margin to the best candidate more than 15 degrees away (a stable fit has a clear margin; two equal azimuths = the model's near-symmetry, flagged ambiguous, no correction used).
### 2d. After the build: score against the photo and the new colour measure (`colour25`, replaces the r24 gate)
- Outline IoU (model silhouette at the fitted camera vs cutout) = the new photo outline score. Occluded/partial masks: recall only.
- Colour, with light handled: render the model flat (face colour from the block's own texture mean, no shading), and compare it with the photo inside the overlap (eroded by 2 px, so edges and trees are out). Photo pixels are split by model face class (roof, wall, other). Per class a gain is fitted: median photo L* / median model L* over the LIT half of the pixels (above the class median) so cast shadow and tree shade cannot drag it; the gain absorbs sun, white balance and exposure and is itself reported (a gain far from 1 = a photo-wide cast, not a model fault). Score = median dE (a*, b* at full weight, L* after the gain) per class, and the share of overlap pixels within dE 20.
- Calibration before any build is judged (free): `colour25` is run on the r24 sheets (12 files: V0, S, ST of St James, UC, Mississauga; cathedral V0, S; Robarts V0) and must rank them as the r24 notes did by eye: UC S (true sandstone) better than UC V0 (dark grey); st_james S not better than V0; cathedral V0 about as good as S. If it cannot, it is dropped and the report says so.
### 2e. After the build: photo colours into mat19 (switch `N25_PHOTOCOL`)
mat19 today: the list names 3-6 materials with a colour and a block kind; each material's centre is moved onto the SHEET's pixels, the block is the nearest of its kind to the LISTED colour. With the photo: for each material take its visible cells in the fitted render, read the photo's lit-half median there (same gain as 2d), and move the material's centre toward that colour by at most 70% of the gap and only if the gap is > dE 12. The block is then picked by mat19's own rule 2 (same kind, nearest to the new colour; two materials never share a block). Two passes: build, fit, write v25/photocol_<s>.json, rebuild reading it. The list stays cached ($0).
### 2f. Optional: look19 (switch `N25_LOOK`, cap `N25_LOOK_CAP`, default 0)
Only on a build that fails the free checks below, once per build, on the final model. Claude CLI subscription, logged in v18/llm_ledger.jsonl and counted per build.

## 3. Test set, lists, budget (binding: fal $0; target $0.15 and hard limit $0.20 per build, sheet + list + look as logged)
- Test builds: St James, University College, Robarts, Mississauga (photo builds) and the cathedral (viewer/refs/cathedral.jpg; note it is a picture of a scale model on a base, so it is not a real-building photo). Existing V0 sheets and cached lists are used for all five. Small builds (castle, tavern, pagoda, onion, santorini, fox, bus, panda) have no photo check; they only prove the switches change nothing.
- New fal: none (no new sheet, no redraw, no S/ST). New list calls: NONE. The warp is applied after the list is read and the subject names do not change, so every list cache stays valid. A new list would be needed only if a panel image itself were repainted (not planned; it would cost $0.04-0.07 a build and change the list by chance).
| build | sheet + list today (spent) | + one look19 (only if free checks fail) | free steps |
|---|---|---|---|
| St James | $0.126 | $0.155 | $0 |
| University College | $0.137 | $0.166 | $0 |
| Mississauga | $0.133 | $0.161 | $0 |
| Robarts | $0.147 | $0.176 | $0 |
| cathedral | $0.142 | $0.171 | $0 |
- Without a look every build stays at or under the $0.15 target. With one look each stays under $0.20 but over the target (by $0.005-0.026). A second look on a build would put Robarts at $0.205 (over the limit), so the rule is ONE look per build. Total possible look spend $0.15 for 5 builds, expected $0.06-0.09 (only failing builds).

## 4. Order of work
1. $0 prep: read mass18 / hybrid14 / spire21 / mat19 for the insertion points; write docstring rules (thresholds above) in photo25 / cam25 / colour25 BEFORE scoring; the perspective projector and the fitter's synthetic validation (2c); mask chain and sanity test on the 5 photos.
2. Read-only reports on the existing A models: camera, photo IoU, `colour25` vs the r24 gate, the sheet-vs-photo disagreement list (2b), and the colour calibration on the r24 sheets. Decide what is usable (stopping rule).
3. `N25_PHOTO` corrections on UC and Robarts first (the near-frontal pair), rebuild all five (A base), by eye.
4. `N25_PHOTOCOL` alone, then both, rebuild all five.
5. look19 on builds that fail, if the user allows (question 3).
6. NOTES round 25, one local commit on `meshfree-rounds-17-22-local` (code and notes only; no photos, cutouts, renders, runs or exports in git).

## 5. Switches (all default off)
`N25_PHOTO` (2b corrections), `N25_CAM` (2c-2d report), `N25_PHOTOCOL` (2e), `N25_LOOK` plus `N25_LOOK_CAP` (default 0 = no LLM call). `N23_A=1 N24_STATE=1` stay on in every run; `M18_OFFLINE=1` stays set except for a capped look. FAL_KEY is not needed this round.

## 6. Rebuild after each step
All five test builds with `N23_A=1 N24_STATE=1` (cycle24.sh style, about 3 minutes), base first, then each switch alone, then together. The 8 small builds are rebuilt once with every switch set but no photo: their model.json must be byte-identical to run A. With all switches OFF the five test builds must be byte-identical to run A (proof that nothing changed by default).

## 7. Success criteria (fixed now)
- Cutout: accepted on at least 4 of 5 photos by the sanity test; a rejected one is reported as n/a.
- Camera fitter: synthetic validation passes (2c). Real fit: IoU >= 0.70 and a margin on every accepted photo, else that photo is reported but not used.
- `colour25` ranks the r24 sheets as the notes did by eye, and agrees with the by-eye order on the five builds.
- `N25_PHOTO`, per build: photo outline IoU up by >= 0.03 on at least 2 of the builds that had a disagreement; valid19 outline within 0.01 of A, colour and detail not lower than A by more than 0.02, relief >= 0.80, block count within 5%; by eye better on at least 3 of 5.
- `N25_PHOTOCOL`: `colour25` median dE down by >= 3 on at least 3 of 5; no material changes kind; no valid19 check lower than A by more than 0.02; by eye better on at least 3 of 5.
- The look (if run): Q not lower than before on the builds changed. Per-build cost <= $0.20.
## 8. Stopping rule
No stacking: each switch alone first; a switch that fails its criteria is written down as tried and dropped, no retuning of thresholds and no third variant. If the fitter fails its synthetic test, stages 2c-2e stop. If the cutout is rejected on 3 or more photos, the report says the photo cannot be used automatically, nothing is built on it, and look19 stays off. If a correction is only a detector (no disagreement above threshold), it ships as a report, not as a change. No new fal, no new list; a call that would pass $0.20 on a build is refused.

## 9. Open questions (max 3)
1. St James: the dusk photo with trees gives no cutout. May I use it as recall-only (or n/a), or can you give a second daylight photo of the same chapel, used for the CHECKS only (the sheet and the list stay as today, so $0)?
2. How hard should "trust the photo" be on 3/4 photos? My plan allows the build to move peaks and heights only by the photo's skyline (at most 15% of the height and 0.06 of the width) and only for near-frontal photos (UC, Robarts). Do you want the build to follow the photo further on 3/4 photos (more risk, mask is partial), or keep it as a report?
3. May I run look19 once on each build that fails the free checks (about $0.03 each, at most $0.15, subscription), and is the cathedral picture (an image of a scale model) fine as the fifth test, or should a real photo replace it?

## 10. Amendment 2026-12-09 21:10 (decision delegated by Utkarsh, pt42u): round 25 continues as SHAPE ONLY
- Colour step DROPPED: the colour25 calibration failed (UC S, the true sandstone, scored worse than UC V0's dark grey because
  the UC photo's own pixels are a dull grey-brown; same with the isnet mask). No colour25 gate and no `N25_PHOTOCOL`. colour25
  may be printed as a report-only column labelled UNRELIABLE. look19 stays off.
- Mask rule v2 (fixed before any shape scoring; full text in photo25's docstring): vegetation and ground are removed from
  GrabCut masks (vegetation = hue 45-150 deg, saturation >= 0.18, excess green >= 0.03; ground = in the bottom 12% of the mask's
  box, pixels outside the building's width at the band's top (+2% margin) and green-ish pixels (saturation >= 0.10)). Columns
  whose v1 skyline top was vegetation are flagged and IGNORED by the skyline check (2b).
- Shape parts kept: 2a (with v2), 2b (sheet vs photo skyline/peaks; builds nudged only on near-frontal photos: UC, Robarts,
  and St James only if its photo shows the same front as the sheet's front panel; caps 15% of height, 0.06 of width, never
  add mass), 2c (camera fit + outline IoU on all 5).
- Outcome (shape-only run): 2b found no ELIGIBLE subject under the rules above (UC and Robarts camera fits ambiguous, margin
  0.018 / 0.004 < 0.02; St James fitted az 27 > 20 from the front axis -> scoring only; Mississauga comparable on the back axis,
  report only; cathedral az 45). Per section 8 the 2b correction is a detector and ships as the photo25.json report; no
  N25_PHOTO build variant was made. Base A (N23_A=1, N24_STATE=1) is the shipped build.
