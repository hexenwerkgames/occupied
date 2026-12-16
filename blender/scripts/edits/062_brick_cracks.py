"""
Edit 062: after the plaster has come down (edit 030) the bricks round the soap are cracked too.
PlasterFall_BrickCracks (new, initially_hidden; the 'fallen' state shows PlasterFall_*): a TileBreak web
(cracks.py, edit 057) from the soap's centre, projected onto the brick faces - where a crack crosses a
mortar joint it breaks off and goes on in the next brick. Dark brownish M_BrickCrack, small chips at the
soap. Cracks start under the soap, so they meet where it sits.
Idempotent: fixed seed; rebuilds its own object.

Run once (after 030 and 036):
  blender -b --factory-startup --python blender/scripts/edits/062_brick_cracks.py
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

SRC_036 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "036_soap_cracks_grow.py")
NAME = "PlasterFall_BrickCracks"
CRACK = (0.10, 0.06, 0.045)
LIFT = 0.0006


def edit_036():
    src = open(SRC_036, encoding="utf-8").read()
    src = src[:src.rindex("\nmain()")]
    ns = {"__file__": SRC_036, "__name__": "edit_036"}
    exec(compile(src, SRC_036, "exec"), ns)
    return ns


def main():
    C.open_master()
    old = bpy.data.objects.get(NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    e36 = edit_036()
    soap = C.obj("SoapShot_Soap")
    saved = bpy.context.scene.frame_current
    strip_end = max(s.frame_end for t in soap.animation_data.nla_tracks for s in t.strips)
    bpy.context.scene.frame_set(int(strip_end))
    bpy.context.view_layer.update()
    c, _ = e36["soap_section"](soap)

    tb = K.TileBreak(random.Random(62), 10.0, 0.004, ((c.x - 0.25, c.y - 0.25), (c.x + 0.25, c.y + 0.25)),
                     w0=0.0035, w_min=0.0012, falloff=0.06, curve=1.2)
    radial = tb.impact((c.x, c.y), 5, 0.006, spill=0.0, flake_r=0.03, max_len=0.16, crushed=False)
    tb.secondaries(radial, 3, (0.3, 0.6))

    bricks = C.obj("PlasterFall_Bricks")
    inv = bricks.matrix_world.inverted()
    rot = bricks.matrix_world.to_3x3()

    def project(q):
        """Point on a brick face in front of (x, z), or None over a joint / outside the bricks."""
        o = inv @ Vector((q[0], 0.02, q[1]))
        d = (inv.to_3x3() @ Vector((0, -1, 0))).normalized()
        hit, loc, nrm, _ = bricks.ray_cast(o, d, distance=0.1)
        if not hit:
            return None
        n = (rot @ nrm).normalized()
        if n.y < 0.7:                 # chamfer or side of a brick: the crack stops at the edge
            return None
        return bricks.matrix_world @ loc, n

    paths3 = []
    for pts in tb.paths:
        run = []
        for q, w in pts:
            pr = project(q)
            if pr is None:
                if len(run) > 1:
                    paths3.append(run)
                run = []
                continue
            run.append((pr[0], pr[1], w))
        if len(run) > 1:
            paths3.append(run)
    bm = bmesh.new()
    K.ribbons(bm, paths3, None, LIFT)
    flakes = 0
    for poly in tb.flakes:
        prs = [project(q) for q in poly]
        if any(p is None for p in prs):
            continue
        f = bm.faces.new([bm.verts.new(p + n * LIFT * 0.9) for p, n in prs])
        if f.normal.y < 0:
            f.normal_flip()
        flakes += 1

    m = bpy.data.materials.get("M_BrickCrack") or bpy.data.materials["M_Crack"].copy()
    m.name = "M_BrickCrack"
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*CRACK, 1)
    b.inputs["Roughness"].default_value = 0.95
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(m)
    o = bpy.data.objects.new(NAME, me)
    bricks.users_collection[0].objects.link(o)
    o["initially_hidden"] = True
    C.log(NAME, "runs", len(paths3), "flakes", flakes, "faces", len(me.polygons))
    bpy.context.scene.frame_set(saved)
    C.save_master()
    C.export_gltf()


main()
