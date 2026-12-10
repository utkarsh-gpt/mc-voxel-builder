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
