"""
Edit 061: the plaster cracks around the soap in the south wall (SoapShot_Hole_Cracks = stage 0,
SoapCrack_1..9, edit 036) break like the tiles (cracks.TileBreak, edit 057) instead of fine jagged
hairlines: few long, gently curved cracks from the soap's outline, ending on the patch edge or on another
crack, a few cross cracks. They still grow pull by pull (each point keeps its distance from the soap,
cross cracks start at their parent's distance) and stay on the plaster patch that falls (edit 030).
Colour: own M_PlasterCrack, a grey shadow line instead of near-black M_Crack.
Idempotent: fixed seed; rebuilds the meshes in place.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/061_soap_cracks_tile_style.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402
import rb_sim as R  # noqa: E402

bpy = C.bpy
from mathutils import Vector  # noqa: E402

SRC_036 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "036_soap_cracks_grow.py")
CRACK = (0.30, 0.29, 0.27)


def edit_036():
    src = open(SRC_036, encoding="utf-8").read()
    src = src[:src.rindex("\nmain()")]          # definitions only, no run
    ns = {"__file__": SRC_036, "__name__": "edit_036"}
    exec(compile(src, SRC_036, "exec"), ns)
    return ns


def network(c, section, poly, e36):
    """TileBreak web on the patch, as 036-style polylines [(Vector(x, z), t)]."""
    xs, zs = [p.x for p in poly], [p.y for p in poly]
    tb = K.TileBreak(random.Random(61), 10.0, 0.004, ((min(xs), min(zs)), (max(xs), max(zs))),
                     w0=0.003, w_min=0.001, falloff=0.08, curve=1.4)
    # all cracks start in the middle, under the soap, so they meet where it sits (no gap round its outline)
    radial = tb.impact((c.x, c.y), 5, 0.006, spill=0.0, flake_r=0.0, max_len=e36["MAX_LEN"] + 0.04, crushed=False)
    tb.secondaries(radial, 4, (0.25, 0.6))
    out = []
    for pts in tb.paths:
        # cut where the crack leaves the patch (it falls with the plaster)
        kept = []
        for q, _ in pts:
            if not R.point_in_poly(Vector(q), poly):
                break
            kept.append(Vector(q))
        if len(kept) < 2:
            continue
        # distance from the soap's outline (sets when a stage shows it): 0 under the soap, counting from
        # where the crack comes out; cross cracks start at their parent's distance
        t0, best = None, None
        for path in out:
            for p, t in path:
                d = (p - kept[0]).length
                if d < 0.004 and (best is None or d < best):
                    best, t0 = d, t
        path, t = [], t0 if t0 is not None else 0.0
        under = t0 is None
        for i, q in enumerate(kept):
            if i:
                step = (q - kept[i - 1]).length
                if under and R.point_in_poly(q, section):
                    step = 0.0
                else:
                    under = False
                t += step
            path.append((q, t))
        out.append(path)
    return out


def main():
    C.open_master()
    e36 = edit_036()
    soap = C.obj("SoapShot_Soap")
    saved = bpy.context.scene.frame_current
    strip_end = max(s.frame_end for t in soap.animation_data.nla_tracks for s in t.strips)
    bpy.context.scene.frame_set(int(strip_end))
    bpy.context.view_layer.update()
    c, section = e36["soap_section"](soap)
    poly = e36["patch_outline"]()
    paths = network(c, section, poly, e36)
    C.log("paths", len(paths), "longest", round(max(p[-1][1] for p in paths), 3))

    m = bpy.data.materials.get("M_PlasterCrack") or bpy.data.materials["M_Crack"].copy()
    m.name = "M_PlasterCrack"
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*CRACK, 1)
    b.inputs["Roughness"].default_value = 0.9

    hair = C.obj("SoapShot_Hole_Cracks")
    bm = e36["ribbons"](paths, 0)
    bm.transform(hair.matrix_world.inverted())
    bm.to_mesh(hair.data)
    bm.free()
    hair.data.materials.clear()
    hair.data.materials.append(m)
    for k in range(1, e36["STAGES"] + 1):
        o = C.obj(f"SoapCrack_{k}")
        bm = e36["ribbons"](paths, k)
        bm.transform(o.matrix_world.inverted())
        bm.to_mesh(o.data)
        bm.free()
        o.data.materials.clear()
        o.data.materials.append(m)
        C.log(o.name, len(o.data.polygons), "faces")
    bpy.context.scene.frame_set(saved)
    C.save_master()
    C.export_gltf()


main()
