"""
Edit 031: a toilet brush standing in the bowl, for the stirring animation.
- ToiletBrushStir (empty, extras initially_hidden) with ToiletBrushStir_Handle / _Knob / _Head: copies of
  the brush meshes, head down in the bowl near the drain, handle leaning towards the room.
  The runtime shows it while stirring (visual 'plunge') and moves the empty up and down, then hides it.
Idempotent: the copies are rebuilt on every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/031_toilet_brush_stir.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

HEAD_CENTRE = Vector((0.65, 0.85, 0.29))   # bowl floor ~0.18, drain at the back slope
LEAN_DEG = 22                                # handle tilts towards -y (the room)
SIDE_DEG = 8                                 # and a little towards +x
PARTS = ("Brush_Handle", "Brush_Knob", "Brush_Head")


def frame(origin, z_dir):
    q = z_dir.normalized().to_track_quat("Z", "Y")
    return Matrix.Translation(origin) @ q.to_matrix().to_4x4()


def centre_of(o):
    pts = [o.matrix_world @ v.co for v in o.data.vertices]
    return sum(pts, Vector()) / len(pts)


def main():
    C.open_master()
    for n in ["ToiletBrushStir"] + ["ToiletBrushStir_" + p.split("_")[1] for p in PARTS]:
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)

    head, knob = C.obj("Brush_Head"), C.obj("Brush_Knob")
    src = frame(centre_of(head), centre_of(knob) - centre_of(head))
    lean, side = math.radians(LEAN_DEG), math.radians(SIDE_DEG)
    up = Vector((math.sin(side), -math.sin(lean), math.cos(lean)))
    dst = frame(HEAD_CENTRE, up)
    m = dst @ src.inverted()

    props = bpy.data.collections["Props"]
    root = bpy.data.objects.new("ToiletBrushStir", None)
    props.objects.link(root)
    root.location = HEAD_CENTRE
    root["initially_hidden"] = True
    bpy.context.view_layer.update()   # parent inverse below needs the real root matrix
    for p in PARTS:
        o = C.obj(p)
        name = "ToiletBrushStir_" + p.split("_")[1]
        c = bpy.data.objects.new(name, o.data.copy())
        c.data.name = name
        props.objects.link(c)
        c.matrix_world = m @ o.matrix_world
        c.parent = root
        c.matrix_parent_inverse = root.matrix_world.inverted()
        c["interactable"] = "toilet"
    bpy.context.view_layer.update()
    h = bpy.data.objects["ToiletBrushStir_Head"]
    low = min((h.matrix_world @ v.co).z for v in h.data.vertices)
    top = max((bpy.data.objects["ToiletBrushStir_Knob"].matrix_world @ v.co for v in
               bpy.data.objects["ToiletBrushStir_Knob"].data.vertices), key=lambda p: p.z)
    C.log("toilet brush stir: head lowest z", round(low, 3), "knob top", tuple(round(v, 3) for v in top))
    C.save_master()
    C.export_gltf()


main()
