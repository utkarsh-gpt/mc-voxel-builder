# Stamping v2: part materials + block-native templates

Status: implemented on `feature-detect` (Nov 27 2026). Design notes: DESIGN.md (stamping redesign).
Old stamper kept: `STAMP_V1=1` (or a subject with no parts list) runs `stamp_generic.stamp` as before.

## Parts list v2 (`parts_list.py`, steps 1-2)
Each part may now carry:
- `type` from a closed vocabulary (`parts_list.TYPES`: `opening.lancet`, `opening.rose`, `portal`, `belfry_opening`,
  `flying_buttress`, `buttress`, `parapet.battlement`, `roof.gable`, `spire`, ...). v1 lists get a type inferred from the
  id / notes (`infer_type`).
- `level` (ground / lower / middle / upper / top / all), `layout` ({pattern, rows, per_row, lights, symmetric}).
- `material` {name, hex, confidence}: colour lives here and only here (still never in notes).
- `photo_box` [x0, y0, x1, y1] (image fractions) for measuring the part's colour in the photo.
- "each side" / "both sides" in where/notes means right + left.

## Material colours (`materials.py`, `materials_lexicon.json`)
`reconcile(name, named_hex, measured_hex)`: the lexicon fixes the chroma class, L range and hue window of a named
material; the photo measurement (lit half of the masked pixels in `photo_box`) wins when it fits, otherwise the named
hue/chroma are kept with the measured L. Slate stays neutral grey even if the photo cluster reads tan.
`auto_cfg` turns part materials into `pm_<role>_<lexkey>` materials (hint_only bases, `strict`, `classes`, `families`,
`prefer`, `part_materials`, `part_of`); photo clusters they explain (dE00 <= 15 or same hue = lighting) are dropped, the
rest stay as capped accents. Materials named only by openings (door wood, window glass) are not colour zones.
Guards downstream: `palette_generic` prior `slope` (a named roof never takes a vertical face), `colour_albedo` clamps
fitted bases into the class and penalises chroma mismatch, `mc_map` rejects blocks outside the class (`block_ok`) and
keeps strict materials in their lexicon families, `shade_gradient` ladders stay inside those families.

auto_cfg fixes folded in: the rembg mask is loaded by path (`.convert()` dropped the filename, the white floor leaked in),
green is hue 95-170 (sandstone h 68-81 was "foliage"), a low sloped cluster can be the roof, a distinct sizeable 6th/7th
cluster is no longer dropped.

## Stamping (`stamp_templates.py`, `stamp_v2.py`)
1. detector boxes -> face coordinates, overlaps merged, a doorway split by a trumeau re-joined
2. greedy match to opening parts (type / level / size score; belfries only on tower columns; cap ceil(count x 1.25));
   size outliers unclaimed; unclaimed boxes kept only if >= 2x2, <= 24 cells and ring dE >= 12 or arched (else speckle)
3. rows: shared size and sill, regular gaps filled; right/left mirrored when one side has < 50% of the other
4. stencil per type with LOD fallbacks (see the module docstring); patch flattened to the local plane (+-2), recess
   depth 2-3 behind it, FILL 1 backing; curved patches keep the old depth-1 cut for listed parts only
5. proud/outline: flying buttresses on the aisle/clerestory step (pier + 45 degree arm, stairs on top, pinnacle), stepped
   buttress piers between bays, battlements / balustrades on flat plateau rims
6. ownership {cell: part}: `run_combined.write_alias` gives owned cells one clean material colour (an opening's
   stonework = its parent's / the wall's material), `mc_features` keeps their template shapes, `mc_map` uses role plain
   with no accent dither, `shade_gradient` skips them. `mc_map.feature_pass` builds template windows from `glass_cells`
   only (no hood / sill / arch stairs) and template doors at the innermost archivolt.
7. per-part checks on the final blocks (`report["part_checks"]`): cut cells air/glass/door, added cells solid, >= 0.85.

Tests: `python -m pytest pipeline/tests/test_stamping_v2.py -q`.

