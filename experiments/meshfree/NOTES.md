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
