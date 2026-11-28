# Stamping v2 review (3cae4a3..acc0ae5): verdicts on Q1–Q9

All the measurements below are the ones you gave me. I didn't re-run the pipeline. The `*_autocfg.json` and `*_parts.json` files for wizard and rapunzel in the working tree are the older pre-v2 versions: they have no `classes`, `part_of` or `material`. So I couldn't check those two subjects' part materials against files on disk (see Bug 1).

---

## Q1: Greedy first-come claim vs Hungarian matching

**Verdict:** Switch to Hungarian (optimal assignment). Keep the two phases: big boxes first, then tiny boxes into whatever capacity is left.

**Implementation** (`stamp_v2.stamp`, replacing the `for sc, i, pid in sorted(pairs…)` loop):
- Each opening part becomes `cap[p] = ceil(1.25·count)` slot columns. Slot k pays `+0.5` cost when `k ≥ count`, so the 25% overflow is only used when it's actually needed.
- Add one "unclaimed" column per detection, with cost `-CLAIM_MIN` (= 0.5).
- Cost for a detection and a slot is `-compat(o,p)`. Incompatible pairs (`None`, or score `< CLAIM_MIN`) cost `1e6`. Add `1e-6·i` to break ties deterministically.
- Phase A: run `scipy.optimize.linear_sum_assignment` over the non-tiny detections.
- Phase B: run it again over the tiny boxes (≤ 2 cells), with only the slots still free.
- Then run the existing size-outlier pass.
- Have the mirror and row-fill steps decrement the same slot pool (Bug 3).

---

## Q2: Guarding the ±2 wall flatten on curved masses

**Verdict:** Don't flatten curved patches to one plane, and don't fall back to the legacy cut. Stamp them against a per-column reference depth, which fits vertical cylinders and polygonal towers. Use legacy only when the patch is curved vertically as well (domes, spires).

**Implementation** (`Stamper.stamp_opening`):
1. **Planar test:** `near = |P − ref| ≤ 1` (down from 2) must cover at least 80% of the live patch cells. If it passes, flatten as now, but only cells with `|P − ref| ≤ 1`.
2. **Otherwise the cylinder path:**
   - `ref_a = median_b S[a, pb0:pb1]` for each column a.
   - Each column must be vertically straight: `|S[a,b] − ref_a| ≤ 1` for at least 80% of its cells.
   - Across the stencil, the spread of `ref_a` must be ≤ 3. If it isn't, shrink the stencil by 2 around the centre column (the face-normal one) until it fits (minimum width 1).
   - Cut depth d is relative to `ref_a`, and flattening stays per column within ±1.
3. **Otherwise** (fails both tests): if the part is listed, use the legacy cut; if not, drop it. Count the shrinks in `rep["curved_shrunk"]`.
4. With this rule, the 7 legacy cuts should mostly become owned template stamps.

---

## Q3: LOD threshold for switching lancet/rect to a 1-wide slot

**Verdict:** Never stamp a width of exactly 2 for a pointed type. The pointed head needs at least 3×5.

**Implementation** (`stamp_templates.lancet` / `belfry`, after the Q8 sizing):
- Pointed when `w ≥ 3 and h ≥ 5`. A 3-wide head uses 1 row, which leaves at least 4 rows of shaft.
- `w == 2`: widen to 3 if the 3-wide patch has wall behind every cell and isn't owned. Otherwise narrow to 1.
- `h < 5` or a final `w == 1` becomes a slot.
- Rect may stay 2 wide.
- Mullion: unchanged (odd `w ≥ 5`).

---

## Q4: Chroma penalty constants (colour_albedo and block_ok)

**Verdict:** Keep the form of the penalty. Make the slack depend on the material's class, add a hue term, and apply the penalty to leftover clusters too. At the moment only part materials pay it, which hands the shaft to the unpenalised brown leftover cluster on Rapunzel. Tighten the hue window in `block_ok`.

**Implementation:**
- **colour_albedo:**
  - `dist_i += 1.5·max(0, |Ct − Cb| − s_i)`, with `s_i = 8` when the class is neutral and `12` when it is warm or chromatic.
  - For warm or chromatic part materials, when `Ct ≥ 10 and Cb ≥ 10`: `+ 0.3·max(0, Δh − 20°)`.
  - Leftover (non-part) clusters pay the same chroma term with `s = 12`, plus a flat `+6` "unnamed tax" whenever part materials exist.
