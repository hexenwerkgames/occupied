"""
Edit 047: the open vent gets depth. Before, the ceiling was a closed slab and Vent_Hole a flat black plate below
it - with the grille off (and highlighted) it read as a light square, not as a hole.
- Ceiling: a real opening cut where the grille sits (0.54-0.76 x 0.94-1.16).
- Vent_Hole (name and interactable kept): rebuilt as a duct shaft, faces pointing inwards: galvanised walls,
  darker further up, a black cap at the top (0.25 m above the ceiling, the use props poke up to ~2.48).
Idempotent: the cut is only made if the ceiling has no opening yet; the shaft is rebuilt every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/047_vent_shaft.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

X0, X1, Y0, Y1 = 0.54, 0.76, 0.94, 1.16
Z_LOW = 2.387                     # just below the ceiling underside (2.40): covers the cut edge of the tile
RINGS = [(Z_LOW, 2.47, "M_VentDuct"), (2.47, 2.56, "M_VentDuctMid"), (2.56, 2.64, "M_VentDuctDeep")]
Z_TOP = 2.64


def material(name, rgb, metallic, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1.0)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = roughness
    return m


def cut_ceiling():
    ceil = C.obj("Ceiling")
    if len(ceil.data.polygons) > 6:
        C.log("ceiling already cut")
        return
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    cutter = bpy.context.active_object
    cutter.name = "VentCutter_tmp"
    cutter.scale = (X1 - X0, Y1 - Y0, 0.2)
    cutter.location = ((X0 + X1) / 2, (Y0 + Y1) / 2, 2.41)
    mod = ceil.modifiers.new("vent_cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = ceil
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    C.log("ceiling cut, polys", len(ceil.data.polygons))


def shaft_mesh(mats):
    bm = bmesh.new()
    corners = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    for k, (za, zb, mname) in enumerate(RINGS):
        lo = [bm.verts.new((x, y, za)) for x, y in corners]
        hi = [bm.verts.new((x, y, zb)) for x, y in corners]
        for i in range(4):
            j = (i + 1) % 4
            # reversed winding: the normal points into the shaft
            f = bm.faces.new((lo[i], hi[i], hi[j], lo[j]))
            f.material_index = k
    cap = [bm.verts.new((x, y, Z_TOP)) for x, y in corners]
    f = bm.faces.new(cap)          # counter-clockwise seen from above -> normal up; flip to face down
    f.normal_flip()
    f.material_index = len(RINGS)
    bm.normal_update()
    # sanity: every wall normal must point towards the shaft axis
    centre = Vector(((X0 + X1) / 2, (Y0 + Y1) / 2))
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(f.normal.z) < 0.5 and f.normal.xy.dot(centre - c.xy) < 0:
            f.normal_flip()
    me = bpy.data.meshes.new("Vent_Hole")
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    return me


def main():
    C.open_master()
    cut_ceiling()
    mats = [material("M_VentDuct", (0.42, 0.43, 0.44), 0.6, 0.45),
            material("M_VentDuctMid", (0.16, 0.165, 0.17), 0.5, 0.5),
            material("M_VentDuctDeep", (0.05, 0.05, 0.052), 0.3, 0.6),
            bpy.data.materials["M_DrainDark"]]
    hole = C.obj("Vent_Hole")
    old = hole.data
    hole.data = shaft_mesh(mats)
    if old.users == 0:
        bpy.data.meshes.remove(old)
    hole.parent = None
    hole.matrix_world = Matrix.Identity(4)
    C.log("shaft polys", len(hole.data.polygons))
    C.save_master()
    C.export_gltf()


main()
