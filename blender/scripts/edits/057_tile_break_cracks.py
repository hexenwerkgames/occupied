"""
Edit 057: cracks that break like real tiles (cracks.TileBreak, derived from reference photos): few long,
gently curved cracks running from the impact to the tile edge, stopped by the joint (sometimes restarting
in the neighbour tile), ending on edges or other cracks, a few cross cracks, wide and chipped near the
impact, hairline further out.
- Floor_Cracks: same impact point as edit 056 (crack_origin), 0.3 m tiles, spills into neighbour tiles.
- SoapShot_Crack_<i> (edits 021/040): kept inside their tile cell, starting at the crater rim; pivot at the
  impact point as before.
- LampBreak_Cracks: the same system on the diffuser (one "tile" = the panel). The lamp still shines, so the
  cracks are no longer pitch black: M_LampCrack is a dimmed glow (the runtime keeps it in step with the
  panel's emission), LampBreak_Hole uses it too. The black LampBreak_Chip_<k> spots are removed (the glaze
  flakes along the cracks replace them).
Idempotent: fixed seeds.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/057_tile_break_cracks.py
"""

import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

SRC_021 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "021_soap_ricochet.py")
LAMP_HIT = Vector((0.57, 0.46, 0))       # edit 028
LAMP_PANEL = ((0.36, 0.21), (0.94, 0.79))
LAMP_HOLE_R = 0.022
LAMP_JOINT = 0.008     # 2 x margin to the panel edge (edit 058 widens it)


def edit_021_constants():
    src = open(SRC_021, encoding="utf-8").read()
    src = src[:src.rindex("\nmain()")]
    ns = {"__file__": SRC_021, "__name__": "edit_021"}
    exec(compile(src, SRC_021, "exec"), ns)
    return ns["IMPACTS"], ns["frame_basis"]


def replace_mesh(o, bm, world_to_local):
    me = bpy.data.meshes.new(o.name)
    bm.transform(world_to_local)
    bm.to_mesh(me)
    bm.free()
    for m in o.data.materials:
        me.materials.append(m)
    old = o.data
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    return me


def floor():
    o = C.obj("Floor_Cracks")
    c = Vector(o["crack_origin"])
    tb = K.TileBreak(random.Random(572), 0.3, 0.005, ((0.0, 0.0), (1.3, 1.3)),
                     w0=0.0065, w_min=0.0022, falloff=0.09, curve=1.6)
    radial = tb.impact((c.x, c.y), 5, 0.012, spill=0.7, flake_r=0.08)
    tb.secondaries(radial, 3, (0.25, 0.6))
    bm = bmesh.new()
    tb.build(bm, lambda q: Vector((q[0], q[1], 0.0)), Vector((0, 0, 1)), 0.0015)
    me = replace_mesh(o, bm, o.matrix_world.inverted())
    C.log("Floor_Cracks paths", len(tb.paths), "flakes", len(tb.flakes), "faces", len(me.polygons))


def soap_tiles():
    impacts, frame_basis = edit_021_constants()
    for i, (p, n, cell) in enumerate(impacts):
        o = bpy.data.objects.get(f"SoapShot_Crack_{i}")
        if o is None or cell is None:
            continue
        crater = bpy.data.objects.get(f"SoapShot_Crater_{i}")
        crater_r = max(v.co.length for v in crater.data.vertices) if crater else 0.012
        u, v, to2d = frame_basis(n)
        pa, pb = to2d(p)
        tb = K.TileBreak(random.Random(5700 + i), 10.0, 0.003, cell,
                         w0=0.0032, w_min=0.0011, falloff=0.045, curve=1.6)
        radial = tb.impact((pa, pb), random.Random(i).choice((4, 5)), crater_r * 0.85, spill=0.0,
                           flake_r=0.035, crushed=False)
        tb.secondaries(radial, 2, (0.3, 0.65))
        bm = bmesh.new()
        tb.build(bm, lambda q: p + u * (q[0] - pa) + v * (q[1] - pb), n.normalized(), 0.0005)
        bm.transform(Matrix.Translation(-p))      # pivot at the impact point (edit 021)
        bm.to_mesh(o.data)
        bm.free()
        C.log(o.name, "paths", len(tb.paths), "faces", len(o.data.polygons))


def lamp():
    panel = C.obj("Lamp_Panel")
    o = C.obj("LampBreak_Cracks")
    bottom = min((panel.matrix_world @ v.co).z for v in panel.data.vertices)
    tb = K.TileBreak(random.Random(571), 10.0, LAMP_JOINT, LAMP_PANEL,
                     w0=0.0042, w_min=0.0014, falloff=0.06, curve=1.0)
    radial = tb.impact((LAMP_HIT.x, LAMP_HIT.y), 6, LAMP_HOLE_R, spill=0.0, flake_r=0.06, crushed=False)
    tb.secondaries(radial, 4, (0.2, 0.55))
    bm = bmesh.new()
    tb.build(bm, lambda q: Vector((q[0], q[1], bottom)), Vector((0, 0, -1)), 0.0012)
    me = replace_mesh(o, bm, o.matrix_world.inverted())   # child of the panel (edit 028)
    C.log("LampBreak_Cracks paths", len(tb.paths), "faces", len(me.polygons))

    # a dimmed glow instead of black: light still comes through the cracked diffuser
    m = bpy.data.materials["M_LampCrack"]
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (0.35, 0.34, 0.32, 1)
    b.inputs["Emission Color"].default_value = (1.0, 0.97, 0.9, 1)
    b.inputs["Emission Strength"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.6
    hole = C.obj("LampBreak_Hole")
    hole.data.materials.clear()
    hole.data.materials.append(m)
    for ob in [ob for ob in bpy.data.objects if ob.name.startswith("LampBreak_Chip_")]:
        me, name = ob.data, ob.name
        bpy.data.objects.remove(ob, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
        C.log("removed", name)


def main():
    C.open_master()
    floor()
    soap_tiles()
    lamp()
    C.save_master()
    C.export_gltf()


if __name__ == "__main__":
    main()
