"""
Edit 053: the four vent screws get a slot in their (downward facing) head, so it is clear why the coin (and
the mirror shard) can undo them. Each slot at its own angle.
- Vent_Screw0..3: boolean cut, 7 mm x 0.9 mm, 1.4 mm deep into the head from below.
Idempotent: a screw that already has a slot (more faces than the plain cylinder) is skipped.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/053_vent_screw_slots.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
from mathutils import Vector  # noqa: E402

ANGLES = (20, -35, 75, 5)          # degrees, slot direction per screw
SLOT = (0.007, 0.0009, 0.0014)     # length, width, depth (m)


def main():
    C.open_master()
    for i, angle in enumerate(ANGLES):
        screw = C.obj(f"Vent_Screw{i}")
        if len(screw.data.polygons) > 14:
            C.log(screw.name, "already slotted")
            continue
        pts = [screw.matrix_world @ v.co for v in screw.data.vertices]
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        bottom = min(p.z for p in pts)
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        cutter = bpy.context.active_object
        cutter.name = "SlotCutter_tmp"
        cutter.scale = (SLOT[0], SLOT[1], SLOT[2] * 2)
        cutter.rotation_euler = (0, 0, math.radians(angle))
        cutter.location = Vector((cx, cy, bottom))          # half above the head face = slot depth
        mod = screw.modifiers.new("slot", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter
        bpy.context.view_layer.objects.active = screw
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)
        C.log(screw.name, "slot at", angle, "deg, faces", len(screw.data.polygons))
    C.save_master()
    C.export_gltf()


main()
