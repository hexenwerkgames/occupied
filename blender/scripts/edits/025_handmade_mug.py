"""
Edit 025: the paper cup in the bin becomes the player's favourite mug - self-made pottery, thrown away by
the colleagues. Slightly lopsided wheel-thrown body, bare clay foot under a dipped glaze with an uneven
drip line, glazed inside, pulled handle. Lies tilted on top of the paper in TrashBin_Contents (same spot
and same object as edit 015's cup: the cup faces are replaced).
Idempotent: removes the cup / mug faces (by material) and rebuilds the mug.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/025_handmade_mug.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

OLD = ("M_PaperCup", "M_CupPaper", "M_CupSleeve", "M_MugClay", "M_MugGlaze")
H = 0.088
SEG = 48
rnd = random.Random(25)
PH = [rnd.uniform(0, 2 * math.pi) for _ in range(4)]


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def wobble(a, z):
    """Hand-thrown: a little out of round, more towards the rim."""
    k = 0.4 + 0.6 * (z + H / 2) / H
    return 1 + k * (0.035 * math.sin(2 * a + PH[0]) + 0.015 * math.sin(3 * a + PH[1]))


def drip_z(a):
    """Lower edge of the dipped glaze: wavy, with a few runs."""
    z = -H / 2 + 0.02 + 0.004 * math.sin(4 * a + PH[2]) + 0.003 * math.sin(7 * a + PH[3])
    for run in (0.7, 2.6, 4.4):
        d = math.atan2(math.sin(a - run), math.cos(a - run))
        z -= 0.008 * math.exp(-(d / 0.12) ** 2)
    return z


def body(bm, s_clay, s_glaze):
    # (r, z, inside?) outside from the foot up, over the rim, down the inside
    prof = [(0.0, -H / 2, False), (0.028, -H / 2, False), (0.031, -H / 2 + 0.003, False),
            (0.034, -H / 2 + 0.008, False), (0.0375, -0.025, False), (0.0395, -0.005, False),
            (0.0395, 0.015, False), (0.0385, 0.033, False), (0.0375, H / 2 - 0.003, False),
            (0.0355, H / 2, True), (0.0335, H / 2 - 0.003, True), (0.034, 0.0, True),
            (0.031, -H / 2 + 0.012, True), (0.0, -H / 2 + 0.010, True)]
    rings = []
    for r, z, inside in prof:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
            continue
        ring = []
        for i in range(SEG):
            a = 2 * math.pi * i / SEG
            rr = r * wobble(a, z)
            zz = z + (0.0012 * math.sin(3 * a + PH[1]) if abs(z - H / 2) < 0.004 else 0)   # uneven rim
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        a_r, b_r = rings[k], rings[k + 1]
        inside = prof[k][2] or prof[k + 1][2]
        for i in range(SEG):
            j = (i + 1) % SEG
            if len(a_r) == 1:
                vs = (a_r[0], b_r[j], b_r[i])
            elif len(b_r) == 1:
                vs = (a_r[i], a_r[j], b_r[0])
            else:
                vs = (a_r[i], a_r[j], b_r[j], b_r[i])
            f = bm.faces.new(vs)
            c = f.calc_center_median()
            ang = math.atan2(c.y, c.x)
            f.material_index = s_glaze if inside or c.z > drip_z(ang) else s_clay


def handle(bm, s_glaze):
    """Pulled handle: a flattened tube along a C from the upper to the lower body."""
    pts = []
    for k in range(15):
        t = k / 14
        x = 0.036 + 0.030 * math.sin(math.pi * t) ** 0.8
        z = 0.028 - 0.052 * t + 0.006 * math.sin(math.pi * t)
        pts.append(Vector((x, 0, z)))
    rings = []
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        side = Vector((0, 1, 0))
        nrm = side.cross(d).normalized()
        w = 0.0085 - 0.0015 * math.sin(math.pi * k / 14)
        ring = [bm.verts.new(p + side * math.cos(2 * math.pi * i / 10) * w + nrm * math.sin(2 * math.pi * i / 10) * 0.004)
                for i in range(10)]
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(10):
            j = (i + 1) % 10
            f = bm.faces.new((a[i], a[j], b[j], b[i]))
            f.material_index = s_glaze


def main():
    C.open_master()
    o = C.obj("TrashBin_Contents")
    me = o.data
    names = [m.name if m else "" for m in me.materials]
    old = {i for i, n in enumerate(names) if n in OLD}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(o.matrix_world)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in old], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    centre = Vector(o["cup_centre"])

    def slot(name, color, rough):
        m = material(name, color, rough)
        if m.name not in [x.name for x in me.materials if x]:
            me.materials.append(m)
        return [x.name if x else "" for x in me.materials].index(m.name)

    s_clay = slot("M_MugClay", (0.55, 0.36, 0.24), 0.85)
    s_glaze = slot("M_MugGlaze", (0.07, 0.30, 0.34), 0.12)

    mug = bmesh.new()
    body(mug, s_clay, s_glaze)
    handle(mug, s_glaze)
    bmesh.ops.recalc_face_normals(mug, faces=mug.faces[:])
    # tossed on top of the paper: on its side, opening towards the room, handle up
    rot = Matrix.Rotation(0.9, 4, "Z") @ Matrix.Rotation(1.35, 4, "Y") @ Matrix.Rotation(-1.2, 4, "Z")
    mug.transform(Matrix.Translation(centre + Vector((0, 0, 0.014))) @ rot)
    pts = [v.co for v in mug.verts]
    C.log("mug bounds", [round(min(p[i] for p in pts), 3) for i in range(3)], [round(max(p[i] for p in pts), 3) for i in range(3)])
    tmp = bpy.data.meshes.new("tmp_mug")
    mug.to_mesh(tmp)
    mug.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)

    bm.transform(o.matrix_world.inverted())
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()
    # unused cup slots stay: popping a slot would shift the material indices of the paper faces
    s_clay = [m.name for m in me.materials].index("M_MugClay")
    s_glaze = [m.name for m in me.materials].index("M_MugGlaze")
    for p in me.polygons:   # smooth mug, crumpled paper stays faceted
        p.use_smooth = p.material_index in (s_clay, s_glaze)
    me.update()
    C.save_master()
    C.export_gltf()


main()
