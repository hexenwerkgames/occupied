"""
Edit 034: the ripped-out paper holder breaks when it hits the floor; only an L-shaped piece is taken.
- PaperHolder_Fallen (from edit 012, interactable 'paper_holder_fallen'): now only the left half of the
  plate with the left arm - the L piece the player picks up. Broken along a slanted line.
- PaperHolder_FallenRest (new, interactable 'paper_holder_rest', initially_hidden): the right half,
  its arm bent flat by the impact; lies a little apart, stays on the floor.
- Both lie on the floor with the plate down and the arms up (edit 012 left half the plate below the floor).
Idempotent: rebuilds both pieces from the mounted parts (PaperHolder_Plate / _ArmL / _ArmR) every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/034_holder_breaks.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

FLOOR_POSE = (Vector((0.68, 0.46, 0.0)),   # thrown towards the player (hard pull): in front of the toilet,
              Euler((math.radians(-90), 0, 0.5)))   # clear of the sink rubble (edit 023) and of the lid pieces
CRACK_CO = Vector((0.006, 0.0, 0.0))                 # local, plate centre ~ origin
CRACK_NO = Vector((1.0, 0.0, 0.38)).normalized()     # slanted break across the plate
BEND_DEG = 68                                        # flattened arm of the rest piece
REST_OFFSET = (Vector((0.035, -0.025, 0.0)), 0.32)   # world shift, extra turn about z


def holder_mesh():
    """Plate + both arms joined, local frame centred on their bounds (as edit 012 did)."""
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
    bm.transform(Matrix.Translation(-(lo + hi) / 2))
    return bm


def half(bm_src, keep_negative):
    bm = bm_src.copy()
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=CRACK_CO, plane_no=CRACK_NO,
                                 clear_outer=keep_negative, clear_inner=not keep_negative)
    cut = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    bmesh.ops.holes_fill(bm, edges=cut, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def bend_arm(bm):
    """Arm of the rest piece (x > 0, in front of the plate) folded outwards about the local z axis."""
    plate_front = max(v.co.y for v in bm.verts) - 0.008
    arm = [v for v in bm.verts if v.co.x > 0.03 and v.co.y < plate_front + 1e-4]
    hinge_x = max(v.co.x for v in arm)
    rot = Matrix.Rotation(math.radians(BEND_DEG), 4, "Z")
    pivot = Vector((hinge_x, plate_front, 0))
    m = Matrix.Translation(pivot) @ rot @ Matrix.Translation(-pivot)
    bmesh.ops.transform(bm, matrix=m, verts=arm)


def place(o, extra=None):
    loc, rot = FLOOR_POSE
    o.rotation_mode = "XYZ"
    o.rotation_euler = rot
    o.location = loc
    bpy.context.view_layer.update()
    if extra:
        shift, turn = extra
        c = sum((o.matrix_world @ v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        o.matrix_world = (Matrix.Translation(c + shift) @ Matrix.Rotation(turn, 4, "Z")
                          @ Matrix.Translation(-c) @ o.matrix_world)
        bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for v in o.data.vertices)
    o.location.z += 0.0005 - low


def main():
    C.open_master()
    old = C.obj("PaperHolder_Fallen")
    mat = old.data.materials[0]
    rest = bpy.data.objects.get("PaperHolder_FallenRest")
    if rest is not None:
        bpy.data.objects.remove(rest, do_unlink=True)

    src = holder_mesh()
    left = half(src, keep_negative=True)
    right = half(src, keep_negative=False)
    src.free()
    bend_arm(right)

    left.to_mesh(old.data)
    left.free()
    place(old)

    me = bpy.data.meshes.new("PaperHolder_FallenRest")
    right.to_mesh(me)
    right.free()
    me.materials.append(mat)
    rest = bpy.data.objects.new("PaperHolder_FallenRest", me)
    for c in old.users_collection:
        c.objects.link(rest)
    rest["interactable"] = "paper_holder_rest"
    rest["initially_hidden"] = True
    place(rest, REST_OFFSET)

    for o in (old, rest):
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        C.log(o.name, len(o.data.polygons), "faces",
              [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)])
    C.save_master()
    C.export_gltf()


main()
