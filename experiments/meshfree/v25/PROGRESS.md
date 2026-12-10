# Round 25 progress (times America/Toronto)
- 20:48 start. Approved (pt41u "go haed with this picture then"; parent brief): implement PLAN.md as written.
  Decisions: St James check photo = /workspace/meshfree-r22-data/photos_r25/st_james/st_james_daylight_A_upright.jpg
  (outside git; build input stays v19/inputs/st_james.jpg); builds may change only on near-frontal photos (UC, Robarts,
  St James if its photo front == sheet front); 3/4 photos scored only; look19 OFF (N25_LOOK_CAP=0); cathedral stays 5th.
  Baseline ledgers: llm v18/llm_ledger.jsonl 58 lines $2.4219 sha 28bbc0be985e; v19 fal sha 827a7c5d181a; v24 fal sha a679569961a7.
  PLAN.md section 0 cross-ref fixed ("section 1" -> "section 2a").
- 20:57 photo25.py written (rules in docstring before any mask run). opencv-python-headless added to the venv (uv) for GrabCut.
- 21:00 photo25 run: accepted 5 of 5 (criterion >= 4). st_james grabcut 52% (isnet 13% rejected: sheet IoU 0.31), UC grabcut
  35% (isnet IoU 0.46), robarts grabcut 77% (isnet IoU 0.16), mississauga isnet 33% (partial flag: dome half), cathedral isnet 34%.
  By eye (renders/masks25.png): cathedral clean; Mississauga misses half the dome; UC/robarts grabcut include lawn/tree at the
  base (skyline fine); st_james grabcut takes the LEFT TREE and the steps/ground: its skyline on the left is the tree, not the
  chapel. Rules not retuned (fixed before the run).
- 21:07 cam25.py written (rules + validation protocol in docstring) before any fit. Synthetic validation started.
- 21:14 colour25.py written (sheet mode + calibration checks, model mode, photocol rules in docstring) before any colour25 number.
- 21:16 colour25 calibration (sheet mode) on the 12 r24 sheets: FAIL. UC S 8.89 vs UC V0 6.22 (S must be lower by > 1.0: it is
  HIGHER); st_james S 12.33 vs V0 11.59 (not better: ok); cathedral V0 6.19 vs S 5.83 (within 2.0: ok). One crash fixed before
  any number existed (sheet-mode gain must use each side's own lit half, as the docstring says). colour25_calibration.json.
  Per Utkarsh's instruction (stop and report if either validation fails): ROUND 25 STOPS HERE. No build, no pipeline hook.
  Camera validation is left to finish (read-only, free) so its result can be reported too.
- 21:22 camera synthetic validation: PASS 24/25 (st_james 5, UC 5, robarts 4, mississauga 5, cathedral 5); the miss is robarts
  az 13.6 fitted 194 (front/back), ambiguous margin 0.007. cam25_validate.json.
- 21:23 diagnosis (read-only): UC photo mask median Lab 44.9/2.1/11.1; V0 sheet 45.8/0.3/6.5; S sheet 60.1/4.1/19.9 -> the
  photo is dull, V0's grey is closer to its pixels. isnet-mask diagnostic gives the same order (V0 4.56, S 8.60).
- 21:24 STOPPED (colour25 calibration failed). NOTES round 25 written. Ledgers unchanged: llm 58 lines sha 28bbc0be985e,
  v19 fal 827a7c5d181a, v24 fal a679569961a7. Next: local commit (code + notes only).
- 21:26 local commit 5774b01 on meshfree-rounds-17-22-local (code + PLAN + PROGRESS + NOTES; no photos, masks, renders, json outputs). Not pushed.
- 21:10 RESUMED as shape-only (parent, Utkarsh delegated: pt42u). Colour step dropped (calibration fail), PLAN section 10 added.
  Next: mask rule v2 (vegetation + ground) pre-registered in photo25 docstring BEFORE any shape scoring.
- 21:14 rule v2 written into photo25 (docstring + code) before running it. Running.
- 21:18 rule v2 run: accepted 5/5 again. GrabCut areas v1 -> v2: st_james 52.1% -> 46.3% (44 veg columns flagged), UC 35.2 ->
  26.6% (lawn and the green trees gone; 28 veg columns at the edges), robarts 76.9 -> 71.6% (ground trimmed; the autumn tree in
  front stays, below the skyline), mississauga / cathedral keep isnet (untouched). sheet IoU: st_james 0.68, UC 0.65, robarts 0.85.
  By eye (renders/masks25.png, masks25_v2_near_frontal.png): St James' left skyline is now the nave/porch gable (y 435-500 of
  800 at x 0-130), NOT the tree (tree top ~y 20). UC: lawn removed, yellow autumn tree on the right kept (hue < 45), below roofline.
- 21:19 camera fits on the base A models (v24/runs/W, = round-24 A) started -> v25/cam25_fit_A.json.
- 21:22 fits on A: st_james az27 el0 IoU .761 used; UC az18 IoU .673 AMBIGUOUS (margin .018) not used; robarts az348 el6 IoU .810 AMBIGUOUS (margin .004) not used; mississauga az161 el20 .809 used; cathedral az46 .916 used. Base cycle A (v25/cycle25.sh A) started.
- 21:25 shape25.py (2b) rules written in its docstring before any 2b number (comparable = fit used + az within 20 deg of a panel axis; eligible = comparable + front axis + near-frontal + disagreement).
- 21:19 base cycle A done (v25/runs/A): 12 old builds + robarts/UC/mississauga/st_james byte-identical to v24 W; cathedral differs (86,644 vs 87,458 blocks, [71,110,112] vs [71,110,113]) because W was built WITHOUT N24_STATE: a rebuild of the cathedral with N24_STATE unset gives W's sha 8ab1c42e4f exactly (ghost residue 432). So A (N24_STATE=1) is the correct base. st_james_S not rebuilt (not a round-25 subject). Ledgers unchanged. 2b shape25 report: NO subject eligible (UC, Robarts fits ambiguous; St James az 27 > 20; Miss comparable on back axis only, report; cathedral az 46) -> N25_PHOTO is detector-only, ships as report, no switch build.
- (note: the hand-written 21:xx times of the earlier lines are approximate and partly out of order; lines from here use `date`.)
- 21:22 2c score25.py A (cam25 fits on v25/runs/A models, cam25_fit_A25.json): photo IoU / recall: st_james .761/.861 used,
  UC .673/.842 not used (ambiguous), robarts .810/.971 not used (ambiguous), mississauga .809/.964 used, cathedral .909/.982 used
  (az 45 el 1). colour25 median dE (REPORT ONLY, UNRELIABLE): 32.6 / 21.1 / 15.8 / 28.3 / 25.9. runs/A/score25.json.
  Renders: renders/cmp_<s>.png (photo | base at fitted camera | outline overlay), renders/overview25.png. By eye the fitted
  views match each photo (St James porch + tower right, cathedral twin spires 3/4, Miss aerial from the back).
  No switch ships (N25_PHOTO detector-only, no eligible subject; N25_PHOTOCOL dropped; look19 off) -> best = base A.
  Export: v25/export25/<s>_A.litematic + .schem (N24_STATE=1), state24 read-back exact 1.0 / props 1.0 on all 5.
  Ledgers after everything: llm 58 lines sha 28bbc0be985e, v19 fal 827a7c5d181a, v24 fal a679569961a7 (unchanged, $0).
- 21:23 local commit 35476e6 (code + PLAN/PROGRESS/NOTES only; no photos, masks, renders, json, exports). Not pushed. Round 25 shape-only DONE.
