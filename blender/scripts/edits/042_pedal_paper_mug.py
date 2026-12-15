"""
Edit 042: three small fixes.
- TrashBin_PedalBroken gets its own interactable 'trash_pedal_broken'. It shared 'trash_pedal' with the
  intact pedal, which is an alias of the bin: the pedal lying far away offered the bin's menu ("open the
  lid by hand") and its look text was the one of the intact pedal ("klemmt ein bisschen").
- ToiletPaperSheet: two sheets (2 x 12.5 cm) hang from the back of the roll, between roll and wall
  (paper off the wall side, the way people hate it). Child of ToiletPaperRoll, so it disappears with the
  roll (holder ripped) and belongs to the roll when clicked. Thin strip wrapped over the back of the roll,
  hanging nearly flat, the lower end curls away from the wall a little; a faint step at the perforation.
- M_MugGlaze: mustard / sunflower yellow instead of teal.
Idempotent: rebuilds its own object, sets values.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/042_pedal_paper_mug.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

SHEET = "ToiletPaperSheet"
ROLL_C = Vector((1.00, 1.12 - 0.065, 0.70))   # roll axis centre (build_room: paper holder)
ROLL_R = 0.055
HALF_W = 0.047                                 # a little narrower than the roll (0.10)
SHEET_LEN = 0.125
GAP = 0.0006                                   # off the roll surface
WRAP = math.radians(55)                        # paper still lying on the roll above the back point
GLAZE = (0.78, 0.50, 0.045)                    # linear: between mustard and sunflower


def build_sheet():
    old = bpy.data.objects.get(SHEET)
    if old:
        me_old = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me_old.users == 0:
            bpy.data.meshes.remove(me_old)
    roll = C.obj("ToiletPaperRoll")
    paper = roll.data.materials[0]

    # centre line in the y-z plane: arc over the back of the roll, then hanging down
    r = ROLL_R + GAP
    line = []
    for i in range(10):
        a = WRAP * (1 - i / 9)                     # angle above the back point (towards the top)
        line.append(Vector((ROLL_C.y + r * math.cos(a), ROLL_C.z + r * math.sin(a))))
    drop = 2 * SHEET_LEN                         # two full sheets below the point where it leaves the roll
    steps = 40
    for i in range(1, steps + 1):
        t = i / steps
        s = drop * t
        y = ROLL_C.y + r - 0.004 * t * t           # sags off the wall a touch
        y -= 0.018 * max(0.0, (t - 0.82) / 0.18) ** 2   # the end curls into the room
        # perforation half way: the lower sheet sits a hair further out
        if s > SHEET_LEN:
            y -= 0.0006
        line.append(Vector((y, ROLL_C.z - s)))

    bm = bmesh.new()
    cols = 6
    rows = []
    for k, p in enumerate(line):
        row = []
        for j in range(cols + 1):
            u = j / cols
            x = ROLL_C.x - HALF_W + 2 * HALF_W * u
            # paper is never quite flat: a soft wave across, more towards the free end
            wave = 0.0012 * math.sin(math.pi * u) * min(1.0, k / len(line) * 1.6)
            row.append(bm.verts.new((x, p.x - wave, p.y)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for j in range(cols):
            # winding: normal towards the room (-y) on the hanging part
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(SHEET)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(paper)
    o = bpy.data.objects.new(SHEET, me)
    for c in roll.users_collection:
        c.objects.link(o)
    o.parent = roll
    o.matrix_parent_inverse = roll.matrix_world.inverted()
    # one-sided strip: render both sides
    paper.use_backface_culling = False
    low = min((o.matrix_world @ v.co).z for v in me.vertices)
    back = max((o.matrix_world @ v.co).y for v in me.vertices)
    C.log(SHEET, "lowest z", round(low, 3), "max y", round(back, 4), "(wall plate front 1.112)")


def main():
    C.open_master()
    pedal = C.obj("TrashBin_PedalBroken")
    pedal["interactable"] = "trash_pedal_broken"
    build_sheet()
    glaze = bpy.data.materials["M_MugGlaze"]
    C.principled(glaze).inputs["Base Color"].default_value = (*GLAZE, 1.0)
    glaze.diffuse_color = (*GLAZE, 1.0)
    C.save_master()
    C.export_gltf()


main()
