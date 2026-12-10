# Playlist findings: "Minecraft Color Theory" by Gneiss Name (research only)

Playlist: https://youtube.com/playlist?list=PLG3c6xiWL1cpUvtA_eWNY-QofcWSAp0cY (20 videos, all by the channel "Gneiss Name").
Source: TubeAlfred `youtube_playlist_get` + `youtube_video_transcript` (English auto-generated captions). **All 20 transcripts were retrieved**; none needed the description/comments fallback. Transcripts saved as plain text in `v27/playlist/vNN_<id>.txt` (local scratch, not committed).
Caveat: auto-captions, and the videos are visual (3D colour-space worlds). Block names are taken from what the narrator says; where the speech-to-text is garbled I mark it "(?)". Nothing here was checked against the frames.
Perspective: the author is a *colour-space* analyst, not an architecture builder. The playlist is strong on **how to measure and compare block colour** and thin on trim/roof/depth rules. Those came from the builder guides in `PALETTE_PROPOSAL.md`.

## 1. Per-video notes

### 1. RGB Block - https://www.youtube.com/watch?v=fl7KivlusfE (3:55)
- Builds one display-entity "block" with ~1,500 colours; averaging all six sides lands in the middle of the RGB cube.
- "The most average block we have in the game color wise ... is cobblestone."
- Normally he looks at a **single face**, "not taking all six sides ... into consideration cuz you don't really do that when you're building." -> face-specific colour matters.
- HSL/HSV are easier for humans, but commenters point out they don't match human perception; he plans a more perceptual space.
- Palette/technique content: low.

### 2. Missing Colors - https://www.youtube.com/watch?v=1ODoe5cNUuI (9:52)
- Blocks sit sparsely in colour space; big empty regions (no shulker-coloured block, little in blue/purple). Isolated colours make it "very hard to bridge" into gradients.
- "The more options you have the more texture you can add, the smoother the gradient you can do": you jump block to block.
- "White" blocks are not pure white: white concrete next to pure white "looks really gray".
- Minecraft is moving toward more realistic, muted colours.
- He made 18 custom flat-colour gap colours; says a real block needs a texture whose *average* is that colour.

### 3. 1.19 Spectrum - https://www.youtube.com/watch?v=guiVFp1m6w8 (14:09)
- Two uses of the 3D spectrum: (a) **add texture/variety**: look for blocks *close in colour* to your base (e.g. a spruce house); (b) **gradients**: move "in a line" from block to block; "the closer the block is in space here the smoother the transition".
- Copper oxidation stages are their own gradient; he paired prismarine bricks with copper, and warped wood with copper sometimes.
- Face categories: six-sided same texture / side-only / top / bottom textures; separate selectors for gravity, glass, light-emitting, live coral and shulkers (they vanish at distance).
- Animated blocks (prismarine) are averaged over the whole animation.
- A big gradient wall of every grey block (black->white concrete) "still looks pretty poor even at this distance"; a gradient with every block through 100 is "super smooth"; viewing distance decides whether block steps show.
- Specific palettes named: copper gradient + prismarine bricks / warped wood.

### 4. 3D Block Spectrum 1.16 - https://www.youtube.com/watch?v=R-Gd_9mEfWY (11:43)
- Average texture colour -> RGB coordinates; blocks compressed by /3 with "very little overlap".
- Blocks with different side/top colours are separable by selectors (acacia log: orange top vs grey side; barrels, blast furnaces).
- Observations on near-colour neighbours: bricks are often paired with granite/smooth granite, sometimes terracotta; brown mushroom block is "really close to the same color" but "I don't think it goes well with it"; exposed mushroom blocks are close to birch; end stone is closer to sandy colours than to yellow.
- Takeaway: **proximity in average colour does not imply the two blocks look good together** (texture/pattern matters).

### 5. RGB vs HSL vs HSV Color Spaces - https://www.youtube.com/watch?v=2kDuYv3ocxU (11:18)
- Explains RGB cube -> HSL cylinder (hue angle, saturation radius, lightness axis) -> HSV. Neutral greys run down the middle.
- Prefers HSV. Displayed only six-sided blocks.
- Little block-picking advice.

