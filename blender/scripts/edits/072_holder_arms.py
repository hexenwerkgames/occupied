"""
Edit 072: tidy paper holder. The rod had the same radius as the black arms and stuck out past their ends
(visible clipping). Now:
- PaperHolder_ArmL / _ArmR: a little thicker (r 7 mm) and longer (reach 7.8 cm from the plate instead of
  6 cm), slightly rounded front end.
- PaperHolder_Rod: thinner (r 4.5 mm), its ends sit inside the arms: only the part between them shows.
- PaperHolder_RodFloor (the rod lying on the floor once taken): same thinner radius.
Objects, props and materials are kept; only the meshes are replaced.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/072_holder_arms.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

PLATE_Y = 1.112          # front face of the wall plate
ARM_R, ARM_TO_Y = 0.007, 1.034
ROD_R, ROD_Y, ROD_Z = 0.0045, 1.055, 0.70
ARM_X = (0.925, 1.075)


def replace_mesh(o, bm):
    """Swap o's mesh for bm (built in world coordinates), keep materials and smooth shading."""
    old = o.data
    inv = o.matrix_world.inverted()
    bmesh.ops.transform(bm, verts=bm.verts, matrix=inv)
    me = bpy.data.meshes.new(o.name)
    bm.to_mesh(me)
    bm.free()
    for m in old.materials:
        me.materials.append(m)
    o.data = me
    for p in me.polygons:
        p.use_smooth = True
    C.smooth(o, 40)
    if old.users == 0:
        bpy.data.meshes.remove(old)


def cylinder(a, b, r, segs=32, round_end=False):
    """Capped cylinder from a to b; round_end: the b end gets a small rounded edge."""
    bm = bmesh.new()
    axis = (b - a)
    length = axis.length
    rot = axis.to_track_quat("Z", "Y").to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=length)
    if round_end:
        top = [e for e in bm.edges if all(abs(v.co.z - length / 2) < 1e-6 for v in e.verts)]
        bmesh.ops.bevel(bm, geom=top, offset=r * 0.35, segments=3, affect="EDGES", profile=0.5)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Translation((a + b) / 2) @ rot)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def main():
    C.open_master()
    for name, x in zip(("PaperHolder_ArmL", "PaperHolder_ArmR"), ARM_X):
        replace_mesh(C.obj(name), cylinder(Vector((x, PLATE_Y + 0.001, ROD_Z)), Vector((x, ARM_TO_Y, ROD_Z)),
                                           ARM_R, round_end=True))
    # rod: from arm centre to arm centre - both ends inside the arms
    replace_mesh(C.obj("PaperHolder_Rod"),
                 cylinder(Vector((ARM_X[0], ROD_Y, ROD_Z)), Vector((ARM_X[1], ROD_Y, ROD_Z)), ROD_R, segs=24))
    # the taken rod on the floor: same rod, lying along x
    fl = C.obj("PaperHolder_RodFloor")
    ws = [fl.matrix_world @ v.co for v in fl.data.vertices]
    x0, x1 = min(v.x for v in ws), max(v.x for v in ws)
    yc = (min(v.y for v in ws) + max(v.y for v in ws)) / 2
    replace_mesh(fl, cylinder(Vector((x0, yc, ROD_R)), Vector((x1, yc, ROD_R)), ROD_R, segs=24))
    C.log("holder arms to y", ARM_TO_Y, "rod r", ROD_R)
    C.save_master()
    C.export_gltf()


main()
