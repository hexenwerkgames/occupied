"""
50 euro cent coin geometry (shared by edit 064 and render_icons).
Real coin: 24.25 mm across, 2.38 mm thick, Nordic gold, fine scalloped edge. Both faces have a raised rim
(Randstab) around a lowered field; the value side carries a stamped "50" and "EURO CENT".
Mesh is centred at the origin, faces point +z / -z, the "50" reads along +x with +y up (on the +z face).
"""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

MM = 0.001
R = 12.125 * MM
H = 2.38 * MM
RIM_IN = 10.7 * MM      # inner edge of the raised rim
FIELD_DROP = 0.22 * MM  # field lies this much below the rim top
RELIEF = 0.2 * MM       # height of the stamped digits above the field
SEGS = 120
LOBES = 60              # scallops round the edge
LOBE_AMP = 0.12 * MM


def _profile():
    """(r, z) from the centre of the +z face round the edge to the centre of the -z face."""
    top, field = H / 2, H / 2 - FIELD_DROP
    half = [(0.0, field), (RIM_IN - 0.25 * MM, field), (RIM_IN, top - 0.03 * MM), (RIM_IN + 0.15 * MM, top),
            (R - 0.25 * MM, top), (R - 0.05 * MM, top - 0.12 * MM), (R, top - 0.35 * MM)]
    return half + [(r, -z) for r, z in reversed(half)]


def body(bm):
    prof = _profile()
    rings = []
    for i in range(SEGS):
        a = 2 * math.pi * i / SEGS
        ring = []
        for r, z in prof:
            if r >= R - 0.3 * MM:
                r += LOBE_AMP * (math.cos(LOBES * a) - 1) * 0.5
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    n = len(prof)
    for i in range(SEGS):
        a, b = rings[i], rings[(i + 1) % SEGS]
        for k in range(n - 1):
            if prof[k][0] == 0.0 and prof[k + 1][0] == 0.0:
                continue
            if prof[k][0] == 0.0:
                bm.faces.new((a[k], a[k + 1], b[k + 1]))
            elif prof[k + 1][0] == 0.0:
                bm.faces.new((a[k], a[k + 1], b[k]))
            else:
                bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _text_mesh(body_text, size, centre, scale_x=1.0):
    cu = bpy.data.curves.new("COIN_TXT", "FONT")
    cu.body = body_text
    cu.size = size
    cu.extrude = RELIEF / 2
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.resolution_u = 6
    ob = bpy.data.objects.new("COIN_TXT", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.curves.remove(cu)
    # text extrudes symmetrically about z = 0: lift it so its bottom sits just inside the field
    me.transform(Matrix.Translation((centre[0], centre[1], H / 2 - FIELD_DROP + RELIEF / 2 - 0.02 * MM))
                 @ Matrix.Diagonal((scale_x, 1, 1, 1)))
    return me


def build(name, material):
    """New mesh object (not linked to a collection) with the coin; caller links and places it."""
    bm = bmesh.new()
    body(bm)
    for txt, size, at, sx in (("50", 9.5 * MM, (0.0, 1.2 * MM), 1.0),
                              ("EURO CENT", 1.9 * MM, (0.0, -6.6 * MM), 1.0)):
        me = _text_mesh(txt, size, at, sx)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material)
    for p in me.polygons:
        p.use_smooth = False
    return bpy.data.objects.new(name, me)