### 6. 1.20 Color World Release - https://www.youtube.com/watch?v=khThgcKWsHk (10:28)
- Gradient rule: "you want to kind of keep moving through blocks that are relatively close to each other ... the spacing between each jump to a different block to be about the same". -> **even steps**.
- Gradient block choice "very different based on the build": you may not want something noisy, or you may want smooth blocks. Honey block "might be a little bit too noisy"; orange concrete or raw gold kept "the same texture".
- Variety: a large area of one block "can tend to look really flat"; look at blocks inside a sphere around it in colour space - "all basically the same color" - and pepper them in. Random placement didn't look great: "you probably want to do more thought into it". (Close to "clumps not splatter".)
- Top textures vs side textures: e.g. warped nylium uses the top.
- Animated, biome-tinted and path blocks: special handling.

### 7. What is CMYK - https://www.youtube.com/watch?v=e0Nw6WzrdTg (3:37)
- Additive vs subtractive; K saves ink. **No block-picking content.**

### 8. 1.20 Color World update 1.1 - https://www.youtube.com/watch?v=XNvzQM2ocS4 (4:13)
- Adds chiseled-bookshelf permutations and creative blocks; text-entity RGB cloud. **No block-picking content.**

### 9. Using HSL to convert a build to black and white - https://www.youtube.com/watch?v=8a0BfnJXpwc (4:08)
- Desaturate a block by moving to the grey axis at the **same HSL lightness**; nearest block = its greyscale equivalent (amethyst -> light gray concrete powder; yellow wool -> string/concrete powder/polished andesite).
- Works from one side only; buggy. -> A "value-only" projection for checking value contrast separately from hue.

### 10. Geology and the Munsell Color System - https://www.youtube.com/watch?v=Io-XayrowBc (14:16)
- RGB/HSL/HSV "don't accurately reflect how the human eye sees color ... an issue if you're trying to use them to compare or pick colors to use together. Ideally you would want to use a perceptually uniform color space to make ... a block palette."
- Munsell separates hue, value and chroma into (approximately) uniform steps; value 0-10, hue 10 steps.
- Soils: "matrix color" = dominant colour of a soil, with separate grey depletion spots. Texture colours of dirt/mud/clay = 10YR hues.
- Doesn't add Munsell (no easy sRGB conversion); will focus on newer, more uniform spaces.

