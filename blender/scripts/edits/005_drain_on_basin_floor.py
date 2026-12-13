"""
Edit 005: put the drain onto the basin floor and give it a dark opening (chrome ring + hole) -
with correct reflections a plain chrome disc vanishes in the bright basin.
Finds the basin floor by ray-casting down onto the sink mesh at the drain position.
Idempotent: can be re-run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/005_drain_on_basin_floor.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
from mathutils import Vector  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    sink = C.obj("Sink")
    drain = C.obj("Sink_Drain")

    # Ray from above the drain straight down, in sink-local space
    origin_w = Vector((drain.matrix_world.translation.x, drain.matrix_world.translation.y, 1.2))
    inv = sink.matrix_world.inverted()
    hit, loc, normal, _ = sink.ray_cast(inv @ origin_w, (inv.to_3x3() @ Vector((0, 0, -1))).normalized())
    if not hit:
        raise RuntimeError("basin floor not found under the drain")
    floor_z = (sink.matrix_world @ loc).z

    # Drain disc: 3 mm thick, top 0.8 mm above the basin floor
    thickness = drain.dimensions.z
    drain.location.z += (floor_z + 0.0008 - thickness / 2) - drain.matrix_world.translation.z
    C.log("basin floor at z =", round(floor_z, 4), "-> drain centre z =", round(drain.location.z, 4))

    # Dark opening inside the chrome ring
    if bpy.data.objects.get("Sink_DrainHole") is None:
        top = drain.matrix_world.translation.z + thickness / 2
        x, y = drain.matrix_world.translation.x, drain.matrix_world.translation.y
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.013, depth=0.0006, location=(x, y, top + 0.0003))
        hole = bpy.context.active_object
        hole.name = "Sink_DrainHole"
        hole.data.materials.append(bpy.data.materials["M_DrainDark"])
        for c in list(hole.users_collection):
            c.objects.unlink(hole)
        bpy.data.collections["Props"].objects.link(hole)
        C.log("added drain hole")

    C.save_master()
    C.export_gltf()


main()
