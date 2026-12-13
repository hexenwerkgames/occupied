"""
Edit 010:
1. Sub-parts without an 'interactable' property were not clickable (faucet lever, flush buttons,
   plunger stick, vent screws, ...). Give each part the interactable of the object it belongs to.
2. Add a water stream under the faucet spout (Faucet_Water), hidden at start
   ('initially_hidden'); the runtime shows it while the faucet is on.
Idempotent: can be re-run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/010_parts_interactable_water.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy

PARTS = {
    "faucet": ["Faucet_Lever", "Faucet_LeverArm", "Faucet_Spout"],
    "flush_plate": ["FlushButton_Big", "FlushButton_Small"],
    "plunger": ["Plunger_Stick"],
    "toilet_brush": ["Brush_Knob"],
    "angle_valve": ["AngleValve_Knob", "SupplyHose"],
    "door": ["DoorFrame_L", "DoorFrame_R", "DoorFrame_T"],
    "door_handle": ["Door_HandleNeck", "Door_HandleRose"],
    "square_spindle": ["Door_LockRose"],
    "mirror": ["Mirror_Frame"],
    "paper_holder": ["PaperHolder_ArmL", "PaperHolder_ArmR"],
    "sink": ["Sink_Drain", "Sink_DrainHole"],
    "siphon": ["Sink_SiphonOut"],
    "toilet": ["Toilet_Hinge"],
    "vent_grille": ["Vent_Hole"] + [f"Vent_Screw{i}" for i in range(4)] + [f"Vent_Slat{i}" for i in range(7)],
}

SPOUT_TIP_X = 1.137     # inner end of Faucet_Spout (x 1.13..1.24), stream sits just inside the tip
SPOUT_BOTTOM_Z = 0.945
STREAM_RADIUS = 0.0045


def water_material():
    m = bpy.data.materials.get("M_Water") or bpy.data.materials.new("M_Water")
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (0.82, 0.9, 1.0, 1.0)
    p.inputs["Roughness"].default_value = 0.05
    p.inputs["Alpha"].default_value = 0.45
    m.blend_method = "BLEND" if hasattr(m, "blend_method") else m.blend_method
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    return m


def main():
    C.open_master()

    for interactable, names in PARTS.items():
        for n in names:
            o = bpy.data.objects.get(n)
            if o is None:
                C.log("missing part", n)
                continue
            o["interactable"] = interactable
    C.log("parts made interactable:", sum(len(v) for v in PARTS.values()))

    # Water stream: from the spout down to the basin floor (ray cast, like edit 005)
    sink = C.obj("Sink")
    from mathutils import Vector
    inv = sink.matrix_world.inverted()
    hit, loc, _, _ = sink.ray_cast(inv @ Vector((SPOUT_TIP_X, 0.425, 1.2)),
                                   (inv.to_3x3() @ Vector((0, 0, -1))).normalized())
    floor_z = (sink.matrix_world @ loc).z if hit else 0.75
    depth = SPOUT_BOTTOM_Z - floor_z

    old = bpy.data.objects.get("Faucet_Water")
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=STREAM_RADIUS, depth=depth,
                                        location=(SPOUT_TIP_X, 0.425, floor_z + depth / 2))
    w = bpy.context.active_object
    w.name = "Faucet_Water"
    w.data.materials.append(water_material())
    bpy.ops.object.shade_smooth()
    for c in list(w.users_collection):
        c.objects.unlink(w)
    bpy.data.collections["Props"].objects.link(w)
    w["interactable"] = "faucet"
    w["initially_hidden"] = True
    C.log("water stream", round(depth, 3), "m, floor at", round(floor_z, 4))

    C.save_master()
    C.export_gltf()


main()
