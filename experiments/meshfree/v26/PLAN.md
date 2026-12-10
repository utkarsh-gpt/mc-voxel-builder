# Round 26 PLAN (2026-12-09 21:45 EST). Approved by Utkarsh to plan and implement at once (pt43u: "focus more on color and detail").
Base for every build: A = round 25 base (`N23_A=1 N24_STATE=1`, cycle22 defaults `N19_PROUD=1 M18_LLM_CAP=2.6`, `M18_OFFLINE=1`),
v25/runs/A. All new code is behind `N26_*` switches, OFF by default (all off = A byte for byte). Budget: fal $0 (a step that needs
fal STOPS and is reported); no list call is planned (every switch acts after the cached list); if one becomes necessary it is
allowed only at <= $0.15 per build logged (hard cap $0.20), in v18/llm_ledger.jsonl.

## 0. Facts (read before planning, $0)
- r25: the camera fitter cannot tell UC's and Robarts' front from their back (margins 0.018 / 0.004: symmetric facades), so the
  2b nudge never acted. 2b disagreements already found: UC photo aspect 32% lower than the sheet front; UC left pavilion peak
  x 0.18 vs 0.12; Robarts one central peak vs the sheet's two towers.
- Colour by eye (renders of A, sheets): UC is dark grey with blotches of the "dark stone base" material and rust specks, no
  window pattern; the sheet is a lighter warm grey-brown with clear arched windows and trim courses; the real building is
  sandstone. Cathedral: big brown blotches where "stone trim and base" (named smooth_sandstone, picked packed_mud) takes the
  shaded tan pixels. St James' "sandstone wall" is packed_mud (named sandstone; r23 B1 predicted the switch).
- r25 lesson: photo pixels are dull (UC photo median Lab 45/2/11, V0 sheet 46/0/7, S sheet 60/4/20); any measure that compares
  LIGHTNESS with the photo prefers the dark V0 sheet, against the by-eye verdict (S, sandstone). Shading and exposure change
  lightness and (in Lab) chroma together; the chromaticity of linear RGB, r = R/(R+G+B), g = G/(R+G+B), does not change with
  a shading factor. Computed so far on UC only: hue angle photo 79 deg, V0 87, S 78 (S closer); St James and cathedral not
  computed yet (they are the out-of-sample checks of section 2a).
- Detail (valid19 detail = Pearson r of L* model vs drawing, the minimum over views): UC 0.233 (right view), Mississauga 0.320
  (top), cathedral 0.355 (top), Robarts 0.549 (right). By eye the models carry no drawn pattern: each material is one block
  everywhere, so windows, string courses and shadows drawn on the sheet are lost unless a listed feature was recessed. r23 B
  (colour from the drawing, smoothed) lowered detail; r24 frame shapes gave +0.002 detail but looked better on some builds.
- mat19 face_samples already gives each surface block its drawn Lab (shading-flattened): the pattern is available at colour time.

## 1. Shape: front/back tie-break + the r25 nudge (switch `N26_PHOTO`, module v26/photo26.py)
Tie-break, only when the cam25 fit is ambiguous AND its runner-up (best IoU more than 15 deg away) lies within 30 deg of the
fitted az + 180 (a front/back flip). Three general cues vote FRONT, BACK or abstain:
- T1 provenance: the photo is the very image the sheet was drawn from (new19 SUBJ input = photo25 photo path), and the sheet
  prompt draws the FRONT panel as the photo's view -> FRONT. Another photo (St James' daylight photo) -> abstain.
- T2 appearance: structure map = gradient magnitude of L* (Gaussian sigma 1 px) inside the cutout, cropped to the bbox and
  resized to 96 x 48; NCC of the photo's map with the front panel's and with the back panel's (as drawn). Difference >= +0.03
  -> FRONT, <= -0.03 -> BACK, else abstain.
- T3 entrance: the cached list's F features whose kind or name contains door / entrance / portal / porch, counted on the front
  vs the back panel: more on the front -> FRONT, more on the back -> BACK, equal -> abstain.
