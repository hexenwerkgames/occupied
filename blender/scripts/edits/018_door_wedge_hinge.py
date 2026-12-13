"""
Edit 018: the way out.
- Door: origin on the hinge line (outer face, hinge side y max), extras hinge_axis z / open_deg so the
  runtime can swing it open into the corridor. Handle, lock rose, spindle and mounted knob become children.
- Door_Wedge (interactable door_wedge): a wooden door wedge, kicked under the door from the corridor;
  its tip shows in the gap (seen from VP_DoorGap).
- Door_WedgeAway (initially_hidden): the same wedge after it has been pushed out, lying in the corridor.
Idempotent: the wedges are rebuilt, the origin move only happens once (extras flag door_hinged).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/018_door_wedge_hinge.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

DOOR_PARTS = ["Door_HandleLever", "Door_HandleNeck", "Door_HandleRose", "Door_LockRose",
              "Door_SquareSpindle", "Door_KnobMounted"]
WEDGE_Y = 0.66            # centre, latch half of the door, in the middle of the VP_DoorGap view
WEDGE_W = 0.045
WEDGE_TIP_X, WEDGE_BACK_X = -0.008, -0.10
WEDGE_TIP_H, WEDGE_BACK_H = 0.003, 0.032   # ~15 mm under the door's outer face: jammed against it


def hinge_door():
    door = C.obj("Door")
    if not door.get("door_hinged"):
        pts = [door.matrix_world @ Vector(c) for c in door.bound_box]
        pivot = Vector((min(p.x for p in pts), max(p.y for p in pts), min(p.z for p in pts)))
        local = door.matrix_world.inverted() @ pivot
        door.data.transform(Matrix.Translation(-local))
        door.matrix_world = door.matrix_world @ Matrix.Translation(local)
        door["door_hinged"] = True
    door["hinge_axis"] = "z"
    door["open_deg"] = -105
    bpy.context.view_layer.update()
    for n in DOOR_PARTS:
        o = bpy.data.objects.get(n)
        if o is None:
            C.log("WARNING: missing door part", n)
            continue
        mw = o.matrix_world.copy()
        o.parent = door
        o.matrix_parent_inverse = door.matrix_world.inverted()
        o.matrix_world = mw
    return door


def wedge_mesh(name):
    bm = bmesh.new()
    y0, y1 = WEDGE_Y - WEDGE_W / 2, WEDGE_Y + WEDGE_W / 2
    v = [bm.verts.new(p) for p in [
        (WEDGE_TIP_X, y0, 0), (WEDGE_BACK_X, y0, 0), (WEDGE_BACK_X, y0, WEDGE_BACK_H), (WEDGE_TIP_X, y0, WEDGE_TIP_H),
        (WEDGE_TIP_X, y1, 0), (WEDGE_BACK_X, y1, 0), (WEDGE_BACK_X, y1, WEDGE_BACK_H), (WEDGE_TIP_X, y1, WEDGE_TIP_H)]]
    for f in [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (3, 2, 6, 7), (1, 5, 6, 2), (0, 3, 7, 4)]:
        bm.faces.new([v[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0012, segments=2, affect="EDGES")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials["M_Wood"])
    return me


def build_wedges():
    for n in ("Door_Wedge", "Door_WedgeAway"):
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    props = bpy.data.collections["Props"]
    w = bpy.data.objects.new("Door_Wedge", wedge_mesh("Door_Wedge"))
    props.objects.link(w)
    w["interactable"] = "door_wedge"
    away = bpy.data.objects.new("Door_WedgeAway", wedge_mesh("Door_WedgeAway"))
    props.objects.link(away)
    # pushed out: half a metre into the corridor, turned, still visible through the gap
    c = Vector(((WEDGE_TIP_X + WEDGE_BACK_X) / 2, WEDGE_Y, 0))
    away.matrix_world = (Matrix.Translation(c + Vector((-0.42, 0.06, 0))) @ Matrix.Rotation(math.radians(35), 4, "Z")
                         @ Matrix.Translation(-c))
    away["interactable"] = "door_wedge"
    away["initially_hidden"] = True


def main():
    C.open_master()
    door = hinge_door()
    build_wedges()
    C.log("door hinge at", tuple(round(x, 3) for x in door.matrix_world.translation), "+ wedge")
    C.save_master()
    C.export_gltf()


main()
