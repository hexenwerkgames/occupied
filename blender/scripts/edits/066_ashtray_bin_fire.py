"""
Edit 066: fire in the bin.
- Ashtray (steel, on the pre-wall shelf right of the vent axis) with Ashtray_Butt_<k> cigarette butts and an ash
  heap (Ashtray_Ash), all interactable 'ashtray'. Ashtray_Lighter: disposable lighter lying across the butts
  (interactable 'ashtray', taken -> hidden; render_icons builds the 'lighter' icon from it).
- TrashFire_Fuel: a few crumpled paper towels low in the bin (the paper of TrashBin_Contents, 6 cm lower) -
  what the player stuffs in. TrashFire_Char: the same heap burnt down, black and sunk. Both interactable
  'trash_bin', initially hidden.
- TrashFire_Soot_W / _S: soot plume on the two walls of the bin's corner (alpha texture, blended), hidden.
- Use_LighterBin: the lighter held over the bin rim (flash visual when lighting it), hidden.
Idempotent: removes and rebuilds its own objects.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/066_ashtray_bin_fire.py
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

PREFIXES = ("Ashtray", "TrashFire_", "Use_LighterBin")
SHELF_Z = 1.22
ASHTRAY_AT = Vector((1.0, 1.2, SHELF_Z))
BIN_C = Vector((0.18, 0.18))
FUEL_DROP = 0.06


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    return m


def link(o, interactable=None, hidden=False):
    bpy.data.collections["Props"].objects.link(o)
    if interactable:
        o["interactable"] = interactable
    if hidden:
        o["initially_hidden"] = True
    return o


def mesh_obj(name, bm, mats, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    return bpy.data.objects.new(name, me)


def revolve(bm, profile, segs, mat_index=0):
    """Surface of revolution about z from (r, z) pairs (r = 0 closes at the axis)."""
    rings = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        rings.append([bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r, z in profile])
    for i in range(segs):
        a, b = rings[i], rings[(i + 1) % segs]
        for k in range(len(profile) - 1):
            if profile[k][0] == 0 and profile[k + 1][0] == 0:
                continue
            if profile[k][0] == 0:
                f = bm.faces.new((a[k], a[k + 1], b[k + 1]))
            elif profile[k + 1][0] == 0:
                f = bm.faces.new((a[k], a[k + 1], b[k]))
            else:
                f = bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
            f.material_index = mat_index
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


# --- ashtray ---------------------------------------------------------------------------------------------

def ashtray(steel):
    bm = bmesh.new()
    # outer wall, rolled rim, inner wall down to the floor (0 = shelf top)
    prof = [(0.0, 0.0), (0.046, 0.0), (0.05, 0.003), (0.054, 0.019), (0.056, 0.022), (0.053, 0.0235),
            (0.05, 0.021), (0.044, 0.006), (0.04, 0.004), (0.0, 0.004)]
    revolve(bm, list(reversed(prof)), 48)
    o = mesh_obj("Ashtray", bm, [steel])
    o.location = ASHTRAY_AT
    return link(o, "ashtray")


def butt(name, rnd, filt, paper, ash):
    bm = bmesh.new()
    length = rnd.uniform(0.018, 0.03)
    r = 0.0038
    # filter (orange-brown), paper, charred end
    for z0, z1, mi in ((0.0, 0.021, 0), (0.021, length, 1)):
        if z1 <= z0:
            continue
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r, radius2=r, depth=z1 - z0)
        for v in res["verts"]:
            v.co.z += (z0 + z1) / 2
            for f in v.link_faces:
                f.material_index = mi
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r * 0.95, radius2=r * 0.7, depth=0.0025)
    for v in res["verts"]:
        v.co.z += max(length, 0.021) + 0.00125
        for f in v.link_faces:
            f.material_index = 2
    # crushed: the burnt end is bent over
    for v in bm.verts:
        if v.co.z > 0.016:
            t = v.co.z - 0.016
            v.co.x += t * t * rnd.uniform(6, 14)
    o = mesh_obj(name, bm, [filt, paper, ash])
    return o


def ashtray_contents(rnd):
    filt = material("M_CigFilter", (0.78, 0.5, 0.24), 0.75)
    paper = material("M_CigPaper", (0.9, 0.88, 0.84), 0.8)
    ash = material("M_Ash", (0.33, 0.32, 0.31), 1.0)
    floor_z = ASHTRAY_AT.z + 0.004
    # ash heap
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=0.03)
    for v in bm.verts:
        v.co.z = max(v.co.z, 0.0) * 0.22
        v.co.x += rnd.uniform(-0.001, 0.001)
        v.co.y += rnd.uniform(-0.001, 0.001)
    o = mesh_obj("Ashtray_Ash", bm, [ash])
    o.location = Vector((ASHTRAY_AT.x, ASHTRAY_AT.y, floor_z - 0.0005))
    link(o, "ashtray")
    for k in range(9):
        b = butt(f"Ashtray_Butt_{k}", rnd, filt, paper, ash)
        a = rnd.uniform(0, 2 * math.pi)
        rr = rnd.uniform(0.005, 0.03)
        lie = rnd.uniform(1.2, 1.5)               # mostly lying, a few propped up
        b.matrix_world = (Matrix.Translation((ASHTRAY_AT.x + math.cos(a) * rr, ASHTRAY_AT.y + math.sin(a) * rr,
                                              floor_z + 0.004 + 0.003 * (k % 3)))
                          @ Matrix.Rotation(rnd.uniform(0, 6.28), 4, "Z") @ Matrix.Rotation(lie, 4, "Y")
                          @ Matrix.Translation((0, 0, -0.012)))
        link(b, "ashtray")


def lighter_mesh(name):
    """Disposable lighter, standing on its base at the origin (z up, 8 cm tall)."""
    body_m = material("M_LighterPlastic", (0.78, 0.07, 0.05), 0.28)
    metal = bpy.data.materials["M_Chrome"]
    dark = bpy.data.materials["M_DrainDark"]

    def part(build, mat_index):
        pb = bmesh.new()
        build(pb)
        for f in pb.faces:
            f.material_index = mat_index
        me = bpy.data.meshes.new("tmp_lighter")
        pb.to_mesh(me)
        pb.free()
        return me

    def body(pb):
        res = bmesh.ops.create_cube(pb, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.025, v.co.y * 0.012, (v.co.z + 0.5) * 0.066))
        bmesh.ops.bevel(pb, geom=list(pb.edges), offset=0.0035, segments=3, affect="EDGES")

    def hood(pb):
        res = bmesh.ops.create_cube(pb, size=1.0)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.0235, v.co.y * 0.0112, 0.0655 + (v.co.z + 0.5) * 0.011))
        bmesh.ops.bevel(pb, geom=list(pb.edges), offset=0.0008, segments=1, affect="EDGES")

    def wheel(pb):
        # spark wheel on top of the hood, axis across the lighter (y), towards one end
        bmesh.ops.create_cone(pb, cap_ends=True, segments=16, radius1=0.0042, radius2=0.0042, depth=0.008,
                              matrix=Matrix.Translation((-0.005, 0, 0.0795)) @ Matrix.Rotation(math.pi / 2, 4, "X"))

    def lever(pb):
        # gas lever beside the wheel
        res = bmesh.ops.create_cube(pb, size=1.0)
        for v in res["verts"]:
            v.co = Vector((0.006 + v.co.x * 0.011, v.co.y * 0.009, 0.0775 + v.co.z * 0.003))

    bm = bmesh.new()
    for build, mi in ((body, 0), (hood, 1), (wheel, 2), (lever, 0)):
        me = part(build, mi)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    o = mesh_obj(name, bm, [body_m, metal, dark], smooth=False)
    return o


def lighters():
    lighter = lighter_mesh("Ashtray_Lighter")
    # lying across the butts, a little tilted
    lighter.matrix_world = (Matrix.Translation((ASHTRAY_AT.x - 0.004, ASHTRAY_AT.y - 0.006, ASHTRAY_AT.z + 0.02))
                            @ Matrix.Rotation(0.5, 4, "Z") @ Matrix.Rotation(math.radians(88), 4, "Y")
                            @ Matrix.Rotation(math.radians(8), 4, "X") @ Matrix.Translation((0, 0, -0.04)))
    link(lighter, "ashtray")
    C.smooth(lighter, 40)
    use = lighter_mesh("Use_LighterBin")
    # held over the bin rim, tipped towards the paper
    use.matrix_world = (Matrix.Translation((BIN_C.x + 0.07, BIN_C.y + 0.07, 0.43))
                        @ Matrix.Rotation(math.radians(-135), 4, "Z") @ Matrix.Rotation(math.radians(30), 4, "Y"))
    link(use, None, hidden=True)
    C.smooth(use, 40)


# --- bin fuel and remains --------------------------------------------------------------------------------

def paper_from_contents():
    src = C.obj("TrashBin_Contents")
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    me.transform(src.matrix_world)
    keep = {i for i, m in enumerate(me.materials) if m and m.name == "M_CrumpledPaper"}
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    bpy.data.meshes.remove(me)
    return bm


def fuel_and_char():
    paper = bpy.data.materials["M_CrumpledPaper"]
    charred = material("M_Charred", (0.025, 0.022, 0.02), 0.92)
    bm = paper_from_contents()
    zmin = min(v.co.z for v in bm.verts)
    for v in bm.verts:
        v.co.z -= FUEL_DROP
    fuel = mesh_obj("TrashFire_Fuel", bm.copy(), [paper])
    link(fuel, "trash_bin", hidden=True)
    base = zmin - FUEL_DROP
    rnd = random.Random(66)
    for v in bm.verts:
        v.co.z = base + (v.co.z - base) * 0.45 + rnd.uniform(-0.002, 0.002)
    char = mesh_obj("TrashFire_Char", bm, [charred])
    link(char, "trash_bin", hidden=True)
    C.log("fuel top", round(max(v.co.z for v in fuel.data.vertices), 3))


def soot_image():
    name = "T_SootPlume"
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    w, h = 64, 128
    img = bpy.data.images.new(name, w, h, alpha=True)
    rnd = random.Random(7)
    px = []
    for j in range(h):
        y = j / (h - 1)                      # 0 bottom .. 1 top
        width = 0.18 + 0.32 * y               # plume widens upward
        for i in range(w):
            x = (i / (w - 1) - 0.5) / width
            a = math.exp(-x * x * 2.2) * (1 - y) ** 0.9 * min(1.0, y * 6) * 0.85
            a *= 0.85 + 0.15 * rnd.random()
            px += [0.02, 0.018, 0.016, max(0.0, min(1.0, a))]
    img.pixels = px
    img.pack()
    return img


def soot():
    img = soot_image()
    m = bpy.data.materials.get("M_Soot") or bpy.data.materials.new("M_Soot")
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
    z0, z1, half = 0.33, 1.75, 0.3
    for tag, corners in (("W", [(0.0006, BIN_C.y - half, z0), (0.0006, BIN_C.y + half, z0),
                                (0.0006, BIN_C.y + half, z1), (0.0006, BIN_C.y - half, z1)]),
                         ("S", [(BIN_C.x + half, 0.0006, z0), (BIN_C.x - half, 0.0006, z0),
                                (BIN_C.x - half, 0.0006, z1), (BIN_C.x + half, 0.0006, z1)])):
        me = bpy.data.meshes.new("TrashFire_Soot_" + tag)
        me.from_pydata(corners, [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new()
        for li, (u, v) in zip(range(4), ((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[li].uv = (u, v)
        me.materials.append(m)
        o = bpy.data.objects.new("TrashFire_Soot_" + tag, me)
        link(o, None, hidden=True)


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIXES)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIXES) and m.users == 0]:
        bpy.data.meshes.remove(me)
    rnd = random.Random(66)
    ashtray(bpy.data.materials["M_BrushedSteel"])
    ashtray_contents(rnd)
    lighters()
    fuel_and_char()
    soot()
    C.save_master()
    C.export_gltf()


main()