### 11. Color Schemes, Featuring HermitCraft Season 8 - https://www.youtube.com/watch?v=-wRFaM7KKmk (10:01)  **(most builder-relevant)**
- He builds "in a rather mechanical way" with rules.
- **Monochrome**: one hue, variety from tints/shades/tones. Grian's crimson and warped Diagon Alley buildings.
- **Analogous**: adjacent hues; "limit the most distant colors to be about 90 degrees from each other". GeminiTay's cottagecore base: bulk green/orange, Birch and Sandstone "bridging that gap in the yellows"; neutrals plus a few colour splashes.
- **Complementary**: opposite hues = highest contrast; overused it is "garish". Use less saturated colours plus "a splash of a saturated color for an accent". Copper aging ends are near opposites (Scar's base: copper + brown/orange). "It's usually better if you don't" have equal parts. Neutrals "work with almost any scheme".
- Split-complementary, triadic (one primary, others as accents), tetradic.
- **Neutral + colour splash**: Pearl's base is nearly all neutral with one saturated colour; Impulse's base has two.
- Palettes named: crimson wood / warped wood; birch + sandstone; copper (oxidized) + browns; purple glass + oxidized copper + acacia (triadic).

### 12. A perceptual color space in Minecraft (Oklab) - https://www.youtube.com/watch?v=nJlZT5AE9zY (15:38)
- RGB interpolation darkens the middle of a gradient; linear RGB helps; HSB doesn't keep perceived brightness equal across hues (blue vs yellow) and doesn't keep hue constant.
- OKLab (2020) is perceptually uniform; straight lines in it give evenly spaced transitions. "There is no perfect color space."
- Experiment: gradient from the same two endpoints in RGB vs OKLCH. He expected little difference with Minecraft's limited palette, "and I'm absolutely wrong. It made a huge difference." RGB red->lime went red wool ... lime; the OKLCH path curves through the middle via bamboo. He prefers OKLCH in both cases.
- Blocks are placed by *average colour*.
- Teases texture noise: melon has a good average colour but "the individual colors of the texture make it too noisy to use for most things."
- Axiom mod adds CIE Lab block colour data.

### 13. The Real Missing Colors of Minecraft (1.20) - https://www.youtube.com/watch?v=EIlp8wyY97c (10:58)
- Redoes "missing colours" in OKLab: grid of OKLab points, distance to nearest block, iterative farthest-point selection (16 colours x rounds).
- The most-distant colours are all very saturated; as a builder "less saturated colors are easier to blend in with things and it looks a little bit more natural".
- "Minecraft can display color differently ... using blocks which makes the colors a little bit darker ... because of how Minecraft renders lighting". -> Texture colour != in-game rendered colour.
- Gaps between existing colours (filling the palette for blending/dithering) may matter more than extreme missing colours.

### 14. Are the new 1.21 paintings really that dark? - https://www.youtube.com/watch?v=khsviAjdjHg (2:05)
- Plots every pixel of a painting in OKLab, size = abundance; weighted-average colour per painting and per group. New Kristoffer paintings are "a little bit darker, but not by that much".
- Method only: abundance-weighted average in OKLab.

### 15. How to average color - https://www.youtube.com/watch?v=e0HM_vfSuDw (7:46)
- Averaging sRGB channels gives a result **darker** than the true average (gamma). Linear-light averaging is better; OKLab averaging is "technically the most correct".
- Difference is large for high-contrast textures: he picked orange glazed terracotta, "about 15 blocks" shift in his colour world.
- His earlier colour-world values came from Photoshop's average filter with gamma applied; he'll switch all averaging to OKLab.
- Photoshop tips: Lab mode for averaging; blend RGB with gamma.
- Minecraft brightness slider is a gamma adjustment.

### 16. Why does Minecraft keep adding new color formats? - https://www.youtube.com/watch?v=p-TzJihKn1Q (5:02)
- Six inconsistent colour formats (particles, glow, text, leather armour dye stacking). **No block-picking content.**

### 17. Block Texture Noise - https://www.youtube.com/watch?v=4meYZQZFuaA (10:11)  **(key for busyness)**
- "When picking blocks for a palette it's not good enough just to look at the average color." Three blocks with almost the same average colour are not interchangeable.
- **Noise = average OKLab-type colour distance of each pixel from the block's average colour** (copper ore noisy; grey concrete uniform).
- A second measure, "kernel noise": compare each pixel with its 5x5 neighbourhood; small for large smooth colour regions, large for fine speckle. Separates bands/stripes (observer side, sculk catalyst) from speckle. He says it needs more work.
- Noise normalised 0-100; filter "only show blocks below X".

### 18. 1.21 Color World - https://www.youtube.com/watch?v=bQ_dgs02zoc (21:12)
- All maths now in OKLab; display in OKLab / HSB / sRGB, plus a noise display (modified HSB with noise on Y).
- **Mean vs median colour**: mean = block as one colour, "useful when viewing builds from far away"; median = more representative of the dominant colour, "useful for builds when viewed up close".
- Face selectors (top/side/bottom; smithing-table bottom is red, top grey).
- Noise filter 1-10 removes the noisiest blocks; at 10 only near-uniform blocks remain (concrete, glass, shulker bottoms). Shows "a huge lack of these green colors".
- Animated textures: average all frames. Biome-dependent leaves not included (biome regions are 4x4).
- Orientation limits (observer, cartography table) matter for which texture shows.
- Bimodal blocks (orange glazed terracotta: blues + oranges) -> the average is a muddy brown; "technically there should be two colors" and it should appear in two places.
- Overlays (lichen on dirt -> grey-green) shift colour.
- Spreadsheet of every texture with mean/median/noise.

### 19. Mean Shift Clustering - https://www.youtube.com/watch?v=HuW9qJbL0xM (14:13)
- Distance-view art: a block = one pixel = mean colour. Close-up decoration: all colours in a block matter.
- Mean and per-channel median fail on **multimodal** textures (cornflower, orange terracotta); nearest existing pixel to the mean can be the least representative colour.
- Median cut fails on few-colour Minecraft textures (deepslate copper ore comes out grey). K-means works but is random and needs k.
- **Mean shift clustering** (density mode seeking) gives good dominant colours: cornflower blue, birch white (not grey), TNT red+white (not pink), powered-bulb red pixels preserved. Downside: fails when all points are very close (red wool's 36 shades).
- Dominant colour = cluster with the most pixels. Merge clusters closer than ~5 (units in his world) ; 10 merges almost everything.
- Will replace "median color" in the colour world with mean-shifted dominant colour. Made a flat "bare-bones" resource pack from the clustered textures.

### 20. Movie Color Animations - https://www.youtube.com/watch?v=7mArP3bdar4 (13:23)
- "Averaging colors is an evil process": averaging contrast yields neutral, washed-out colour.
- Averaging blue+yellow: sRGB -> grey, linear RGB better, OKLab -> light blue (blue is farther from neutral than yellow).
- Dominant colour (clustering) gives brighter, truer results than the average for a "palette" picture.
- Animated OKLCH colour-space display of a trailer / Shrek. Method only.

## 2. Cross-video synthesis

### Consensus (repeated across videos)
1. **Use a perceptual space (OKLab/OKLCH) for comparing and interpolating block colours**, not RGB/HSL/HSV (v10, v12, v13, v15, v18, v20). OKLCH changed gradient block choices "a huge difference" (v12).
2. **Average in linear light or OKLab, never plain sRGB** (v15, v20). Our `blocks.json` already uses the OKLab mean, so we are aligned.
3. **Average colour alone is not enough**: blocks with the same average differ in texture noise and are not interchangeable (v17, v12 "melon too noisy", v4 brown mushroom vs brick).
4. **Mean is a distance-view colour; the dominant/clustered colour is the close-up colour** (v18, v19). Multimodal/bimodal textures need several representative colours (v18, v19, v20).
5. **Gradients move block-to-block along a line with even spacing; closer blocks = smoother transition** (v3, v6). Texture/noise should stay consistent along the gradient (v6). Viewing distance decides whether steps show (v3).
6. **Variety comes from neighbouring, same-colour blocks, placed deliberately** (sphere in colour space, v3, v6). Random peppering was judged not good (v6).
7. **Neutrals work with almost any scheme; muted colours blend better than saturated ones** (v11, v13). Accent = a small splash of a saturated colour (v11).
8. **Hue-relationship schemes**: monochrome, analogous (<= ~90 deg hue span), complementary (unequal parts), triadic/split (one primary, rest accents) (v11).
9. **Use the face that will actually be seen** (side for walls, top for roofs/floors) (v1, v3, v4, v6, v18).
10. **Rendered colour is darker than the texture colour** because of Minecraft's lighting (v13). Same class of problem as our sheet-vs-photo lightness mismatch.

### Disagreements / tensions
- **Variety vs calm.** v6 says a large one-block area "can tend to look really flat" and adds same-colour neighbours; our proposal and the builder guides say walls should be calm, with variation only in clumps. Reconcile: variety only from *near-identical* neighbours (dE small, same texture class), in clumps, never contrasting blocks.
- **Proximity != harmony.** v4: brown mushroom close to brick but "doesn't go well". So a small dE is necessary, not sufficient; busyness/pattern must be checked.
- **Even gradient steps** (v6) vs our proposal's ramp steps of 3-8 dE: compatible, but add an *evenness* constraint.
- **Dominant colour vs mean.** v18/v19 argue for dominant colour up close; our block table only has the mean (+stddev). Not a contradiction: add dominant colour as a second descriptor.
- No video gives ratios like 60/30/10 or trim/roof rules; the playlist does not contradict those builder-guide rules, it just doesn't cover them.

### Specific block palettes / combos named in the playlist
| Combo | Video | Use |
|---|---|---|
| Copper oxidation stages (own gradient) + prismarine bricks; sometimes warped wood | v3 | gradient / cool-warm pairing |
| Bricks + granite / smooth granite; sometimes terracotta (brown mushroom close but "doesn't go well") | v4 | brick walls |
| End stone ~ sandy colours; exposed mushroom blocks ~ birch | v4 | sandstone / pale wood neighbours |
| Crimson wood, warped wood (monochrome) | v11 | monochrome builds |
| Birch + sandstone bridging green/orange (analogous) | v11 | cottagecore |
| Oxidized copper + browns/orange (complementary, copper aging ends) | v11 | complementary |
| Purple glass + oxidized copper + acacia (triadic) | v11 | accent triad |
| Neutral tones + one/two saturated splashes (Pearl, Impulse) | v11 | neutral-plus-accent |
| Honey block too noisy in a yellow->grey terracotta gradient; orange concrete / raw gold smoother | v6 | gradient texture consistency |
| Deepslate bricks + same-colour neighbours for variety | v6 | wall variety |
| Amethyst -> light gray concrete powder; yellow wool -> polished andesite (greyscale equivalents) | v9 | value-only matching |

Caveat: the narrator rarely lists full ordered ramps; these are pairings, so preset ramps below are *candidates to verify against `gradient_chains`*, not quoted ramps.

## 3. What this changes in palette27 (proposed edits; PALETTE_PROPOSAL.md not edited)

### A. Block colour descriptors (block-table upgrade, extends 4.4)
1. Keep the **OKLab mean** (already in `blocks.json`) for far-view / overall matching.
2. **Add a dominant colour** per block: mean-shift (preferred, deterministic) or a small k-means in OKLab over texture pixels; store the top 1-3 clusters with pixel share (v18, v19). Match walls on the dominant colour when the texture is multimodal, and flag bimodal blocks (two clusters each > ~30%).
3. **Add a texture-noise score** like v17: mean OKLab distance of pixels from the block's mean (our `l_stddev`/`spatial_contrast` are close but L-only). Optionally add the 5x5 "kernel noise" to separate speckle from bands/stripes.
4. **Face-specific colours**: match walls on the side face, roofs on the top face (already flagged `faces_differ` in the data; v1, v3, v18).
5. Note the rendered-vs-texture darkening (v13): keep colour comparisons *relative* within a role, as the proposal already does.

### B. Rules we could encode
1. **Same-noise rule**: blocks mixed within one role/ramp should have similar texture-noise (within a tolerance); penalise mixing a noisy block into a smooth ramp (v6, v17).
2. **Near-colour neighbours only for variety**: salt variants only from blocks within a small OKLab radius of the base (a "sphere"), same texture class, placed in clumps (v3, v6 + proposal 4.3).
3. **Even ramp spacing**: ramp steps should be similar in size (ratio max/min step <= ~2) (v6).
4. **Hue-scheme check**: classify the palette's hue span in OKLCH: monochrome / analogous (<= ~90 deg) / complementary (~180 deg). Complementary only allowed if one side is an accent <= 10% and saturation is low (v11).
5. **Neutral anchor**: at least the main wall or trim should be low-chroma so accents read (v11, v13).
6. **Gradient path in OKLab/OKLCH**, not RGB (v12).
7. **Named block as tie-break** stays; the playlist agrees that average-colour proximity is not enough (v4), so keep texture/family terms.

### C. Preset ramps (candidates; verify with `gradient_chains` and by eye)
- **Grey stone**: stone, stone_bricks, andesite, polished_andesite, smooth_stone, tuff, cobbled_deepslate, deepslate_tiles (value ramp dark->light; noise varies, so split into a smooth set and a textured set).
- **Sandstone / pale**: smooth_sandstone, sandstone, cut_sandstone, end_stone (v4 says end stone is sandy), birch_planks as pale neighbour.
- **Brick / warm**: bricks, granite, polished_granite, terracotta; exclude brown mushroom block (v4 "doesn't go well").
- **Copper**: copper -> exposed -> weathered -> oxidized (own gradient, v3).
- **Woods**: spruce, oak, birch, dark oak, crimson, warped as monochrome sets (v11).
- **Roofs**: slate-type (deepslate_tiles, polished_blackstone) and copper ramps; nothing specific in the playlist.
Use `data/blocks.json` `gradient_chains` to order each preset by OKLab L and drop blocks whose noise differs strongly from the base.

### D. Evaluation checks to add
1. **Noise-consistency**: std of texture-noise across blocks used in a wall; target small.
2. **Ramp evenness**: max/min OKLab step within a role ramp.
3. **Hue-span**: OKLCH hue range of the palette (excluding accents) <= ~90 deg.
4. **Dominant-vs-mean agreement**: if a block's dominant and mean differ a lot (multimodal), flag it.
5. Keep the existing blotch metrics and calibration against Utkarsh's by-eye verdicts.

### E. What does NOT change
- Role-based palette (wall/trim/roof/accent/glass), clumps not per-cell, features restricted to palette, relative-value use of the sheet, $0 / no LLM.

## 4. Contradictions with PALETTE_PROPOSAL.md / earlier research
- None hard. Soft tensions: (1) "large one-block area looks flat, add variety" (v6) vs calm-wall goal; (2) dominant colour preferred for close-up over mean (v18/v19) while the proposal uses only the mean; (3) average-colour proximity does not guarantee a good pairing (v4), so the proposal's dE-based cost needs the noise term. The proposal already has a texture-variance penalty, which the playlist supports and strengthens.

## 5. Videos with little or no block-picking content
7 (CMYK), 8 (colour world update), 14 (paintings darkness), 16 (colour formats), 20 (movie barcodes). All 20 transcripts were available.
