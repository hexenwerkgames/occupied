"""
Edit 046: the half of the paper holder the player cannot take stays mounted on the wall instead of lying on the
floor (players kept trying to pick it up).
- PaperHolder_FallenRest (name kept, interactable 'paper_holder_rest', initially_hidden): rebuilt as the right
  half of plate + arm, unbent, exactly where the holder was mounted (same slanted break as edit 034, so it fits
  the L piece on the floor). Shown by the runtime when the holder is ripped (paper_holder: ripped).
Idempotent: rebuilds the mesh from the mounted parts every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/046_holder_rest_on_wall.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

CRACK_CO = Vector((0.006, 0.0, 0.0))                 # as edit 034 (local, plate centre ~ origin)
CRACK_NO = Vector((1.0, 0.0, 0.38)).normalized()


def holder_mesh():
    """Plate + both arms joined in world space; returns (bmesh centred on its bounds, centre)."""
    bm = bmesh.new()
    for n in ("PaperHolder_Plate", "PaperHolder_ArmL", "PaperHolder_ArmR"):
        o = C.obj(n)
        tmp = bmesh.new()
        tmp.from_mesh(o.data)
        tmp.transform(o.matrix_world)
        me = bpy.data.meshes.new("tmp")
        tmp.to_mesh(me)
        tmp.free()
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    lo = Vector([min(v.co[i] for v in bm.verts) for i in range(3)])
    hi = Vector([max(v.co[i] for v in bm.verts) for i in range(3)])
    centre = (lo + hi) / 2
    bm.transform(Matrix.Translation(-centre))
    return bm, centre


def right_half(bm):
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=CRACK_CO, plane_no=CRACK_NO,
                                 clear_outer=False, clear_inner=True)
    cut = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    bmesh.ops.holes_fill(bm, edges=cut, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def main():
    C.open_master()
    rest = C.obj("PaperHolder_FallenRest")
    bm, centre = holder_mesh()
    right_half(bm)
    bm.transform(Matrix.Translation(centre))
    old = rest.data
    me = bpy.data.meshes.new("PaperHolder_FallenRest")
    bm.to_mesh(me)
    bm.free()
    for m in old.materials:
        me.materials.append(m)
    rest.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    rest.parent = None
    rest.matrix_world = Matrix.Identity(4)
    pts = [v.co for v in me.vertices]
    C.log("rest", [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)])
    C.save_master()
    C.export_gltf()


main()
