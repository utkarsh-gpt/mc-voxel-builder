# Round 24 progress (times America/Toronto)
- 18:04 start. Approved: option B (cathedral), ridge as darker roof tone, list calls for tests only (pt37u).
  LLM ledger before: 56 lines, $2.3206 logged. fal: v19 ledger untouched; round 24 uses v24/fal_ledger.jsonl.
- 18:06 step 1a export fix (N24_STATE in bloxy_pipeline/mc_render.export, experiments copy): v24/state24.py exports and reads back
  .litematic and .schem. OFF: tavern 2,359 voxels with props, 0 kept (546 top slabs come back as bottom slabs; trapdoors lose
  facing/open); st_james 1,231 top slabs lost. ON: 100% exact on both files, both models.
- 18:08 step 1b shape test v24/shapes24.py -> renders/shapes24.png. Found: the picture renderer (pipeline/mc_render.py) draws
  walls, fences, panes, bars as FULL cubes (it lacks their geometry). v24/view24.py swaps in the experiments copy's `boxes`
  for all round-24 pictures (baseline too). Fixed in the experiments copy: a wall with up=false had a gap at its centre.
  Stairs geometry checked: facing=north puts the step on the wall side (z 0..0.5); half=top = corbel/cornice lip. OK.
- 18:11 step 1c sheet gates v24/sheet24.py (rules in its docstring). Photo mask: rembg u2net failed on 3 of 5 photos, switched
  to isnet-general-use BEFORE any new sheet existed; St James' dusk photo gives no mask (0.7%) -> colour gate n/a there.
  V0 (existing sheets): st_james fails stretch (1.20); university_college fails stretch 1.33, panels (back+top dropped),
  ink (frame); mississauga_ss fails colour (+16.7 L*), sheet (0.633), ink (captions); robarts fails ink (captions).
  UC colour gap is only -5.7 against the photo's building (the photo itself is dull), so it passes colour.
- 18:14 step 1d written before any scoring: prompt24.py (rules + template inputs/template24.png), gen24.py (paid, refuses
  without N24_FAL_CAP), frame24.py (rules in docstring), subj24.py (subject names; hook in new19), cycle24.sh.
  Debug build st_james with N24_FRAME: rules matched (eave corbel band, tower cornice, porch posts) but drawn sizes
  (cornice 1.6 blocks, posts 1.26 wide) fall in the "as today" band, so 0 cells changed. Rules NOT retuned.
- 18:15 step 2 cycles started: A (base), F (all rules), then each rule alone.
- 18:20 cycle A done (= round 23 A: st_james 37,809 0.944/0.905/0.628 etc.). First F run showed substring matching bug
  ("bamboo leaves" -> cornice via "eave"): fixed to whole-word matching before any per-rule scoring; F and the per-rule
  runs restarted (the partial F_sill / F_lintel runs deleted). Also new19 show skipped unbuilt round-24 subjects.
- 18:30 F (all rules) done. Cells changed: UC cornice stairs 121; Mississauga coping slabs 35 + canopy slabs/stairs 89
  (233 cornice cells fell back to full: no stairs twin); castle corbel stairs 69; tavern sill slabs 48, rail fences 102,
  rail walls 51, post walls 28; pagoda balcony walls 339 + fences 90; onion steps 22 stairs; santorini cornice slabs 36;
  bus rail walls 17; st_james and robarts 0 (drawn sizes in the "as today" band). By eye (crops renders/crop_*_F.png):
  onion steps clearly better; castle corbel lips and Mississauga coping lips small plus; UC string course near-identical;
  tavern worse (grey deepslate-tile wall rails and posts where trapdoors were brown); pagoda railings chunkier.
