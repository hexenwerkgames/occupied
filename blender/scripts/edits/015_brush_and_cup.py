"""
Edit 015: readable toilet brush and coffee cup.
- BrushHolder: open tube (wall, floor, rolled rim) instead of a solid cylinder, a bit lower (0.25 m)
  so the brush head shows at the opening.
- Brush_Head (new): brown bristle tufts around a core at the lower end of the handle; hidden together
  with the handle when the brush is taken (interactions.de.json).
- Brush_Handle: reaches down into the head.
- TrashBin_Contents: the faceted brown cylinder ("coffee cup") becomes a smooth, tapered paper cup
  (white, brown sleeve, open top, rolled rim).
Idempotent: every mesh is rebuilt from scratch.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/015_brush_and_cup.py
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

HOLDER_H = 0.25
HOLDER_R = 0.05
WALL = 0.005
HEAD_Z = (0.035, 0.215)     # bristle zone (world z)
HEAD_R = 0.041              # tips, inside the tube (inner radius 0.045)


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    return m


def lathe(bm, profile, segments, mat_index_fn=None):
    """Revolve (r, z) points around the local z axis; r == 0 makes a pole."""
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments),
                                        r * math.sin(2 * math.pi * i / segments), z)) for i in range(segments)])
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            if len(a) == 1:
                vs = (a[0], b[j], b[i])
            elif len(b) == 1:
                vs = (a[i], a[j], b[0])
            else:
                vs = (a[i], a[j], b[j], b[i])
            f = bm.faces.new(vs)
            if mat_index_fn:
                f.material_index = mat_index_fn(k)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def set_mesh(o, bm, world=True):
    """Replace o's mesh; bm is in world space when world=True."""
    if world:
        bm.transform(o.matrix_world.inverted())
    me = o.data
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()
    me.update()


def holder_centre(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector((sum(p.x for p in pts) / 8, sum(p.y for p in pts) / 8))


def build_holder(c):
    o = C.obj("BrushHolder")
    bm = bmesh.new()
    rim = 0.003
    prof = [(0, 0), (HOLDER_R - 0.004, 0), (HOLDER_R, 0.004), (HOLDER_R, HOLDER_H - rim),
            (HOLDER_R - rim * 0.3, HOLDER_H - rim * 0.3), (HOLDER_R - WALL / 2, HOLDER_H),
            (HOLDER_R - WALL + rim * 0.3, HOLDER_H - rim * 0.3), (HOLDER_R - WALL, HOLDER_H - rim),
            (HOLDER_R - WALL, 0.012), (HOLDER_R - WALL - 0.004, 0.008), (0, 0.008)]
    lathe(bm, prof, 48)
    bm.transform(Matrix.Translation((c.x, c.y, 0)))
    set_mesh(o, bm)
    C.smooth(o, angle=40)


def build_handle(c):
    o = C.obj("Brush_Handle")
    bm = bmesh.new()
    lathe(bm, [(0, HEAD_Z[0] + 0.01), (0.011, HEAD_Z[0] + 0.012), (0.011, 0.715), (0.009, 0.72), (0, 0.72)], 24)
    bm.transform(Matrix.Translation((c.x, c.y, 0)))
    set_mesh(o, bm)
    C.smooth(o, angle=40)


def build_head(c):
    old = bpy.data.objects.get("Brush_Head")
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    rnd = random.Random(15)
    bm = bmesh.new()
    core_r, tuft_r = 0.012, 0.0022
    rows, per_ring = 22, 30
    z0, z1 = HEAD_Z
    for row in range(rows):
        z = z0 + 0.006 + (z1 - z0 - 0.012) * row / (rows - 1)
        # round the ends of the head: shorter tufts at the top and bottom rows
        end = min(row, rows - 1 - row)
        reach = HEAD_R if end >= 2 else HEAD_R - (2 - end) * 0.006
        for i in range(per_ring):
            a = 2 * math.pi * (i + 0.5 * (row % 2)) / per_ring + rnd.uniform(-0.08, 0.08)
            d = Vector((math.cos(a), math.sin(a), rnd.uniform(-0.12, 0.12))).normalized()
            length = reach - core_r - rnd.uniform(0, 0.004)
            res = bmesh.ops.create_cone(bm, segments=6, radius1=tuft_r, radius2=tuft_r * 0.6, depth=length,
                                        cap_ends=True)
            rot = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
            m = Matrix.Translation((c.x, c.y, z)) @ Matrix.Translation(d * (core_r + length / 2)) @ rot
            bmesh.ops.transform(bm, matrix=m, verts=res["verts"])
    # a tuft cap at the bottom and the twisted wire core
    for i in range(7):
        a = 2 * math.pi * i / 7
        off = Vector((0.012 * math.cos(a), 0.012 * math.sin(a), 0)) if i else Vector()
        res = bmesh.ops.create_cone(bm, segments=6, radius1=tuft_r, radius2=tuft_r * 0.6, depth=0.014, cap_ends=True)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((c.x + off.x, c.y + off.y, z0 + 0.002)) @
                            Matrix.Rotation(math.pi, 4, "X"), verts=res["verts"])
    res = bmesh.ops.create_cone(bm, segments=12, radius1=core_r, radius2=core_r, depth=z1 - z0 - 0.004, cap_ends=True)
    bmesh.ops.transform(bm, matrix=Matrix.Translation((c.x, c.y, (z0 + z1) / 2)), verts=res["verts"])

    me = bpy.data.meshes.new("Brush_Head")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("M_BrushBristles", (0.30, 0.17, 0.07), 0.9))
    o = bpy.data.objects.new("Brush_Head", me)
    bpy.data.collections["Props"].objects.link(o)
    o["interactable"] = "toilet_brush"
    C.smooth(o, angle=50)