## Late rules (validation round 2)

- `parts_list.infer_type` reads only `notes` (the `where` text names neighbouring parts) and never
  infers an opening type for a part whose `built_as` lacks `set_back`/`open` (a proud ornament is not a hole).
- `materials.lookup`: colour words steer stone class — a warm word (tan, sandy, honey, buff, ochre, ...)
  turns `grey_stone` into `limestone`; a grey word turns `limestone`/sandstone into `grey_stone`.
- Detections of 1–2 cells are claimable only with contrast evidence (ring dE ≥ 8 or an arch), and are
  matched after every larger box (they only fill remaining capacity); the size-outlier median ignores them.
- With part materials present, the free dark-grey `window_dark` slot only takes dark *neutral* voxels
  (C < 10); dark warm patches are shaded masonry and stay with the wall material.

## Opus review round (see stamping-v2-opus-review.md)

Implemented:
- Q1 optimal assignment (`stamp_v2._assign`, scipy `linear_sum_assignment`), two phases (big, then 1–2 cell boxes), overflow slots past `count` cost +0.5; mirror pass respects the cap.
- Q2 planar test at ±1 covering ≥ 80%; else per-column reference depth (vertical cylinders / polygonal towers, spread ≤ 3); else legacy (listed) / drop (unlisted).
- Q3 pointed heads need ≥ 3×5; a 2-wide pointed type becomes a 1-wide slot (after Q8 sizing it is widened to 3 when the bay allows).
- Q4 named-material chroma slack 8 (neutral) / 12 (warm, chromatic) plus a hue term 0.3·max(0, Δh−20°); leftover clusters pay the chroma term and +6; `block_ok` neutral C ≤ Cmax+3, chromatic C ≥ max(6, Cmin−3), hue ±8; lexicon grey_stone C ≤ 10.
- Q5 flying-buttress profile from the pre-cut surface, mode depths, detected plinth, recess-tolerant step, scale-aware acceptance.
- Q6 belfry: local prominence run (w+2 … 0.45·A) above the wall top, or a tower subject (H ≥ 2·max(W, D)); opening in the upper 45% of its column.
- Q7 shading = same hue (< 15°) and C/L within 0.12 and |ΔL| ≤ 35; neutral: |ΔL| ≤ 35. (Spatial photo_box evidence not yet implemented.)
- Q8 `size_row`: width from the bay period (largest odd ≤ period−2, capped at max(3, 1.6·median w)), height ≥ 2w+1 for pointed types, centres snapped to the row grid.
- Q9 named materials use an L-weight of 0.5; level bands from the parts list (+20 wall, +1e3 ground/roof outside the band except on top faces; ground never on vertical faces above its band); leftover clusters capped at max_share overall and 35% per 10%-height slab.
- Bugs: autocfg cache keyed by a parts+lexicon hash; despeckle of small named-material components (< 6, roofs < 20) inside another material; merged detections carry the merged rectangle to legacy cuts; per-subject hand tables (STRICT, ACCENT_ALL, WARM, PREFER_SUBJ, shade weights) are off when the parts list is v2; no "None" owned material.

Parts list prompt / parsing (from the live Haiku diff): one dominant material per part, colour word first; ground/mound listed as a plinth; side features on both flanks; walls/roofs are outline; corbels are not buttresses; doorways are door/portal. `_parse` closes a reply that lost its final brace(s). `materials.lookup` reads the head noun (text before "with/and/,") and prefers the alias at its end; a chromatic colour word turns a neutral stone/slate into "painted". A symmetric ("bilateral"/"near") subject's one-flank feature is given both flanks.

Deviations from the Opus verdicts found in validation:
- Q7: Opus's C/L-ratio test kept the cathedral's deep sandstone shadows as fake brown materials (leftovers took ~40% of the
  model). Added: same hue (< 15°), darker and not more saturated (C ≤ Cnamed + 3) also counts as shading.
