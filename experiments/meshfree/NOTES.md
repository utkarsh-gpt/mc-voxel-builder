# Bloxy mesh-free pipeline experiment (2026-12-06)

Question: can we drop the Tripo multiview-to-3d mesh stage ($0.30/job, ~110 s) and build the voxel model straight from
the 4 ortho drawings (front/right/back/left) + the existing paint/shape/carve/palette/albedo/features/combined(stamp_v2) stages?

## Plan
1. Work dir /workspace/bloxy-meshfree-exp (repos untouched). Pipeline code = copy of /workspace/bloxy-seed/backend-run/bloxy_pipeline
   (identical to bloxy-backend main 10b1bb4 except llm.py uses the claude CLI transport).
2. Subjects (existing drawings + Tripo-mesh baselines in /workspace/bloxy-seed/run): fox_f, panda_s, castle_s, tavern, clock_tower, double_decker.
3. Per subject copy the run dir to runs/<slug>/, delete everything mesh-derived (out/input_lowpoly.glb, art/input_lowpoly*.json,
   art/input_shapefit*, out/v2, out/albedo|combined|features|grad|glass, art/final/*voxels*, output/), keep drawings, parts list,
   views, LLM caches (out/cache) so features/style reuse cached answers.
4. scripts/hull.py: visual hull from the 4 elevation silhouettes (ortho_carve.mask_of masks, no top view exists):
   per-view flip voting by reprojection IoU, z-pair (front/back) and x-pair (right/left) combined, intersection -> occupancy
   at ~96 res; marching cubes -> trimesh with vertex colours projected from the drawing the normal faces; save as
   out/input_lowpoly.glb in pipeline frame (front=+z, y up) + art/input_lowpoly.json (fal_shape.voxelize, local) + meta
   (model "visual_hull", no url).  Variants: strict AND of all 4 vs pairwise-OR (robust to inconsistent AI views).
5. Run the unmodified pipeline from start="paint" (paint -> shape (4-way yaw) -> carve -> palette -> albedo/features -> combined -> export).
   fal_io.call/upload/download are monkeypatched to raise -> guaranteed zero fal. LLM: only cached features/style calls; parts/sheets skipped.
   BPM=1 (40-block footprint default), never V2_NO_LLM.
6. Metrics vs Tripo-based output/model.json: voxel IoU (best of 4 yaws, bbox-centred, small shift search), dims, block counts,
   hull reprojection IoU, runtime, cost; side-by-side isometric renders (numpy/matplotlib) in out-compare/.
7. Failure modes: concavities (courtyards, between legs, under arms), hidden volumes, thin parts, inconsistent AI views.

## What was actually run (2026-12-06)
- scripts/hull.py (visual hull -> marching cubes GLB with projected vertex colours -> art/input_lowpoly.json), scripts/run_exp.py
  (deletes mesh-derived files, builds hull, runs pipeline from 'paint' with fal_io.call/upload/download patched to raise),
  scripts/compare.py (metrics + PIL isometric renders), scripts/batch.sh.
- Variants: rect = plain 4-view hull (union per view pair, intersection across axes); round = superellipse (p=2.5) per slice run-pair
  (for parts.json organic subjects); rect-bpm2 = rect at BPM 2 only to match the tavern/clock_tower/double_decker baselines,
  which were built at BPM 2 before the BPM 1 rule.
- Fix needed on the way: several sheets are studio renders on a grey backdrop with cast shadows (tavern, castle, clock tower, bus);
  ortho_carve.mask_of (rembg | non-white) returns the whole canvas there -> hull.robust_mask falls back to rembg + vertical opening.
- Spend: fal $0.00 (network calls disabled). LLM (claude CLI, features-grid re-reads only; parts/sheets/style cached) ~$0.13 for the
  final runs, ~$0.25 including discarded first attempts.

## Results (out-compare/metrics.json, *_compare.png)
see final report table. Verdict: viable only for some subject types, not as a blanket replacement.
- Good: compact organic subjects with consistent drawings (panda round IoU 0.68, fox round 0.54 but silhouettes match the drawings
  better than Tripo: 0.93 vs 0.70), simple box buildings (tavern at matched BPM: IoU 0.65, drawing fit 0.90 vs 0.82).
- Bad: castle (front/left 'ortho' views are actually 3/4 perspective renders -> blob, no towers/courtyard), clock tower spire lost
  (thin part) + right view shadow, bus tiny at BPM1 and noisy colours, every hull is fatter (bbox fill +30..100%).
- Animals come out bigger than the Tripo runs (39x58x43 vs 30x43x33 fox): the axis-aligned hull hits the 40-block footprint rule
  exactly, the Tripo meshes landed at 30-34. Needs a compact-animal cap for parity.

# Round 2 (2026-12-06 ~01:40): from-scratch mesh-free design, work in v2/
Box: 8 CPU, 15 GB RAM (~2 GB free, shared), no GPU, no torch -> depth via onnxruntime + Depth Anything V2 small ONNX (v2/models/da2s.onnx).
Directions considered:
 A. direct voxel carving at block scale (R=3 subvoxels/block), pair-consistency (AND when views agree, OR when not), top view when present,
    per-slice priors (superellipse organics / rectangle buildings), see-through holes carved when paired views agree,
    silhouette completion at block level so thin parts survive.
 B. A + depth fusion: DA2 disparity per view, robust (L1) affine fit to the hull's own surface depth, carve voxels in front of the
    predicted surface from each of the 4(5) views (recovers concavities the silhouettes cannot see: under chins, between legs, recessed walls).
 C. part-based assembly for buildings: one Opus call per subject (claude CLI) reads the 4 drawings and returns primitives in block coords
    (box, cylinder, cone, pyramid, gable prism, ellipsoid); voxelise; variants raw and intersected with dilated hull.
 D. single 3/4 view (the existing reference photo refs/input.png, no new images): DA2 depth + assumed camera + mirror symmetry. Time-boxed.
 E. (rejected) LLM writing voxels directly / per-voxel classification: too many tokens, spatially unreliable.
 F. (needs new images) more views (diagonals/top) for a better hull; true iso render with fixed camera for D.
Colour for all: per exposed face sample the matching view, k-means sub-palette mapped to full solid MC blocks (blocks.json),
no glass except LLM-labelled window cells in C, no creaking_heart/emissive/gravity/cutout blocks. Output mc_blocks model.json via mc_render.attach_bake.
Scale rule: buildings longest horizontal 40 (height cap 64); animals compact: footprint 32, height cap 44.

## Round 2 results (v2/)
Code: v2/lib.py (masks, carving, depth fusion, colour, palette, model.json), v2/parts.py (LLM primitives), v2/single.py (one photo),
v2/run.py <A|B|C|Cs|C2|D> <subjects>, v2/evaluate.py. Results: v2/results/<subj>__<method>/{model.json,report.json};
renders + metrics: v2/compare/; viewer-loadable exports: v2/export/ (checked with viewer/js/loader.js parseVoxelArt).
Ranking: 1) C LLM parts (Sonnet ~$0.10/subject is as good as Opus $0.23-0.44): cleanest, readable, handles perspective/inconsistent
 drawings (castle), hollows, courtyards. Loses fine facade detail and colour nuance.  2) A/B carving: free, <1 s, very faithful to clean
 orthos (bus, tavern, clock tower, cottage), but fat for organics/castle, colour noise on shaded drawings; B (depth) trims fullness
 ~10-20% on organics, little effect on buildings.  3) D single photo: not viable (bas-relief, wrong back, 3/4 photos misread).
LLM spend round 2: Opus 7 calls $2.17 (5 were not intended: the C2 batch called Opus for every subject), Sonnet 2 calls $0.21.

## Round 3 (v3/) — B carve+depth + cheap LLM structural hints (2026-12-06)
- Code: v3/hints.py (2x2 composite of the drawings + compact-JSON hint prompt, claude CLI, cache + direct-API cost estimate),
  v3/build.py (B0 = no hints, Hh = Haiku, Hs = Sonnet), v3/evaluate.py. Results v3/results, sheets v3/compare, exports v3/export.
- Hints: unreliable_views, symmetric_x, slices round/square, subtract (courtyard/arch/gap/hollow), thin (cone/cyl/box), upper
  (separate towers above a height, with footprints -> removes the visual-hull "phantom tower grid").
- Geometric guards were essential (Haiku alone flagged flat views as angled, invented a bus gap, made the bamboo a blob):
  drop a view only if its pair IoU < 0.85; symmetry only if front mirror IoU >= 0.85; arch/gap only where a drawing shows
  background; courtyard = hull eroded 2.5 blocks in the hinted height band; thin parts must be thin (xz area <= 25%) and
  inside the silhouettes; removals capped.
- Outcome: hints neutral (+-0.01) on flat-drawing subjects; castle is the only big win (courtyard + 4 corner towers + keep with
  Sonnet; Haiku misplaced one tower). Animals unchanged. Colour (muddy on shaded renders) is now the main weakness.
- Spend round 3: $0.528 CLI over 27 calls (prompt iterations included). Production estimate: Haiku ~$0.0014/call
  (1053 image + ~740 text tokens in, output as the CLI reported), Sonnet ~$0.009/call.

## Round 4 (v4/) — "C-first": LLM parts skeleton + shape matching + colour matching (2026-12-06)
- Code: v4/parts4.py (parts prompt on ONE composite image; Haiku/Sonnet calls cached in v4/cache; r2 Opus/Sonnet caches reused),
  v4/build.py (<src haiku|sonnet|opus> <raw|m>; V4_COLOUR=px drawing colours (default) | llm part colours -> suffix L),
  v4/evaluate.py, v4/closeup.py. Results v4/results, sheets v4/compare, exports v4/export.
- Shape matching: trusted views (pair IoU >= .85 -> both, else the one agreeing better with the skeleton); global extent snap;
  trim outside trusted silhouettes (0.5-block tolerance); add back where BOTH axis views miss material (carve+depth voxels),
  else extend the nearest part's depth column into silhouette pixels touching the model; LLM subtract regions protected; added
  voxels inherit nearest part id. Consistently +0.05..0.15 drawing match and large thin-part recall gains.
- Colour matching tried: per-part robust medians (dark/muddy), LLM-palette voting + exposure calibration (fragile: thin trims and
  gable ends skew it), drawing-pixel clusters with per-part smoothing (default 'px': faithful facades e.g. tavern half-timber,
  bus windows, but shaded roofs/walls read darker/tan). LLM part colours on the matched shape (SmL) look cleanest overall.
- Spend round 4: $0.596 CLI (7 Haiku, 5 Sonnet composite calls). Production per call: Haiku $0.0006 (JSON only) .. $0.008 avg
  incl. thinking-sized output; Sonnet $0.013 .. $0.026 avg (max $0.033).

## Round 5 (v5/) — "B-first": carve+depth base, validation-gated LLM shapes (2026-12-06)
- Code: v5/build.py (imports v4 build helpers), v5/evaluate.py, v5/closeup.py. Results v5/results, sheets v5/compare, exports v5/export.
- Checks (regions, not global): (a) ghost grid = heights where both axis silhouettes split into >=2 runs (fires if >=3% of base);
  (b) pair outline XOR rays when pair IoU < 0.85; (c) thin drawn features <3 blocks with <60% projection support;
  (d) see-through holes drawn in only one view of a pair. LLM gate = a or b or d (c is fixed LLM-free by extend-nearest).
- When gated: Sonnet parts (cached; r2 for castle/panda, r4 composite for the rest) intersected with the base in a/b regions,
  shape-validated ghost removal (far from shapes AND silhouette-redundant), shapes added on thin rays, LLM subtract ops kept if
  >=90% silhouette-redundant. Colour: drawing clusters (r4 px) + LLM colour where shape-covered or where it agrees (dE<20).
  6-connected fragments < max(4 blocks, 0.5% of the largest) dropped. Top drawing now used for colour when present.
- LLM needed: fox (b, IoU 0.839), panda (d), castle (a+b), tavern (a), clock tower (b); skipped: bus, cottage.
- Spend round 5: $0.00 (all parts cached).

## Round 6 (v6/) — router + gated shapes + thin add-back, with pass renders (2026-12-06)
- Code: v6/build.py (stages saved to results/<s>__V6/stages.npz), v6/evaluate.py, v6/passes.py, v6/validate.mjs.
- Router: mean outline rectilinearity of the 4 silhouettes (approx-polygon, axis-aligned share): >=0.37 building, <=0.27 animal,
  between -> LLM parts roof/window/door share. Fox 0.13, panda 0.22 -> animal; castle 0.46 ... clock tower 0.75 -> building. No LLM needed to route.
- Animal path = SmL + new cap: parts may not exceed visual hull (+1 subvoxel) -> fox 0.932 match / thin 0.861, panda 0.921 / 0.542.
- Building path = v5 checks with pair check retuned (IoU<0.80 AND disagree area >=4%); r4 thin add-back (b1+b2) on both paths; fragments.
- LLM called: fox, panda (animal route), castle (a+b), tavern (a), clock tower (b right/left). No LLM: bus, cottage.
- Pass renders: v6/passes/<s>_passes.png, overview.png, castle_walkthrough/01..15, test_results.md/.png. Exports v6/export (loader OK).
- Spend round 6: $0.00 (all parts cached).

## Round 7 (v7/) — free fixes + six-view single-sheet fal test (2026-12-06)
- Code: v7/build.py (from v6), evaluate.py, passes.py, validate.mjs; sheet test in v7/sheet/ (gen.py, split.py, run_sheet.py, report.py).
- Fixes: (1) subtract guard = drawn-outline loss <= 0.3% (fires only if parts carry subtract ops; cached Sonnet parts have ~none),
  parts-empty removal min 3 blocks / >1 block from shapes, invisible interior hollow (2-block shell; fill_holes metrics unchanged);
  (2) animals: core-extent snap clamped 0.9-1.1, per-view thin fill from carve, one-view hole cut gated by drawing match (panda: rejected,
  white fur is detected as 'holes'); (3) fragments: keep + bridge pieces that add >=30% unique drawn silhouette, lib debris drop bypassed;
  (4) missing view: pair check N/A, colour mirrored only if front L/R symmetry >= 0.90 (cottage 0.862 -> no mirror);
  (5) same-part colour islands <= 2 blocks recoloured (castle 77). Thin fill / add-back may not undo shape removals.
- Results vs v6: fox thin .861->.917, panda thin .542->.662 & match .921->.933, castle match .832->.857 thin .787->.856;
  others unchanged. Fullness unchanged (Tripo-relative fill_holes metric; no free evidence for open concavities).
- Sheet test: 11 nano-banana/edit calls = $0.4378. LEFT panel copied FRONT in 5/7 first sheets; top missing/duplicated in several;
  castle sheet drawn in perspective with shadows; labels/grey backgrounds appear. Split + panel validation (left = mirrored right,
  top != elevation) drops bad panels. Sheets helped clock tower / cottage / panda IoU-vs-Tripo a little, hurt castle/fox/tavern.
- LLM spend round 7: $0.00 (cached parts; sheet subjects alias the cached parts of the same object).

## Round 8 (v8/) — rebase on v6 + cleanliness gate + sheet parsing (no fal, no new LLM)
Spend: fal $0.00, LLM $0.00 (all parts from cache; no new parts_* cache files written; extras built with `claude` off PATH).

### Part A
- v8/build.py = v6 geometry + only the look-neutral v7 bits: colour-island cleanup, missing-view colour mirror (symmetric only),
  interior hollow (now 26-connected erosion: the 6-conn v7 shell had diagonal see-through holes -> black panels on the castle keep).
- Cleanliness metric `cleanliness(B)` (prot% + 100*jag + small + 0.5*wire%; lower = cleaner) used as a local gate.
- Thin fill: offered through the gate; on all 7 subjects every candidate was detached -> 0 added (fox 2 offered, panda 1).
- Fragment rescue: tried with 6-conn bridges (castle kept 5 pieces -> a free-standing grey pillar beside a tower, and an
  L-shaped hook in the courtyard: both read as debris although the metric passed) -> DISABLED (`THR["rescue_fragments"]=False`).
- Result: v8 geometry == v6 on all 7 (solid diff +0/-0), metrics identical to v6, cleanliness == v6
  (fox 3.94, panda 4.28, castle 0.06, tavern 2.04, clock 0.24, bus 0.20, cottage -0.29; v7 was 6.6/8.5/32.6/2.26/...).
  Visible differences vs v6: none in shape; tiny colour-speckle reduction (roofs). Renders: v8/compare/<s>_v6_vs_v8.png,
  v8/compare/castle_closeup_v6_v8.png.
- Extras (no cached parts -> offline fallback, LLM gate WOULD fire on all 4): pagoda IoU-T .639 match .962; santorini .355/.763
  (sheet shadows + grey ground -> blob); onion_church .429/.881 (domes lost, ghost courtyard filled: needs the LLM shapes);
  cathedral .541/.843 (its 'back' panel is a second top view -> input bug). v8/compare/<extra>_compare.png.
### Part B
- v8/sheet/split8.py: layout from widest empty runs vs v7 gutters (picked by a cell-quality score), frame components/lines,
  caption clusters outside the object, robust bg colour (thick frames), shadow strip (sidecar mask only), duplicate detection
  (NCC>=0.92 & IoU>=0.90), back-is-a-side detection, top-as-arbiter for copied side panels, side-vs-top footprint check,
  mirrored left used as right, never zero side views. lv8.py: sidecar mask only where rembg fails (top views).
- Results in v8/sheet/sheet8_metrics.md / sheet8_overview.png. Panel decisions mostly right; sheets still below the original
  4 drawings on castle/tavern/clock; top view does NOT reduce castle ghost % (15.3 vs 15.2; 26.1 vs 23.6) because the top
  panels carry cast shadows/perspective. Root cause is generation, not parsing.
- Ranked paid plan + templates (template_elevations_1x4.png, template_top_iso_1x2.png) in the round-8 report.

## Round 9 — paid view generation (options 1–4), castle / tavern / fox / bus
- fal spend: 30 calls, **$1.3988** (cap $1.40). o1 Qwen multi-angle 12×$0.0367=$0.4404; o2 Nano Banana 8×$0.0398=$0.3184; o3 Seedream 4.5 4×$0.04=$0.16; o4 Nano Banana 2 6×$0.08=$0.48 (incl. 2 repeat samples, castle and tavern). Prices from the fal pricing API; the usage API is not permitted for this key. LLM: $0 (cached parts only, no new parts cache files written).
- Files: v9/gen9.py, split9.py, run9.py, overview9.py, fal_ledger.jsonl, raw/, sheets/, split9_report.json, run9_metrics.json, metrics.md, overview.png, renders/<s>_options.png.
- Verdicts (visual first):
  - o1 Qwen: right/back views consistent. Builds near v8 for fox, bus, tavern (darker). Castle fails because it inherits the input's elevated perspective (ghost 14%, IoU .32). Top views are not plans; split8 dropped 2 of 4 as elevations.
  - o2 Nano Banana 2-call: unusable. Copied panels, sides facing the wrong way, frames and labels drawn. Bus build became a cube (39×59×40); fox parsed to front+right only.
  - o3 Seedream: unusable. Blank panels (tavern build = white box, IoU .18), guide lines drawn, wrong views.
  - o4 Nano Banana 2 sheet: best generator. Clean, flat, orthographic views, and repeat samples gave the same building. Builds: castle is clean and plan-consistent (4 towers + courtyard) but ghost 19–24% and match .72–.76 vs v8 .83. Tavern is a clean but different house (match .76 vs .95). Bus ≈ v8 (match .93 vs .948). Fox fails: side views show a longer animal, so the build is a squat horizontal fox (match .74 vs .93).
  - Repeats: in each repeat, one panel was the wrong face. Castle: back = copy of front. Tavern: back = gable, left = long side. split8 caught both, which left front+right+top only. The castle repeat also swapped the 3/4 and left panel positions; the left-panel check rejected it.
- No option matches or beats the original 4 drawings across subjects. Drawing match is lower for every option × subject except o1 bus (.937) and o4 bus (.93), which are about equal.

## Round 10 — front-anchored hybrid from the 30 round-9 outputs (FREE: 0 fal calls, 0 LLM spend)
- Files: v10/hybrid10.py (selection), run10.py (v8 builds), diag10.py/est10.py/flat10.py (diagnostics), overview10.py, overview.png, renders/<s>_variants.png, metrics.md, PROMPT_DRAFT.md (improved option-4 prompt + single-panel re-ask, NOT run), hybrid_sel*.json, run10_metrics.json.
- Method: (a) the original front always wins; W/H comes from it. Each generated side gives a depth ratio rho = D/W: width-anchored (side width / same-sheet front width) unless the panel is fit-to-cell (then height-anchored); the top gives a scale-free rho (rotated hypothesis too). (b) o4/o4r/o1 panels are chosen by weighted consensus of rho (15% tol, sheet trust = IoU of the generated front with the original, height-ratio penalty), left must agree with right (IoU>=.85), back must agree with the mirrored original front (>=.85). (c) builds use the unchanged v8 pipeline with anchored dims. Iteration 2 added a flatness rule (reject elevated/3-4 panels) after I saw the H1 renders; both iterations are reported.
- What improved: proportion drift. Tavern dims aspect error 21–36% -> 3% (width-anchoring fixes the "taller/different house"; A4r/H2 match .84/.82 vs v9 .76, IoU .65/.63 vs .60). Fox elongation 57–68% -> 15% (fox H2 = o1-quality: match .845, IoU .49). Castle dims 19–22% -> 9%.
- What did not: nothing matches v8 on the original drawings except bus (o1/o4/H ~.93-.94 vs .948, but H bus dims are 67% off: the only side panel left (o1, cut at the image edge) is too short). Castle got WORSE vs Tripo with the original front (IoU .37–.45 vs .69–.71 for pure o4/o4r): the user's castle "front" is an elevated view (baseline flatness .23) and conflicts with true elevations. Thin recall of every hybrid is below v8 (tavern .29 vs .815). Tops stay unreliable: o1 tops are not plans; o4 tops often rotated.
- Castle ghost ~22% is the v8 baseline itself (check a fires on the original drawings), not drift.
- Verdict: no hybrid matches or beats v8-on-original-drawings; hybrid is the right way to repair proportions, not enough on its own to replace the drawing set. Next: PROMPT_DRAFT.md (not run).

## Round 11 — paid test of v10/PROMPT_DRAFT.md (castle, tavern, fox, bus)
- Spend **$0.5167** (cap $0.60): 4 × NB2 sheet $0.32 (1:1 1K, user front pasted in the template top-left, right/back/top only), 2 × NB2 top re-asks $0.16 (tavern, fox), 1 × Qwen right re-ask $0.0367 (bus). Cumulative incl. round 9: $1.9155. LLM $0 (cached parts). Files: v11/gen11.py, split11.py, hybrid11.py (rules + triggers + low-trust), run11.py, overview11.py, overview.png, metrics.md, fal_ledger.jsonl, raw/, renders/.
- Prompt result: panels are now same-scale flat orthographic elevations; sheet-level failures from round 9 (copied panels, wrong face) mostly gone. Remaining failures are semantic: fox side drawn with the tail stretched out (D/W 2.0 vs ~1.1) and tavern top/back scale.
- Low-trust rule (castle): the user's castle front is elevated (flat .31) -> sheet back elevation (mirrored) becomes the front. Castle IoU vs Tripo .687 (v8 .544), dims err 3% (19% without the rule), match .807 (v8 .832), thin .525 (v8 .787), ghost 29% (v8 baseline 22%). Visually the best generated castle so far.
- Bus: S11/H11 ≈ v8 or better (match .946 vs .948, thin .799 vs .775, IoU .555/.54 vs .536, clean .1 vs .2; dims err 10%) from ONE $0.08 sheet.
- Tavern: plausible house, dims err 12–19% (v10 A4r got 3%), match .84 vs .95, thin .37 vs .815: not consistent. Fox: fails (dims err 82–89%, match .71 vs .93).
- Re-asks: 3 fired, none moved the metrics; bus's was a false positive of the flatness rule (wheels) and the Qwen output was rejected (clipped). Flatness now measured at 12% tolerance (post-hoc fix, disclosed).

## Round 12 — pooled hybrid + cross-source depth check (FREE: 0 fal, 0 LLM; re-ask dropped)
- Files: v12/hybrid12.py (rules), run12.py, overview12.py, overview.png, metrics.md, renders/, hybrid_sel.json, run12_metrics.json, GENERALISATION_TEST_DRAFT.md (not run).
- Method: pool o5 (r11 pasted-front sheet) + o4/o4r + o1 panels. Each source (one generator call) votes once per depth cluster (+-15%); depth is cross-confirmed only with >=2 sources; side/back must be elevations (flat12>=.5); low-trust front rule kept (castle). Final = P12L: a second-source left view is NOT carved (P12 with it regressed bus thin .799->.684).
- Results (final P12L vs v8 / r11): castle IoU .716 (v8 .544, r11 .687), match .781 (.832/.807), dims err 3%; tavern IoU .616, match .839, thin .362, err 9% (r11 12%, r10 A4r 3%); fox match .843, IoU .497, err 19% (r11 89%, r10 15%); bus match .946, thin .799, IoU .541, err 10% (= r11, bus did not regress).
- Fox is not robustly fixed: only works at tol .15 (o1 cluster, flagged not cross-confirmed); tol .10 -> 1.64, tol .20/.25 -> 1.80 (NB2 sheets agree on a stretched tail). Sources must be different model families to be independent.
- Tavern proportions did not return to r10 A4r; thin recall .36 (v8 .815).

## Round 13 — generalisation test (4 new subjects, 8 fal calls)
- Run: pagoda, santorini_chapel, onion_church, panda. One NB2 sheet each (r11 prompt, user's real front pasted) + one Qwen right view each. Pooled hybrid P12L. No re-asks.
- Spend: 8 calls (4 NB2 x $0.08 + 4 Qwen x $0.0367) = $0.4668 of $0.50 cap (ledger v13/fal_ledger.jsonl). LLM spend $0. Tripo bases exist for all four (pagoda/santorini very coarse).
- Frozen P13 vs bar: numerically all four pass (err 5-8%; match -.056/-.018/-.054/-.011 vs v8; IoU +.004/+.078/-.037/+.037). Visual: pagoda PASS, panda PASS, santorini FAIL and onion_church FAIL (wrong pose).
- Why: the hybrid chose Qwen's right view as the carving side; for santorini and onion church Qwen returned elevated 3/4 shots with cast shadow/ground that flat12 does not reject. Build gets diagonal slabs (santorini) / scattered domes and an animal route flip (onion). Depth consensus itself was right (rho within 6% of v8; santorini overruled the sheet's 1.39 side).
- Post-hoc ablation P13c (disclosed, not counted): Qwen may vote on depth but never carve while a sheet panel exists. All four pass numerically and visually (santorini match .723 IoU .499 thin .83; onion match .853 IoU .501 thin .546, pagoda .955/.632, panda = P13). Needs confirmation on fresh subjects before adoption.
- Thin recall is below v8 for all four under P13; sheet panels also lose some fine parts vs 4 drawings.
- Verdict: sheet route generalises for depth/dims and for pagoda/panda; building carving from a second-family view is unsafe without a vote-vs-carve split. Files: v13/ (overview.png, metrics.md, renders/, run13_metrics.json, hybrid13.py, fal_ledger.jsonl).

## Round 14 — NB2-only (no Qwen) P14, 8 subjects, FREE (v14/)
- Direction (Utkarsh): production will not use Qwen; liked P12Ln (front,right,back carve, no top, no second-source carve). P14 = P12Ln with every Qwen input removed; pool = existing NB2 sheets only (o5; o4/o4r for castle/tavern/fox/bus). Zero fal calls, zero new LLM calls (cached parts only). Rule pre-registered in v14/PREREG.md before scoring.
- Guard G14 (general): per sheet three depth estimators (side extent, top footprint, NEW row-profile median ratio), weighted log-median over all sheets, mean within +-15%; carve the side whose extent is closest to consensus; no per-subject constants. Ablation P14a = same pool, round-12 consensus without the guard.
- Results (P14 vs v8): castle err0 m-.065 I+.100 PASS; tavern err12 m-.112 I-.063 FAIL (same as P12Ln); fox err42 m-.159 I-.104 FAIL wrong pose; bus err8 m-.007 I+.004 PASS; pagoda err0 m-.046 I+.001 PASS; santorini err10 m-.041 I+.126 PASS (ragged annex); onion err25 m-.029 I+.070 FAIL (guard squashed depth); panda err2 m-.011 I+.030 PASS. 5/8 (P14a 5/8 with different failures, P12Ln 6/8 numeric but 4 effective after pose).
- Qwen removal cost: only the fox (its sheets are both stretched; Qwen side was the only good depth vote). Castle/tavern/bus/panda are unchanged or within noise; pagoda, santorini, onion actually look better and tidier than their Qwen versions (Qwen side was the wrong-pose carve).
- Guard is a wash (fixes santorini 32%->10%, breaks onion 6%->25%); not validated, do not adopt on this evidence. Shared-bias caveat confirmed on fox (o4 and o5 sheets agree on the same wrong tail).
- Next (not run): second independent NB2 sheet (different seed) for fox, santorini, onion = 3 x $0.08 = $0.24, plus 1 NB2 fox right-side single-panel re-ask $0.08 -> $0.32 total; free: appendage (tail) trim of the carving side.

## Round 15 — DIAGNOSIS: sheets or process? (FREE, v15/)
- Question (Utkarsh): is it really the sheets losing thin shapes? Answer: mostly NO. Full tables in v15/DIAGNOSIS.md, strips in v15/strips/, overview in v15/overview.png.
- Evidence: (1) scored against the panels it was BUILT from, P14 keeps thin features as well as v8 does on its own drawings (pipeline-frame mean .84 vs .79; repo metric .82 vs .82). The earlier gap (P14 .62 vs orig drawings) is input difference: the v8 model scores only .76 on the NB2 panels, NB2 panels cover ~40% of the originals' thin px (silhouette IoU .63-.97). (2) NB2 panels have thin content at usable width (7-17 px/block, similar thin-area share). (3) Perfect Tripo orthographic renders through the same pipeline: thin .88, IoU .53 - same band as sheets/v8; 4-view silhouette-hull bound is IoU .70.
- Process losses (any input): subvoxel->block quantization (mean>=.5) erodes tips (pipeline-frame base grid thin recall mean .57); completion (.35 coverage) and thin add-back repair most of it; leftover ~5% sub-block features, ~6% supported-but-lost (castle tower tips dropped by fragment removal), ~7% no ray support (view disagreement AND; animals' superellipse prior: panda, bus, onion). Depth carve is a big transient loss but NOT a culprit (ablation off/protect: identical final recall). Existing gated thin fill/fragment rescue basically never fire.
- Metric caveats: thin set is mostly pointed tips; bbox-cropped projection metric moves up to .15 when an extremity tip is missing.
- Fix prototype thin20 (completion coverage .20 only for thin cells, through the existing block pipeline): thin(frame) .842 -> .871, match(own) .941 -> .954, clean +0.10 worst, IoU unchanged; visually near-identical to P14, small dark slab regression on santorini. cell20 (global) +.05 thin but fattens edges (not recommended). Not a game changer.
- Recommended next: (a) report thin recall against the built-from panels (frame metric), not original drawings, for the sheet route; (b) fix quantization at source (silhouette-consistent block grid / thin-aware hull) rather than more rescue stages; (c) animals: use plain hull for thin support instead of the superellipse prior; (d) add the top view back for the carve (hull IoU bound .70 -> .77).

## Round 16 — silhouette-consistent block grid, tip keeping, animal thin hull, shape vs colour (FREE)
Date: 2026-12-06 (America/Toronto). No fal, no LLM calls (cached parts), no Qwen. Base = P14 (NB2 sheets). Code: v16/h16.py, run16.py, shapecol16.py, colgap16.py, overview16.py. Outputs: v16/overview.png, metrics.md, renders/, shapecol/.

What changed (general rules, no per-subject constants):
1. SC block grid (replaces 50%-fill quantisation): per-view block targets = cell coverage >= .35, or >= .20 for cells in parts narrower than 3 blocks. Block hull of the targets (opposite views AND if IoU >= .85 else OR). Keep blocks with fill >= .25 inside that hull; then complete every target cell by the best-filled block on its ray (prefers the hull, falls back to plain hull).
2. TIPS: fragment removal re-attaches dropped 6-connected pieces that are >= 80% hull-supported and add drawn silhouette cells, via the shortest bridge inside plain hull AND the drawn block silhouettes, no longer than the piece itself.
3. ATH: animals - plain hull overrides the superellipse prior on rays through thin silhouette pixels.
Bugs fixed on the way: the first SC draft double-flipped the right/back masks (view_masks already returns object order) and restricted completion to the block hull; both fixed before the reported runs.

Results (8-subject means; thin_fair = fair frame metric vs own panels):
- P14 .842 thin / .941 match / IoU .552 / clean 1.31. N16 .883 / .958 / .545 / 1.55. N16x (no rescue stages) .897 / .950 / .545 / 1.09, but fox loses its tail (71 blocks dropped) and panda gets a stick -> rescue stages still needed for animals.
- Attribution: SC gives nearly all of the gain (.881). TIPS +.003 overall (pagoda +.016, panda +.005). ATH ~0 (fox +.013 alone).
- Biggest wins: santorini .807->.896 (match .855->.944), panda .746->.840, pagoda .858->.905, castle .785->.825, onion .815->.846. bus unchanged; tavern .968->.991.
- IoU vs Tripo -.007 (within noise); thin_orig -.014 (it measures against v8's drawings, not the panels used).
- glass 0, creaking_heart 0, footprints within 40 / 32.
Visual: castle cleaner (smooth stepped cone roofs, no white debris, but blunter tips on 2 towers). fox and panda as clean or cleaner than P14. tavern/bus/onion about the same.
Visual flaws: santorini gets a dark 1-block ledge at the back base (shadow pixels pass the .20 coverage bar - same as round-15 thin20). pagoda spire comes out white in N16 (colour clustering flips with the geometry; red in N16x/SC/TIPS) - colour stage instability, not shape.
Shape vs colour (vs ORIGINAL drawings, swap colours on fixed shapes):
- fox: the gap is shape. Swapping colour changes dE by <= 1.9. The two colourings differ by only dE 3-5. Side IoU is P14 .776 vs v8 .934; front IoU is equal (.956 vs .964).
- tavern: by error, colour is not the issue: P14 colours are as close or closer to the drawing (front dE 16.3 vs 22.7 on the same shape). But the two colourings differ a lot (dE ~21 between them; P14 ~6 L* darker), so a large part of the visible look difference is colour (palette/brightness choice). The rest is side shape (IoU .839 vs .95; front P14 better .981 vs .896).
Next: keep SC+TIPS+ATH as the default (N16). Fix the colour stage next: brightness normalisation (75th-pct L* rule / shading flatten) and stable palette assignment so thin parts keep their colour; and make thin-cell targets ignore ground-shadow strips (colour/darkness test on cov .20-.35 cells).

## Round 17 — features list + deterministic placement (v17/)
Date: 2026-12-07 (America/Toronto). Base = N16. No fal. LLM: 8 calls (claude CLI, Sonnet), **$1.0641** (v17/llm_ledger.jsonl), $0.10–0.17 per subject.
Code: v17/feat17.py (list, snap, placement, check), run17.py, overview17.py, ortho17.py (flat face pictures). Lists cached in v17/cache/features_<s>.json (not in git).

Why: before this round the "parts" list was only loaded for animals and for buildings whose shape checks fired; tavern and santorini had none, pagoda and onion church had no cached list. Features were never checked against the model.

What it does (general rules, no per-subject constants):
1. One LLM call per subject, on the panels the model is CARVED from (gridded 0-100), lists every surface feature per panel: box, colour, surround colour, kind, relief.
2. Each box is snapped to the drawing (pixels nearer the feature colour than the surround colour; both colours re-measured on the drawing; stray components < 20% of the largest dropped).
3. Rasterised onto that view's block grid: a cell is feature where features cover >= 50% of it; a LINE (thinner than 1.5 blocks, >= 3x longer than wide) also takes the cells it runs through, one block wide. Never fewer than one block per feature. Painted on the first block the view ray hits. A missing left side takes the right side's features (not doors/signs).
4. Colour authority by route. Buildings: the drawing; every feature with drawing contrast >= 15 dE is painted, and the drawn surface right around it is repainted when the colour stage's block is >= 12 dE off (plaster between beams). Animals: the LLM parts own the masses; only details up to 4% of the view silhouette are painted, no backdrop, and a detail the model already shows keeps the model's block.
5. Check: every listed feature is reported landed / kept / flat / mass / missed in results/<name>__V8/features.json.

Results (F17 vs N16, 8 subjects): 456 features listed, 592 placements (incl. mirrored left); landed 498, kept 18, flat 36 (shade of the surround, not painted), mass 23 (animals), missed 17. Shape metrics identical to N16 on all 8 (thin_fair, match_own, IoU, cleanliness, block count): F17 only repaints.
Block types: tavern 3 -> 15, santorini 3 -> 15, onion church 3 -> 22, pagoda 4 -> 31, castle 10 -> 20, bus 11 -> 28, fox 4 -> 10, panda 5 -> 13.
Visual: tavern now shows its timber frame and door on all four faces (was grey/white blobs); castle arrow slits, tower windows, gate; fox eyes, nose, inner ears, black socks; pagoda spire gold (was white); santorini blue doors/windows; bus cream band, wheels, lights.
Missed (17): parts that stick out of the built silhouette, so no block to paint (castle finial + flagpole, bus mirrors, pagoda bell, onion finial): shape losses the check now names; two features in one block (tavern chimney pots); empty snaps (castle wall slit 3, bus platform pole).
Weak spots: panda (pencil-sketch drawing) is only slightly better than N16 and has a few stray dark blocks by the ears; a left side with no panel is a mirror of the right (tavern's left gets the lean-to framing); onion church gets a green ground strip from the drawn grass.
F17r (windows/doors/openings recessed one block, whole feature or not at all, only where no silhouette changes): fine on castle/santorini, uneven on the bus (some windows recess, neighbours do not). Not recommended as default.
Not done: proud relief (beams, sills), glass for windows, features on top faces, LLM via API instead of the CLI (would cut the per-call cost).

## Round 18 — mass parts built from the drawing (domes, cones, round towers, tier roofs) + one lean list call (v18/)
Date: 2026-12-07 (America/Toronto). Base = N16 + round 17 placement. No fal. LLM: 16 calls on the claude CLI (subscription), **$0.4132** as reported by the CLI (v18/llm_ledger.jsonl; token-count list price $0.31): Sonnet 8 calls $0.359, Haiku 8 calls $0.054.
Code: v18/mass18.py (list call, measuring, round and tier-roof builders, colour, slab export), run18.py, overview18.py. Lists cached in v18/cache/list_<model>_<s>.json (not in git). Variants: N16, F18 (new list's features only), M18 (+ mass parts).

Why: a two-view silhouette hull cannot know a part is ROUND (it carves a square-plan lump: dome slices fill 1.00 of their box) or THIN (a pagoda roof becomes a solid wedge 5-8 rows thick). The stamping-v2 templates run unmodified on these grids, but their mass templates find no host. So these parts are built by type from the drawing instead of carved.

Cost per build (the reason for the lean call): round 17's list call cost $0.10-0.17 (agent harness overhead). Round 18 makes ONE single-turn call (panels inline, no tools, one compact line per item) that returns mass parts AND features:
- Sonnet, low effort: $0.030-0.065 per subject (mean $0.045), 4.7-7.4k tokens in, 0.9-3.5k out, ~13 s.
- Haiku, medium effort: $0.003-0.010 per subject (mean $0.007), ~48 s (most output tokens are thinking).
- Build total = sheet $0.08 + list: **~$0.12 with Sonnet, ~$0.09 with Haiku** (animals add the existing parts call, $0.013-0.033). Was $0.20-0.28 in round 17.

What it does (general rules, no per-subject constants):
1. List: `M|id|type|panel|box|colour` lines for dome / cone / round_tower / tier_roof and `F|...` lines for the round-17 features.
2. Measuring: the part's colour inside its box, clustered in a "shade space" (lightness x0.4, chroma along the part's own hue x0.6) so its own shading stays and a neighbour of a close colour (red soffit under grey tiles) does not get in.
3. Round parts: axis + radius per half block from the mask; solid of revolution with slabs at half cells; the hull's square lump is cleared first. Missing depth, in order: same id on a side panel; axis of a located round part directly under/over; depth of a like part a panel gives; hull lump nearest the viewer. Like parts seen at x1,x2 in one panel and z1,z2 in the other are built at every (x,z) the hull fills.
4. Tier roofs: listed boxes are only a window; the hull inside gives eave row, plan and the storey above; wedge cleared to the storey core with stepped brackets; roof = watertight slab sheet.
5. Colour: one slab family per part from its drawn colour (families whose full block is in the colour stage's table); parts of one type listed in one colour share it. Slab cells exported as slabs.

Results, Sonnet list (M18 vs N16; blocks, slabs, pieces):
- pagoda: 4/4 roofs; 19,312 -> 13,308 blocks, 3,180 slabs, 1 piece. Four thin grey stone-brick roofs with open eaves instead of red/grey wedges.
- castle: 4 listed + 4 repeats = 4 round towers with 4 cone roofs; 532 slabs, 1 piece.
- santorini chapel: dome r 6.6 on its drum (was a stepped pyramid); 158 slabs.
- onion church: 17 of 20 (3 under 1.5 blocks radius left as carved); 593 slabs. Round red onion domes on round towers; the clearest gain.
- tavern, fox, bus, panda: no mass parts listed, identical to F18.
Features (8 subjects, Sonnet): F18 391 listed, 503 placements, landed 430, kept 15, flat 28, mass 19, missed 11. M18 landed 420, missed 21 (the extra misses are pagoda eave bells, which hung on the removed wedge).
Metrics move against the drawing where the drawing shows what was removed: pagoda thin_fair .905 -> .663, match_own .973 -> .874 (the drawing shows the eave undersides); castle thin_fair .825 -> .934. Cleanliness score rises on every mass subject (pagoda 6.0 -> 13.6, onion 23.2): the score counts slab/round edges as roughness; read it with the pictures.

Sonnet vs Haiku lists: Haiku is ~6x cheaper but types masses worse: it lists the castle's tower eaves and the tavern's lean-to as tier_roof (flat plates not in the drawing; tavern thin_fair .991 -> .864), misses the chapel drum, and leaves a square lump on the onion church. Features are comparable (Haiku 371 listed, landed 421, missed 5). Recommendation: Sonnet for the list (+$0.04 per build) until the tier_roof rule is guarded.

Weak spots seen in the renders: castle plinth is cut where the round towers stand (ragged ends at ground level); santorini keeps bands of the old square lump around the drum (front panel is a shaded perspective picture, so the hull there is fat); roofs are stepped plates, flat near the eave, with no upswept corners beyond half a block; ids are panel-relative on the castle (towerL/towerR on both panels), repaired by rule (3) rather than by the list; materials are whatever the colour stage's table offers (blue wool dome, poplar towers).
Not done: stamper openings/trim with scale-aware recess, merging the animal parts call into the list call, a guard for tier_roof (only when the hull really narrows above and below), features that hang under eaves, glass.

## Round 18b — residue of the replaced lumps: step order, explained-away cells, collars, colour parts (v18/, FREE)
Date: 2026-12-07 (America/Toronto). 0 fal, 0 LLM (cached Sonnet lists). Code: v18/mass18.py (`CFG["explain"]`, now the default of mass builds; `CFG["order"]`), order18.py, overview_order18.py -> v18/order18.json, v18/renders/order_<subject>.png.

Question (Utkarsh): salmon mounds on the onion church, blue bands on the chapel, an orange patch on the castle keep: residue of the old square lumps. Does moving the mass step earlier or later remove it?

Step order (castle, santorini chapel, onion church; blocks / pieces / ghost cells = cells every drawing shows only as a mass part):
- late (after colour), mid (after fragment rescue, round 18), early (right after the block grid): the same model. Onion church 12,639 / 12,639 / 12,704 blocks, ghost 1,807 / 1,807 / 1,846; chapel 8,575 in all three, ghost 130; castle 14,155 / 14,155 / 14,167. Order is not the lever.
- first (round parts' outlines cut out of the silhouettes before carving): no ghost cells, but the walls drawn behind or beside a tower go with it: castle 8,306 blocks in 5 pieces (four free towers, no curtain walls), onion church 7,107 in 5 pieces, chapel thin_fair .896 -> .776. Most damage by far.

What the residue is (measured, not order-dependent):
1. Geometry: the hull between two lumps at their height is the product of two silhouettes; clearing each part's own square leaves it. 
2. Colour: on single-part buildings (church, chapel) the whole body is ONE colour part, so cells no drawing shows took the nearest dome/collar colour, and the stage's small-region rule never fired (the dome cells were in the same part). Dropping samples instead moved the k-means palette (grass went olive).
3. Castle keep: not from the towers. The old parts list has a `keep_roof` (#b5593b) the drawings do not show; v8 paints a listed part in its listed colour wherever a shape covers it.

Rules added (general, pre-registered constants: RING 2 blocks, COLLAR_MAX 3 rows, COLLAR_WIDER 1 block, ROOF_AGREE 30 dE):
1. Explained-away cells (`explained`): a cell no mass part owns is removed when (a) a drawing shows a dome or cone at its pixel and no mass cell stands between it and that viewer, or (b) every drawing either shows a round mass part at its pixel or has a mass cell in front of it, and at least one shows one. Claims for this are the built solids' own outlines where the drawing has the part's colour. The 3 rows a round part stands on are never removed.
2. Collars (`collars`): the band between a dome/cone and the round part under it (half-rows whose drawn colour is neither part's) is built as a round part of its own, before the two it joins, in its drawn colour.
3. Colour (`_colour`): the palette is found on the same pixels as without mass parts; a pixel that shows a mass part (dome/cone colour up to RING blocks outside the built outline, plus a block of outline) is not counted for a cell no mass part owns; each built mass is a colour part of its own.
4. A roof of the parts list whose cells the drawings show (>= 12 sampled) further than ROOF_AGREE from its listed colour keeps the colour stage's blocks.

Results (mid -> 18b):
- onion church: 2,326 cells explained away, 9 collars; 12,639 -> 10,660 blocks, 1 piece; salmon/copper 816 -> 4 blocks, grass stays green; thin_fair .849 -> .828, uncovered outline cells 22 -> 34.
- santorini chapel: 26 cells (a bar the bell gable's top row extruded under the dome); lapis blocks 518 -> 210, the blue bands around the drum are gone; dome finial now white as drawn; thin_fair .896 -> .862 (that bar covered thin outline pixels by accident).
- castle: geometry unchanged; orange on the keep 52 -> 2 blocks.
- pagoda, tavern, bus, fox, panda: identical to round 18 (blocks, palette, features).

Still there:
- onion church: ~160 tan blocks in bars and white ridges on the roof between the towers. 296 of the 880 leftover cells above the wall top are kept by the right panel alone: it draws towers at depths where the model has none (the towers one panel lists were placed by the stack/sibling guess, all near z 16-19), and the back panel draws the towers a few blocks off the front panel. Next: place a one-panel round part at the depth where the other panel shows unexplained pixels of its colour in its rows.
- chapel: the cast shadow in the front picture is in the object mask; it is a dark patch at the base (polished basalt now, grey before: the clustering is sensitive to 26 cells). Sheet problem.
- Tried offline, not kept: counting windows/trim inside a round part's outline as the part (27 more cells on the church: not the lever).

## Round 19 — grazing-ray cleanup rule + three NEW subjects straight from photos (v19/, 3 fal calls)
Date: 2026-12-08 (America/Toronto). fal: 3 NB2 sheets x $0.08 = $0.24 (cap $0.48, v19/fal_ledger.jsonl). LLM: 3 Sonnet list calls $0.1522 (v18/llm_ledger.jsonl; total to date $0.5654).
Code: v18/mass18.py (`explained`, `CFG["skin"]`, default on), v19/new19.py (sheet / split / build / show), v15/h15.py + mass18.score (a subject without a Tripo base: iou = None).

1. Cleanup rule (free, general). Rule (b) of round 18b kept a cell when a drawing showed "something else" at its pixel and no mass cell stood in front. The outermost pixels of a round part's drawn outline are never claimed (the built solid is rounded to blocks), so each such pixel kept a one-block bar of hull across the whole model. Now a ray that passes within one block of a built part counts as showing that part for the cells behind it.
   - onion church: explained cells 2,326 -> 2,988, 10,660 -> 9,957 blocks, 1 piece, thin_fair .828 = .828, uncovered 34 -> 38; leftover non-mass cells above the wall top 880 -> 528.
   - castle 14,155 -> 14,036 (148 cells, thin_fair .915 =), chapel 8,549 -> 8,462 (thin_fair .862 =), pagoda / tavern / bus / fox / panda identical.
   - What is left on the church (528 cells: back 173, right 161, none 114, right+back 40, front 30) is the drawings disagreeing: the back panel draws the main dome and the tower cluster a few blocks off the front panel, and the right panel draws the central tower cluster wider than the towers the front gives. Not a placement problem (every one-panel tower already takes a sibling's measured depth), so the "place by evidence in the other panel" step of round 18b was dropped.

2. New subjects from ONE photo each: robarts (viewer/refs/robarts.jpg), university_college, mississauga_ss (school + the air dome behind it, as one object). No existing drawings: one NB2 call turns the photo into the 2x2 sheet (front | right / back | top), and the sheet's own front panel is the anchor. No parts call (single-part body), one list call. Cost per build: robarts $0.142, university_college $0.125, mississauga_ss $0.125.
   - Sheets: all three are clean, flat elevations with a plausible top plan. NB2 drew captions and cell borders on two of them; split8 removed them. University College: back dropped ("copy of front": the building is near-symmetric), top dropped (footprint aspect .75x of what front/right imply).
   - Builds (40-block footprint, M18 + cleanup): the pipeline runs end to end, 1 piece each, glass 0. Visual verdict: WEAK.
     - robarts 40x30x36, 14,896 blocks: a plain box. Front and right outlines are near-rectangles; the tower, the cantilevered wings and the recessed base are all inside the outline, where two silhouettes cannot see. 104/115 features landed as flat colour. 0 mass parts listed.
     - university_college 40x26x24, 6,169 blocks: long block with the tower (built as a round tower; spire skipped: radius 0.6 blocks). No courtyards (top not carved), pavilion roofs are steps. The roof tops are WHITE: white background between the roof ridge and the thin iron cresting is inside the object mask (1.2% of it) and is the nearest sample for every roof cell no elevation sees.
     - mississauga_ss 40x14x39, 8,161 blocks: the dome is built as a real dome (N16: a stepped pyramid), 572 cells explained away. The school is a low brown slab 14 blocks high with white patches; canopy tier roof skipped.
   - Trial M18t (top plan carved when split8 kept it and its depth ratio is in the consensus cluster): robarts 14,896 -> 9,925 blocks but the plan lands misaligned (a ragged half-carved block, colours from the plan take over); mississauga_ss 8,161 -> 6,442, the L-shaped school and grey flat roofs appear but the base is ragged with overhangs. NOT adopted as is.
   - Why weak (same three causes on all three): (a) relief inside the outline is invisible to a 2-3 view hull, and these buildings are mostly relief; (b) 40 blocks is far below player scale for buildings this size (the old Tripo Robarts was 89x61x60); (c) the top plan, which has the missing information, is not registered to the footprint well enough to carve.
   - Next, in order: register the top plan to the footprint (scale each axis to W and D, vote the orientation, carve only where plan and elevations agree on height); use the list's relief field (recessed / proud) for depth inside the outline; ignore near-white samples at the mask rim for unseen cells; a larger footprint for large buildings is Utkarsh's call (standing 40-block rule).

## Round 19b — size chosen by the list call (max 150) + depth relief calibrated across views (v19/, 0 fal)
Date: 2026-12-08. Requirements asked first (Utkarsh): the LLM decides the size from the picture, max 150 blocks; cost per build below $0.20; after any added or changed step every subject is rebuilt from its sheet start to finish; he judges the three builds by eye. LLM this round: 4 list calls $0.2006 (one, University College with a first metres-based size prompt, was discarded). The three sheets of round 19 were reused (the sheet step did not change).
Code: v18/mass18.py (`ask(size=True)`, `SIZE_PROMPT`, `foot_blocks`, FOOT_MIN 40 / FOOT_MAX 150), v15/h15.py (`FOOT`), v19/depth19.py (new depth carve), v19/depth_probe.py, v19/new19.py.

1. Size: the list call starts with `S|blocks` (longest footprint side, 40-150, "smallest features worth keeping about 2 cubes wide"). All three came back 120. Height cap scales with it. Build time at 120 blocks: a few minutes per subject.
2. Depth audit. The old depth step (v2 `depth_carve`: fit each drawing's Depth-Anything map to the hull's OWN first-hit depth) removed 0.0% of the hull on Robarts (all three views "negative slope"), 1.0% on University College, 6.4% on the school. The depth maps themselves show the relief clearly (v19/renders/depth_check.png: Robarts' tower and podium near, upper walls far; the school in front of the dome). A box hull has a constant first hit, so the fit has no slope: the information was there and was thrown away.
3. New depth step (`depth19`, general, constants fixed before looking at a build): surface = front-most plane - A x (1 - normalised depth); A per view is the FIRST peak of the agreement curve (Pearson r between the carved solid's first-hit depth seen from the perpendicular drawings and their depth maps; grid 0..0.75 of the ray in 12 steps; gain over the hull >= 0.05; a curve that only rises to the end of the grid carves nothing).
   - Robarts: front 20 blocks, back 20, right 68 (agreement -0.09 -> +0.33..0.37). University College: nothing confirmed (front curve only rises). School: back 29 blocks, front and right none.
4. Builds, start to finish (M18 + cleanup + size + depth19), judged by eye:
   - mississauga_ss 120x43x116, 89,414 blocks, $0.125: the best. Rows of windows and the entrance read on the brick front, the dome is a real dome. Wrong: a white diagonal sweep on the left wall (dome colour on unseen cells), brick-coloured wedges on the roof.
   - university_college 120x78x71, 64,205 blocks, $0.129: windows, door and the battlemented tower now read. Still one solid block (no courtyards: top plan failed split8's aspect check; no depth confirmed), roof tops white and brown (mask-rim background on unseen cells), spire skipped.
   - robarts 120x91x107, 120,831 blocks, $0.142: relief is there now (projecting tower, podium, recessed upper walls) but it reads as a ruin: surfaces are ragged and slanted because the smooth depth map is carved as is, and the right view's 68-block relief hollows out a corner. Not acceptable as is.
   Verdict: size and depth both move the builds the right way; one of three is close, none is done.
5. Next (free): depth as flat steps (one depth per colour/depth region of the drawing, so facades stay planar), a sanity bound on a view's relief from the opposite view; top plan registered to the footprint; unseen cells take the colour of the nearest SEEN cell of the same surface, never mask-rim white.

## Round 19c — flat depth steps, top plan as hull, courtyards, mirrored unseen sides (v19/, FREE)
Date: 2026-12-08. The four fixes Utkarsh approved after round 19b. No fal, no new LLM calls (sheets and list replies reused; every build re-run from its sheet to the model after each change). Per build: robarts $0.142, university_college $0.129, mississauga_ss $0.125.
Code: v19/depth19.py (steps, row anchor, mirrored left, courtyards, loss bound), v19/plan19.py (new: reading the top plan), v19/new19.py (top plan used by default, `mirror_unseen`), v18/mass18.py (`_unseen`), v19/trace19.py and v19/ctrace19.py (stage trace and colour trace: slices / first-hit pictures after every stage).

1. Depth as flat steps (`depth19.steps`): each view's depth map is reduced to at most 6 depths (1-D k-means, depths closer than 0.08 merged, block-sized majority vote, patches thinner than a block take the neighbour's), so facades stay planar. Each row is anchored on its own front-most hull cell. The relief amplitude is the first confirmed peak of the agreement curve, then the smallest value within 0.03 of it (flat curves used to run to the grid end: UC front, Robarts back 46.8 blocks).
2. Bound from the other views: a carve that removes more than 2% of what the other outlines show is stepped down (`LOSS_MAX`); a symmetric front (mirror IoU >= 0.85) gives a virtual left view = right mirrored.
3. Top plan: used whenever split8 kept it or dropped it only for its aspect (it is stretched to W x D and its orientation voted anyway). The hull ANDs it; its holes are cut to the ground (courtyards).
   - BUG found with the stage trace (not by guessing: two wrong diagnoses first, the back-view depth carve and then `explained()`): the school's air dome is white on a white page, split8's mask opens thin lines away, so the dome was missing from the plan mask and the hull under it was cut to a ring of fragments. `plan19.fix_top`: every area the drawn lines enclose belongs to the plan (lines = any pixel differing from the page by > 24, no opening, gaps up to 1.5% closed); an enclosed white area is a ROOF when the front drawing shows white object pixels over >= 50% of its columns, otherwise an OPENING. School: 1 roof. University College: 2 openings. Robarts: none.
4. Unseen sides (`mirror_unseen`): a side no drawing shows is coloured from the opposite drawing mirrored instead of from the nearest seen cell.

Builds (120 blocks, 1 piece each), by eye:
   - mississauga_ss 120x43x116, 84,720 blocks: solid and whole. Window rows and the entrance read on the brick front, grey flat roofs, a real dome. Wrong: the dome's foot at the rear is brick with stepped terraces (the sheet's BACK drawing puts a brick wing in front of the dome where the plan says the dome reaches the ground: the sheet contradicts itself), white patches on two side walls, the dome is round where the real one is a rounded rectangle.
   - robarts 120x91x107, 102,687 blocks: a coherent brutalist mass (chamfered plan, projecting tower and podium, fins; front relief 27 blocks). Wrong: two greys in blobs, the tower projects less than in the photo, only the front has relief.
   - university_college 120x78x71, 70,591 blocks: two courtyards, battlemented tower. Wrong: one grey everywhere, flat-topped walls where the roofs are pitched, spire skipped, no depth confirmed in any view. The weakest.
   Verdict: shape is now sound on all three (no torn or ruined surfaces); colour and roofs are what is left. None is "done".

Tried and NOT adopted:
   - `claim_fill` (a cell most of whose pixels show a mass part keeps those pixels): the dome's foot stayed brick, school walls turned white. Removed.
   - `tone19.py` (finer palette: 12 clusters, merge at dE 6, no share rule, patches under 4 blocks merged): Robarts a little better, school roofs pink (nearest block to beige = cherry planks), University College brown speckle. File removed in round 20 (its vote and patch rules live on in v19/mat19.py).
Why colour is weak (colour trace, v19/renders/colour_<subject>.png): the colours sampled from the drawings are right on > 97% of the visible cells; the stage then merges them (clusters closer than dE 12, and with no parts list the whole building is ONE part) down to one or two blocks. Earlier rounds got their colours from parts-list materials; these builds skip the parts call to stay under $0.20.
Not yet verified on the eight old subjects: depth19, plan19 and `mirror_unseen` run only through new19.

Next (needs Utkarsh's call):
   a. materials from the list call (3-6 lines `M|name|hex|block`), colour stage votes among them. Same call, a few more tokens: about +$0.005 per build.
   b. pitched roofs: none of the elevations sees a wing's roof slope behind its end pavilion; the top plan draws the ridges. Roofs as list parts (ridge line + eave height) built like round-18 tier roofs.
   c. sheet consistency: check each elevation against the top plan before building and redraw a panel that contradicts it (one extra NB2 call, $0.08, only when it fires).

## Round 20 — validation, recessed windows and doors, colour from named materials, popped-out framing (v19/, fal $0.08, LLM about $0.46)

Decisions (Utkarsh, 2026-12-08): relief is one block; on small builds the recess stays one block and framing may be a thin block (trapdoor, shelf); a bad sheet panel is redrawn once automatically, whole build capped at $0.25; the model is also looked at next to the photo; colour from named materials is done together with windows and doors.
Test set: robarts, university_college, mississauga_ss (LLM-sized, 120 blocks), castle, tavern (40 blocks, `v19/old20.py`). Regression: fox, bus, pagoda, onion_church, santorini_chapel, panda (old lists, no materials).
One full cycle (five builds from their sheets, renders, validation) takes about 90 s: `N19_PROUD=1 bash v19/cycle20.sh <tag>`.

Stage 1, validation (`v19/valid19.py`, thresholds fixed before scoring: outline IoU 0.90, colour dE 20 on 70% of cells, detail r 0.50, features 0.85, relief 0.80, sheet 35% of shared cells):
   - model against its drawings per view (outline, colour, detail = Pearson r of L*), features landed, relief built, and the sheet against itself (cells two elevations both see, drawn in different colours).
   - `v19/look19.py`: one Sonnet call, photo + sheet + four corner renders, about $0.029 a build. Scores 3-4 of 10 on the three large builds at every stage; the top items are massing (Robarts cantilevers and centre tower, school entrance block, University College roofs), not colour.
   - sheet check: Robarts and University College pass, the school fails (right and back drawings disagree on 66% of shared cells).
   - redraw (`new19.py redraw <subject> <panel> <keep>`, $0.08): ONE paid redraw of the school's back panel did NOT fix it (still 62% different). Original sheet restored (`raw/o5_mississauga_ss_r1.png` keeps the failed one). Redraw is not to run automatically until a version passes its own check.

Stage 2, windows and doors cut one block in (`v19/relief19.py recess`): a feature listed "recessed" is cut when 80% of its cells have a solid cell behind and no outline changes; a window's inner cell becomes a glass pane of the nearest pane colour, joined along the wall.
   recessed built / listed: robarts 77/81, university_college 39/39, mississauga_ss 56/56, castle 46/54, tavern 1/1 (its drawings show no windows).
Stage 2, colour from named materials (`v19/mat19.py`, list lines `C|name|#hex|block`, same call):
   - pixels go to the nearest material (centres moved onto the drawing, median); the block comes from the LISTED colour within the named block's kind (wood, fabric, metal, masonry); the named block is kept only within dE 15 of the listed colour; materials never share a block.
   - tried and dropped: nearest block of any kind (planks for plaster, copper for clay tiles, wool for the dome); block from the drawn colour (plaster drawn in shade became grey stone); most common colour as the centre (Robarts' shadow grey took half the building); the whole block table cut down to the listed kinds (castle walls turned mossy green).
   - builds with a parts list (castle) still take most of their colour from the listed parts, not from the materials: the castle's walls are plank blocks, as in round 18.
Stage 3, framing popped out one block (`relief19.proud`, `N19_PROUD=1`): a feature listed "proud" gets one block outward per painted cell. Builds up to 60 blocks: an open trapdoor of the nearest colour (dE 25) when the list names that kind of material, else a full block; no material list, no thin panels. Corners are filled for full blocks only.
   proud built / listed: robarts 6/6, university_college 9/9, mississauga_ss 4/4, castle 11/11 (full blocks), tavern 86/87 (dark oak and spruce trapdoors).
   Bug fixed: popped-out cells outside the grid grow the model; the residue measure read the grown model against the old grid (crash on santorini_chapel).

Results after stage 3 (final rebuild, all from their sheets):
   - robarts 120x91x107, 105,510 blocks: all six checks pass. By eye: four greys in large patches, recessed glass in the window bays; still a blobby mass, look 3/10.
   - university_college 120x78x71, 72,080: fails detail (r 0.17). By eye: too dark (the sheet is darker than the photo) and blotchy; the "dark stone course" material takes every window and shadow pixel (24% of blocks). Flat roofs. Look 4/10. The weakest.
   - mississauga_ss 120x43x116, 85,718: fails outline (0.885), detail, sheet. By eye the best of the large ones: brick walls, rows of recessed windows with glass, glazed entrance, grey roofs, pale dome. Dome foot still brick at the rear. Look 3/10.
   - castle 38x31x40, 14,278: fails detail (0.465). By eye: as round 18 plus recessed windows and dark collars standing one block proud on the towers.
   - tavern 40x37x33, 11,605: fails colour (0.693, after the panels). By eye: white plaster (calcite), brick-red roof, the timber frame stands proud as thin panels on the front; side walls are messy and a brown stone (dripstone) spreads beyond the chimney.
   Regression (old lists): fox, panda, pagoda, onion_church unchanged by eye; bus windows now recessed glass; santorini_chapel LOST its blue shutters (listed as windows, so they became thin blue panes in a recess and no longer read).

Per build: sheet $0.08 + list $0.044-0.058 + look $0.028-0.030 = $0.15-0.17; with one redraw $0.23-0.25.
Open: the chapel's shutters (pane only for glass-like windows?); University College darkness and window blotches; castle plank walls; `valid19.py old` fails on pagoda (KeyError 'right'); pitched roofs (stage 5) not started; massing on Robarts and the school.

## Round 21 — spires as one tapering column, glass rules (v19/, fal $0, LLM about $0.53)

Asked by Utkarsh (2026-12-08): identify spires (pagoda, onion church) and build them as one-block-wide towers or a gradual
ascent full block -> wall -> fence -> iron/copper bars, material by material, for small scale; try "pane only for glass-like
windows"; a glass pane only with a block on either side of it, otherwise a full glass block.
Run everything: `M18_LLM_CAP=2.2 bash v19/cycle21.sh <tag>` (about 4 minutes, list calls cached after the first run).

Blocks added to data/blocks.json (git-ignored; `python v19/add_blocks21.py` rebuilds them from a local asset folder): iron_bars,
four copper_bars, glass and the 16 stained glass blocks. The picture renderer gets them through `v19/render21.py`.
List prompt (`mass18.ask(..., spires=True)`, cache suffix `_p`, same call): feature kind `spire` (finial, mast, pinnacle,
needle, pole, cross; one line per panel, foot to tip), and a rule that look-alike parts at the front and back get different
ids. The first new onion-church list named the front and back corner domes alike and only two of four were built; with the
rule the second list was right. List calls vary from run to run: the new lists also changed the sizes (Robarts 120 -> 110,
University College 120 -> 130, school 120 -> 130), the school's dome (now reaches the ground at the rear) and split two of
the castle's rear towers from its walls.

Spires (`v19/spire21.py`, rules in its docstring): x from a front/back line, z from a side line (paired when their rows
overlap), else from the spire's own cells or the highest point under its foot; must stand in the open (nothing above, not
inside a mass, not on a dome's flank) and on a block directly under it. Rows drawn narrower than 2.5 blocks (1.5 on builds
over 60) become ONE column: full >= 0.75 > wall >= 0.375 > fence >= 0.19 > bars by drawn width; mode `taper` (default) ends
in wall, fence, bars; mode `tower` (`N21_SPIRE=tower`) is full blocks only; `N21_SPIRE=off` skips the step. Thin blocks
are the nearest of their shape within dE 30 of the drawn colour, else the next thicker shape's block.
   pagoda: one spire, rows 56-63, FFFFFwfb (birch_planks, sulfur_wall, birch_fence, exposed_copper_bars); by eye a straight
     mast on its stepped base where round 18 had a ragged zigzag.
   onion_church: 9 of 10 built (one had nothing under it), a post on every dome; the main one FFwfb.
   university_college: 4 pavilion finials + the turret tip; castle: one tower finial + the keep's mast (bars); chapel: both
     crosses become 2-row posts (the cross arms are lost).
   Loose pieces on the onion church (a gate dome floating over the front) are there with the step off too.
Glass (`v19/relief19.py`): a window whose drawn colour has chroma over 35 keeps its own full block in the recess (the
chapel's blue shutters read again); at export a pane with no block on both sides along the wall becomes the full glass
block of its colour. Checked on all 11 builds: 0 panes with an open side. Robarts 1798 panes + 1052 full glass (its slit
windows are one block wide), University College 718 + 54, school 345 + 158.
Checks against the drawings after the rebuild: robarts fails detail (0.47), university_college fails detail, mississauga_ss
fails colour (0.50), detail and sheet, castle fails detail, tavern passes all. The photo look was not rerun.
Open: the list call's run-to-run variance (sizes, mass ids) now moves results more than the steps do; castle's finial colour
(a teal block); crosses lose their arms; pitched roofs not started.

## Round 22: pitched roofs (2026-12-08)

Test subject: Chapel of St. James-the-Less, Toronto (new; one NB2 sheet, $0.08 fal, photo credit kept out of git). Why the
baseline roof was flat: the outline hull carves a gable only where nothing else fills the gable's outline in that view;
here the tower, the chimney and a lower roof behind the gable fill the front outline, so the hull kept a flat top at ridge
height and the slate colour landed on vertical walls (trace19: the flat top is in the hull, not added later).
The list (`mass18.ROOF_PROMPT`, cache suffix `_r`) now names `gable_roof` / `hip_roof` M lines, one per roof per panel.
`v19/roof22.py` (rules in its docstring, fixed before scoring) builds them: which panel shows the gable end (the box with
less roof colour), span across the ridge from the end panel (apex = top of the drawn triangle), length from the side panel
carried on behind a tower over hull columns about ridge high, heights from the side panel's roof colour; a half-block slab
surface, carve only, columns taller than the ridge kept; the side panel's roof pixels clear hull cells nearer that viewer
than the roof (mass18.explained rule (a)); the undrawn side is the drawn one mirrored for this claim only, never emptying a
ray of the front outline (removed the chimney's outline that the hull had stretched along the whole nave).
`N22_NOROOF=1` drops the roof lines from the list; `N22_NOBUILD=1` keeps the list but skips the step (used for the A/B below).
   st_james (same list, step off -> on): outline 0.814 -> 0.814, colour 0.41 -> 0.68, detail 0.20 -> 0.50; by eye a real
     pitched slate nave roof with stone gable ends, the side shows the long slope like the drawing. Left over: a tower-wide
     block at the back end (the side drawing shows the chimney there above the roof, so nothing claims it), the right side
     is a flat ledge beside the nave (the tower's outline under the eave; only the top plan could say, and split rejected
     it: depth ratio 1.53 vs 1.27), walls are packed_mud brown (the drawn sandstone is darker than Minecraft sandstone;
     mat19 rule 2 picks the block from the listed colour).
   university_college (same list): outline 0.951 -> 0.93, colour 0.939 -> 0.947, detail 0.251 -> 0.185; by eye MIXED: the
     front wings get slopes, but roofs listed in one panel only take their span from the hull, which is flat at ridge height
     everywhere, so the "carried on" rule stretched one gable across the whole depth (22-35 -> 4-68) and a rear hip roof cut
     14k cells into a ramp; part of a courtyard got roofed over.
   tavern: two gable roofs built (the hull already had the pitch, small change); the other small builds list no pitched
     roofs; fox/bus/panda unchanged (old list, step off).
Full cycle (`v19/cycle22.sh`): all 12 builds start to finish, no errors; 8 new list calls plus the chapel's (ledger $1.88 -> $2.32 on the subscription,
bookkeeping cap raised to $2.60). Checks: robarts passes all; university_college fails detail; school fails outline, detail,
sheet; castle fails detail; tavern fails colour and detail.
Open: roofs listed in one panel only (span from the hull is not trustworthy when the hull is flat at ridge height);
the UC rear hip; tower/chimney outlines under the eave on the undrawn plan.

### Round 22b: roofs drawn in one panel only (2026-12-09)
Fix for the University College damage above (rules 2 and 2b in `v19/roof22.py`, fixed before the rebuild):
- the length is carried on behind a tower only when both panels are drawn, and only toward the drawn gable end;
- a roof drawn only from its sloping side takes, across the ridge, the hull's run at the eave row nearest that panel's
  viewer (median over its length), at most 2 x 1.732 x rise deep (no roof flatter than 30 degrees), near edge kept.
University College (same list): side_gable 22-35 deep instead of 4-68; rear hip cut 14,114 -> 4,016 cells (capped); the two
entry gables are now skipped ("no hull under the roof"). Checks: outline 0.93 -> 0.951 (= step off), colour 0.947 -> 0.94,
detail 0.185 -> 0.215 (step off 0.251). By eye: both courtyards open again, wing roofs slope; the pavilion hips are steep
stepped ramps. st_james unchanged (outline 0.814, colour 0.677, detail 0.493).
Full cycle (cycle22.sh, lists cached, no LLM cost): no errors; small builds identical to round 22.
Handoff for rounds 17-22: HANDOFF.md.

## Round 23: roofs and top plan (track A) vs colour (track B), compared (2026-12-09, $0)

Two independent fixes, each behind an env flag that is off by default (`N23_A=1`, `N23_B=1`; hooks are one line each in
`v19/new19.py` / `v19/old20.py`, code in `v23/`). Rules were written into each module's docstring before scoring. Every
test build was rebuilt per variant (`v23/cycle23.sh <tag>` runs `v19/cycle22.sh` with `M18_OFFLINE=1` forced, cached lists
only): base, A, B, AB. Ledgers unchanged in every run (LLM 56 -> 56 lines, fal 5 -> 5): no spend.
Honest caveat: the thresholds were set while debugging st_james and university_college by eye (dbg_roofs.py /
dbg_colour.py), and then frozen before the final four cycles. They are general (no subject names), but they were tuned on
these two builds.

Track A (`v23/plan23.py`, `v23/roof23.py`, `r23.accept_top`):
- A1 top plan: a plan the split guard rejected is used when its stretch, max(rt/rho, rho/rt), is <= 1.35; the
  "footprint aspect off" exception is bounded at 1.35 too. st_james 1.20 -> used; UC 1.33 -> still used.
- Rule 7 ridge from the plan: plan line map = Lab dE > 15 from a 2-block median; ridge = peak of the across-span line
  profile (middle 60% of the length, middle half of the span), excluding lines within 1.5 blocks of the outline and
  below 0.5 x p90 of the line share; a near-square hip (aspect <= 1.3) reads no ridge; the orientation turns when the
  along-profile peak beats it 1.5x; two half-span pitches allow an off-centre ridge.
- Rule 8: hip or gable per end from the drawn ridge run (gap 2).
- Rule 9: tall columns are cut only on this roof's faces (plan areas between thickened lines that touch the ridge, run
  >= half of it, elongation >= 2, >= half inside the roof box); kept if outside the plan, > dE 20 from the roof colour, or
  not on a face. 9b: the same faces outside the box are cut to the eave.
- Rule 10: truncated hip (flat top) only when both panels list it and both top/bottom ratios are >= 0.4 (cap 0.7).
Track B (`v23/mat23.py`):
- B1: the named block wins when it is within a*b* 12 of the listed colour and 0-25 L* lighter (st_james wall
  packed_mud -> sandstone; UC trim dripstone -> sandstone).
- B2 (v2): drop ink pixels (> 15 L* below the local 2-block median, all views incl. top), block mean, min patch scaled by
  4 x (max(W,D)/40)^2, then 3x3x3 neighbourhood smoothing. Skipped for lists with < 2 materials (fox/bus/panda untouched).

Results (valid19 outline/colour/detail; * = fail):
  st_james   base 0.814*/0.677*/0.493*  A 0.944/0.905/0.628 (all pass, 41,676 -> 37,809 blocks)  B 0.814*/0.477*/0.337*
             AB 0.944/0.510*/0.569. By eye A: clean nave gable, right and front ledges gone, porch roof, tower base a
             truncated copper hip; the back block is the chimney the drawings show. B: sandstone walls nearer the photo,
             big brown timber blobs on back/right.
  university_college  base 0.951/0.940/0.215*  A 0.951/0.941/0.233* (sheet 0.062 -> 0.055, 96,018 blocks)
             B 0.951/0.915/0.141*  AB 0.951/0.918/0.151*. By eye A: wing gables cut, entry gables built, small change;
             B: fewer rust specks but still dark grey (the NB2 sheet itself is drawn dark, L* median ~45; listed colours
             come from it), flatter walls, a few odd sandstone patches.
  robarts    A = base; B detail 0.549 -> 0.481 (now FAILS): smoothing flattens the window bands.
  mississauga_ss  A = base; B colour 0.794 -> 0.723: the front glazing strip is lost.
  tavern     A ~ base (11,755 -> 11,820); B colour 0.685 -> 0.707, detail 0.353 -> 0.392 (still fail). castle: no change.
  pagoda / onion_church / santorini_chapel / fox / bus / panda: same block counts in all variants; not scored (their
  valid19 list is not cached; scoring would need a new LLM call).
Tried and dropped: A_v1 truncation from one panel (made the UC left pavilion one flat slab, 97,557 blocks); B v1 (ink + mean
+ patch, no smoothing: UC darker, bigger blotches); B smoothing alone; B smoothing + ink without patch scaling.
Renders: `v23/renders/cmp_{st_james,university_college,robarts,mississauga_ss,small}.png`; runs in `v23/runs/<variant>/`.
Recommendation: ship A (default on next round); don't ship B2. B1 (named-block override) alone is worth a separate test;
the UC darkness has to be fixed at the sheet / list colour, not in block picking.

## Round 24: frame shapes (relief), strict sheet prompt, export states (2026-12-09, fal $0.64, lists $0.1013 logged)
Base: round 23 track A (`N23_A=1`). Plan: v24/PLAN.md; running log: v24/PROGRESS.md. All switches off by default.
- Export fix (`N24_STATE=1`, experiments mc_render.export): palette states carry `[prop=value]`. Read-back (v24/state24.py):
  OFF tavern 0/2,359 prop voxels exact, St James 1,231 top slabs lost; ON 100% exact on .litematic and .schem (also cathedral,
  st_james_S). Production pipeline/mc_render.py not touched. Renderer: walls with up=false get their centre section.
- Relief rework (`N24_FRAME=1`, v24/frame24.py; rules sill/lintel/cornice/buttress/parapet/column/steps; `N24_F2=1` takes the
  shape from the old trapdoor's own stem): no rule meets the plan bar (+0.03 detail on 2 large builds); best +0.002. Not shipped
  by default. By eye: onion steps clear win, castle corbel lips and Mississauga coping small plus, UC/robarts neutral, pagoda
  chunkier, tavern worse with nearest-colour grey deepslate rails -> F2 (material family from the trapdoor stem) fixes it
  (colour 0.667 -> 0.684, A 0.683). Buttress matched 0 cells. Whole-word name matching needed ("leaves" matched "eave").
- Strict prompt S vs S+template ST (v24/prompt24.py, gates v24/sheet24.py): failed gates V0/S/ST: St James 1/0/2, UC 3/4/1,
  Mississauga 3/1/4, cathedral (new) 3/3/-. Winner S (5 vs 7). ST: NB2 ignored the template on Mississauga (captioned 6-panel
  layout). Only st_james_S passed all gates -> built; its new list chose 84x111x110 (vs 63x80x80) and grey materials:
  detail 0.628 -> 0.249, colour 0.905 -> 0.812, by eye much worse. Prompt variant dropped.
- Colour gate doubt: UC_S drew the true sandstone and failed (+8.3) while V0's dark grey passed (-5.7); cathedral photo L* 39 for
  a tan model. The photo-side L* (rembg isnet mask) reads shadowed parts; do not trust this gate without a lit-side mask.
- Cathedral V0 (new subject, viewer/refs/cathedral.jpg): 71x110x112, 87,458 blocks; outline 0.911, colour 0.726, detail 0.285,
  features 1, relief 1, sheet 0.235. Cost 0.08 + 0.0618 = $0.142. Export: v24/export24/cathedral_W.litematic (not in git).

## Round 25: check against the photo (2026-12-09, fal $0, lists $0; STOPPED at the validations)
Plan: v25/PLAN.md (approved; section 0 cross-ref fixed to 2a); log: v25/PROGRESS.md. St James' checks use a daylight photo
kept outside git (a Commons photo; source and credit kept outside git); its build input is unchanged.
- Cutout chain (v25/photo25.py, isnet -> GrabCut with sky model + sheet-aspect prior): accepted 5 of 5 (isnet: cathedral,
  Mississauga [partial dome]; GrabCut: St James 52%, UC 35%, Robarts 77%). By eye: GrabCut takes lawn/tree at the base on
  UC/Robarts and St James' left tree, so St James' left skyline is a tree.
- Camera fitter (v25/cam25.py, perspective silhouette projector, az/el/vfov grid + refine): synthetic validation PASS,
  24/25 trials within 5 deg (per model 5/5/4/5/5). The one miss: Robarts seen almost level from the front fitted as the back
  (front/back near-symmetric silhouette, flagged ambiguous, margin 0.007).
- colour25 (v25/colour25.py) calibration on the 12 r24 sheets: FAIL. UC S (true sandstone) scored 8.89, UC V0 (dark grey)
  6.22: the photo's own pixels are a dull grey-brown (median Lab 45/2/11, sheet V0 46/0/7, S 60/4/20), so a measure that
  reads the photo cannot prefer the sandstone sheet; the same order with the isnet mask (4.56 vs 8.60), so not the mask.
  St James (S not better: ok) and cathedral (V0 ~ S: ok) held.
- Per the stop rule (Utkarsh: stop and report if either validation fails) nothing was built: no pipeline hook, no
  N25_PHOTO / N25_PHOTOCOL runs, look19 off. Open: the by-eye colour reference and the photo disagree on UC; decide whether the
  photo or the by-eye note is the colour truth before any photo-colour step.

### Round 25 resumed as shape-only (2026-12-09 evening; $0, ledgers unchanged)
Decision delegated by Utkarsh: colour step DROPPED (no colour25 gate, no N25_PHOTOCOL) because the colour25 calibration failed
on UC (above); colour25 kept only as a report column marked UNRELIABLE. look19 off. PLAN section 10.
- Mask rule v2 (photo25 docstring, pre-registered): on the GrabCut stage remove vegetation (hue 45-150, sat >= 0.18, ExG >= 0.03,
  3x3 opening) and ground (bottom 12% band outside the building's width, or weak-green sat >= 0.10), keep the component with the
  most isnet pixels, fill holes; columns whose v1 skyline top was vegetation are flagged (veg_cols) and ignored by 2b. 5/5
  accepted; St James 52 -> 46%, UC 35 -> 27%, Robarts 77 -> 72%. By eye St James' left skyline is now the gable, not the tree;
  UC lawn and green trees gone (yellow autumn tree stays, below the roofline); Robarts' autumn tree in front stays (below skyline).
- Base cycle A (v25/cycle25.sh: N23_A=1 N24_STATE=1 N19_PROUD=1 M18_LLM_CAP=2.6 M18_OFFLINE=1, + cathedral): every build
  byte-identical to v24 W except the cathedral, which W built without N24_STATE (rebuilt without it = W's sha exactly). With
  N24_STATE the cathedral has 86,644 blocks [71,110,112], detail 0.355 (W 0.285), relief 0.859 (W 1.0). [CORRECTED in round 26: this is NOT
  N24_STATE (export only). The A cycle's cathedral had no N19_PROUD, see the round 26 entry.]
- 2b (v25/shape25.py, rules in its docstring before any number): NO subject eligible. UC (margin 0.018) and Robarts (0.004)
  camera fits are ambiguous so their comparison is skipped (PLAN 2b: unstable estimate -> skipped); St James fitted az 27 is
  > 20 deg from the front axis -> not the same front as the sheet's panel, scoring only; Mississauga is comparable on the back
  axis (report only: aspect +37%, two extra peaks = the dome); cathedral az 45. Detector-only -> ships as the photo25.json
  report, no N25_PHOTO build variant (section 8). Unscored hints in the report: UC photo aspect 32% lower than the sheet's
  (photo wider/lower), Robarts one central peak vs the sheet's two towers.
- 2c (v25/score25.py on base A): photo IoU/recall St James .761/.861, UC .673/.842 (not used), Robarts .810/.971 (not used),
  Mississauga .809/.964, cathedral .909/.982. Renders v25/renders/cmp_<s>.png, overview25.png; export v25/export25/<s>_A.litematic.
- Open: the near-frontal pair is exactly where the fitter's front/back margin is tiny (symmetric facades), so 2b never gets to
  act on them. A general fix would be a front/back tie-break (e.g. the sheet's front-only features) pre-registered for a later
  round; not tried here (no third variant).

## Round 26: tie-break + photo nudge, colour, detail (2026-12-09 evening, fal $0, lists $0, ledgers unchanged)
Plan: v26/PLAN.md; log: v26/PROGRESS.md; cycles v26/cycle26.sh -> v26/runs/<tag>/ (+ score26.json). Base A2 = A (r25) with the cathedral
built with N19_PROUD=1. All switches off by default; nothing meets its pre-registered criteria, so NOTHING SHIPS; base A2 stays.
- Cathedral question (r25 A 86,644 blocks vs W/r26 87,458): cause = N19_PROUD. cycle22.sh exports N19_PROUD=1 only inside its own
  shell, cycle24.sh's "extra" step (cathedral) runs afterwards in the parent shell, so the cathedral is proud-framed only when the
  CALLER exported N19_PROUD (W and my r26 cycles: yes; the r25 A cycle: no, proud_built 0/12). Unset N19_PROUD reproduces the r25 A
  model exactly (sha 5273982b11); set gives W (8ab1c42e4f). Not N24_STATE, not hash order (10 seeds identical). cycle25.sh now exports it.
- Tie-break (v26/photo26.py, N26_PHOTO): cues = provenance / appearance NCC / door count on the list's panels. v1 resolved nothing (UC
  runner-up 160 vs fit 18; Robarts runner-up 15 vs 348 is a left/right mirror, not a flip); v2 (post-hoc, axis-based, PLAN 7) -> Robarts
  "same axis" = used; UC cues all FRONT but fit IoU 0.673 < 0.70 stays unused. Only Robarts was nudged: hull cut (c) only (a0 unchanged,
  no x map since its peaks mismatch by count): photo IoU 0.810 -> 0.870, outline 0.969 -> 0.883 (fails the 0.03 allowance), 87,046 blocks.
  By eye a mild plus (side shoulders lowered, centre block stands out). UC's "32% lower" disagreement remains unacted (fit unused).
- Colour: chroma26 (chromaticity of linear RGB, shading-invariant) FAILED its calibration too (UC V0 1.178 < S 1.501; st_james S better
  than V0): the photo's pixels are the problem, not the lightness. Report-only column. N26_CHR (photo chromaticity as truth) dropped
  before building. N26_B1 (r23 B1 alone): by eye the cathedral becomes tan limestone like the photo and sheet (brown packed_mud blotches
  gone), St James cream instead of chocolate, UC trim patches sandstone; valid19 colour guard fails (St James 0.905 -> 0.516, cathedral
  0.726 -> 0.530, detail down) because the drawn colours are darker than the named blocks. Guard vs eye conflict -> OPT-IN, for Utkarsh.
  N26_LIT (lit-half lightness of the listed colour): only UC's trim block changes (dripstone -> sandstone), UC colour -0.022, detail
  0.233 -> 0.140 -> dropped.
- Detail: N26_SHADE (darker/lighter tier blocks from drawn shade): Miss detail 0.320 -> 0.413, nothing else > +0.003 (needed 2 builds);
  by eye subtle roof shading only -> dropped (cheap, harmless, opt-in). N26_WIN (detected windows) dropped before building: UC/cathedral
  windows are already LISTED but feat17 rejects 35 of 64 UC features as "flat" (contrast < 15 dE on the shading-flattened drawing).
  N26_WINC (MIN_CONTRAST 15 -> 8): flat -> 0 everywhere, UC landed 29 -> 64, recessed 22 -> 54, glass 273 -> 680, ground-floor window rows
  and main door visible by eye; scores flat to slightly down (UC detail 0.233 -> 0.227, Robarts 0.549 -> 0.534, st_james outline
  0.944 -> 0.932) -> fails the score criterion, by eye a plus on UC -> OPT-IN. FRAME/F2 re-test: large builds within 0.001 of A2, small
  builds change as in r24 -> unchanged verdict (opt-in). The detail weakness is mostly material blotches and merged window rows: the
  detail metric (Pearson L*) cannot be moved by a one-block recess.
- EYE = N26_B1 + N26_WINC + N26_PHOTO (all by-eye positives; NOT a shipping candidate under the rules, built to let Utkarsh judge):
  v26/renders/overview26.png, cmp_<s>.png, crop_<s>.png; exports v26/export26/<s>_{A2,EYE}.litematic.
- Open: windows read only when drawn contrast survives shading-flattening; a general fix would be to measure window contrast on the
  unflattened drawing; and B1's guard failure suggests the valid19 colour check should compare against lit-side drawn colours.

## Round 27: palette plan, leak limit, palette painting, flat blocks (2026-12-10 early morning, fal $0, no list/LLM calls)
Plan: v27/PLAN.md (from PALETTE_PROPOSAL.md + PLAYLIST_FINDINGS.md); log: v27/PROGRESS.md; results: v27/RESULTS.md; cycles v27/cycle27.sh ->
v27/runs/<tag>/. Base A2 (r26). All N27_* switches off by default. The owner asked to try every option and compare (pt47u).
- Stage 0 table27 (blocks27.json: dominant colours, noise, side/top OKLab) agrees with blocks.json on 347/357 = 0.972.
- score27 calibration PASS: BI ranks cathedral B1 (tan) < A2 and St James A2 < B1 as by eye; the valid19 colour guard gets P1 wrong. UC N/A.
  In this round BI mostly rewards few blocks, not correct colour (P_mot_single: lowest BI on Mississauga, red brick gone).
- Stage 1 plan (N27_PLAN=1): byte-identical to A2; swatches in renders/swatch_<s>.png.
- Stage 3 LEAK4 (N27_LEAK=1): leaks 0.515/0.049/0.08/0.332/0.418 (A2) -> 0.003/0.002/0/0/0; distinct blocks per elevation 27->11, 16->10, 18->5,
  16->4, 10->4. But St James roof: cobbled_deepslate -> polished_basalt (colour 0.905 -> 0.558); Robarts colour -0.039, cathedral -0.028.
  Small builds: castle walls poplar_planks -> andesite/smooth_stone, tavern roof jungle_slab -> brick_slab, Santorini dome blue_wool -> amethyst.
  Fails the LEAK criteria.
- Stage 2 PAINT (N27_PAINT=1) x A calm/mottled x B two/single: walls are repainted from ramps. By eye the cathedral turns clean pale sandstone (a
  plus, like r26 B1) but its colour guard falls 0.726 -> 0.208-0.282; St James becomes cream sandstone with big grey/brown patches (step rate
  0.061 -> 0.13-0.15); UC stays grey and gets busier (detail negative); Robarts gets blotchy panels. Single merges Mississauga's brick into the grey
  main wall (colour 0.794 -> 0.279). Fails the PAINT criteria.
- Stage 4 D (N27_SHAPE=1 + N24_FRAME=1): no change on St James, 54 wall cells on the cathedral (calm only); Robarts gets rust/brown terracotta
  stripes; Mississauga roof quartz_pillar -> white_concrete; tavern roof grey-striped; Santorini dome back to blue.
- Verdict: nothing meets its pre-registered criteria, so A2 stays the base. Recommendations: calm over mottled, two materials over single, D off;
  the owner decides. Exports v27/export27/<s>_<tag>.{litematic,schem} (30 pairs, read-back 1.0), not committed.

## Round 27 default: P_calm_two on (2026-12-10 01:55 EST)
Utkarsh (pt48u): "I dont see much of a difference between p_mot and p_calm. But they seem like the best. If you like calm then let's go with that".
- P_calm_two = N27_LEAK=1 N27_PAINT=1 N27_A=calm N27_B=two, N27_SHAPE/D off.
- Code: v27/palette27.py `ON(k, default)` now treats 0/false/off/no/"" as off (before, any non-empty value was on). N27_LEAK and N27_PAINT default
  ON. Hooks in v19/new19.py and v19/old20.py always import palette27 (it installs only if PLAN/LEAK/PAINT is on).
- Turn off: `N27_LEAK=0 N27_PAINT=0` -> A2 (round 26 base). Opt-in: `N27_A=mottled`, `N27_SHAPE=1` (+ N24_FRAME=1 for D).
- Note: the palette27 docstring's older sentence "All switches default OFF" was updated.
- Verification (02:0x EST): one fresh full cycle `bash v27/cycle27.sh DEF27` with NO N27_* set (base env N23_A=1 N24_STATE=1 N19_PROUD=1
  M18_LLM_CAP=2.6 M18_OFFLINE=1 from the cycle scripts). All 14 model.json (and features.json) are byte-identical to v27/runs/P_calm_two.
  Ledger shas unchanged (llm 28bbc0be985e, fal19 827a7c5d181a, fal24 a679569961a7).

## Rounds 28, 29 and the Seven Wonders (2026-12-10)
Not written up here; they have their own files: `v28/NOISE_RESULTS.md`, `v28/TILES_RESULTS.md`, `v28/TILEBUILD_RESULTS.md` (round 28, fal $0.24),
`v29/CHANGELOG.md` (round 29 fix sprint, $0, every switch with its revert commits), `wonders/RESULTS.md` (Seven Wonders, $1.1134).
The overall picture, spend ledger and plan are in `HANDOFF.md`.