def rebuild_cup():
    o = C.obj("TrashBin_Contents")
    me = o.data
    names = [m.name if m else "" for m in me.materials]
    old_slots = {i for i, n in enumerate(names) if n in ("M_PaperCup", "M_CupPaper", "M_CupSleeve")}
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(o.matrix_world)
    cup_faces = [f for f in bm.faces if f.material_index in old_slots]
    if cup_faces:
        verts = {v for f in cup_faces for v in f.verts}
        centre = sum((v.co for v in verts), Vector()) / len(verts)
        bmesh.ops.delete(bm, geom=cup_faces, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        o["cup_centre"] = list(centre)
    centre = Vector(o["cup_centre"])

    def slot(name, color, rough):
        m = material(name, color, rough)
        if m.name not in [x.name for x in me.materials if x]:
            me.materials.append(m)
        return [x.name if x else "" for x in me.materials].index(m.name)

    s_paper = slot("M_CupPaper", (0.90, 0.88, 0.83), 0.6)
    s_sleeve = slot("M_CupSleeve", (0.45, 0.29, 0.15), 0.85)

    h, rb, rt, t = 0.09, 0.024, 0.034, 0.0015
    def r_at(z):
        return rb + (rt - rb) * (z + h / 2) / h
    zs = [-h / 2, -0.018, 0.025, h / 2]   # sleeve between -0.018 and 0.025
    prof = [(0, -h / 2), (rb - 0.002, -h / 2), (rb, -h / 2 + 0.002)]
    prof += [(r_at(z), z) for z in zs[1:3]]
    prof += [(rt, h / 2 - 0.002), (rt + 0.0015, h / 2), (rt - t, h / 2 - 0.001),
             (r_at(-h / 2 + 0.004) - t, -h / 2 + 0.004), (0, -h / 2 + 0.004)]
    sleeve_band = {3}   # profile segment index 3 = between the two sleeve points
    cup = bmesh.new()
    lathe(cup, prof, 40, lambda k: s_sleeve if k in sleeve_band else s_paper)
    rot = Matrix.Rotation(0.4, 4, "Z") @ Matrix.Rotation(0.3, 4, "Y") @ Matrix.Rotation(1.2, 4, "X")
    cup.transform(Matrix.Translation(centre) @ rot)
    tmp = bpy.data.meshes.new("tmp_cup")
    cup.to_mesh(tmp)
    cup.free()
    bm.from_mesh(tmp)
    bpy.data.meshes.remove(tmp)

    bm.transform(o.matrix_world.inverted())
    me.clear_geometry()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:   # smooth cup, faceted paper lumps stay crumpled
        p.use_smooth = p.material_index in (s_paper, s_sleeve)
    me.update()


def check_mirror_debris(c):
    # The baked mirror fall (edit 013) used the old 0.33 m holder as collider: nothing may rest on it.
    for o in bpy.data.objects:
        if o.name.startswith("MirrorFall_") or o.name == "MirrorShard":
            p = o.matrix_world.translation
            if (Vector((p.x, p.y)) - c).length < HOLDER_R + 0.03 and p.z > HOLDER_H:
                C.log("WARNING: mirror debris on the brush holder:", o.name, tuple(p))


def main():
    C.open_master()
    c = holder_centre(C.obj("BrushHolder"))
    build_holder(c)
    build_handle(c)
    build_head(c)
    rebuild_cup()
    check_mirror_debris(c)
    C.log("brush holder hollow at", tuple(c), "+ bristle head; smooth paper cup in the bin")
    C.save_master()
    C.export_gltf()


main()