- 19:11 per-rule runs all complete (F_sill .. F_steps, each a full cycle, no errors, ledgers unchanged). Per rule:
  sill: tavern 48 slabs, scores unchanged. lintel: Mississauga canopy 89 cells, unchanged. cornice: UC 121 stairs (detail
  0.233->0.232), Mississauga 35 slabs (+233 fell back to full), castle 69 stairs (colour 0.896->0.887, detail 0.452->0.445),
  santorini 36 slabs. buttress: 0 (no listed buttress big enough). parapet: tavern 153 (colour 0.683->0.663, detail
  0.349->0.341), pagoda 429, bus 17, robarts 86 diorite wall (rim; unchanged scores). column: tavern 28 walls + 20 fallback
  (detail 0.349->0.345). steps: onion 22 stairs + 20 full (clear by-eye win; unscored build).
  FINDING (material family): tavern rails/posts became grey deepslate-tile walls where today's trapdoors were brown; the
  colour stage's full block for that brown was deepslate tile. Added F2 (N24_F2, docstring): where today's path put a
  trapdoor, the shape comes from the trapdoor's own wood (spruce_fence ...), else the trapdoor stays. Cycle F2 started.
- ~19:14 FROZEN before any paid call: prompt24.py text + template, sheet24.py gates/thresholds, gen24.py caps.
  Reading of the stage-1 stopping rule (PLAN 7+8), fixed now: S "fails" a subject when its number of failed gates is not
  lower than V0's (V0: st_james 1, UC 3, Mississauga 3) or it loses a panel V0 kept. S fails 2 of 3 -> stop at $0.24.
  Winner S vs ST: fewer total failed gates over the three subjects, then valid19 after the build; tie -> S.
