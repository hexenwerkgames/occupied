"""
Edit 029: the door knob is a WC thumb turn, not a ball: round collar at the rose, then a flat, elongated grip
(rounded-rectangle cross-section, edges rounded off at the front). Its orientation shows whether the bolt is
locked: horizontal = locked, vertical = open.
- Door_KnobMounted: rebuilt with its origin on the spindle axis; extras hinge_axis 'x', open_deg 90, so the
  runtime turns it from horizontal (as put on, locked) to vertical (open) with the 'open' visual.
- Toilet_DoorKnob: the same shape lying flat on the bowl floor (same place as before).
Idempotent: replaces the meshes of both objects.

Run once (after 011 and 017):
  blender -b --factory-startup --python blender/scripts/edits/029_thumb_turn.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

HALF_LEN = 0.023      # grip: half length (y in knob space)
HALF_THICK = 0.0065   # grip: half thickness (z)
EXP = 4.0             # superellipse exponent: 2 = oval, higher = more rectangular
COLLAR_R = 0.011
SEGS = 48


def superellipse(a, b, s):
    pts = []
    for k in range(SEGS):
        t = 2 * math.pi * k / SEGS
        c, si = math.cos(t), math.sin(t)
        pts.append((a * s * math.copysign(abs(c) ** (2 / EXP), c), b * s * math.copysign(abs(si) ** (2 / EXP), si)))
    return pts


def circle(r):
    return [(r * math.cos(2 * math.pi * k / SEGS), r * math.sin(2 * math.pi * k / SEGS)) for k in range(SEGS)]


def knob_mesh(name):
    """Knob space: x = along the spindle (0 at the rose, + into the room), y = grip length, z = thickness."""
    rings = [
        (0.0, circle(COLLAR_R)),
        (0.0045, circle(COLLAR_R)),
        (0.0055, circle(COLLAR_R * 0.82)),
        (0.0065, superellipse(HALF_LEN, HALF_THICK, 0.55)),   # grip grows out of the collar
        (0.009, superellipse(HALF_LEN, HALF_THICK, 0.97)),
        (0.010, superellipse(HALF_LEN, HALF_THICK, 1.0)),
        (0.0215, superellipse(HALF_LEN, HALF_THICK, 1.0)),
        (0.0235, superellipse(HALF_LEN, HALF_THICK, 0.95)),
        (0.0250, superellipse(HALF_LEN, HALF_THICK, 0.82)),
        (0.0258, superellipse(HALF_LEN, HALF_THICK, 0.6)),
    ]
    bm = bmesh.new()
    loops = [[bm.verts.new((d, y, z)) for y, z in pts] for d, pts in rings]
    for a, b in zip(loops, loops[1:]):
        for k in range(SEGS):
            j = (k + 1) % SEGS
            bm.faces.new((a[k], a[j], b[j], b[k]))
    bm.faces.new(list(reversed(loops[0])))
    bm.faces.new(loops[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials["M_Chrome"])
    for p in me.polygons:
        p.use_smooth = True
    return me


def swap_mesh(o, me):
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    me.name = o.name


def main():
    C.open_master()

    # mounted on the spindle: origin on the spindle axis, grip horizontal (locked)
    sp = C.obj("Door_SquareSpindle")
    pts = [sp.matrix_world @ Vector(c) for c in sp.bound_box]
    x0 = min(p.x for p in pts)
    cy = sum(p.y for p in pts) / 8
    cz = sum(p.z for p in pts) / 8
    mounted = C.obj("Door_KnobMounted")
    swap_mesh(mounted, knob_mesh("Door_KnobMounted_new"))
    mounted.parent = None
    mounted.rotation_mode = "XYZ"
    mounted.rotation_euler = (0, 0, 0)
    mounted.scale = (1, 1, 1)
    mounted.location = (x0, cy, cz)
    mounted["hinge_axis"] = "x"
    mounted["open_deg"] = 90
    # child of the door leaf, so it swings with the door (world transform unchanged)
    door = C.obj("Door")
    mounted.parent = door
    mounted.matrix_parent_inverse = door.matrix_world.inverted()

    # in the bowl: same shape lying flat (grip thickness vertical), turned a bit, origin at its centre
    knob = C.obj("Toilet_DoorKnob")
    old_pts = [knob.matrix_world @ v.co for v in knob.data.vertices]
    floor_z = min(p.z for p in old_pts)
    centre = sum(old_pts, Vector()) / len(old_pts)
    me = knob_mesh("Toilet_DoorKnob_new")
    # collar side resting a little lower than the grip tip: lies on the curved bowl floor
    me.transform(Matrix.Translation((-0.013, 0, 0)))
    me.transform(Matrix.Rotation(math.radians(35), 4, "Z") @ Matrix.Rotation(math.radians(-6), 4, "Y"))
    low = min(v.co.z for v in me.vertices)
    swap_mesh(knob, me)
    knob.rotation_mode = "XYZ"
    knob.rotation_euler = (0, 0, 0)
    knob.scale = (1, 1, 1)
    knob.location = (centre.x, centre.y, floor_z - low)
    C.log("thumb turn mounted at", (round(x0, 3), round(cy, 3), round(cz, 3)),
          "in the bowl at", tuple(round(v, 3) for v in knob.location))
    C.save_master()
    C.export_gltf()


main()
