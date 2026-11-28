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
