"""
Edit 067: a wall socket above the sink, beside the mirror (east wall x = 1.3, facing west).
- Socket (plate, white plastic) with Socket_Insert (recessed round insert), Socket_Holes (two contact holes),
  Socket_Clips (earthing clips) - all interactable 'socket'. Centre at y 0.8, z 1.1: the flood reaches its
  lower edge at about 1.06 m.
- Socket_Scorch: black burn marks round the holes and a soot streak up the wall (after the short circuit).
- Socket_Paper: a wad of paper stuffed against the socket.
- Use_ClipSocket: the paperclip bent straight, poked into one hole (flash visual).
The hidden ones are initially_hidden. Idempotent: removes and rebuilds its own objects.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/067_socket.py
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

PREFIXES = ("Socket", "Use_ClipSocket")
WALL_X = 1.3
CY, CZ = 0.8, 1.1
HALF = 0.04
PLATE_T = 0.009
FRONT = WALL_X - PLATE_T
INSERT_R = 0.021
INSERT_X = FRONT + 0.004          # insert face, recessed 4 mm
HOLE_DY = 0.0095


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    return m


def finish(name, bm, mats, interactable=None, hidden=False, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    if interactable:
        o["interactable"] = interactable
    if hidden:
        o["initially_hidden"] = True
    return o


def disc_x(bm, x, cy, cz, r, segs, facing=-1):
    """Flat disc in the plane x, facing -x (towards the room) by default."""
    vs = [bm.verts.new((x, cy + math.cos(2 * math.pi * i / segs) * r, cz + math.sin(2 * math.pi * i / segs) * r))
          for i in range(segs)]
    f = bm.faces.new(vs)
    if (f.normal.x > 0) == (facing < 0):
        f.normal_flip()
    return f


def plate(white):
    bm = bmesh.new()
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res["verts"]:
        v.co = Vector((WALL_X - PLATE_T / 2 + v.co.x * PLATE_T, CY + v.co.y * 2 * HALF, CZ + v.co.z * 2 * HALF))
    front = [e for e in bm.edges if all(abs(v.co.x - FRONT) < 1e-6 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=front, offset=0.004, segments=4, affect="EDGES")
    o = finish("Socket", bm, [white], "socket")
    # round opening for the recessed insert (boolean, applied)
    cb = bmesh.new()
    bmesh.ops.create_cone(cb, cap_ends=True, segments=40, radius1=INSERT_R, radius2=INSERT_R, depth=0.02,
                          matrix=Matrix.Translation((FRONT, CY, CZ)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    cme = bpy.data.meshes.new("Socket_Cutter")
    cb.to_mesh(cme)
    cb.free()
    cutter = bpy.data.objects.new("Socket_Cutter", cme)
    bpy.context.scene.collection.objects.link(cutter)
    mod = o.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.remove(mod)
    old = o.data
    o.data = me
    me.name = "Socket"
    bpy.data.meshes.remove(old)
    bpy.data.objects.remove(cutter, do_unlink=True)
    bpy.data.meshes.remove(cme)
    return o


def insert(white, dark, metal):
    bm = bmesh.new()
    # insert face (recessed disc) and the short cylinder wall from the plate front to it
    segs = 40
    ring_f, ring_b = [], []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        y, z = CY + math.cos(a) * INSERT_R, CZ + math.sin(a) * INSERT_R
        ring_f.append(bm.verts.new((FRONT - 0.0003, y, z)))
        ring_b.append(bm.verts.new((INSERT_X, y, z)))
    for i in range(segs):
        j = (i + 1) % segs
        f = bm.faces.new((ring_f[i], ring_f[j], ring_b[j], ring_b[i]))
        f.material_index = 0
    face = bm.faces.new(list(reversed(ring_b)))
    if face.normal.x > 0:
        face.normal_flip()
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f is not face])
    # the cylinder wall must face inward (seen from the room)
    for f in bm.faces:
        if f is not face:
            c = f.calc_center_median()
            if (Vector((0, c.y - CY, c.z - CZ))).dot(f.normal) > 0:
                f.normal_flip()
    o = finish("Socket_Insert", bm, [white], "socket")

    bm = bmesh.new()
    for dy in (-HOLE_DY, HOLE_DY):
        disc_x(bm, INSERT_X - 0.0002, CY + dy, CZ, 0.0024, 16)
    finish("Socket_Holes", bm, [dark], "socket")

    bm = bmesh.new()
    for dz in (-1, 1):
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res["verts"]:
            v.co = Vector((INSERT_X - 0.002 + v.co.x * 0.004, CY + v.co.y * 0.008, CZ + dz * (INSERT_R - 0.002) + v.co.z * 0.003))
    finish("Socket_Clips", bm, [metal], "socket")
    return o


def scorch(rnd):
    m = material("M_Scorch", (0.02, 0.018, 0.016), 0.95)
    bm = bmesh.new()

    def blob(cy, cz, r, n, stretch=1.0, x=FRONT - 0.0006):
        vs = []
        for i in range(n):
            a = 2 * math.pi * i / n
            rr = r * rnd.uniform(0.55, 1.2)
            vs.append(bm.verts.new((x, cy + math.cos(a) * rr, cz + math.sin(a) * rr * stretch)))
        f = bm.faces.new(vs)
        if f.normal.x > 0:
            f.normal_flip()

    for dy in (-HOLE_DY, HOLE_DY):
        blob(CY + dy, CZ + 0.002, 0.0065, 14, 1.3, x=INSERT_X - 0.0004)
    blob(CY, CZ + 0.012, 0.012, 16, 1.6, x=INSERT_X - 0.0005)
    o = finish("Socket_Scorch", bm, [m], "socket", hidden=True)
    soot_plume(o)


def soot_plume(parent_scorch):
    """Soft soot plume (M_Soot / T_SootPlume from edit 066) up the plate and the wall above it.
    Two quads: one on the plate front, one on the wall (its lower part hides behind the plate).
    A second material slot on Socket_Scorch, so it shows and hides with the burn marks."""
    soot = bpy.data.materials["M_Soot"]
    z0, z1, half = CZ - 0.012, CZ + 0.22, 0.07
    v_plate = (CZ + HALF - z0) / (z1 - z0)
    me = parent_scorch.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for x, zt, vt in ((FRONT - 0.0008, CZ + HALF - 0.001, v_plate), (WALL_X - 0.0006, z1, 1.0)):
        vs = [bm.verts.new((x, CY + half, z0)), bm.verts.new((x, CY - half, z0)),
              bm.verts.new((x, CY - half, zt)), bm.verts.new((x, CY + half, zt))]
        f = bm.faces.new(vs)
        if f.normal.x > 0:
            f.normal_flip()
        f.material_index = 1
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = ((CY + half - co.y) / (2 * half), (co.z - z0) / (z1 - z0))
    bm.to_mesh(me)
    bm.free()
    me.materials.append(soot)


def paper_wad(rnd):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.02)
    for v in bm.verts:
        v.co *= rnd.uniform(0.75, 1.15)
        v.co.x *= 0.7
    bmesh.ops.translate(bm, verts=bm.verts, vec=(FRONT - 0.012, CY, CZ))
    finish("Socket_Paper", bm, [bpy.data.materials["M_CrumpledPaper"]], "socket", hidden=True)


def clip_prop():
    """Paperclip bent straight with the inner loop left: poked into the right-hand hole."""
    r = 0.00045
    pts = [Vector((INSERT_X + 0.008, CY + HOLE_DY, CZ)), Vector((FRONT - 0.04, CY + HOLE_DY, CZ))]
    # loop at the outer end
    c = Vector((FRONT - 0.047, CY + HOLE_DY + 0.004, CZ))
    for i in range(1, 15):
        a = -math.pi / 2 + i * math.pi * 2 / 14 * 0.9
        pts.append(c + Vector((math.cos(a) * 0.007, math.sin(a) * 0.004 + 0.0, 0)))
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized()
        w = d.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(t) + w * math.sin(t)) * r)
                      for t in [2 * math.pi * k / 8 for k in range(8)]])
    for a, b in zip(rings, rings[1:]):
        for k in range(8):
            bm.faces.new((a[k], a[(k + 1) % 8], b[(k + 1) % 8], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    finish("Use_ClipSocket", bm, [bpy.data.materials["M_Chrome"]], hidden=True, smooth=True)


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIXES)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIXES) and m.users == 0]:
        bpy.data.meshes.remove(me)
    rnd = random.Random(67)
    white = bpy.data.materials["M_PlasticWhite"]
    plate(white)
    insert(white, bpy.data.materials["M_DrainDark"], bpy.data.materials["M_Chrome"])
    scorch(rnd)
    paper_wad(rnd)
    clip_prop()
    C.save_master()
    C.export_gltf()


main()
