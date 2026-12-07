# DRAFT — NOT RUN. Generalisation test of the single-sheet route on 4 subjects not used in any paid test so far

## Subjects (all have the user's front drawing, original side drawings and a Tripo base, so the same metrics apply)
- buildings: **pagoda**, **santorini_chapel**, **onion_church** (v8 extras, built offline only; zero paid generation so far)
- animal: **panda** (`panda_s`; used in earlier free rounds, never in a paid sheet; has cached Sonnet parts)
Not the personal photos in /home/box/reference.

## Flow per subject (v12 rules, frozen BEFORE the run; no per-subject constants; no re-ask step)
1. FREE: `<s>_front_1024.png` from the user front; template with the real front pasted top-left (v11 `make_template`).
2. 1 × NB2 sheet (v11 prompt verbatim, 1:1 1K): **$0.08**.
3. Animals only (panda): + 1 × Qwen multiple-angles side (azimuth 90, elevation 0, 1024²) from the user's front: **$0.0367**. Used as an independent model-family depth vote (the fox lesson: NB2 sheets share a bias).
4. FREE parse + pooled hybrid on [new sheet (+ Qwen side)]; low-trust rule for non-orthographic fronts; v8 build with cached/offline parts. Depth rule: cross-source if >=2 sources, else flagged.
Pre-registered success bar per subject vs v8-on-original-drawings: dimension error <= 15%, match >= v8 - 0.08, IoU vs Tripo >= v8 - 0.05, no render with a wrong pose; and depth flagged "cross-confirmed" or Qwen+NB2 agree within 15%.

## Exact cost
| item | calls | each | total |
|---|---|---|---|
| NB2 sheets (pagoda, santorini_chapel, onion_church, panda) | 4 | $0.0800 | $0.3200 |
| Qwen side, panda only | 1 | $0.0367 | $0.0367 |
| re-asks | 0 | – | $0 |
| LLM (Sonnet parts) | 0 | – | $0: buildings built offline exactly like their v8 baselines; panda reads its cached parts |
| **Expected fal total** | 5 | | **$0.3567** |
**Hard cap $0.40** (booked in a new v13 ledger before every call; stop before exceeding; no retries except one failed-call retry if the failed call returned no image and was not billed, never beyond the cap).
Optional extension, only if approved separately: Qwen side for the 3 buildings too (3 × $0.0367 = $0.1101) to measure what a second family adds on non-animals; total then $0.4668, cap $0.50.
Per-job projection if it passes: $0.08 (buildings), $0.1167 (animals), + Sonnet parts $0.012–0.033 when the gate fires.
