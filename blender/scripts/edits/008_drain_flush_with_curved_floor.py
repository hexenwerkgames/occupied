"""
Edit 008: the drain ring is a flat disc, but the basin floor is curved. With its top only 0.8 mm
above the floor at the centre, the rim of the ring disappeared into the floor where the curvature
is strongest (across the short basin axis), so the visible ring looked oval.
Fix: sample the floor height along the ring's rim and stretch the disc (mesh data, not object
scale) so it reaches from below the lowest floor point to just above the highest one.
Idempotent: can be re-run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/008_drain_flush_with_curved_floor.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

bpy = C.bpy

ABOVE_FLOOR = 0.0008   # ring top above the highest floor point on its rim
BELOW_FLOOR = 0.0010   # ring bottom below the lowest floor point
SAMPLES = 32


def floor_z(sink, x, y):
    inv = sink.matrix_world.inverted()
    origin = inv @ Vector((x, y, 1.2))
    direction = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    hit, loc, _, _ = sink.ray_cast(origin, direction)
    if not hit:
        raise RuntimeError(f"basin floor not found at {x:.3f}, {y:.3f}")
    return (sink.matrix_world @ loc).z


def main():
    C.open_master()
    sink = C.obj("Sink")
    drain = C.obj("Sink_Drain")
    hole = C.obj("Sink_DrainHole")

    cx, cy = drain.matrix_world.translation.x, drain.matrix_world.translation.y
    radius = drain.dimensions.x / 2
    heights = [floor_z(sink, cx, cy)]
    for i in range(SAMPLES):
        a = 2 * math.pi * i / SAMPLES
        for r in (radius * 0.5, radius):
            heights.append(floor_z(sink, cx + r * math.cos(a), cy + r * math.sin(a)))
    z_min, z_max = min(heights), max(heights)
    C.log("floor under drain: min", round(z_min, 4), "max", round(z_max, 4))

    bottom, top = z_min - BELOW_FLOOR, z_max + ABOVE_FLOOR
    depth = top - bottom

    # Stretch the mesh in local Z around its centre, then move the object to the new centre
    old_depth = drain.dimensions.z
    me = drain.data
    me.transform(Matrix.Diagonal((1.0, 1.0, depth / old_depth, 1.0)))
    me.update()
    drain.location.z += (bottom + depth / 2) - drain.matrix_world.translation.z

    hole.location.z += (top + hole.dimensions.z / 2 + 0.0001) - hole.matrix_world.translation.z
    C.log("drain ring depth", round(depth, 4), "top", round(top, 4))

    C.save_master()
    C.export_gltf()


main()
