"""
Edit 020: the toilet brush after the bin-lid gag, lying behind the toilet.
- Brush_Behind (empty, initially_hidden) with copies of Brush_Handle / Brush_Knob / Brush_Head: head under the
  back of the wall-hung bowl, handle poking out towards the room, so the player sees where it went.
  Interactable toilet_brush (state behind_toilet -> "Hervorziehen").
Idempotent: rebuilt on every run.

Run once (after 015):
  blender -b --factory-startup --python blender/scripts/edits/020_brush_behind_toilet.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

HEAD = Vector((0.60, 1.04, 0.041))     # head centre, under the bowl near the pre-wall
KNOB = Vector((0.17, 0.58, 0.017))     # knob end on the floor, visible from the room
PARTS = ("Brush_Handle", "Brush_Knob", "Brush_Head")


def main():
    C.open_master()
    for n in [p + "_Behind" for p in PARTS] + ["Brush_Behind"]:
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)

    holder = C.obj("BrushHolder")
    pts = [holder.matrix_world @ Vector(c) for c in holder.bound_box]
    cx, cy = sum(p.x for p in pts) / 8, sum(p.y for p in pts) / 8
    # local brush axis: vertical through (cx, cy); head centre at z 0.125, knob at z 0.725
    src_head, src_dir = Vector((cx, cy, 0.125)), Vector((0, 0, 1))
    d = (KNOB - HEAD).normalized()
    rot = src_dir.rotation_difference(d).to_matrix().to_4x4()
    m = Matrix.Translation(HEAD) @ rot @ Matrix.Translation(-src_head)

    props = bpy.data.collections["Props"]
    root = bpy.data.objects.new("Brush_Behind", None)
    props.objects.link(root)
    root.location = HEAD
    root["initially_hidden"] = True
    root["interactable"] = "toilet_brush"
    bpy.context.view_layer.update()
    for n in PARTS:
        src = C.obj(n)
        c = bpy.data.objects.new(n + "_Behind", src.data.copy())
        c.data.name = n + "_Behind"
        props.objects.link(c)
        c.matrix_world = m @ src.matrix_world
        c.parent = root
        c.matrix_parent_inverse = root.matrix_world.inverted()
        c["interactable"] = "toilet_brush"
    bpy.context.view_layer.update()
    low = min((o.matrix_world @ v.co).z for o in root.children for v in o.data.vertices)
    C.log("brush behind the toilet, lowest point z", round(low, 4))
    C.save_master()
    C.export_gltf()


main()
