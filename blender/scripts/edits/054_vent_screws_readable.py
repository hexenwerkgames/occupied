"""
Edit 054: the slotted vent screws (edit 053) read as dots from the toilet lid: 8 mm heads, the slot in the same
chrome. Heads 1.5x wider, and a dark slot on each head so it reads from the player's position.
- Vent_Screw0..3: scaled 1.5x in x/y about their centre (applied to the mesh; height unchanged).
- Vent_ScrewSlot0..3 (new): dark strip on the head underside, 1.5 mm wide, along the slot of edit 053.
  interactable 'vent_grille'; hidden with the screws when the grille comes off (visual hides Vent_Screw*).
Idempotent: scales only once (marker property), rebuilds the slot strips every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/054_vent_screws_readable.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

ANGLES = (20, -35, 75, 5)          # as edit 053
SCALE = 1.5
SLOT_W = 0.0015


def main():
    C.open_master()
    dark = bpy.data.materials["M_DrainDark"]
    for o in [o for o in bpy.data.objects if o.name.startswith("Vent_ScrewSlot")]:
        bpy.data.objects.remove(o, do_unlink=True)
    for i, angle in enumerate(ANGLES):
        screw = C.obj(f"Vent_Screw{i}")
        mw = screw.matrix_world
        pts = [mw @ v.co for v in screw.data.vertices]
        cx = sum(p.x for p in pts) / len(pts)
        cy = sum(p.y for p in pts) / len(pts)
        if not screw.get("heads_scaled"):
            local_c = mw.inverted() @ Vector((cx, cy, 0))
            m = Matrix.Translation(local_c) @ Matrix.Diagonal((SCALE, SCALE, 1, 1)) @ Matrix.Translation(-local_c)
            screw.data.transform(m)
            screw["heads_scaled"] = True
            pts = [mw @ v.co for v in screw.data.vertices]
        bottom = min(p.z for p in pts)
        radius = max((Vector((p.x - cx, p.y - cy))).length for p in pts)
        half = radius * 0.92
        d = Vector((math.cos(math.radians(angle)), math.sin(math.radians(angle)), 0))
        s = Vector((-d.y, d.x, 0)) * (SLOT_W / 2)
        c = Vector((cx, cy, bottom - 0.0002))
        bm = bmesh.new()
        vs = [bm.verts.new(c + d * half * a + s * b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        f = bm.faces.new(vs)
        if f.normal.z > 0:
            f.normal_flip()        # seen from below
        me = bpy.data.meshes.new(f"Vent_ScrewSlot{i}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(dark)
        slot = bpy.data.objects.new(f"Vent_ScrewSlot{i}", me)
        for col in screw.users_collection:
            col.objects.link(slot)
        slot["interactable"] = "vent_grille"
        C.log(slot.name, "radius", round(radius * 1000, 1), "mm")
    C.save_master()
    C.export_gltf()


main()
