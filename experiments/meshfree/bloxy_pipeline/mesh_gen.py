"""image-to-3D mesh from the verified ortho views -> GLB -> paint-grid voxels.

  tripo3d/tripo/v2.5/multiview-to-3d (default, $0.30): front + back / left / right elevations; its output faces +x, so it
      is turned -90 degrees about y into the pipeline frame (front = +z)
  hyper3d/lowpoly/image-to-3d ($0.40): F/R/B/U labelled views, settings.mesh_faces faces

generate(n) reads out/N_verify.json (or art/final/meta/N_views.json); writes out/N_lowpoly.glb, art/N_lowpoly.json and
art/final/meta/N_mesh.json (the mesh URL and turn, so a lost GLB can be re-downloaded instead of paying again)."""
import json, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from .context import p as _p, cmap, current
from . import fal_io, fal_shape, ortho_verify

TRIPO = "tripo3d/tripo/v2.5/multiview-to-3d"
HYPER3D = "hyper3d/lowpoly/image-to-3d"
LAB = {"front": "F", "right": "R", "back": "B", "top": "U"}


def paint_grid(glb):
    """paint grid: 48 cells on the longest side, more for slender subjects so the narrowest horizontal side keeps >= 12 cells
    (a 2-cell shaft cannot match its drawing); capped at 192"""
    import trimesh
    sc = trimesh.load(glb); m = sc.to_geometry() if isinstance(sc, trimesh.Scene) else sc; e = m.extents
    return int(min(192, max(48, np.ceil(12 * e.max() / max(1e-6, min(e[0], e[2]))))))


def generate(n, faces=None, views=None, suffix=""):
    faces = int(faces or current().settings.mesh_faces)
    model = current().settings.mesh_model
    V = json.load(open(next(p for p in (_p(f"out/{n}_verify.json"), _p(f"art/final/meta/{n}_views.json")) if os.path.exists(p))))
    tag = V["chosen"]
    if views: V["views_used"] = list(views)
    upload = lambda v: fal_io.upload(_p(f"ortho/{n}{tag}_{v}.png"))
    yaw = 0.0
    if model == TRIPO:
        vs = [v for v in V["views_used"] if v in ("front", "back", "left", "right")]
        if "front" not in vs: vs = ["front"] + vs
        with ThreadPoolExecutor(4) as ex:
            up = dict(zip(vs, cmap(ex, upload, vs)))
        args = {"front_image_url": up["front"], "texture": "standard"}
        for v in ("back", "left", "right"):
            if v in up: args[f"{v}_image_url"] = up[v]
        res = fal_io.call(model, args, f"mesh {n}")
        url = (res.get("model_mesh") or res.get("base_model"))["url"]; yaw = -90.0
    else:
        with ThreadPoolExecutor(4) as ex:   # parallel uploads
            urls = cmap(ex, upload, V["views_used"])
        res = fal_io.call(model, {"image_urls": urls, "image_labels": [LAB[v] for v in V["views_used"]], "prompt": ortho_verify.get_spec(n)[0],
                                  "face_count": faces, "geometry_file_format": "glb", "material": "Shaded"}, f"mesh {n}")
        url = res["model_mesh"]["url"]
    glb = fal_io.download(url, _p(f"out/{n}_lowpoly{suffix}.glb"))
    if yaw: fal_shape.turn_glb(glb, yaw)
    os.makedirs(_p("art/final/meta"), exist_ok=True)
    json.dump({"url": url, "model": model, "yaw_deg": yaw, "sheet": tag, "views": V["views_used"], "faces": faces},
              open(_p(f"art/final/meta/{n}_mesh{suffix}.json"), "w"), indent=1)
    d = fal_shape.voxelize(glb, paint_grid(glb)); d["name"] = n + "_lowpoly" + suffix; d["camera"] = {"azim": 0, "elev": 10}
    json.dump(d, open(_p(f"art/{n}_lowpoly{suffix}.json"), "w")); print(n, "views", V["views_used"], "voxels", len(d["voxels"]), d["size"])
    return glb