- Q2/Q8: the planar / per-column tests read only the stencil's own columns (a buttress beside a window is not curvature), and
  `size_row` only grows a window over straight wall (no aisle step inside the box); two detections snapped to one bay are deduplicated.
- Bilateral flank completion doubles the part count (Haiku counts what one flank shows).

## Round 3: Haiku scale estimate, gable and balcony templates (see stamping-v2-opus-review-r3.md)
### Scale (`shape_fit.load_scale`, 1 block = 1 m at bpm 1)
The parts list (step 1) now also returns `size_estimate {height_m, width_m, depth_m?, cues, confidence}` read from scale
cues (doors 2-2.5 m, storeys 3-4 m, people 1.7 m, cars 4.5 m; the known size for a famous landmark). `parts_list.size_estimate`
checks it (0.5-2000 m, confidence clamped, default 0.3). The scale is chosen in this order:
1. `art/final/meta/NAME_scale.json {"length_m"}` (the frontend's length_m arrives here) -> `explicit`. Only the hard
   ceiling clamps it (`explicit+hard_ceiling`).
2. Haiku estimate with confidence >= 0.4. Height is preferred (s_h = h/V). If width is also given and s_w = w/X (X = front
   width = mesh x) differs from s_h by more than 1.5x, the one nearer the default rule wins (`+conflict`). Width alone is
   used only when V < 0.6 X.
3. The default rule (`default_40w` / `cap_64h` / `floor_24h`). An estimate under 0.4 confidence falls here (`+haiku_low_conf`).
Then, for branches 2 and 3:
- **Minimum-feature floor.** The thinnest constant-width shaft must be >= `SCALE_MIN_FEATURE` (2) blocks wide.
  - Candidates are type tower, or a mass named or described as a minaret, turret, shaft, tower or belfry.
  - Spires, masts, antennas, needles, chimneys, finials and columns are excluded.
  - f = photo_box width / front photo span, clamped >= 0.04; boxes under 0.02 wide are ignored.
  - The floor raises the scale by at most 2x (`+min_feature` / `+min_feature_capped`).
- **Memory ceiling.** `SCALE_MAX_H` 128, `SCALE_MAX_FOOT` 128 and `SCALE_MAX_CELLS` 1.5e6 (bounding-box blocks), all
  env-configurable and in blocks (bpm-aware) -> `+ceiling`. The hard ceiling (explicit) is `SCALE_HARD` 1.5x the soft
  one, and its cell term never passes `SHAPE_SUBVOXEL_BUDGET/8`.
The record (`branch`, `size_estimate`, `haiku_scales`, `thinnest_part` with blocks before/after, `ceiling`) is written to
`art/NAME_shapefit.json` and copied into the combined report as `scale`.

Shape-stage memory: the bloxy-backend memfix is ported. The sub-voxel R is adaptive (8 -> 4 -> 2 until W*H*D*R^3 <=
`SHAPE_SUBVOXEL_BUDGET`, 4e7), `drop_small_components` is chunked, and regularise uses int32/float32 band arrays.
cathedral_l96 at 96 m: peak RSS 5669 -> 959 MB. Subjects under the budget keep R=8, so their output is unchanged.

### Templates
A template is a code stencil or procedure keyed by the part's `type`. It is sized from the voxel model and positioned by
the part's `level` / `faces` / `photo_box` / `parent`, and its cells are owned by the part, so they take the part's material
colour. Nothing is per subject.
- **gable** (`Stamper.gable`):
  - Finds the widest flat wall-top run (+-1) inside the part's (or parent's) photo x-range whose top lies within 2 of the
    face's wall plane, and needs w >= 5.
  - Builds a 45 deg stepped (or stairs-sloped) triangle, height <= 0.6 w, extruded back through the mass depth (cap w).
  - The top cells are the coping (`coping` part material when given).
  - Faces: at most one opposite pair. With no face given, the short sides; mirrored only when bilateral.
  - Skipped when >30% of the triangle is already mesh, or when the wall top in range already rises to an apex >= 3 above
    both ends (`mesh_has_gable`).
