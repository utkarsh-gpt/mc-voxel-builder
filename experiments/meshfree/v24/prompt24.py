"""round 24: the strict sheet prompt (S) and the layout template (ST). Written BEFORE any round-24 sheet was asked for.

Rules (PLAN.md section 1), each one sentence block of the prompt:
 1. colour: true colours of the photo under neutral white daylight, the lightest clean surface colour; no shading, no darker
    edges, no outline or ink lines anywhere; stone drawn in its sunlit colour.
 2. plan lines: every ridge, hip and valley drawn on the TOP PLAN as a thin line in the roof's own hue about 20% darker (not
    black), 1.5-2% of the cell wide. (Utkarsh 2026-12-09: a darker tone of the roof colour is fine.)
 3. plan proportions: plan width = front width, plan depth = right-side width, front edge at the bottom; with the template,
    front and plan both span the same guide box from its left line to its right line.
 4. back vs plan: the TOP PLAN is worked out first and every elevation is read off it; on the BACK what is on the plan's
    right is on the drawing's LEFT; a part is drawn in front of another only where the plan puts it nearer that camera.
 5. thin parts: crosses, spires, chimneys, finials, pinnacles at least 2% of the object's width, in their true colour, at
    most 3x their real thickness.
 The rest is today's prompt (new19.photo_prompt): one face per panel, same scale and ground line, zero perspective, white
 background, nothing that is not the object.
Template (ST): 1024x1024 white, 2x2 cells of 512, in each cell one guide box from 10% to 90% (lines 3 px, #EEEEEE, i.e.
lighter than split8's 235 cut so a guide left in the output is background); the elevation cells' bottom box line is the
ground line (5 px); the plan cell's bottom line is the front edge (5 px). No text, no front pasted in.
Switch: N24_PROMPT=strict|strict_tpl picks the variant in gen24.py (no default: gen24 refuses without it)."""
import os
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
GUIDE = (238, 238, 238)
def template(path=f"{HERE}/inputs/template24.png"):
    os.makedirs(os.path.dirname(path), exist_ok=True); im = Image.new("RGB", (1024, 1024), "white"); d = ImageDraw.Draw(im)
    for r in range(2):
        for c in range(2):
            x0, y0 = c * 512 + 51, r * 512 + 51; x1, y1 = c * 512 + 461, r * 512 + 461
            d.rectangle((x0, y0, x1, y1), outline=GUIDE, width=3); d.line((x0, y1, x1, y1), fill=GUIDE, width=5)
    im.save(path); return path
STYLE = ("COLOUR: use the object's true colours as they would look in neutral white daylight, each surface in its lightest clean colour "
         "(stone and brick in their sunlit colour, not in shadow). Completely flat colour fills: no shading, no darker edges, no gradients, no highlights, "
         "no cast or ground shadows. Do NOT outline anything: no black or dark lines around the object, its walls, windows, doors or roofs; "
         "edges show only as the change from one surface colour to the next. "
         "Pure white background; no ground plane, frames, borders, grid lines, captions, text or labels. One object per cell, fully visible, centred, at least 10% margin. "
         "THIN PARTS: crosses, spires, chimneys, finials and pinnacles are drawn at least 2% of the object's width wide, in their true colour, "
         "never thinner (they may be up to 3 times thicker than in reality so that they stay visible).")
def strict_prompt(h, tpl=False):
    t = ("Image 2 is a blank layout template: four cells, each with a very faint guide box. Draw each drawing inside its own cell's guide box. "
         "The elevations stand on the bottom line of their box (the ground line). The FRONT elevation fills its box: its widest point touches the box's left and right lines, "
         "unless its top would leave the box first. The TOP PLAN spans the same width between its box's left and right lines as the front does, with its front edge on its box's bottom line. "
         "The RIGHT SIDE and BACK use exactly the front's scale. Do not draw the guide boxes: the finished sheet has a pure white background with no lines.\n") if tpl else ""
    return (f"Image 1 is a photo of {h}. Draw a 2x2 sheet of four orthographic drawings of that ONE object alone, as a clean architectural model with its windows, doors and roofs drawn. "
            "Leave out everything that is not the object: trees, plants, people, cars, street furniture, flag poles, signs, sky, ground, roads, other buildings.\n" + t +
            "All four cells are drawn at EXACTLY the same scale: the object is the same height in every elevation (within 3%) and stands on the same ground line height in every cell.\n\n"
            "WORK OUT THE TOP PLAN FIRST, then read every elevation off it: each part stands in an elevation exactly where the plan puts it, and a part is drawn in front of another "
            "only where the plan puts it nearer that camera. A part that reaches the ground on the plan is drawn reaching the ground.\n\n"
            "ONE FACE PER PANEL. Each cell shows exactly one face of the object and nothing else. Never repeat another cell's drawing.\n"
            "- TOP-LEFT = FRONT elevation. Camera level with the ground, looking straight at the main face the photo shows.\n"
            "- TOP-RIGHT = RIGHT SIDE elevation. Camera level with the ground, on the object's right, looking at its right wall. The object's front points to the LEFT edge of the cell. The front face must NOT be visible here.\n"
            "- BOTTOM-LEFT = BACK elevation. Camera level with the ground, behind the object, looking at its rear face. What is on the plan's RIGHT appears on the LEFT of this drawing; its outline is the mirror image of the front's outline.\n"
            "- BOTTOM-RIGHT = TOP PLAN. Camera directly above, looking straight down. The front edge of the object is at the BOTTOM of the cell. Its width equals the front's width; its depth equals the right side's width. "
            "Show only roofs/tops; no walls visible, not a 3/4 view. Draw EVERY roof ridge, hip and valley as a thin straight line (1.5-2% of the cell wide) in the roof's own colour about 20% darker, never black.\n\n"
            "ZERO perspective: no vanishing points, no camera tilt, parallel lines stay parallel, the bottom edge of every elevation is one flat horizontal line.\n" + STYLE)
if __name__ == "__main__":
    print(template()); print(len(strict_prompt("X")), len(strict_prompt("X", True)))