- ~19:15 F2 (all rules + trapdoor-stem material) done, ledgers unchanged. Tavern now brown spruce/dark-oak fences where the
  trapdoors were (renders/crop_r20_tavern_F2.png): colour 0.683->0.684, detail 0.349->0.351 (F was 0.667/0.337). Pagoda parapet
  now all fence (429), onion steps 14 stairs. Other builds same as F.
  STEP 2 DECISION (plan criteria: detail +0.03 on >=2 large builds AND better by eye on 3 of 4): no rule passes
  (best detail gain +0.002). Relief/frame24 is NOT shipped by default; stays opt-in (N24_FRAME=1, N24_F2=1).
  By-eye positives to report: onion steps, castle corbel lips, Mississauga coping. Material-family finding: substituting a
  shape by nearest colour alone gives grey deepslate rails on tavern; F2 (shape from the trapdoor's own stem) fixes it.
  Final frame cycle on the winner will use N24_FRAME=1 N24_F2=1.
- ~19:16 freeze hashes: 968cf804f82b prompt24.py; edb74a144cd9 sheet24.py; 2c1fcf6728a1 gen24.py; 
- ~19:17 stage 1 sent: 3 S sheets ok, round-24 fal $0.24 (ledger).
- ~19:17 stage 1 gates (sheet24.json): failed gates V0 -> S: st_james 1 (stretch) -> 0 (pass); UC 3 (stretch, panels, ink)
  -> 4 (colour +8.3, stretch 1.695, panels 3 kept, ink frame on top); Mississauga 3 (colour, sheet, ink) -> 1 (colour +17.3).
  S fails 1 of 3 (UC) -> stage 2 goes ahead. No panel lost vs V0.
- ~19:17 by eye S sheets: clean, no captions/frames; UC cell grid uneven (front cell wide, top cell offset). Stage 2 starting.
- 19:18 stage 2 sent: st_james_ST ok; university_college_ST ok; mississauga_ss_ST ok, cum $0.48
- ~19:19 stage 2 gates: ST failed gates: st_james 2 (sheet, ink), UC 1 (ink), Mississauga 4 (colour, stretch, panels, ink:
  by eye NB2 ignored the template there: 6 captioned panels "FRONT ELEVATION." etc.). Totals over 3: S 5, ST 7 -> WINNER = S.
  By eye: ST UC sheet has even cells and all 4 panels (its one real gain); ST st_james gutters fine but caption-like marks.
- 19:19 stage 3 sent: cathedral V0 + cathedral_S; ledger cum $0.64, rows 8
- 19:19 stage 3 done: fal ledger 8 rows all ok, total $0.64 = cap. No more fal calls this round. By eye: both cathedral sheets clean, two spires, rose window, buttresses; S top cell dropped by split (footprint aspect 0.69x).
- ~19:20 Which sheets get lists/builds (PLAN 3: "Lists and builds run only for sheets that pass the free gates"), read literally:
  a sheet passes when it fails NO gate. Passing so far: st_james_S only (UC_S 4, Miss_S 1 [colour], st_james_ST 2, UC_ST 1 [ink],
  Miss_ST 4). Cathedral V0 gets its list as the baseline (plan's 8-list budget names it); cathedral_S is gated once the V0
  list gives px/block. NOT built: UC_S/ST, Miss_S/ST, st_james_ST (recorded as tried-and-failed, sheets kept for the report).
  List calls: one at a time, M18_OFFLINE unset only for `new19.py build <s>`, M18_LLM_CAP = ledger total + 0.005 (exactly one call).
- 19:21 lists: cathedral $0.0618, st_james_S $0.0395 (llm ledger 56 -> 58 lines). Per build: cathedral 0.08+0.0618=$0.142, st_james_S 0.08+0.0395=$0.120 (both <= $0.15 target).
- ~19:21 cathedral gates: V0 fails 3 (colour +19.7, stretch 1.289, ink frame rows on right); S fails 3 (colour +25.4,
  stretch 1.449, panels: top dropped). S is not better and loses a panel -> cathedral_S NOT listed or built (6 list calls
  unused). Note: photo L* 39.4 for a tan model looks low (shadowed side + grey card in the mask?); thresholds frozen, not retuned.
  Prompt verdict: S beats V0 on 2 of 3 old subjects by gate count (st_james, Miss) but fails on UC and on the new cathedral
  -> does not generalise; UC colour <= 8 not met, Miss sheet 0.633 -> 0.0 met, stretch <= 1.20 met only on st_james/Miss.
  Final cycles next: W (no frame) and WF (frame+F2), both N23_A=1, N24_EXTRA="cathedral st_james_S".
- 19:30 (times from ~19:14 to ~19:21 above were first typed by hand and wrong; corrected to box time from fal/llm ledger stamps.)
- 19:30 cycle W (no frame, + cathedral, st_james_S) done, ledgers unchanged (llm 58, fal 8). Old 12 builds = A exactly.
  st_james_S vs st_james (V0): outline 0.944->0.949, colour 0.905->0.812, detail 0.628->0.249(FAIL), relief 0.900->0.903,
  sheet 0.135->0.066. cathedral V0: outline 0.911, colour 0.726, detail 0.285 FAIL, features 1, relief 1, sheet 0.235.
- 19:33 cycle WF (frame+F2 on top of W) done, ledgers unchanged. Old builds = F2. st_james_S+frame: steps:stairs 53,
  outline 0.949->0.936, detail 0.249->0.238. cathedral+frame: parapet:wall 54, scores unchanged.
  FINDING: the new st_james_S list chose a bigger size (84x111x110, 83,116 blocks vs 63x80x80, 37,809): list variance
  confounds S vs V0 on valid19 (detail 0.628 -> 0.249).
- 19:36 renders: cmp_st_james/cathedral/university_college/mississauga_ss/robarts.png, cmp_small.png, crop_m18_st_james_S_WF,
  crop_m18_cathedral_WF, gates24.png (all sheets + gate results). By eye: st_james_S build grey and broken (worse than V0);
  cathedral V0 recognisable (two spires, nave roof, buttress rows); cathedral frame = mud-brick wall bits, neutral.
  Export: v24/export24/cathedral_W.litematic (+ .schem), N24_STATE=1, state24 read-back 100% exact (87,458 voxels, 6,326 with props).
  NOTES round 24 written. Next: one local commit (code + notes only).
- 19:35 local commit 668da5e on meshfree-rounds-17-22-local (code + notes; no photos, renders, runs, ledgers, exports). No push.