- **balcony** (`Stamper.balcony`):
  - The shaft is a slice component <= 35% of the footprint, or any component when the subject is tall (V >= 2 x footprint)
    or the parent is a tower. Several shafts are resolved by photo x.
  - If a row in the band is already a pod (>= 1.5x the median slice), only a railing goes on the pod top.
  - Otherwise a ring at the narrowest row near the level, needing the shaft >= 3 rows above and 2 rows of headroom. The
    ring is full 3x3 dilation, r=2 when the shaft is >= 3 across: top-slab walkway, wall-post railing at y+1, and
    upside-down corbel stairs at y-1.
  - Works on round or polygonal sections. `count` = shafts when that many exist, else tiers. `faces` limit the ring to
    half-planes.
Report keys: `outline:<id>` (gables), `proud:<id>` (balconies), `proud_log:<id>:<reason>`, `not_built:<id>:<type>`.

### Round-3 deviations
- cathedral_l96 runs at its explicit 96 m. `meta/cathedral_l96_scale.json` restores the frontend length of the original
  L96 test; Haiku's estimate (conf 0.3) would have fallen to the default rule.
- Offline reruns must not set `V2_NO_LLM=1` when the geometry is unchanged. The feature-detect Haiku calls then hit the
  cache for $0, while `--no-llm` switches to the image-only detector and loses windows (CN pod glazing 58 -> 1 glass).

## Round 4: template catalog implementation (see /workspace/fd-work/templates-catalog/CATALOG.md, specs/stamping-v2-opus-review-r4.md)
### M0 height rule (Opus A2-A5)
The flat 128 height cap is replaced by four ceilings in blocks per mesh unit; `s = min(s_floor, s_H, s_F, s_B, s_N)`:
- `s_H = (H_WORLD - 1) / V`, `H_WORLD = min(320, 319 - MC_BASE_Y - 2)` (env `MC_BASE_Y`, default -60 superflat -> 320;
  `SCALE_MAX_H` overrides). The grid is ceil(extent)+1 rows, hence the -1.
- `s_F = 128 / max(x, z)` (`SCALE_MAX_FOOT`), `s_B = cbrt(1.5e6 / XYZ)` (`SCALE_MAX_CELLS`).
- `s_N = cbrt(3e5 / (f XYZ))` (`SCALE_MAX_FILLED`), f = `fill_fraction(mesh)`: solid fraction on an anisotropic 64^3 grid
  over the bbox (a 553 x 46 m tower keeps a resolved footprint).
- Explicit scales skip the soft ceilings; hard = the world height itself, footprint / bbox / filled x `SCALE_HARD` (1.5).
- Back-check: if the fitted model has > 1.25 x the filled budget, shape_fit refits once with the measured fill.
- Recorded in the scale meta: `scale_source`, `s_req`, `s_floor`, `ceilings_blocks`, `binding`, `f_coarse`, `est_filled`,
  `actual_filled`, `subvoxel_R`, `H_WORLD`, `MC_BASE_Y`.
CN Tower (Haiku 553 m): 15x129x15 -> 35x321x35 (height binds; 47.6k filled vs 50.4k estimated, R=4), peak RSS 589 MB.

## Round 4: stencil v2 + Tier-1 templates (feature-detect)

- `stencil.py`: v2 stencil format (layers massing 0 / refit 10 / artic 20 / open 30 / trim 40 / addon 50, roles, protect,
  backing, journal + connectivity guard), legacy opening adapter `from_legacy` (cut never goes through the wall; one
  clamped depth per pane / door set), template windows registered per (face, plane) so stray glass stays 0.
  `STENCIL_V1=1` restores the old path; `STENCIL_SKIP=name,...` leaves templates out (debugging).
- `templates_v2.py` REGISTRY: window_grid (pod ring / strip / flat grid, part-checked), opening_trim (sills, lintels,
  arched-head stairs), plinth, cornice + string course, chimney, wall_pattern, dome, finial, roof_revolve, roof_skin.
