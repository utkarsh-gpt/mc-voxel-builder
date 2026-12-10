# Round 27 proposal: a palette picker (research + proposal only; nothing built, $0, no LLM calls)

> **ERRATUM (2026-12-10 00:09 EST):** the leak figures in section 2 item 3 and the "named vs final" numbers in section 3 used the wrong run19 entry (st_james_S) and loose name matching. The corrected per-building shares (material / feature-only / other) and the corrected diagnosis (mat19 itself uses only 3-5 blocks; the extra blocks come from feat17, mass blocks, frame24, panes and the wall patchwork from near-identical materials) are in `PLAN.md` section 0. Use PLAN section 0, not the numbers below.


Written Dec 9 2026 (America/Toronto) in answer to pt44u: "research color theory in minecraft and picking block palettes ... we need a script to pick a palette".
Read-only measurement script: `v27/blotch27.py` (output `v27/blotch27.json`). No other code touched.

## 1. What the research says (consistent across sources)

**Builder practice**
1. **Value first, then hue, then texture.** If the wall is one value it reads flat however many block types it has; squint test. Value is the property to get right. (MineSpecs: https://minespecs.com/blog/why-your-builds-look-flat/ , https://minespecs.com/blog/block-palettes-guide/ ; Palettinator https://palettinator.com/articles/how-to-choose-a-minecraft-block-palette ; Astroworld https://guide.astroworldmc.com/how-to-choose-a-block-palette ; wiki https://minecraft.wiki/w/Tutorial:Color_palette)
2. **Roles and ratios.** A palette is 3-5 block families in roles: main (~60%), secondary/trim (~30%), accent (<=10%), often a base course. Walls get a primary plus 1-in-8 same-family variants; trim/base differ from the wall by at least two value steps; the roof differs from the wall in value (60/30/10 guides: https://guides.gaialegends.pro/posts/60-30-10-rule-minecraft-builds , https://mctoolhub.com/en/blog/minecraft-block-palette-beautiful-build-guide , https://experimental-gameplay.org/guides/minecraft-block-palette-guide).
3. **How many blocks.** 3-4 for a small wall, 5-7 for a large facade. We use 20-41 distinct blocks on one elevation (section 3).
4. **Variation is gradient or cluster, never per-cell splatter.** Drip gradients (dark low / light high, dark under windows and eaves), clusters of 2-3 blocks; adjacent steps should be neighbours in the ramp (don't touch light to dark). Conquest Reforged calls splatter "a lazy way to add detail" that "rarely looks good": https://www.conquestreforged.com/guides/gradients ; ArdaCraft https://www.ardacraft.me/resources/gradient-guide ; wall/roof gradients https://minecraftgradient.blog/minecraft-wall-gradient/ , https://minecraftgradient.blog/minecraft-gradient-roof/ ; Reddit "my wall texturing looks bad" (answer: chunks, not noise): https://www.reddit.com/r/Minecraftbuilds/comments/1s90bog/my_wall_texturing_looks_bad/
5. **Texture busyness matters.** Noisy blocks (cobble, ore, logs) blend; flat blocks (concrete) show every edge; the CTM/texture variance of a block changes how a gradient reads, so avoid mixing many blocks around a busy one. (BlockLab method: smooth <5, textured 5-10, busy >=10 L* std dev: https://blocklab.tools/method ; Conquest guide above)
6. **Shading is mostly geometry.** Java has fixed per-face multipliers (top full, N/S ~0.8, E/W ~0.6, bottom 0.5) plus smooth-lighting AO in inside corners, and no cast shadows. So a wall should not be shaded by painting colour: depth steps give the tonal change for free (MineSpecs flat-builds page above; wiki lighting pages: http://greyminecraftcoder.blogspot.com/2020/04/lighting-1144.html). The commonly quoted multipliers come from one source and I did not cross-verify them.

**Tools and algorithms**
7. Palette tools (blockpalettes.com, BlockLab, GoFeDaKo, shapecraft, mctools, MapForge) all treat **block colour = texture mean**, computed in linear light or OKLab (plain sRGB mean is too dark on noisy textures), and a few store texture variance separately. Gradient generators interpolate in OKLab then take the nearest *unused* block per step (https://mc-toolbox.com/minecraft-gradient-generator/ , https://mctools.gg/block-gradient-generator , https://gofedako.com/tool/palette/ , https://note.yuzhes.com/posts/mapforge/).
8. Image-to-block converters (Spritecraft, MapForge, PixelPics, MCPaletteDither) **restrict the candidate set first** (a palette of 1 block per colour family), then quantise; dithering (Floyd-Steinberg, Atkinson, Bayer, Yliluoma) is for pixel art / maps and makes checkerboards on architecture, so dampen or avoid it (https://github.com/JoJoDeveloping/MCPaletteDither , https://minecraftpixelart.xyz/ , https://www.minecraftforum.net/forums/mapping-and-modding-java-edition/minecraft-tools/1261370-tool-spritecraft-turn-images-into-minecraft). Our per-cell nearest pick over *all* allowed blocks is the unconstrained version of this.
9. **Colour science.** OKLab is more uniform than CIELAB, especially for blues and for hue-linear gradients, and is simple to compute (https://bottosson.github.io/posts/oklab/ ; caveats: https://raphlinus.github.io/color/2021/01/18/oklab-critique.html). Rule of thumb for OKLab dE x100: <3 near-identical, 3-6 close, >10 clearly different. Palette extraction: k-means in OKLab (https://github.com/IanManske/Okolors/ , https://dgroshev.com/blog/okmain , https://coloristic.org/blog/dominant-color-extraction-algorithms/). Median cut is fine; k-means weights by area, so dominant material wins.

## 2. What our code does today (read-only inspection)

- `data/blocks.json` (693 blocks) is already good: canonical colour is the **OKLab mean**, plus `oklab`, CIEDE2000 helpers, `l_stddev`, `spatial_contrast`, `busyness`, per-face colours, `lightness_rank`, and 75 `gradient_chains` (per-family value ramps). `v2/lib.block_table()` keeps 210 full blocks (drops flat concrete/terracotta/wool, noisy, glazed, ores...) and **only uses `overall.lab` with plain Euclidean (dE76)**; busyness is used only as a yes/no filter, the stddev/spatial stats and the ramps are unused.
- **mat19**: palette = the list's `C|name|#hex|block` materials; centres are moved onto the *drawing* by median (L at half weight); `pick_blocks` takes the named block if within NAME_DE=15 of the listed colour, else nearest block of the same kind; two materials never share a block. Each block takes the material most of its drawn pixels are nearest to, then a 3x3x3 per-part majority vote and MIN_PATCH=4 merge. **mat23 B1** also lets the named block win by a*b* (<=12) when it is lighter by <=25 L*.
- **Features (feat17)** are painted *outside* that palette: `d = norm(labs - j["col"])` over the full 210-block table, nearest block to the drawn feature colour, with a MIN_BLOCK_CONTRAST rule. Hence raw_iron_block, prismarine_bricks, acacia_wood, pale_oak on stone buildings.
- Shade/ink in the drawing are flattened (`shading_flatten`), but the block grid keeps the sheet's residual noise.

### Where blotches come from (diagnosis, backed by section 3)
1. **Per-cell choice** instead of per-surface ramps: block resolution (KPX=4 px per block) samples a noisy drawing (ink lines, brush texture, light/shade) and every cell votes independently; vote + MIN_PATCH only trim the tiny islands.
2. **Palette leaks:** features, recess panes and the fall-back kind-matching add blocks outside the building palette.
3. **Named block vs picked block disagree.** The LLM names a block, the colour guard replaces it when dE>15 / not lighter-by-rule, so a "sandstone wall #a8957a" ends up packed_mud (St James: packed_mud 45% of the front; the list named other blocks for 86% of visible faces; cathedral 38%, Mississauga 29%, UC 3%, Robarts 7%; this "named vs final" figure is approximate: it compares run19's named block to the final id and ignores slab/stair suffixes).
4. **Mean-colour match ignores texture:** blocks with the same mean differ in busyness (stone_bricks sd 7.3 vs smooth_sandstone 2.1), and neighbouring pairs of "different but same-looking" blocks produce visible texture seams where the eye wants one calm tone.
5. **The reference is the drawn sheet,** which is darker/dull relative to real stone, so the colour guards (and our own eye metrics) disagree with the eye (rounds 24-26).

## 3. Quantified check (r26 A2 builds; also B1, EYE in `blotch27.json`)

Front elevation, 4-neighbour block pairs, block colour = bake mean in OKLab (dE x100). `edge` = share of pairs with different ids; `hard` = share with dE>10; `needless` = different ids but dE<3; `small/100` = same-id patches of <4 cells per 100 cells; `sheet_hard` = the *drawn sheet itself* averaged to the block grid.

| building | ids | top-3 share | edge | hard (model) | hard (sheet) | needless | small/100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| st_james | 41 | .59 | .23 | .09 | .12 | .03 | 7.8 |
| university_college | 23 | .81 | .25 | .13 | .13 | .04 | 2.9 |
| robarts | 21 | .70 | .19 | .10 | .16 | .04 | 1.9 |
| mississauga_ss | 21 | .66 | .24 | .11 | .13 | .12 | 5.3 |
| cathedral | 23 | .61 | .30 | .22 | .15 | .04 | 4.5 |

Side (right) elevations: 19-28 ids, edge .18-.27, hard .04-.13. B1/EYE have the same ids/edge numbers but a higher "hard" rate than A2 on St James (.09 -> .17) and UC (.13 -> .15), so B1/EYE do not reduce blotching by this measure.
What this says:
- A calm facade by the guides has 3-7 blocks and edge ~5-10%; we have **19-41 ids and 18-30% of neighbouring cells change block**. 14% of St James cells are in blocks used by <2% of the facade (30 such ids); cathedral/UC 5-7%.
- The model's "hard step" rate is about the same as the sheet's own (UC .133 vs .133, Robarts .104 vs .156, St James .09 vs .12). **We faithfully reproduce the sheet's noise at block scale; we are not adding contrast, we are failing to remove it.** The cathedral is the exception (.22 vs .15: the packed_mud/sandstone/birch/raw_iron mix adds steps the sheet does not have).
- Mississauga has 12% "needless" edges (different id, dE<3): variety the eye can't see but the texture shows as seams.
- Small isolated patches: St James 7.8 per 100 cells, Mississauga 5.3, cathedral 4.5 (the walls Utkarsh called blotchy).

## 4. Proposal: `palette27.py` (a pre-pass, then constrained build)

### 4.1 Inputs
- the cached list (`C` materials, `M` masses, `F` features) and the building's masses/roles;
- the sheet panels (colour source, because they are the style the whole pipeline matches to);
- optional photo as a **hue hint only** (never lightness or chroma; rounds 25/26).
No new LLM call needed.

### 4.2 Steps (deterministic, cached per building)
1. **Role per material.** From the list: wall (largest mass surface), trim/base (lowest + frames), roof (top-facing surfaces of roof masses), accent (features, doors, domes), glass. Fallback by mass id/area; no per-subject rules.
2. **Surface colour per role** in OKLab: lit-side pixels only (drop the darkest and ink-like pixels: L below p10 of the material or edge pixels, as `shading_flatten` already knows), linear-light mean, then k-means (k<=3) of the role's pixels to get *base* and *light/dark variants*. Photo contributes hue if the sheet chroma is below a floor.
3. **Pick blocks per role**: candidate set = `block_table` extended by `busyness`/`l_stddev`, one family per role. Cost = CIEDE2000/OKLab dE(role colour, block mean) + w1*texture penalty (high stddev on large flat walls, low on trims) + w2*(family consistency with the listed named block) + hard constraints (not already used by another role with dE<8 for wall vs trim/roof; stairs/slab variants available for roofs/trim). The named block is **a tie-break, not a gate** (replaces NAME_DE=15 and B1).
4. **Value ramp per role**: 3-5 blocks of the same family/hue band sorted by OKLab L (use `gradient_chains` first, otherwise nearest-neighbour ramp), steps of 3-8 dE, so "base, light, dark, accent variants" are adjacent in the ramp. Enforce **wall/trim and wall/roof separation of >= 2 ramp steps in L** (about dL_OK >= 0.08).
5. **Output** `palette27/<subject>.json`: roles, ramp (ordered ids, OKLab colours, busyness), role proportions, hue anchor, a short human-readable report and a swatch strip PNG (for the eye check).

### 4.3 Constraining the build
- Replace per-cell nearest-colour with a **role map + ramp index**: each surface cell gets its role from the part/mass it belongs to (already known in `mat19`), then a *ramp index* = f(drawn lightness tier, height, depth/recess (AO), edge/corner, window-reveal), smoothed to clusters (minimum cluster 3-5 cells, no isolated cells; 1-in-8 salted variants placed by clump, not per cell). Drawn lightness is used as **relative** value within the role (percentile of that role), never compared to the photo or a block L* directly: this removes the "sheet is darker than real stone" issue.
- **Features** (F lines, windows, doors, recess panes) pick from the palette's accent/trim/glass roles; any block outside the palette needs an explicit role ("door", "glass"). That kills raw_iron_block, prismarine, acacia, pale_oak leakage.
- Hard cap: wall <= 5 blocks, trim <= 3, roof <= 4, accent <= 2, glass 1 (so <= ~12-15 per building vs 20-41 now).
- Keep 3x3x3 vote and MIN_PATCH, but as a post-pass on the ramp index rather than on block identity.

### 4.4 Block table upgrade (cheap, data already exists)
- Match in **OKLab dE** (or CIEDE2000, which the dataset already defines) rather than CIELAB dE76; weigh L by 1.0 (not 0.5) for a given role colour since value is the primary property, and allow hue to be soft (hint).
- Add `l_stddev`, `spatial_contrast`, `busyness` and `lightness_rank` to the in-memory table; busyness enters the cost and decides "blends in gradients".
- Use `gradient_chains` for ramps; add stairs/slabs via `add_stairs` data.
- Optionally add "wall-suitable" tag: full block, not flat (concrete) for big walls (keep concrete for trim/roof/domes where flat reads right), not noisy.

## 5. Evaluation (replaces the photo/sheet lightness gates)
1. **Blotch metrics** (from `blotch27.py`, per elevation): ids <= 7 per wall and <= 15 per building; `edge` <= 0.10 on wall regions; small patches per 100 cells <= 1; `needless` <= 0.02; no block <2% of the facade except in the accent role.
2. **Palette coherence:** all blocks in the final model belong to the palette file (leak count 0); number of hue families <= 3 (OKLab hue bands) apart from accents; role value contrast: wall vs trim and wall vs roof >= 2 ramp steps.
3. **Eye metrics** (by-eye proxies): the ramp is monotone along the surface (value rank correlates with the sheet's relative lightness within the role, Spearman > 0.5 where the drawing has shading); squint test: blur the model render at block-scale sigma 2 and compare the region-level colours to the **blurred sheet** (not the photo), in OKLab per role.
4. **Calibration test to run first (before any pipeline change):** score the existing r24-r26 variants where Utkarsh gave a verdict (UC: S sandstone judged better than V0 grey; St James: S not better; the cathedral's brown packed_mud judged blotchy), with the new metrics. Pass = the new metrics rank them the way he did, in at least 4 of 5 known verdicts, and the old colour guards are shown to fail the same cases. If it fails, the metric is wrong and we fix the metric, not the build.
5. Final acceptance: side-by-side crops (old vs palette build) for his by-eye verdict, same as round 26.

## 6. Risks
- A texture-mean can match while the pattern doesn't (brick, tile); the stddev and busyness penalties only partly cover this.
- Role assignment errors (a mass labelled wall but really trim) will produce a coherent but wrong build; needs a check on 5 buildings plus new subjects.
- Ramps flatten real colour variety (St James cream/brown patchwork may be real stone colour): the ramp index might hide true multi-material walls; keep the list's *distinct* materials as separate roles.
- Block availability: some ramps lack stairs/slabs, so roofs may need the slope-variants list.
- The drawn sheet remains the colour source: still dull/dark. Relative-value use reduces this, but the absolute hue/chroma anchor might still be off. Photo hue hint can disagree with the sheet.
- Over-fit to 5 buildings; avoid per-subject constants (the rules above are general; only thresholds are calibrated on the 5).
- Over-smoothing: removing noise may remove legit detail (banding, quoins); keep feature and edge exceptions.

## 7. Cost
$0. All pre-pass and build work is numpy on cached lists/sheets. No fal, no LLM calls. **Optional, only if the roles prove unreliable:** one list-prompt tweak so every `C` line carries a `role` (wall/trim/roof/accent/glass) and a lit and shaded colour; that needs a re-run of the list stage (small LLM spend, would need approval). Not part of the plan.

## 8. Rough build order (if approved)
1. Port metrics (`blotch27.py` -> `score27.py`) and run the calibration test on existing variants (no build, free).
2. `palette27.py` for the 5 subjects; swatches PNG for Utkarsh to eyeball *before* anything is built.
3. Constrained build hook (`N27_PALETTE=1`), run on 5 subjects, compare to A2 on blotch metrics and crops.
4. If it passes: new subjects.

## 9. Questions for Utkarsh
1. Is a **calm, 3-5 block wall** the look he wants (Minecraft-builder style), or should the model stay close to the sheet's mottling (more "painterly")? That decides how hard to flatten.
2. For St James: is the cream/brown patchwork he dislikes the *shading* in the drawing or the picked blocks? Does he want one wall block with a slightly darker/lighter variant, or two distinct materials?
3. Which of his by-eye verdicts can I treat as ground truth for the calibration (UC sandstone > grey; St James S not better; cathedral brown blotches bad)? Any others?
4. May the palette use stairs/slabs and flat blocks (concrete/terracotta) on trim, roof and domes, though not on large walls?
5. Is a one-time list prompt tweak (role + lit/shade colour) acceptable if roles prove unreliable?
