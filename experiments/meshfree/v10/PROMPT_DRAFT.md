# DRAFT — NOT RUN. Improved option-4 (Nano Banana 2, `fal-ai/nano-banana-2/edit`) prompt + single-panel re-ask flow

Why a new prompt (from the 30 round-9 outputs): the 2x3 sheet failed per panel, not per sheet. Failure modes seen: back = copy of front (castle, bus), left/right showing the wrong face (tavern gable vs long wall), side drawn in a different pose (fox lying down), plan drawn rotated or as a 3/4 (bus, tavern), gen "front" re-drawn with different proportions (tavern: 0.79x aspect). The hybrid only needs FRONT (the user's drawing) + RIGHT + TOP (+ BACK as a check), so the new sheet asks for only three generated panels and pastes the real front into the template.

## Inputs (all free to prepare)
1. `front.png`: the user's own front drawing, cropped to the object mask, on white, 1024 px.
2. `template_2x2.png`: 2x2 grid with 80 px white gutters, NO guide lines, NO labels. Top-left cell holds the real front drawing pasted at final scale (so its height/ground line define the scale); the other three cells are blank white.

## Call 1 — sheet (1 call, 3:2 or 1:1, 1K) — `{hint}` e.g. "tavern building"
```
Image 1 is the FRONT elevation of a {hint}. Image 2 is a 2x2 sheet whose top-left cell already contains that same front drawing. Keep the top-left cell exactly as it is. Fill the other three cells with orthographic elevations of the SAME {hint}, drawn at EXACTLY the same scale as the top-left cell: the object is the same height in every cell (within 3%) and stands on the same ground line height in every cell.

ONE FACE PER PANEL. Each cell shows exactly one face of the object and nothing else. Never repeat another cell's drawing.
- TOP-RIGHT = RIGHT SIDE elevation. Camera level with the ground, on the object's right, looking at its right wall. The object's front points to the LEFT edge of the cell. The front face must NOT be visible here.
- BOTTOM-LEFT = BACK elevation. Camera level with the ground, behind the object, looking at its rear face. Its outline is the mirror image of the front's outline.
- BOTTOM-RIGHT = TOP PLAN. Camera directly above, looking straight down. The front edge of the object is at the BOTTOM of the cell. Its width equals the front's width; its depth equals the right side's width. Show only roofs/tops; no walls visible, not a 3/4 view.

ZERO perspective: no vanishing points, no camera tilt, parallel lines stay parallel, the bottom edge of every elevation is one flat horizontal line.
Flat albedo colours, evenly lit from all directions: no cast shadows, no ground shadow, no gradients, no highlights. Pure white background; no ground plane, frames, borders, grid lines, captions, text or labels (the template has none). One object per cell, fully visible, centred, at least 10% margin. Keep thin parts (chimneys, spires, legs, tails, poles) at true proportions.
```
Cost: **$0.08** (verified unit price, 1K, 1 image).

## Triggers for a single-panel re-ask (all computed offline, free; rules already implemented in hybrid10.py / split8)
A panel is re-asked when ANY of: (i) split8 drops it (duplicate of front/back, side-vs-back, frame/blank); (ii) baseline flatness < 0.5 (elevated/3/4 camera); (iii) height vs the pasted front outside 0.85–1.15; (iv) its depth ratio rho is an outlier (>15% in ln) from the other panels' consensus (right vs top; for fit-to-cell panels the height-anchored rho is used); (v) back silhouette IoU vs mirrored front < 0.85. Max 2 re-asks per job, never the same panel twice.

## Call 2 — single-panel re-ask (inputs: front.png + the failed sheet for style/scale; output 1:1, 1K)
```
Image 1 is the FRONT elevation of a {hint}; image 2 is a sheet that already contains correct views of the same object. Draw ONE new image: only the {FACE} of the same {hint}, at exactly the same scale as the front in image 1 (same object height, same flat ground line), pure white background, centred, 10% margin, no text, no frame, no shadow, flat albedo colours, zero perspective.
{FACE_SPEC}
The previous attempt was wrong because: {WHY}. Do not repeat that mistake.
```
- RIGHT: "RIGHT SIDE elevation: camera level with the ground, on the object's right; the object's front points to the LEFT edge. The front face is NOT visible."
- BACK: "BACK elevation: camera level with the ground, behind the object; the outline is the exact mirror image of the front's outline."
- TOP: "TOP PLAN: camera directly above looking straight down, front edge at the bottom; roofs/tops only, no walls visible. The plan is {W}:{D} wide-to-deep (from the right side's width / the front's width)."
- `{WHY}` is filled from the trigger ("it showed the front face again", "it was a 3/4 view", "it was drawn lying down / at a different scale", "it was the plan rotated 90 degrees").

Models for the re-ask (pick by face): RIGHT/BACK -> Qwen multiple-angles from front.png (azimuth 90 / 180, elevation 0, 1024²) **$0.0367**, falling back to NB2 if flatness < 0.5 (round 9: Qwen right/back were consistent, but elevated-camera inputs give elevated outputs); TOP -> NB2 single panel **$0.08** (Qwen tops were never plans).

## Exact per-job cost (unit prices from the fal pricing API in round 9: NB2 1K $0.08/image, Qwen $0.035/MP = $0.0367 per 1024² call)
| case | calls | fal cost | + Sonnet parts (only when the v8 gate fires; round-8/9 measured $0.012–0.033) |
|---|---|---|---|
| sheet only, no re-ask | NB2 x1 | **$0.0800** | $0.092–0.113 |
| + 1 re-ask RIGHT/BACK via Qwen | +$0.0367 | **$0.1167** | $0.129–0.150 |
| + 1 re-ask TOP via NB2 | +$0.08 | **$0.1600** | $0.172–0.193 |
| worst case: 2 re-asks, both NB2 | +$0.16 | **$0.2400** | $0.252–0.273 |
| worst case: 2 re-asks, both Qwen | +$0.0734 | **$0.1534** | $0.165–0.186 |
Hard per-job cap enforced by the ledger: $0.25. The user's own front drawing costs $0 (it is input, not generated).
