"""
Edit 016: a plunger standing in the toilet bowl, for the plunging animation.
- ToiletPlunger (empty, extras initially_hidden) with ToiletPlunger_Cup / ToiletPlunger_Stick: copies of the
  plunger meshes, cup on the bowl floor above the door knob, stick leaning slightly towards the room.
  The runtime shows it while plunging (visual 'plunge') and moves the empty up and down.
Idempotent: the copies are rebuilt on every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/016_toilet_plunger.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Vector  # noqa: E402

CUP_CENTRE = Vector((0.645, 0.825, 0.245))   # bowl floor ~0.18, knob at z 0.21
LEAN_DEG = 12                                  # stick tilts towards -y (the room)


def frame(origin, z_dir):
    q = z_dir.normalized().to_track_quat("Z", "Y")
    return Matrix.Translation(origin) @ q.to_matrix().to_4x4()


def main():
    C.open_master()
    for n in ("ToiletPlunger_Cup", "ToiletPlunger_Stick", "ToiletPlunger"):
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)

    cup, stick = C.obj("Plunger_Cup"), C.obj("Plunger_Stick")
    pts = [cup.matrix_world @ Vector(c) for c in cup.bound_box]
    centre = sum(pts, Vector()) / 8
    far = max((stick.matrix_world @ v.co for v in stick.data.vertices), key=lambda p: (p - centre).length)
    src = frame(centre, far - centre)
    lean = math.radians(LEAN_DEG)
    dst = frame(CUP_CENTRE, Vector((0, -math.sin(lean), math.cos(lean))))
    m = dst @ src.inverted()

    props = bpy.data.collections["Props"]
    root = bpy.data.objects.new("ToiletPlunger", None)
    props.objects.link(root)
    root.location = CUP_CENTRE
    root["initially_hidden"] = True
    bpy.context.view_layer.update()   # parent inverse below needs the real root matrix
    for o, name in ((cup, "ToiletPlunger_Cup"), (stick, "ToiletPlunger_Stick")):
        c = bpy.data.objects.new(name, o.data.copy())
        c.data.name = name
        props.objects.link(c)
        c.matrix_world = m @ o.matrix_world
        c.parent = root
        c.matrix_parent_inverse = root.matrix_world.inverted()
        c["interactable"] = "toilet"
    bpy.context.view_layer.update()
    top = max((root.children[1].matrix_world @ v.co for v in root.children[1].data.vertices), key=lambda p: p.z)
    C.log("toilet plunger: cup at", tuple(round(v, 3) for v in CUP_CENTRE), "stick top", tuple(round(v, 3) for v in top))
    C.save_master()
    C.export_gltf()


main()
