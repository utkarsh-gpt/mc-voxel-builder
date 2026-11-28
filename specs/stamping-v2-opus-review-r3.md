# Review: scale precedence and gable/balcony templates

Both changes are worth keeping, but each needs fixes before commit. The scale change has one real bug: width is divided by the wrong mesh extent. Its feature floor also has no limit on how far it can push the scale. The gable and balcony templates are only loosely tied to the part they build, so they can end up on the wrong wall or the wrong part of a tower.

## S1: Precedence and the minimum-feature floor
- **The precedence order is right**: explicit > Haiku > default, then the floor, then the ceiling.
- **Width bug.** `size_estimate.width_m` is the visible front width, but `load_scale` divides it by `H = max(x, z)`. By the time `load_scale` runs, the mesh is already rotated and flipped so the facade is on +z, which means front width is `mesh_ext[0]` (x). The floor has the same problem: `f` is a fraction of the photo's front span, so it should use `X = mesh_ext[0]`. With max(x,z), any subject deeper than it is wide gets too small a scale.
- **Which parts the floor should apply to.** Only shafts with roughly constant width: minaret, turret, shaft, tower, belfry. Spires, masts, antennas, needles, columns and chimneys should be left out. Their photo box measures the base or a speck, and one 1% box gives `need = 200/X`, which drives the whole model straight to the ceiling. Spires can taper to 1 block at the tip; that is normal.
- **Outlier guards:**
  - Clamp `f` to at least 0.04, not 0.01.
  - Never let the floor raise the scale by more than 2× its pre-floor value. If more is needed, record `+min_feature_capped`.
  - Skip any box narrower than 0.02 of the photo, which is likely a mislabelled feature.

## S2: The ceiling
- **Use volume, not two lengths.** Two separate 128 limits can't tell a slim 128-high tower (cheap) from a 128×128×128 block (≈2.1M filled cells). `write_alias` builds a Python dict per occupied cell, and that per-cell cost is what drives RSS. I recommend keeping 128 as a per-axis limit and adding `SCALE_MAX_CELLS` (≈1.5M, configurable by env) on `s³·X·V·Z`.
- **`bpm` is ignored.** `run` multiplies by `bpm` after `load_scale`, so `--bpm 2` doubles the ceiling and the 2-block floor. Pass `bpm` in and apply both limits in blocks.
- **Explicit scale.** The soft ceiling should not override it. Add a hard limit, about 2× the soft one, that does clamp an explicit scale, with branch `explicit+hard_ceiling` and a log warning. Memory safety comes first.

## S3: How far to trust Haiku's size estimate
- **Below 0.4 confidence, ignore it** and use the default rule. Record the branch as `haiku_low_conf`.
- **Prefer height.** Storey and door cues are vertical, while width is distorted by perspective in 3/4 views.
- **Cross-check when both are given.** Compute `s_h = h/V` and `s_w = w/X`.
  - If they are within 1.5× of each other, use `s_h`.
  - Otherwise use whichever is closer to the default-rule scale, and log the conflict.
  - Reason: the mesh often loses a thin antenna, which makes `h/V` too large.
- **Use width alone only for subjects wider than they are tall** (V < 0.6 X) or when there is no height.

## T1: Gable
1. **It isn't tied to its part.** `top` is the column-wise silhouette across every depth, so the widest flat run can be a flat roof, a tower top behind the facade, or the full length of a long side wall. Limit the search to the a-range of the gable's (or its parent's) `photo_box`, mapped the same way the balcony maps `xfrac`. Also require `S[a, top]` to be within 2 of the wall plane, so the top belongs to the face wall and not to something set back.
2. **It can fire on all four faces.** If the part has no `face`, `faces_of` returns all four, which gives a cardboard pyramid. Allow at most one pair of opposite faces. With no face given, pick the pair with the shorter flat run, since gable ends are the short sides. Mirror to the opposite face only when symmetry is bilateral.
3. **The `mesh_has_gable` test can't trigger.** A run that is flat within ±1 is never peaked by construction, and the test only looks 2 columns past each end. Instead, test whether the mesh rows above `base` within the run already hold more than about 30% of the triangle.
4. **Two blocks thick reads as a false front from the side.** Extrude the triangle back through the mass's depth at the base row, i.e. while `F.V[a, base, n]` is set, with a cap of `w`. That makes a real roof prism, which the "stamps may add geometry" rule allows. Put the coping on the top cell of each depth column. Also cap the height at about `0.6·w`, in case a run stays wide even after the part bounds.

## T2: Balcony
1. **Shaft vs pod.** If some row in the band already has a component at least 1.5× the shaft's median slice, the mesh already has the gallery. In that case add only the railing on top of that pod row, not a new ring.
   - When building a new ring, the shaft must continue at least 3 rows above it; reject rows near the slice's top, so the ring never lands on a spire tip.
   - The ring also needs 2 empty rows of headroom above it.
2. **Standalone towers find no shaft.** The test `sz ≤ 0.35·fa` fails for a straight standalone tower or minaret, where the slice is the whole footprint. Also accept a component when the subject is tall overall (V ≥ 2·max(W,D)), or when the part's parent is a tower mass.
3. **Ring shape.** Dilating with the default cross leaves corner gaps around square shafts. Use a full 3×3 structuring element.
   - With r=1, the railing covers every ring cell, so there is no walkway and it reads as a solid band. Use r=2 whenever the slice is at least 3 cells across: inner ring as top slabs, wall posts on the outer edge.
   - Add upside-down stairs (corbels, facing inward) under the outer ring at y−1. That way a 2-wide slab ring doesn't float.
4. **`count` is ambiguous.** It is treated as a number of shafts, but for a minaret it usually means tiers. Use it as shafts only if at least that many matching shafts exist at the same row; otherwise space that many tiers evenly through the band on the chosen shaft.

## Code changes, most important first
1. In `load_scale`, use `X = mesh_ext[0]` for `width_m` and for the floor's `f·X`; keep `max(x,z)` only for the footprint ceiling.
2. In `thinnest_part`, keep only constant-width shafts (drop spire, mast, antenna, needle, column, chimney), clamp `f ≥ 0.04`, and limit the floor's increase to 2×.
3. Replace the two 1D ceilings with per-axis 128 plus a `SCALE_MAX_CELLS` volume cap. Pass `bpm` into `load_scale`. Add a hard ceiling that also applies to explicit scale, and log when it does.
4. Haiku trust: ignore confidence below 0.4, cross-check `s_h` against `s_w`, and record the branch and the conflict.
5. In `gable`, limit the search to the part or parent `photo_box` a-range and to tops near the wall plane. Allow at most one opposite-face pair, defaulting to the short sides.
6. In `gable`, replace the dead `mesh_has_gable` test with an occupancy test, extrude the triangle through the mass's depth, and cap the height at `0.6·w`.
7. In `balcony`, add the existing-pod rail-only path, require shaft above and headroom, and accept standalone towers.
8. In `balcony`, use a full 3×3 structuring element, r=2 with slab walkway, rail and corbel stairs, and treat `count` as tiers when only one shaft is found.
