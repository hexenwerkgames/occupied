"""
Edit 065: the toilet brush is filthy (edit 026) - poking it into the vent shaft smears the shaft.
- VentMuck_Wall_<side>: brush strokes on each inner wall of Vent_Hole (edit 055): bands of bristle streaks
  pushed up into the shaft and dragged back, slightly slanted, with gaps, clumps at the stroke ends.
- VentMuck_Drip_<k>: blobs of muck hanging from the bottom edge of the shaft walls, at the ceiling.
Material M_VentMuck: darker and wetter than M_BrushMuck (edit 026). 0.4 mm in front of the walls.
Everything is initially_hidden, interactable 'vent_grille'; the runtime shows VentMuck_* with vent_dirt=smeared.
Idempotent: removes and rebuilds its own objects.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/065_vent_muck.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

PREFIX = "VentMuck_"
INSET = 0.001
X0, X1, Y0, Y1 = 0.54 + INSET, 0.76 - INSET, 0.94 + INSET, 1.16 - INSET   # shaft walls (edit 055)
Z0, Z1 = 2.4, 2.64
LIFT = 0.0004
# wall: (point on wall, inward normal, horizontal tangent, tangent range)
WALLS = {
    "W": (Vector((X0, 0, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)), (Y0, Y1)),
    "E": (Vector((X1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), (Y0, Y1)),
    "S": (Vector((0, Y0, 0)), Vector((0, 1, 0)), Vector((1, 0, 0)), (X0, X1)),
    "N": (Vector((0, Y1, 0)), Vector((0, -1, 0)), Vector((1, 0, 0)), (X0, X1)),
}


def material():
    m = bpy.data.materials.get("M_VentMuck") or bpy.data.materials.new("M_VentMuck")
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (0.13, 0.085, 0.035, 1.0)
    p.inputs["Roughness"].default_value = 0.32
    return m


def wall_point(wall, s, z):
    base, n, t, _ = WALLS[wall]
    p = Vector((base.x if n.x else 0, base.y if n.y else 0, z))
    return p + t * s + n * LIFT


def ribbon(bm, pts, widths, wall):
    _, n, t, _ = WALLS[wall]
    prev = None
    for i, (s, z) in enumerate(pts):
        if i + 1 < len(pts):
            d = Vector((pts[i + 1][0] - s, pts[i + 1][1] - z))
        side = Vector((-d.y, d.x)).normalized() * widths[i] / 2
        a = bm.verts.new(wall_point(wall, s + side.x, z + side.y))
        b = bm.verts.new(wall_point(wall, s - side.x, z - side.y))
        if prev:
            f = bm.faces.new((prev[0], prev[1], b, a))
            if f.normal.dot(n) < 0:
                f.normal_flip()
        prev = (a, b)


def blob(bm, wall, s, z, r, rnd, count=10, stretch=1.0):
    _, n, _, _ = WALLS[wall]
    vs = []
    for k in range(count):
        a = 2 * math.pi * k / count
        rr = r * rnd.uniform(0.7, 1.15)
        vs.append(bm.verts.new(wall_point(wall, s + math.cos(a) * rr, z + math.sin(a) * rr * stretch)))
    f = bm.faces.new(vs)
    if f.normal.dot(n) < 0:
        f.normal_flip()


def stroke(bm, wall, rnd):
    lo, hi = WALLS[wall][3]
    width = rnd.uniform(0.035, 0.075)
    s0 = rnd.uniform(lo + width / 2 + 0.003, hi - width / 2 - 0.003)
    z0 = rnd.uniform(Z0 + 0.003, Z0 + 0.05)
    length = rnd.uniform(0.12, 0.23)
    slant = rnd.uniform(-0.35, 0.35)
    # smeared underlay: the muck pressed flat by the bristles, broken into a few patches along the band
    u = rnd.uniform(0.0, 0.15)
    while u < 0.9:
        u1 = min(1.0, u + rnd.uniform(0.15, 0.4))
        pts, ws = [], []
        for k in range(9):
            uu = u + (u1 - u) * k / 8
            s = s0 + slant * uu * length + rnd.uniform(-0.003, 0.003)
            pts.append((min(max(s, lo + 0.004), hi - 0.004), min(Z1 - 0.004, z0 + uu * length)))
            ws.append(width * rnd.uniform(0.45, 0.85) * (1.0 - 0.7 * abs(2 * (k / 8) - 1) ** 2))
        ribbon(bm, pts, ws, wall)
        u = u1 + rnd.uniform(0.04, 0.15)
    for _ in range(rnd.randint(12, 20)):          # bristle streaks across the band
        off = rnd.uniform(-width / 2, width / 2)
        u0, u1 = rnd.uniform(0, 0.35), rnd.uniform(0.55, 1.0)
        n = 14
        pts, ws = [], []
        wob = rnd.uniform(0, 6)
        for k in range(n + 1):
            u = u0 + (u1 - u0) * k / n
            z = min(Z1 - 0.004, z0 + u * length)
            s = s0 + off + slant * u * length + 0.002 * math.sin(wob + u * 9)
            s = min(max(s, lo + 0.002), hi - 0.002)
            pts.append((s, z))
            ws.append(rnd.uniform(0.0018, 0.005) * (1.0 - 0.6 * abs(2 * (k / n) - 1) ** 3))
        ribbon(bm, pts, ws, wall)
    # clumps where the bristles were pressed hardest (stroke ends)
    for end in (0.0, 1.0):
        for _ in range(rnd.randint(1, 3)):
            s = s0 + slant * end * length + rnd.uniform(-width / 2, width / 2)
            z = min(Z1 - 0.01, z0 + end * length + rnd.uniform(-0.006, 0.006))
            blob(bm, wall, min(max(s, lo + 0.006), hi - 0.006), max(z, Z0 + 0.005), rnd.uniform(0.003, 0.008), rnd)


def drip(name, wall, s, rnd, mat):
    """Hanging drop at the lower edge of a wall: a stretched blob on the wall plus a tear below it."""
    bm = bmesh.new()
    r = rnd.uniform(0.003, 0.006)
    blob(bm, wall, s, Z0 + r * 1.2, r, rnd, 12, stretch=1.6)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # a small teardrop hanging below the ceiling edge (UV sphere, squashed)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r * 0.8)
    for v in bm.verts:
        v.co.z *= 1.7
    _, n, _, _ = WALLS[wall]
    c = wall_point(wall, s, Z0 - r * 0.9) + n * r * 0.7
    for v in bm.verts:
        v.co += c
    tmp = bpy.data.meshes.new(name + "_t")
    bm.to_mesh(tmp)
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.from_mesh(tmp)
    bm.to_mesh(me)
    bm.free()
    bpy.data.meshes.remove(tmp)
    return finish(name, me, mat)


def finish(name, me, mat):
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    o["interactable"] = "vent_grille"
    return o


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIX)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIX) and m.users == 0]:
        bpy.data.meshes.remove(me)
    rnd = random.Random(65)
    mat = material()
    for wall in WALLS:
        bm = bmesh.new()
        for _ in range(rnd.randint(7, 10)):
            stroke(bm, wall, rnd)
        lo, hi = WALLS[wall][3]
        for _ in range(rnd.randint(8, 14)):       # flung blobs between the strokes
            blob(bm, wall, rnd.uniform(lo + 0.01, hi - 0.01), rnd.uniform(Z0 + 0.01, Z1 - 0.015),
                 rnd.uniform(0.003, 0.012), rnd, 11)
        me = bpy.data.meshes.new(PREFIX + "Wall_" + wall)
        bm.to_mesh(me)
        bm.free()
        o = finish(PREFIX + "Wall_" + wall, me, mat)
        C.log(o.name, "faces", len(me.polygons))
    k = 0
    for wall in ("S", "W", "E", "N", "S"):
        lo, hi = WALLS[wall][3]
        drip(f"{PREFIX}Drip_{k}", wall, rnd.uniform(lo + 0.02, hi - 0.02), rnd, mat)
        k += 1
    C.save_master()
    C.export_gltf()


main()
