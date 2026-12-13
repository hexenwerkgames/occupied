"""
Edit 004: smooth sink basin. The basin was cut with a coarse, flat-shaded UV sphere, so every
ring showed as a facet. Re-cut with a dense sphere, apply the modifiers into the mesh and shade
smooth by angle (rim edge stays sharp, basin curvature is smooth).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/004_smooth_sink_basin.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    sink = C.obj("Sink")
    old_cutter = bpy.data.objects.get("CUT_SinkBasin")
    if old_cutter is None:
        C.log("edit 004 already applied - nothing to do")
        return

    # Dense replacement cutter with identical shape and position
    loc = old_cutter.matrix_world.translation.copy()
    dims = old_cutter.dimensions.copy()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=1, location=loc)
    cutter = bpy.context.active_object
    cutter.scale = (dims.x / 2, dims.y / 2, dims.z / 2)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.ops.object.shade_smooth()

    boolean = next(m for m in sink.modifiers if m.type == "BOOLEAN")
    boolean.object = cutter
    try:
        boolean.solver = "EXACT"
    except TypeError:
        pass

    # Bake bevel + boolean into the mesh
    C.bpy.ops.object.select_all(action="DESELECT")
    sink.select_set(True)
    bpy.context.view_layer.objects.active = sink
    for m in list(sink.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)

    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.objects.remove(old_cutter, do_unlink=True)

    C.smooth(sink, angle=40)
    C.log("sink basin re-cut and smoothed, faces:", len(sink.data.polygons))

    C.save_master()
    C.export_gltf()


main()