- **block_ok:**
  - Neutral: `C ≤ rec.C[1] + 3`. The `max(10, …)` floor never takes effect with this lexicon, so drop it.
  - Warm/chromatic: `C ≥ max(6, rec.C[0] − 3)` and hue inside `rec.hue ± 8`. That matches `fits()`; ±12 on top of the lexicon's 48°-wide windows lets limestone pick orange terracotta.
- **Lexicon:** `grey_stone.C` goes from `[0, 13]` to `[0, 10]`. 13 overlaps earth (C ≥ 5) and limestone (C ≥ 8), and that overlap feeds the Wizard bleed.

---

## Q5: Flying-buttress profile detection (step_profile)

**Verdict:** The fixed 3-row plinth skip and the median window are fragile. Window recesses end `b_step` too early, and the skip doesn't scale. Detect the plinth instead, use the most common depth (mode), and tolerate gaps.

**Implementation** (`Stamper.step_profile`):
- Read the profile from the surface as it was before any openings were stamped. Cache `S0 = F.surf()` at the start of `stamp()`.
- `n_out = mode(p[b_lo : b_lo + (b_hi − b_lo)//3])`, ignoring −1.
- Plinth: from `b_lo`, skip rows while `p[b] ≥ n_out + 1`, at most `max(2, 0.08·(b_hi − b_lo))` rows.
- `b_step` is the last b where `p[b] ≥ n_out − 1`. Allow runs of up to 3 rows below that (recesses) before the step ends.
- `n_in = mode(p[b_step+2 : b_step+2+max(6, (b_hi − b_lo)//3)])`.
- Accept when `n_out − n_in ≥ max(3, round(0.03·H))` and `b_step − b_lo ≥ max(4, 0.15·(b_hi − b_lo))`.

---

## Q6: Belfry on_tower rule

**Verdict:** The single global threshold fails in two ways. On single-tower subjects (wizard, rapunzel) every column is the tower, so nothing counts as "on tower". On facades, gables trip it. Replace it with a local prominence test plus a tower-subject test.

**Implementation** (per detection, in `stamp()`):
- **`on_tower` is true if (a) or (b) holds:**
  - **(a) Prominence:** the run of contiguous columns containing the opening, with `top[a] ≥ b0 + h + 3`, has width in `[w + 2, 0.45·A]`, and `col_top ≥ b_lo + 1.12·(b_wall − b_lo)`.
  - **(b) Tower subject:** `H ≥ 2.0 · max(W, D)`.
- **In both cases**, the opening must also sit high on its column: `b0 ≥ b_lo + 0.55·(col_top − b_lo)`.

---

## Q7: "Hue-similar cluster = shading of a named material" rule

**Verdict:** "Same hue at any L" is too loose: dark wood next to tan stone gets merged, or survives for the wrong reason. Shading keeps the hue and the C/L ratio roughly constant, so test those. Also require spatial evidence from the photo.

**Implementation** (`auto_cfg._same_material_lit`):
- **Chromatic** (both C ≥ 9): `Δh < 15°` and `|C1/L1 − C2/L2| ≤ 0.12` and `|L1 − L2| ≤ 35`.
- **Neutral** (both C < 9): `|L1 − L2| ≤ 35`. Replace the dE < 30 test; dE00 compresses L.
- **Spatial evidence** (in `_merge_part_materials`): drop the cluster only if at least 50% of its photo pixels fall inside the matching part's `photo_box`. Without a box, accept on colour alone.

---

## Q8: Crisper windows when detections are about 2×2

**Verdict:** Size openings from the bay rhythm, not from the detected box. Detections only supply the centre and the count.

