"""
Edit 055: the vent shaft of edit 047 looked stepped: three wall rings in three shades, and the walls started
13 mm below the ceiling, so a lighter lip showed inside the opening and z-fought with the cut edge of the tile.
- Vent_Hole rebuilt: one wall material throughout (M_VentDuct, darker), black cap at the top. The walls sit
  1 mm inside the opening and start at the ceiling underside: they cover the tile's cut faces exactly.
Idempotent: rebuilds the mesh every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/055_vent_shaft_clean.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

INSET = 0.001
X0, X1, Y0, Y1 = 0.54 + INSET, 0.76 - INSET, 0.94 + INSET, 1.16 - INSET
Z_LOW, Z_TOP = 2.3995, 2.64       # ceiling underside is 2.40


def main():
    C.open_master()
    wall = bpy.data.materials["M_VentDuct"]
    p = C.principled(wall)
    p.inputs["Base Color"].default_value = (0.2, 0.205, 0.21, 1.0)
    p.inputs["Metallic"].default_value = 0.5
    p.inputs["Roughness"].default_value = 0.55
    cap_mat = bpy.data.materials["M_DrainDark"]

    bm = bmesh.new()
    corners = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    lo = [bm.verts.new((x, y, Z_LOW)) for x, y in corners]
    hi = [bm.verts.new((x, y, Z_TOP)) for x, y in corners]
    centre = Vector(((X0 + X1) / 2, (Y0 + Y1) / 2))
    for i in range(4):
        j = (i + 1) % 4
        f = bm.faces.new((lo[i], hi[i], hi[j], lo[j]))
        f.material_index = 0
    cap = bm.faces.new(list(reversed(hi)))
    cap.material_index = 1
    bm.normal_update()
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(f.normal.z) < 0.5:
            if f.normal.xy.dot(centre - c.xy) < 0:
                f.normal_flip()         # walls face into the shaft
        elif f.normal.z > 0:
            f.normal_flip()             # cap faces down
    me = bpy.data.meshes.new("Vent_Hole")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(wall)
    me.materials.append(cap_mat)
    hole = C.obj("Vent_Hole")
    old = hole.data
    hole.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    hole.matrix_world = Matrix.Identity(4)
    for n in ("M_VentDuctMid", "M_VentDuctDeep"):
        m = bpy.data.materials.get(n)
        if m and m.users == 0:
            bpy.data.materials.remove(m)
    C.log("shaft faces", len(me.polygons))
    C.save_master()
    C.export_gltf()


main()
