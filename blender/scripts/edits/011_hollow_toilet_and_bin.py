"""
Edit 011: things that can be opened must have an inside.
- Toilet_Seat: elliptic hole.
- Toilet_Bowl: ellipsoid basin cut from the top, murky water standing high (clogged),
  a chrome door knob at the bottom (PROJECT_PLAN: 'Knauf aus Klo').
- TrashBin: hollowed out (floor and wall stay), crumpled paper and a coffee cup inside
  (TrashBin_Contents, hidden by the runtime after searching).
Idempotent: works on a copy of the original mesh data stored on first run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/011_hollow_toilet_and_bin.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def original_mesh(o):
    """Restore the mesh from before this edit (kept as <name>_pre011), or store it."""
    key = o.name + "_pre011"
    if key in bpy.data.meshes:
        old = o.data
        o.data = bpy.data.meshes[key].copy()
        o.data.name = old.name
        bpy.data.meshes.remove(old)
    else:
        backup = o.data.copy()
        backup.name = key
        backup.use_fake_user = True


def cutter(kind, loc, scale, name):
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1, location=loc)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=1, location=loc)
    c = bpy.context.active_object
    c.name = name
    c.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    return c


def subtract(target, cut):
    mod = target.modifiers.new("CUT", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cut
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cut, do_unlink=True)
    # booleans leave hard edges; clear and re-smooth (same as edit 006)
    me = target.data
    if "sharp_edge" in me.attributes:
        me.attributes.remove(me.attributes["sharp_edge"])
    C.smooth(target, angle=40)


def material(name, color, roughness, metallic=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Alpha"].default_value = alpha
    if alpha < 1 and hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    return m


def link_props(o):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    bpy.data.collections["Props"].objects.link(o)


def replace(name):
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)


def main():
    C.open_master()

    # --- toilet seat hole -------------------------------------------------
    seat = C.obj("Toilet_Seat")
    original_mesh(seat)
    subtract(seat, cutter("cyl", (0.65, 0.80, 0.413), (0.12, 0.155, 0.1), "CUT_SeatHole"))

    # --- bowl basin -------------------------------------------------------
    bowl = C.obj("Toilet_Bowl")
    original_mesh(bowl)
    centre, radii = (0.65, 0.80, 0.40), (0.13, 0.17, 0.22)
    subtract(bowl, cutter("sphere", centre, radii, "CUT_BowlBasin"))

    water_z = 0.365   # clogged: water stands high
    k = math.sqrt(1 - ((centre[2] - water_z) / radii[2]) ** 2) * 0.985
    replace("Toilet_Water")
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=0.001, location=(centre[0], centre[1], water_z))
    w = bpy.context.active_object
    w.name = "Toilet_Water"
    w.scale = (radii[0] * k, radii[1] * k, 1)
    bpy.ops.object.transform_apply(scale=True)
    w.data.materials.append(material("M_ToiletWater", (0.36, 0.38, 0.30), 0.04, alpha=0.62))
    link_props(w)
    w["interactable"] = "toilet"

    replace("Toilet_DoorKnob")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.022,
                                         location=(0.64, 0.83, centre[2] - radii[2] + 0.03))
    knob = bpy.context.active_object
    knob.name = "Toilet_DoorKnob"
    knob.scale = (1, 1, 0.8)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.shade_smooth()
    knob.data.materials.append(bpy.data.materials["M_Chrome"])
    link_props(knob)
    knob["interactable"] = "door_knob"
    knob["state"] = "in_toilet"

    # --- trash bin --------------------------------------------------------
    bin_ = C.obj("TrashBin")
    original_mesh(bin_)
    bx, by = 0.18, 0.18
    subtract(bin_, cutter("cyl", (bx, by, 0.24), (0.115, 0.115, 0.4), "CUT_BinInside"))

    replace("TrashBin_Contents")
    rnd = random.Random(11)
    paper = material("M_CrumpledPaper", (0.86, 0.85, 0.8), 0.85)
    parts = []
    for i in range(7):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.0, 0.07)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rnd.uniform(0.03, 0.045),
                                              location=(bx + r * math.cos(a), by + r * math.sin(a),
                                                        rnd.uniform(0.27, 0.34)))
        p = bpy.context.active_object
        p.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        p.data.materials.append(paper)
        parts.append(p)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.09, location=(bx + 0.03, by - 0.02, 0.33))
    cup = bpy.context.active_object
    cup.rotation_euler = (1.2, 0.3, 0.4)
    cup.data.materials.append(material("M_PaperCup", (0.55, 0.38, 0.22), 0.7))
    parts.append(cup)
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    contents = bpy.context.active_object
    contents.name = "TrashBin_Contents"
    link_props(contents)
    contents["interactable"] = "trash_bin"

    C.log("seat hole, bowl basin + water + knob, hollow bin + contents")
    C.save_master()
    C.export_gltf()


main()