**Implementation** (new `size_row()` in stamp_v2, called per (part, face, row band) after the row snap):
1. **Bay period:** `per` = median centre spacing of the row when it has 3 or more openings. Otherwise use `face_span_of_wall / layout.per_row` if the layout is given. Otherwise there's no period.
2. **Width:** `w* = largest odd ≤ per − 2`, capped at `max(3, round(1.6 · median_det_w))`. With no period, `w* = 3` if the median detected width is ≥ 2 and the patch fits, else 1. Minimum width is 3 for lancet and belfry when `per ≥ 5`. Never 2.
3. **Height:** `h* = max(median_det_h, 2·w* + 1)` for lancet/belfry, or `w*` for rect. Cap it at the space below the next row up (or `b_wall − 1`), less 1.
4. **Positions:** `a0_k = round(c_first + k·per − w*/2)`, the shared row grid, so spacing stays regular.
5. **Count:** when a row has more than `ceil(1.25 · per_row)` openings, drop the lowest-scoring ones.

On the cathedral this turns the 35 slots into 3×7 pointed lancets wherever the bay period is at least 5.

---

## Q9: General fix for Rapunzel (named wall loses) and Wizard (ground bleeds onto walls)

**Verdict:** Three general rules: shading-tolerant distance for part materials, a per-level cap on leftover clusters, and a level prior taken from the parts list.

**Implementation** (colour_albedo, after the Q4 penalties):
1. **Shading tolerance:** for part materials, the distance weights the L axis by 0.5: `‖(0.5·ΔL, Δa, Δb)‖`. Leftover clusters keep weight 1. The darker shaft voxels then follow hue and chroma back to the named limestone.
2. **Level prior:**
   - Each part material's allowed height band is the union of its parts' `PL.level_of` bands, ±0.08.
   - Outside the band, add `+20` for wall roles and `+1e3` for ground and roof roles, except where `upn ≥ 0.5` (top surfaces).
   - Ground roles also pay `+1e3` on vertical faces (`|upn| < 0.3`) above `y_lo + hf_hi·H`.
   - This keeps the mound's earth off the grey shaft.
3. **Leftover cap per level band:** in each band that belongs to a named mass material, a leftover cluster may hold at most 35% of the band's surface voxels. The excess goes to that band's named material, starting with the voxels where the switch costs the least (`dist_named − dist_leftover`).
4. **Global cap:** also enforce the existing `max_share` (0.12) for leftovers in colour_albedo itself. Right now only `palette_generic` applies it.

---

## Bugs and design deviations

1. **The auto_cfg cache is never invalidated.** `auto_cfg.build()` returns any existing non-partial record without rebuilding. Adding or changing a v2 parts list therefore silently runs with no part materials. The wizard and rapunzel autocfg files in the working tree have no `classes` or `part_of`. Fix: store a `parts_hash` (sha1 of the parts JSON plus the lexicon) and rebuild when it differs.
2. **Dark speckle on the v2 cathedral walls.** About 40 dark blobs are visible on the walls and towers in `cathedral_side_by_side.png`. They aren't glass (stray glass is 0). The likely sources are `pm_roof_slate` on up-facing ledges (the roof prior only blocks `upn < 0.1`) or `window_dark` on dark neutral voxels. Fix:
   - Roof materials only where `y ≥ b_wall − 2` or on connected components of 20 or more voxels.
   - Despeckle: any part-material component under 6 voxels, with at least 70% of its neighbours in another material, takes the majority material.
   - Add an audit count of deepslate-family blocks on cells that aren't roof.
3. **Mirror ignores the cap.** The symmetry pass adds openings without checking `used[pid] < cap[pid]`, so the `ceil(1.25·count)` limit the spec states can be exceeded. Row-fill checks it; mirror doesn't.
4. **Legacy cuts use the unmerged box.** `_merge_dets` keeps only the larger box's `orig`. The legacy cut and the `part_checks` for merged detections then use that smaller, unmerged rectangle. Rebuild `orig["rect"]` from the merged a0/b0/w/h.
5. **Per-subject tables still active (breaks the "general rules only" constraint).** `mc_map.STRICT`, `PREFER_SUBJ`, `ACCENT_ALL` and `run_combined`'s `{"cottage_v2": …}` weights still apply per subject. The cathedral's `STRICT["cathedral"]` is unioned with the v2 `strict` set, so its v2 result isn't purely the product of general rules. Gate these tables off when `rec["classes"]` is present.

Minor: in `write_alias`, `omat[m]` is incremented even when `m` is `None`, which produces a `"None"` key in `owned_materials`.