Resolved to FRONT when FRONT votes >= 2 and BACK votes = 0 (BACK likewise, az flipped by 180); else the fit stays ambiguous.
A resolved fit counts as USED (IoU >= 0.70 still required) for 2b, for the colour measure and for N26_CHR.
Nudge (the r25 2b rules unchanged, shape25.compare on the resolved fit; ELIGIBLE = comparable + front axis + near-frontal + a
disagreement), corrections applied after the cached list is read, caps as r25:
- (a) aspect disagreement: a0 <- a0 / k, k = clip(photo aspect / sheet aspect, 0.85, 1.15) (height scales by k, footprint kept).
- (b) a matched peak with |dx| > 0.06: one monotone piecewise-linear x map through (0,0), (1,1) and (sheet x -> sheet x +
  clip(dx, +-0.06)) per such peak (an anchor that breaks monotonicity is dropped), applied to the front and back panels' rgb /
  mask / holes (back mirrored) when they are loaded, and to the x of the list's mass and feature boxes on the front and back
  panels. The top plan is not warped (its orientation is only voted later); the hull follows the front/back.
- (c) hull cut: front and back silhouettes (object frame) lose the cells above the photo skyline in each of the 64 bins where
  the photo column reaches down >= 30% of the height and is not a veg column, the cut capped at 15% of the height. Never adds.

## 2. Colour (module v26/colour26.py)
### 2a. Measure chroma26 (pre-registered here and in the docstring; calibrated BEFORE it judges anything)
Pixels -> linear RGB -> chromaticity (r, g); dropped: luminance Y < 0.03 (ink, deep shadow) or > 0.95 (clipped), and photo
vegetation (photo25.veg). Photo = the accepted v2 mask eroded 2 px. Sheet = the kept elevations' object pixels (front/right/back,
eroded 2 px). k-means 12 on each side (seed 0, 20,000 samples); m1 = median over photo pixels of the distance to the nearest
other-side centre, m2 the reverse; chroma26 = 100 x (m1 + m2) / 2, lower = better. Model mode (after a build, USED fits only):
the model's flat render at the fitted camera (colour25.model_view, baked side/top colours, no shading) inside the photo mask
vs the photo mask pixels, same formula.
Calibration on the r24 sheets (by-eye verdicts of r24): PASS needs all three: UC_S < 0.95 x UC_V0; st_james_S >= 0.95 x
st_james_V0 (S not better); |cathedral V0 - cathedral S| <= 0.15 x their mean. FAIL -> chroma26 is reported only and the
colour switches are judged by eye with the valid19 colour guard.
### 2b. Colour switches
- `N26_B1`: r23 rule B1 alone (named block also taken when its a*b* is within 12 of the listed colour and it is LIGHTER by at
  most 25 L*; the drawing only darkens). Predicted: St James wall packed_mud -> sandstone, UC trim -> sandstone.
- `N26_LIT`: lit-face lightness. A material's listed colour, before the block is picked, takes the median L* of the lit half
  (L* >= median) of its own drawn pixels (ink L* < 15 dropped) when that is lighter; a*, b* scale by the same factor (cap 1.5)
  so chromaticity is kept. Rationale: the drawn and listed colours read shading as albedo (UC too dark by eye).
- `N26_CHR`: photo chromaticity (only for a USED or tie-broken fit). A material owns the overlap pixels of its block (and its
  slab/stairs/wall forms), >= 200 needed (r25 PHOTOCOL ownership); target = median (r, g) of its lit-half pixels (veg dropped).
  If the target is more than 0.012 from the listed colour's (r, g), the listed colour moves 70% of the way in (r, g) at its own
  luminance; the block is then picked as usual (same kind, never two materials on one block). Targets computed once from
  base A (cache v26/cache/chr_<s>.json), so the build itself never reads the photo.

## 3. Detail (module v26/detail26.py)
- `N26_SHADE`: drawn shade within a material. After mat19 assigns each surface block a material, its drawn L* (face_samples
  mean) is compared with the median drawn L* of that material's shown blocks: <= -12 -> DARK tier, >= +12 -> LIGHT tier. A tier
  needs company: kept only where at least 2 of the block's 6 face neighbours are surface blocks of the same tier (no single
  specks). Tier blocks: for the material's block b, the block of the same kind, not used by another material, with a*b* within
  10 of b and L* closest to b's L* -12 (dark) / +12 (light) among those 6 to 25 L* away; none -> no tier. Effect: windows,
  string courses, recesses and drawn shadows become a darker variant of the same stone, light trim a lighter one.
