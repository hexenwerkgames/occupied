"""
Edit 069: what is left in the bin after the fire.
- TrashFire_Char (replaces the squashed black paper heap of edit 066, which still read as paper balls):
  a low bed of black char on the bin floor with curled, black, charred paper flakes on top.
- TrashFire_Soot_Inside: soot on the inner wall of the bin, black at the bottom, thinning out towards the
  rim (alpha gradient), down to the inner floor (4 cm), plus an opaque black soot disc on the floor: from
  standing height the bare steel floor and lower wall showed as a pale dome between the burning paper. Shown with the other 'TrashFire_Soot_*' while the fire burns, stays afterwards.
Both interactable 'trash_bin', initially hidden. Idempotent: removes and rebuilds its own objects.

Run once (after 066):
  blender -b --factory-startup --python blender/scripts/edits/069_bin_ash.py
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

NAMES = ("TrashFire_Char", "TrashFire_Soot_Inside")
BIN_C = Vector((0.18, 0.18))


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = 0.0
    return m


def link(name, bm, mats, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o["interactable"] = "trash_bin"
    o["initially_hidden"] = True
    return o


def bin_dims():
    """Inner radius, ash level and rim height, measured from the bin mesh (wall 1 cm, inner floor 4 cm).
    The ash lies well below where the paper was (~0.18-0.31 m), but high enough to be seen from the crouch."""
    b = C.obj("TrashBin")
    vs = [b.matrix_world @ v.co for v in b.data.vertices]
    rim = max(v.z for v in vs)
    r_in = min((Vector((v.x, v.y)) - BIN_C).length for v in vs if v.z > rim - 0.001)
    return r_in, 0.13, rim


def ash_bed(bm, r, z0, rnd, mat_index):
    """Polar grid disc, slightly mounded and lumpy."""
    rings, segs = 7, 36
    centre = bm.verts.new((BIN_C.x, BIN_C.y, z0 + 0.026))
    prev = None
    for i in range(1, rings + 1):
        rr = r * i / rings
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            mound = 0.022 * (1 - (i / rings) ** 2)
            z = z0 + 0.006 + mound + rnd.uniform(-0.004, 0.004) * (1 if i < rings else 0.3)
            ring.append(bm.verts.new((BIN_C.x + math.cos(a) * rr, BIN_C.y + math.sin(a) * rr, z)))
        if prev is None:
            for k in range(segs):
                f = bm.faces.new((centre, ring[k], ring[(k + 1) % segs]))
                f.material_index = mat_index
        else:
            for k in range(segs):
                f = bm.faces.new((prev[k], ring[k], ring[(k + 1) % segs], prev[(k + 1) % segs]))
                f.material_index = mat_index
        prev = ring
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        if f.normal.z < 0:
            f.normal_flip()


def bed_height(r, z0, d):
    return z0 + 0.006 + 0.022 * (1 - min(1.0, d / r) ** 2)


def flake(bm, at, size, rnd, mat_index):
    """A charred paper fragment: a small sheet, curled up at the edges, lying on the ash."""
    n = 4
    w, h = size * rnd.uniform(0.7, 1.0), size * rnd.uniform(0.5, 0.9)
    curl = rnd.uniform(1.5, 4.0)
    rot = Matrix.Rotation(rnd.uniform(0, 2 * math.pi), 3, "Z") @ Matrix.Rotation(rnd.uniform(-0.35, 0.35), 3, "X")
    grid = []
    for i in range(n + 1):
        row = []
        for j in range(n + 1):
            u, v = i / n - 0.5, j / n - 0.5
            # curl: edges lift (like burnt paper that rolled up), a little crumple noise
            lift = curl * (u * u * w + v * v * h * 0.4) * size + rnd.uniform(-0.0015, 0.0015)
            p = rot @ Vector((u * w, v * h, lift))
            row.append(bm.verts.new(at + p))
        grid.append(row)
    for i in range(n):
        for j in range(n):
            f = bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
            f.material_index = mat_index


def char_remains(r, z0):
    ash = material("M_Ash", (0.03, 0.028, 0.026), 1.0)   # burnt out black (user: "komplett schwarz")
    charred = bpy.data.materials.get("M_Charred") or material("M_Charred", (0.025, 0.022, 0.02), 0.92)
    rnd = random.Random(69)
    bm = bmesh.new()
    ash_bed(bm, r - 0.002, z0, rnd, 0)
    for _ in range(26):
        d = r * math.sqrt(rnd.uniform(0, 0.8))
        a = rnd.uniform(0, 2 * math.pi)
        x, y = BIN_C.x + math.cos(a) * d, BIN_C.y + math.sin(a) * d
        flake(bm, Vector((x, y, bed_height(r, z0, d) + 0.002)), rnd.uniform(0.025, 0.06), rnd, 1)
    link("TrashFire_Char", bm, [ash, charred], smooth=False)


def soot_liner_image():
    name = "T_BinSoot"
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    w, h = 64, 64
    img = bpy.data.images.new(name, w, h, alpha=True)
    rnd = random.Random(9)
    streak = [rnd.uniform(0.75, 1.25) for _ in range(w)]
    px = []
    for j in range(h):
        y = j / (h - 1)                       # 0 bottom .. 1 rim
        for i in range(w):
            # black at the bottom, ragged upper edge (soot creeps up in streaks)
            top = 0.75 * streak[i] * (0.9 + 0.1 * math.sin(i * 0.7))
            a = min(1.0, 1.4 * max(0.0, 1 - y / max(0.2, top)) ** 0.7)   # fully black at the bottom
            px += [0.02, 0.018, 0.016, min(1.0, a)]
    img.pixels = px
    img.pack()
    return img


INNER_FLOOR = 0.04   # inner bin floor (Blender z, picked in the game)


def soot_liner(r, z0, rim):
    img = soot_liner_image()
    m = bpy.data.materials.get("M_BinSoot") or bpy.data.materials.new("M_BinSoot")
    m.use_nodes = True
    nt = m.node_tree
    p = C.principled(m)
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
        nt.nodes.remove(n)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], p.inputs["Alpha"])
    p.inputs["Roughness"].default_value = 1.0
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    else:
        m.blend_method = "BLEND"
    m.use_backface_culling = True
    segs = 40
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    rr = r - 0.0008          # just inside the wall
    zb, zt = INNER_FLOOR + 0.002, rim - 0.003
    lo = [bm.verts.new((BIN_C.x + math.cos(2 * math.pi * k / segs) * rr,
                        BIN_C.y + math.sin(2 * math.pi * k / segs) * rr, zb)) for k in range(segs)]
    hi = [bm.verts.new((v.co.x, v.co.y, zt)) for v in lo]
    for k in range(segs):
        k2 = (k + 1) % segs
        # winding: normal points inwards (seen from inside the bin)
        f = bm.faces.new((lo[k], hi[k], hi[k2], lo[k2]))
        if (f.calc_center_median().to_2d() - BIN_C).dot(f.normal.to_2d()) > 0:
            f.normal_flip()
        for loop in f.loops:
            ang = math.atan2(loop.vert.co.y - BIN_C.y, loop.vert.co.x - BIN_C.x)
            u = (ang / (2 * math.pi)) % 1.0
            if loop.vert in (lo[k2], hi[k2]) and k2 == 0:
                u = 1.0
            loop[uv].uv = (u * 4, (loop.vert.co.z - zb) / (zt - zb))
    # floor disc (opaque, own material): normal up
    fl = [bm.verts.new((BIN_C.x + math.cos(2 * math.pi * k / segs) * rr,
                        BIN_C.y + math.sin(2 * math.pi * k / segs) * rr, INNER_FLOOR + 0.002)) for k in range(segs)]
    f = bm.faces.new(fl)
    if f.normal.z < 0:
        f.normal_flip()
    f.material_index = 1
    for loop in f.loops:
        loop[uv].uv = (0.5, 0.0)
    floor = material("M_BinSootFloor", (0.018, 0.016, 0.014), 1.0)
    link("TrashFire_Soot_Inside", bm, [m, floor])


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name in NAMES]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name in NAMES and m.users == 0]:
        bpy.data.meshes.remove(me)
    r, floor, rim = bin_dims()
    C.log("bin inner r", round(r, 3), "floor", round(floor, 3), "rim", round(rim, 3))
    char_remains(r, floor)
    soot_liner(r, floor, rim)
    C.save_master()
    C.export_gltf()


main()
