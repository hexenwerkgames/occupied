"""
Edit 052: the cracks in the lamp diffuser looked organic (random walk, slight turn every 5 mm). The diffuser
breaks like glass: straight radial cracks with a few hard kinks and sharp-angled side branches, connected by
angular concentric cracks (spider web: each ring segment is pulled in towards the hit point at its middle).
- LampBreak_Cracks: rebuilt (same name, parent Lamp_Panel, material, initially_hidden, interactable).
  Hole, chips, falling fragments and the animation of edit 028 stay untouched.
Idempotent: rebuilds the crack mesh every run.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/052_lamp_glass_cracks.py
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

HIT = Vector((0.57, 0.46, 0))       # as edit 028
PANEL = ((0.36, 0.21), (0.94, 0.79))
RADIALS = 10
RINGS = (0.045, 0.08, 0.125)        # radius of the concentric cracks (m from the hit)


def inside(p):
    (x0, y0), (x1, y1) = PANEL
    return x0 + 0.004 < p.x < x1 - 0.004 and y0 + 0.004 < p.y < y1 - 0.004


def radial(rnd, a):
    """Straight pieces with hard kinks, from the hole edge outwards; list of points."""
    d = Vector((math.cos(a), math.sin(a), 0))
    p = HIT + d * 0.022
    pts = [p.copy()]
    rest = rnd.uniform(0.13, 0.34)
    while rest > 0:
        seg = min(rest, rnd.uniform(0.018, 0.055))
        q = p + d * seg
        if not inside(q):
            break
        pts.append(q)
        p = q
        rest -= seg
        d = (Matrix.Rotation(rnd.choice((-1, 1)) * rnd.uniform(0.1, 0.45), 3, "Z") @ d).normalized()
    return pts


def at_radius(pts, r):
    """Point on the polyline at distance r from the hit (None if it ends before)."""
    for a, b in zip(pts, pts[1:]):
        ra, rb = (a - HIT).length, (b - HIT).length
        if ra <= r <= rb:
            t = (r - ra) / max(rb - ra, 1e-6)
            return a.lerp(b, t)
    return None


def ribbon(bm, a, b, w, z):
    d = (b - a)
    if d.length < 1e-5:
        return
    d.normalize()
    s = Vector((-d.y, d.x, 0)) * (w / 2)
    # a little past both ends: kinks close without gaps
    a2, b2 = a - d * (w / 2), b + d * (w / 2)
    vs = [bm.verts.new((v.x, v.y, z)) for v in (a2 + s, b2 + s, b2 - s, a2 - s)]
    f = bm.faces.new(vs)
    if f.normal.z > 0:
        f.normal_flip()     # seen from below


def main():
    C.open_master()
    rnd = random.Random(52)
    panel = C.obj("Lamp_Panel")
    cracks = C.obj("LampBreak_Cracks")
    bottom = min((panel.matrix_world @ v.co).z for v in panel.data.vertices)
    z = bottom - 0.0009     # clear of the diffuser: no z-fighting from afar

    bm = bmesh.new()
    lines = []
    for i in range(RADIALS):
        a = 2 * math.pi * i / RADIALS + rnd.uniform(-0.25, 0.25)
        pts = radial(rnd, a)
        lines.append(pts)
        n = len(pts) - 1
        for k, (p, q) in enumerate(zip(pts, pts[1:])):
            ribbon(bm, p, q, 0.0026 - 0.0010 * k / max(n, 1), z)
            # sharp side branch now and then: short, straight, splits off at a steep angle
            if k > 0 and rnd.random() < 0.3:
                d = (q - p).normalized()
                bd = (Matrix.Rotation(rnd.choice((-1, 1)) * rnd.uniform(0.45, 0.9), 3, "Z") @ d).normalized()
                e = p + bd * rnd.uniform(0.015, 0.04)
                if inside(e):
                    mid = p.lerp(e, rnd.uniform(0.4, 0.7))
                    mid += Vector((-bd.y, bd.x, 0)) * rnd.uniform(-0.004, 0.004)
                    ribbon(bm, p, mid, 0.0015, z)
                    ribbon(bm, mid, e, 0.0012, z)

    # concentric cracks between neighbouring radials, bent in at the middle (two straight pieces)
    for r in RINGS:
        for i in range(RADIALS):
            if rnd.random() < 0.3 + 0.15 * RINGS.index(r):
                continue
            a = at_radius(lines[i], r * rnd.uniform(0.9, 1.1))
            b = at_radius(lines[(i + 1) % RADIALS], r * rnd.uniform(0.9, 1.1))
            if a is None or b is None:
                continue
            mid = a.lerp(b, rnd.uniform(0.4, 0.6))
            mid = HIT + (mid - HIT) * rnd.uniform(0.8, 0.92)
            if inside(mid):
                ribbon(bm, a, mid, 0.0014, z)
                ribbon(bm, mid, b, 0.0014, z)

    me = bpy.data.meshes.new("LampBreak_Cracks")
    bm.to_mesh(me)
    bm.free()
    for m in cracks.data.materials:
        me.materials.append(m)
    me.transform(panel.matrix_world.inverted())     # world -> panel-local (parent), as edit 028
    old = cracks.data
    cracks.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    C.log("cracks faces", len(me.polygons))
    C.save_master()
    C.export_gltf()


main()