- `N24_FRAME=1 N24_F2=1` (round 24 frame shapes) re-tested on the new base, judged by eye (its score gain was +0.002).
- Proposed, not in this round unless the above leave time: window-grid regularisation (snap recessed windows to the drawn grid),
  string courses / cornices from long drawn horizontal bands, pilasters / buttresses from vertical light bands, crenellation on
  flat-roof parapets, roof ridge and dormer detail.

## 4. Order of work
1. Docstrings with the rules above (photo26, colour26, detail26) BEFORE any number. 2. chroma26 calibration (sheets). 3. Tie-break
report on base A (fits + cues). 4. Cycles: each switch alone vs A (PHOTO, B1, LIT, CHR, SHADE, FRAME), then the shippable ones
combined. Every cycle rebuilds all builds (cycle25.sh: 8 small/regression + 5 large incl. cathedral). 5. Score (valid19, cam25
photo IoU, chroma26 model), renders photo | base | best, facade crops, overview. 6. Export the best (.litematic, N24_STATE=1).

## 5. Success criteria (fixed now)
- N26_PHOTO: on each nudged build, photo IoU (cam25, own fit) up >= 0.02; valid19 outline not lower than A by > 0.03 (the
  nudge moves away from the sheet by design), other checks not lower by > 0.02; by eye not worse; builds not nudged unchanged.
- Colour switch: valid19 colour not lower than A by > 0.02 on any build; chroma26 model score (if calibrated) lower by >= 5% on
  >= 2 scored builds and higher by > 5% on none; by eye better on >= 3 of the 5 large builds and not worse on the small ones.
- N26_SHADE: detail +0.03 on >= 2 of UC / Mississauga / cathedral / Robarts, no detail drop > 0.02 anywhere, valid19 colour not
  lower by > 0.02; by eye windows and courses read and not blotchier on >= 3 of 5.
- FRAME: by eye better on >= 3 of 5 large builds, no check lower by > 0.02.
- Combined: the passing switches together; each single gain must survive (at least half of it) or the best subset by eye ships.

## 6. Stopping rule
No stacking before each switch is tested alone; a switch that fails its criteria is written down as tried and dropped, no
retuning of thresholds and no third variant. A detector-only result ships as a report. A step needing fal or a list call over
the cap stops and is reported. chroma26 failing calibration does not stop the round (by eye decides colour, as planned).

## 7. Amendment v2 of the tie-break (2026-12-09 21:48, POST-HOC, flagged)
v1 result on base A: UC runner-up az 160 (fit 18) is 38 deg from az + 180 -> "no flip"; Robarts runner-up az 15 (fit 348) is
the left/right mirror of a near-frontal view, not a front/back flip. Neither was resolved, although for UC all three cues voted
FRONT. v2 makes the ambiguity test axis-based like the r25 comparability rule: runner-up on the SAME panel axis (within 20 deg)
-> the ambiguity cannot change the compared panel -> used ("same axis"); fit on the front axis and runner-up on the back axis
(or the reverse) -> front/back flip, cues decide; else ambiguous. Written after seeing the runner-up azimuths (not blind); it
changes logic, not a threshold; no further variant. Note: on Robarts the appearance cue T2 votes BACK (T1, T3 FRONT).

## 8. Amendment (2026-12-09 22:01): N26_WIN dropped before building, N26_WINC added (pre-registered, before any WINC build)
N26_WIN (windows detected on the drawing as extra features; rules in detail26.py) was dry-run as a detector only: UC 0 and the
cathedral 0 new windows, because every drawn window there overlaps a LISTED window. feat17 already has those windows and
rejects them as "flat" (re-measured drawing contrast < MIN_CONTRAST 15 dE on the shading-flattened drawing; UC 35 of 64
features). So the missing windows are a contrast-threshold problem, not a listing problem. N26_WINC: feat17.MIN_CONTRAST
15 -> 8 (all kinds); success criteria as N26_SHADE (detail) plus by eye: windows read and no new blotches.
