# Round 27 PLAN (planning only, 2026-12-09 23:40 EST). Requested by Utkarsh (pt46u: "Plan ways to implement this research into our pipeline").
Merges `PALETTE_PROPOSAL.md` and `PLAYLIST_FINDINGS.md`. Nothing here has been built: no fal, no list call, no pipeline change, nothing committed.
Base for every build: A2 = round 26 base (`N23_A=1 N24_STATE=1`, cycle defaults `N19_PROUD=1 M18_LLM_CAP=2.6`, `M18_OFFLINE=1`), `v26/runs/A2`.
All new code lives in `v27/` behind `N27_*` switches, OFF by default (all off = A2 byte for byte). Budget: fal $0; no list call planned (see section 6).

## 0. Facts found while planning ($0, read-only probes; one correction to my earlier proposal)
- **Erratum to PALETTE_PROPOSAL.md section 2 item 3 and section 3.** My "share of visible faces that are not a listed-material block" figure was computed against the wrong
  run19.json entry for St James (the `_S` variant) and compared against the building's final blocks by name only. Recomputed on `M18_<s>.colour.materials[].block`
  (the blocks mat19 actually picked), visible cells over the 4 elevations, glass excluded:

  | build | material blocks (mat19) | share of visible cells in a material block | feature-only blocks (in features.json, not a material) | other blocks (masses, frames, stairs/slab forms, tiers) |
  |---|---|---:|---:|---:|
  | st_james | 5 | 0.53 | 0.14 (raw_iron_block, acacia_wood, poplar_wood) | 0.29 (cobbled_deepslate, prismarine_bricks) |
  | university_college | 4 (+1 part kept) | 0.95 | 0.02 | 0.01 |
  | robarts | 5 | 0.80 | 0.05 (pale_moss_block, stripped_pale_oak_wood) | 0.02 |
  | mississauga_ss | 4 | 0.68 | 0.12 (pale_oak_planks, iron_block) | 0.17 (pale_oak stairs/slabs) |
  | cathedral | 3 | 0.50 | 0.04 (mud_bricks, oak_wood) | 0.34 (raw_iron_block 2,717 cells, birch_planks 2,002, stone_brick stairs/slabs) |

  The other numbers in the proposal (blotch table: distinct ids, edge, hard, needless, small patches) are from `blotch27.json` and stand. The diagnosis changes: **mat19 itself
  produces only 3-5 blocks.** The 19-41 distinct ids on one elevation come from the stages AFTER and AROUND it, which pick blocks from the whole 210-block table with no palette:
  (1) `feat17.place` (feature colour -> `labs[...]argmin`, v17/feat17.py ~line 279-292) and its ground repaint; (2) built masses (spires, roofs, domes, cones): `mass18._colour` /
  `apply_masses`, each mass painted with the slab-table block nearest its own `lab_shared` (mass18.py ~line 700-706); (3) `relief19` glass panes (`pane_for`) and
  `frame24.variant` stair/slab forms (these keep the colour stage's block, so they inherit its leaks); (4) `N26_SHADE` tiers. Where the walls themselves look patchy, it is mat19's
  per-pixel nearest-MATERIAL assignment between near-identical materials (cathedral "tan limestone" vs "stone trim and base", St James wall vs trim): shaded wall pixels are
  nearer the trim colour, so the trim block lands in blotches on the wall. That is the source of the cream/brown patchwork and the brown packed_mud blotches.
- Block data: `data/blocks.json` (693 blocks) already holds OKLab mean colour, per-face colours, `l_stddev`, `spatial_contrast`, `busyness`, `lightness_rank`, `pattern`
  (hatching/stippling...), 75 `gradient_chains`, 97 stairs and 101 slabs with shapes. **`dominant_colours` exists as a key but is EMPTY for all 375 full blocks** in this copy,
  although the dataset README says it is filled. Stage 0 must compute it. The textures are on the box (`/workspace/mc-blocks/assets/assets/minecraft/textures/block/*.png`,
  Mojang assets, kept out of git like `data/blocks.json`). scikit-learn is not installed; numpy/scipy are (mean-shift is ~30 lines).
- Playlist (Gneiss Name, 20 videos) adds what the builder guides lack: OKLab averaging and gradient paths, texture noise, dominant colour for close-up, hue schemes (see PLAYLIST_FINDINGS.md).
- Runs available as calibration inputs without any new build: v26/runs/{A2,B1,EYE,FRAME,LIT,PHOTO,SHADE,WINC}/models/m18_<s>/model.json (5 large builds each) and the r24 sheet variants (v24/runs; tags listed at calibration time).

## 1. Integration map (what each piece hooks into; replace vs wrap)
Pipeline today (cycle25.sh -> new19.py `build`): photo -> NB2 sheet -> split8 panels -> hybrid14 select -> **list call** (mass18.ask: M masses, F features, C materials; cached
`v18/cache/list_sonnet_<s>_s_m_p_r.json`) -> h15/v8 shape -> masses (mass18.apply_masses) -> **colour stage** (`mass18._cmp` = `mat19.wrap(...)` -> `mass18._colour` / `_colour_claims`)
-> **features** (feat17.place via mass18) -> relief19 (recess, panes, proud) -> frame24 (shapes) -> model.json (relief19/mass18 `to_model_json`) -> export (bloxy_pipeline/mc_render
`.schem/.litematic`, state24 check) -> render26 / score26 (valid19, cam25).
Hook style: monkey-patch in new19.py `_build_env` and old20.py, exactly like `colour26.install(mat19, mass18)` (new19.py line 127, old20.py line 15). New line in both:
`if os.environ.get("N27_PAL"): sys.path.insert(0, f"{E}/v27"); import palette27; palette27.install(mat19, mass18, relief19, frame24)`.

| piece | file / function | hook | replaces or wraps |
|---|---|---|---|
| Stage 0 block table | NEW v27/table27.py (offline) -> `v27/cache/blocks27.json` | read by palette27 only; `v2/lib.block_table` and `v4b.block_table` stay | adds fields, replaces nothing |
| Palette pre-pass | NEW v27/palette27.py `plan(subject)` | reads list cache `materials`, `masses`, `features`, sheet panels (v19/views/o5_<s>/), `blocks27.json`; writes `v27/cache/pal_<s>.json` + swatch PNG | new; no pipeline change on its own (Stage 1 is testable alone: the plan + swatches) |
| Role assignment | palette27.roles() | uses M lines (mass type/box/colour: roofs = gable_roof/cone/dome, walls = box...), F lines (kind: door/window/trim), C lines (name/colour/block) | reads only |
| Block pick per role | `mat19.pick_blocks(mats, cent, share, ids, labs)` | patched like `colour26` does (`mat19.pick_blocks = ...`); signature unchanged, returns the role's BASE block per material | **replaces** the NAME_DE=15 gate (default stays: named block wins whenever it passes the role constraints); wraps `mat23.pick_blocks_wide` (B1 is subsumed, kept as the fallback) |
| Painting (Stage 2) | NEW v27/paint27.py, wraps `mat19.wrap(...)`'s `colour()` closure (old20/new19 line 122) | `mass18._cmp = paint27.wrap(mass18.v4b, mass18.CTX, mass18._cmp_mat19)`; falls back to mat19 when a build has < 2 materials, same as mat19 does | **wraps** mat19: same `face_samples` / `reg` / per-part vote machinery, but after the per-part vote each cell's material index becomes a role + ramp index (section 2, Stage 2); materials in one role merge before painting |
| Mass colours | `mass18._colour` / `apply_masses` -> `mass_report[].block`, `slab` | palette27 supplies a `mass_block(report)` that maps each mass's `lab_shared` into its ROLE's ramp (roof masses -> roof ramp, wall masses -> wall ramp) | **replaces** the "nearest slab-table block to lab_shared" choice (mass18.py ~line 700-706) behind N27_PAL |
| Features (Stage 3) | `feat17.place(B, blk, ids)` ~line 236-300: `bi = d.argmin()` over all `labs`, `gb` ground repaint | wrap: restrict `labs` to the palette blocks for the call (candidate set = accent + trim + wall ramp + glass), keep MIN_BLOCK_CONTRAST 10 rule | **wraps**: same algorithm, smaller table |
| relief19 panes | `relief19.pane_for`, `recess`, `proud` | panes already come from a closed PANES set (glass role); `proud` uses the feature's block from feat17 (so it inherits Stage 3) | no change expected; verify by the leak count |
| frame24 | `frame24.variant(base, shape, kinds_of)` / `proud` | uses `base` = the colour stage's block; variant search "same textures, else nearest-colour block of that shape" | Stage 3: restrict the fallback search to the palette's base blocks (the same-texture path already stays inside) |
| N26_SHADE tiers | `detail26.install(mass18, mat19)` | tiers are variants of the material's block | Stage 2 subsumes tiers inside the ramp (SHADE stays a separate opt-in; off when N27_PAL paints) |
| Export | `bloxy_pipeline/mc_render` `.schem/.litematic`, `state24.check` | none: it reads model.json palette entries (`id`, `props`, `bake`) | unchanged; N24_STATE=1 stays on. Stage 4 adds stairs/slabs ids that already export (r24) |
| Cycle / score | `v26/cycle26.sh` (cycle25 env), `score26.py`, `render26.py` | NEW `v27/cycle27.sh` (copy; same env + N27_*), NEW `v27/score27.py` | reuses valid19/cam25 scoring unchanged |
| Optional list prompt | `mass18.ask(...)` prompt + parse (`p[0] == "C" and len(p) >= 4`, mass18.py ~line 200) | extra fields after the 4th: `C|name|#hex|block|role|#lit|#shade` (parse tolerant, old caches still load) | only if roles prove unreliable (section 6) |

## 2. Components, staged, each testable alone (switches `N27_*`, all default OFF)

### Stage 0. Block table upgrade (offline, one-time, $0; no switch, just a file) -> `v27/table27.py` -> `v27/cache/blocks27.json`
For every full block and every shape variant with a mapped base: read the block's top/side textures from the local assets (alpha-aware, as block_colors.py), convert pixels to OKLab, then
- `ok_mean_side`, `ok_mean_top` (linear-light = OKLab mean, face-specific: walls use side, roofs use top; `faces_differ` blocks get both);
- `noise` = mean over pixels of the OKLab distance from the block's own mean, x100 (playlist v17), and `noise_k` = the 5x5 neighbour version (separates speckle from bands);
- `dominant`: mean-shift (flat kernel, bandwidth 0.03 OKLab, seeds = all distinct pixels, merge modes closer than 0.02) -> up to 3 clusters (OKLab, share), plus `bimodal` = the two largest clusters each >= 30% and 100 x dist > 12 (playlist v19, v18: orange terracotta, copper ores). Mean-shift fails when all pixels are close (red wool): then 1 cluster = the mean, as the video says;
- `step_to`: for each full block, nearest neighbours in OKLab dE (x100) with their `noise` difference (so a ramp builder can filter);
- lightness rank/percentile in OKLab L (reuse the dataset's, recomputed on `ok_mean_side`).
- **Game-lighting darkening (optional field `lit`):** the texture colour renders darker in-game (playlist v13). Cheap form: `render_side = ok_mean_side` scaled in linear light by one constant per face (top 1.0, N/S 0.8, E/W 0.6, bottom 0.5; I did not cross-verify those numbers, so they enter only the squint metric as a relative per-face factor, never the picker). Default: not used by the picker; stored only.
Test alone: (a) re-derive `overall.oklab` and `l_stddev` from textures and compare with blocks.json (should agree to 0.005 / 0.5 for 95% of blocks); (b) spot list: the 20 noisiest and the 20 bimodal blocks printed for eye; (c) the table can be loaded and queried in < 1 s. Switch: none (offline). Effort: 0.5-1 day.

### Stage 1. palette27 pre-pass, `N27_PLAN=1` (report only: writes plan + swatches, builds nothing different)
Inputs: list `materials` (C), `masses` (M), `features` (F), the sheet panels, `blocks27.json`. Steps, in order, all deterministic, cached per subject:
1. **Role per material.** wall = the material that owns the most surface (mat19 `share` from the drawn pixels, or the list's masses with type box/prism/wall); roof = the material the roof-type masses (gable_roof, hip, cone, dome, flat roof) use (by colour match of the M line colour to the C colours); trim = materials whose name/colour matches F kinds (cornice, course, sill, string, base, steps, trim, quoin...) or that sit in the lowest 12% of the height / outline the openings; accent = door/porch/timber/copper/metal kinds, <= 10% share; glass = windows' panes (relief19 PANES). Ties and unknowns: by name keywords, then share order (wall, roof, trim, accent). A material gets exactly one role. No per-subject rules.
2. **Surface colour per role** (OKLab): the material's drawn pixels (mat19's centre step, ink L* < 15 dropped) -> the LIT HALF (L >= the material's median) -> OKLab mean; hue and chroma are read from the lit pixels, lightness is kept RELATIVE (the sheet is dark/dull; rounds 24-26). The photo is not read. Listed colour (C line) is the fallback.
3. **Merge near-identical materials** into one role: same kind, listed colours within OKLab 100 x dE < 12 and hue within 25 deg -> one role (wall) with several ramp members, instead of two competing blocks (the cause of the patchwork, section 0). A pair >= 2 ramp steps apart in value stays separate (wall/trim).
4. **Ramp per role, 3-5 blocks:** start from the named block (the default; it stays the role's BASE block when it passes the checks below), pick neighbours from (a) `gradient_chains` that contain the base, (b) preset ramps (below) that contain the base's family, (c) nearest neighbours in OKLab from `blocks27` with the same kind. Constraints (pre-registered): step 100 x dE in [3, 10] and max step / min step <= 2 (even spacing, v6/v3); texture noise within 2.5 of the base's noise (same-noise rule, v17/v6); same hue band as the base (OKLCH hue within 30 deg) and a block never in two roles; base chroma kept. Roof ramps use the TOP face colours, wall ramps the SIDE.
5. **Palette-level checks (flag, auto-repair once, else flag):** hue span of non-accent roles <= 90 deg (OKLCH hue, chroma >= 0.03; v11 analogous rule); wall chroma <= 0.08 (low-chroma walls, so accents read; a listed colour that needs more keeps it and flags); wall/trim and wall/roof >= 2 ramp steps apart in OKLab L (>= 0.08); accents <= 10% of the surface; the named block stays default: it is replaced only when it breaks a hard check (wall/roof separation, complementary-with-equal-parts, noise mismatch with its ramp) and the report says why.
6. **Output** `pal_<s>.json` (roles, ramp ids in order with OKLab colours and noise, shares, flags) and `pal_<s>.png` (swatch strip per role). **Preset ramps** (candidates verified against gradient_chains and the table before use; ids from the playlist/guide pairings, not copied blindly): grey stone (deepslate_tiles, cobbled_deepslate, stone_bricks, andesite, polished_andesite, smooth_stone, calcite split into smooth and textured sets), sandstone/pale (smooth_sandstone, sandstone, cut_sandstone, birch_planks, end_stone), brick/warm (bricks, granite, polished_granite, terracotta; NOT brown mushroom block, v4), wood (spruce, oak, birch, dark_oak, crimson, warped as monochrome sets), copper (copper/exposed/weathered/oxidized, v3), roofs (deepslate_tiles, polished_blackstone, copper ramp; brick or terracotta for red tile).
Test alone: run `palette27.py plan <subject>` on the 5 large builds + 8 small ones: swatches for Utkarsh's eye BEFORE any build (cost: none), role correctness check against the list by hand, the checks above printed, determinism (two runs identical). Effort: 2-3 days.

### Stage 2. Palette-constrained painting, `N27_PAINT=1` (needs Stage 1's plan; `paint27.py`)
Inside `paint27.colour()` (wrapping mat19's colour closure, same face_samples S/N, same per-part loop):
1. **Role map:** each surface cell's role = the role of the material that mat19 assigned it (after the merge in Stage 1 step 3, so near-identical materials already share a role). Cells in a built mass use that mass's role (`mass_block`).
2. **Ramp index** t in {0..R-1} per role: z = percentile rank of the cell's drawn L* (S[...,0], shading-flattened as mat19 gets it) within its role (relative lightness; this replaces comparing with the photo or a block's L*), plus structural terms, each clipped to +-0.15 of the rank: depth (cells inside a recess or one block behind a feature/mass junction: AO proxy = number of solid face neighbours in the 3x3x3 that are in front of the cell) -> darker; height (rank offset -0.10 x (1 - y / H), weathering/rain darker low, cleaner high); convex edge/corner of the part -> slightly lighter, concave junction and window reveal/under-eave -> darker (builder rules). t = round(R x clipped rank).
3. **Smooth into clumps:** a 3x3x3 majority on t (reuse mat19 `_vote` on the index), then relax so face neighbours differ by <= 1 step (gradient, not splatter; Conquest/ArdaCraft), then merge same-t patches smaller than MIN_PATCH=4 (as mat19). Cells whose drawn pixels are absent take the nearest shown cell of their part, as mat19 does.
4. **Variety only from near-identical salt blocks:** up to 12.5% of a role's cells (1 in 8), in clumps of 2-4 placed deterministically (seeded hash of the clump's anchor cell), only blocks within 100 x dE <= 6 of the base and noise within 2.5, on large wall/roof roles only (area >= 40 cells), never on trim/accent/glass.
5. **Per-role caps (pre-registered):** wall <= 5 blocks, trim <= 3, roof <= 4, accent <= 2, glass 1; total non-glass base blocks per building <= 15 (stairs/slabs counted by base block). If the ramp length exceeds the cap, trim the ends of the ramp by lowest share.
6. Parts too small or without samples: keep the part's listed colour block mapped INTO the palette (nearest palette block), not the whole table.
Test alone (Stage 3 off): the leak count falls only by the material path; blotch metrics on the 5 builds vs A2; by-eye crops. Effort: 3-4 days.

### Stage 3. Features, masses and frames limited to palette blocks, `N27_LEAK=1` (works with or without Stage 2)
- `feat17.place` candidate table = palette blocks only (ids in `pal_<s>.json` for accent, trim, wall ramp, glass); `MIN_BLOCK_CONTRAST` 10 stays between a feature block and its surround; ground repaint (`GROUND_REPAINT` 12) picks within the wall ramp.
- `mass_block`: roof masses -> roof ramp, wall masses -> wall ramp, dome/accent masses -> accent (e.g. Mississauga's white dome = the accent/dome role; flat concrete allowed there if Stage 4 is on).
- `frame24.variant` fallback search restricted to base blocks in the palette (the same-texture stairs/slab path already stays inside).
- Per-feature exceptions: a door may use a role "door" = the accent block; windows = glass only (relief19 PANES).
Test alone (needs Stage 1's plan only): palette-leak count = 0 on all 13 builds, other metrics not worse than A2 by the criteria below. Effort: 1.5-2 days.

### Stage 4 (optional, `N27_SHAPE=1`): stairs, slabs and flat blocks for trim and roofs
Depends on Utkarsh's answer (section 4, option D). Trim and roof ramps may take concrete/terracotta/wool (the table filters them as "flat" today, `lib.block_table` busyness filter), plus slab/stair variants of the ramp blocks for roof pitch/edges (r24 `frame24.variant` already finds same-texture variants and slab/stairs state export is solved by `N24_STATE=1`); big walls stay textured. Test alone: roofs/trim by eye and the existing frame guards. Effort: 1-2 days (mostly selection rules; the shapes exist).

## 3. Evaluation (replaces photo / drawn-sheet lightness gates; `v27/score27.py`)
All thresholds below are written into the docstring BEFORE any number is looked at.
1. **Calibration FIRST (no build).** score27 is run on existing models and must reproduce Utkarsh's by-eye verdicts. Pairs (better, worse): UC: r24 S-sheet build (sandstone) beats the V0 grey build [v24/runs, tags confirmed at run time]; cathedral: v26/runs/B1 (tan) beats v26/runs/A2 (brown blotchy packed_mud); St James: the patchwork build is worse than the calmer one (the pair is **not pinned yet**, option C in section 4: my default is A2 St James as "worse" than a build with the trim/wall merge that I would make in Stage 2). PASS = the composite ranks every pair the way he did (3 of 3 pinned pairs; 4 of 4 if the St James pair is pinned) AND the old guards (valid19 colour / chroma26) are shown to fail at least one of them. FAIL -> fix or drop the measure, not the build; the by-eye crops decide the round.
2. **Blotch metrics** (blotch27, per elevation, front/right/back/left): distinct blocks per elevation and per building; visible-step rate (neighbouring cells with OKLab dE x100 > 10, compared with the sheet's own rate at block scale; the model must not exceed it); tiny patches per 100 cells (same-block components < 4 cells); invisible seams (different ids, dE < 3); palette leaks = visible cells whose base block is not in `pal_<s>.json` (glass panes excepted, which have their own role).
3. **Palette checks:** wall/trim and wall/roof OKLab L separation; texture-noise consistency (std of `noise` over the blocks of one role, and between wall and trim); ramp evenness (max/min step ratio per role); hue span (OKLCH, non-accent roles); accent share <= 10%; caps respected.
4. **Squint test:** flat model render at the fitted camera (colour25.model_view) and the sheet's lit-half colour field (pixels with L >= each panel's median, region means) both Gaussian-blurred (sigma = 2 blocks); per role region compare the OKLab mean (hue/chroma) and the lightness RANK order (Spearman across the roles); not absolute lightness (the sheet is dark).
5. **Existing guards stay:** valid19 outline, colour, detail (r26 numbers on A2 are the floor), cam25 photo IoU where fits are USED, state24 export check, frame24/relief19 recess counts. Shape must not regress.
6. **By-eye facade crops are REQUIRED for every ship decision:** render26 `crop`/`cmp` on the 5 large builds (front + right), A2 | N27 side by side, plus the overview; Utkarsh's eye is the final judge. A switch with good numbers and a worse crop is dropped.

## 4. Utkarsh's open choices, with my defaults (used if he does not answer)
- **A. Calm vs mottled walls.** Options: (1) calm: 3-5 block wall ramp, deliberate clumps, <= 12.5% near-identical salt; (2) mottled: stay close to the sheet's mottling (more blocks, more patches). **Default: (1) calm plus a little clumped salt.** (2) is reachable by raising the salt share and the ramp length cap (`N27_SALT`, `N27_RAMP`), not a different code path.
- **B. St James: single vs two wall materials.** Options: (1) follow the list (the list gives "sandstone wall" + "stone trim steps" + porch timber: keep what the list says, merge only if the two are within the merge radius), (2) force a single wall block. **Default: (1) follow the list.**
- **C. Other by-eye truths** I can use as calibration pairs beyond the four given (UC sandstone > grey; old cathedral brown worse than B1 tan; St James patchwork worse; plus "A2 vs ?"): which exact St James builds are the better/worse pair (tag names), and any verdicts on Robarts / Mississauga. **Default: use only the pinned pairs; the St James pair as stated in section 3.1; no pair for Robarts/Mississauga (they get crops only).**
- **D. Flat blocks (concrete/terracotta/wool) and stairs/slabs.** Options: (1) allowed for trim and roofs (and domes/accents), textured blocks for large walls; (2) never; (3) allowed everywhere. **Default: (1).** Stage 4 depends on it; if (2), Stage 4 is dropped.
- **E. Optional list-prompt tweak** (roles + lit/shade colours per C line, a re-run of the list): **Default: no.**

## 5. Pre-registered rules, success criteria, stopping rule
Fixed now, before any palette27 number is seen (docstrings first; same discipline as r26): thresholds in sections 2 and 3, the calibration, and the criteria below.
- **Order of work:** (1) docstrings with the rules; (2) Stage 0 table + checks; (3) score27 + the calibration test on existing models (no build); (4) Stage 1 plans + swatches for the 5 large + 8 small builds, shown for Utkarsh's eye; (5) Stage 3 alone (leaks), then Stage 2 alone, then both; each switch alone vs A2 before any stacking; every build cycle rebuilds all 13 builds (`cycle27.sh`, same set as cycle26); (6) score27, valid19, renders + crops + overview; (7) Stage 4 only if D(1); (8) export the shippable subset (.litematic, N24_STATE=1).
- **N27_LEAK success:** palette leaks = 0 on all 13 builds; distinct blocks per elevation down by >= 30% on >= 3 of the 5 large builds; valid19 outline not lower than A2 by > 0.01, colour/detail not lower by > 0.02; by eye not worse on any, better on >= 2.
- **N27_PAINT success:** distinct blocks per large elevation <= 15 and per wall role <= 5; visible-step rate <= the sheet's own rate at block scale on >= 4 of the 5 large builds; tiny patches per 100 cells <= 2 on >= 4 of 5 (A2: St James 7.8, Mississauga 5.3, cathedral 4.5); invisible seams <= 0.02 on >= 4 of 5 (A2 Mississauga 0.12); wall/trim and wall/roof separation, noise consistency, ramp evenness and hue-span checks pass on >= 4 of 5; valid19 outline not lower by > 0.01, colour and detail not lower than A2 by > 0.02 on any build (detail may only go up: palette painting should not delete drawn pattern); squint test: rank correlation across roles >= 0.8 on >= 4 of 5; by-eye crops better on >= 3 of 5 and not worse on the small builds.
- **Combined:** the passing switches together; each single gain must keep at least half of its size or the best subset by eye ships. No default flips on: everything ships opt-in (`N27_*`), as r26 did; promotion to default is Utkarsh's call.
- **Stopping rule:** the calibration failing stops stages 2-4 until the measure is fixed (one fix, written down). A switch failing its criteria is recorded as tried and dropped: no retuning of thresholds, no third variant. A step needing fal or a list call over the cap stops and is reported. If Stage 1 swatches look wrong to Utkarsh, stop and revise the plan before building. A detector-only result (plan + swatches + score27) ships as a report.

## 6. Cost
- **fal $0; no list call; no LLM call.** Everything acts after the cached list on cached sheets (numpy/scipy; one-time texture pass in Stage 0 takes minutes on the box).
- **Optional list-prompt tweak (not needed for the plan):** roles + lit/shade colour in every C line (`C|name|#hex|block|role|#lit|#shade`). It would be needed only if the heuristic role assignment (Stage 1 step 1) is wrong on > 1 of the 5 large builds, or if the lit-half colour from the drawing proves unreliable. Cost: a re-run of the list for the 5 large + 8 small subjects; from the ledger (v18/llm_ledger.jsonl) a list call is about $0.13-0.14 per build (robarts $0.142, university_college $0.129, mississauga_ss $0.125 per build in r19b, within the $0.15 per-build rule), so roughly $1.5-1.8 for 13 subjects, hard cap $0.20 each, and it would need Utkarsh's approval first. Not part of the plan; default no.

## 7. Effort per stage, risks, and what I would ship first
| stage | effort | risk |
|---|---|---|
| 0 table | 0.5-1 d | texture alpha / animated blocks; mean-shift bandwidth (small data); mitigated by the cross-check against blocks.json |
| score27 + calibration | 1-1.5 d | verdict pairs too few (3-4) to calibrate; metric may rank ties; we only claim "reproduces these verdicts" |
| 1 palette27 plan | 2-3 d | role mistakes (a wall labelled trim); too-tight checks forcing a palette the list did not want; swatches before building catch this |
| 3 leak limit | 1.5-2 d | `feat17.place` candidates too few -> a feature loses contrast and disappears (MIN_BLOCK_CONTRAST); glass/door roles must be explicit |
| 2 paint | 3-4 d | over-smoothing removes drawn pattern (detail guard is the floor); clumps look fake; real multi-material walls merged by mistake (St James cream/brown may be real); ramp-index terms hand-set from builder rules |
| 4 shapes (opt.) | 1-2 d | flat blocks on trims read plastic; stairs/slab availability per ramp |
Whole round, sequential: about 9-13 working days; the first useful ship (below) is about 4-5.
Risks overall: sheet colours stay dull and dark (relative value mitigates but hue/chroma anchor still comes from the sheet); five buildings are a small calibration set; the earlier diagnosis was partly wrong (section 0), so stage order puts the cheap, bounded fix (Stage 3) first and measures before the bigger rewrite.
**Ship first: Stage 0 + score27 + calibration + Stage 1 report (plan and swatches), then Stage 3 (leak limit) alone.** Reasons: (a) it is the cheapest change with the clearest measurable effect (palette leaks = 0; on A2 the cathedral has 34% and St James 29% "other" cells and 14% feature-only blocks); (b) it changes no wall colour decisions, so it cannot make the wall worse; (c) the calibration and the swatches tell us whether the Stage 2 ramp design is worth the effort before anyone writes it. Stage 2 follows only if the swatches look right to Utkarsh and the calibration passes.

## 8. Flow of the new pipeline (new pieces marked [N27])
```mermaid
flowchart TD
  P[photo] --> S[NB2 sheet + split8 panels]
  S --> L["list call (cached): M masses, F features, C materials"]
  T0["[N27 Stage 0] table27: noise, dominant (mean-shift), side/top OKLab"] --> PL
  L --> PL["[N27 Stage 1] palette27 plan: roles, 3-5 block ramps, checks -> pal_<s>.json + swatches"]
  S --> PL
  PL --> SW["swatch strip for Utkarsh's eye (before any build)"]
  L --> SH["h15/v8 shape + masses (mass18.apply_masses)"]
  S --> SH
  SH --> CO["colour stage: mat19.wrap -> mass18._colour"]
  PL -.palette.-> PT
  CO --> PT["[N27 Stage 2] paint27: role map + ramp index, clumps, salt, caps"]
  PL -.palette.-> MB["[N27 Stage 3] mass_block, feat17.place and frame24 limited to palette"]
  PT --> MB
  MB --> RE["relief19 (recess, panes, proud) + frame24 shapes (Stage 4 may add stairs/slabs/flat blocks)"]
  RE --> MJ[model.json] --> EX["mc_render export: .schem / .litematic (N24_STATE=1)"]
  MJ --> SC["[N27] score27: blotch metrics, palette checks, squint + existing valid19/cam25 guards"]
  SC --> EY["by-eye facade crops (required)"]
  CAL["[N27] calibration on existing models vs Utkarsh's verdicts (run first)"] --> SC
```