- `templates_v2b.py` (second Tier-1 batch, all flagged): arcade_trim (capital slabs at the springing), buttress_caps (set-off
  stairs on a pier's own steps), parapet_trim (merlon caps / balustrade rail + pedestals), gable_trim (rake trim + stairs
  facing the peak), balcony_ring (deck slab ring / wall rail / corbel stairs), pilaster + quoin, column (porch recess
  shafts), dormer (box + registered pane + gablet). Legacy parapet / gable / buttress / balcony band still build the
  massing; the refits shape on top. With `pilaster` enabled the legacy pier loop leaves pilaster parts to it.
- Safety rules: an opening's patch flattening never refills an earlier cut; <= 8-cell orphans a stamp cut off the body are
  removed (never finial rods / crosses); a mast-like piece (>= 3 tall, <= 3x3) floating <= 8 rows above the body is
  re-joined by a vertical run.
- Vocabulary: 36 catalog types + style / head / infill / profile fields (`template_catalog.json`), v1 names as aliases.
- Final regression (old -> new): cathedral_l96 173986 -> 174616 blocks, glass 1863 -> 1863, parts 11/11, components 7 -> 7;
  mosque 15516 -> 15725, glass 61 -> 59, 10/10, 8 -> 8; rapunzel_tower_v2 3949 -> 3956, 21 -> 21, 3/3, 12 -> 11;
  cn_tower 15x129x15 -> 35x320x35, 2825 -> 43858, glass 58 -> 456, 2/2, 3 -> 2. Stray glass 0, creaking_heart 0
  everywhere. Peak RSS 640 / 186 / 170 / 336 MB.
- Opus q3: nothing becomes default until D4 (facing conversions), D6 (mirror), D8 (determinism hash) are measured;
  roof_skin, roof_revolve, plinth, finial are DEFAULT-once-those-pass; opening_trim, window_grid, dome, cornice, chimney,
  wall_pattern stay FLAG pending their D7 / D5 numbers.

### Acceptance + default set (`accept_checks.py`, Opus q4 / q5)
- `accept_checks.py SUBJECT` -> `out/combined/{n}_combined_accept.json`: D3 |docc| <= 3%, D4 conversions on applied
  stairs < 1%, D5 hit / tried (resolvable hosts only) >= 80%, D6 bbox-centre mirror (1-cell tolerance, >= 100 cells) minus
  a baseline (subject; window_grid rings only; opening_trim: max of opening glass and the openings' sill / head / jamb
  lines weighted by the trim's use) <= 5 pts, D7 coverage (material-limited counted). D8 (`fd-work/.../tools/d8.sh`):
  legacy == v2 hash with templates off and v2 run twice identical on all four subjects, overhead -2 .. +1%.
- `STENCIL_TEMPLATES` = default (REGISTRY minus FLAGGED) | all | name,... DEFAULT: window_grid, dome, finial.
  FLAGGED: roof_skin (Opus q6: with roof_revolve flagged it takes the mosque's round roofs, D6 8.9; follow-up: never
  shape revolve-candidate roofs),  opening_trim (cathedral D6 +19 over its line baseline: aisle openings differ per side), plinth (mosque D6 17.0),
  roof_revolve (rapunzel 19.2, cathedral 11.0), cornice / chimney / wall_pattern (never triggered), the whole second batch
  (arcade_trim / buttress_caps / gable_trim miss D5 on a subject; parapet_trim / balcony_ring pass on too few cells;
  pilaster / column / dormer only in the gallery + unit tests).
- Fixes this round: one opening narrowed at its edge columns instead of skipped as overlapping (mosque 61 -> 63 glass);
  finial parts take distinct apexes (cathedral layer conflicts 17 -> 0); the mosque dome (37 cells) is the mesh's 5-row cap
  on a drum, not undersized; gable runs allow a 3-row step at a coped apex.
- CN legacy baseline under the new height rule (`STENCIL_V1=1`): 44286 blocks, 0 glass, 0 part checks -> v2 43858, 456, 2/2.
