"""
Edit 039: the sink is rebuilt procedurally with a squarer basin (rounded rectangle instead of an ellipse, to
match the rectangular outer shape) and a rounded edge between basin and rim top (it was a hard edge; a bevel
on the old mesh clamped to nothing because of a wall ring 0.8 mm under the edge).
- Outer body: the same box as before (x 0.95..1.30, y 0.20..0.65, z 0.70..0.85, edges rounded 25 mm).
- Basin: the old basin's height profile (sampled from the original mesh, so resting mirror shards still lie
  on it) with the old elliptic sections pushed out to superellipses with the same half axes (exponent
  N_FRONT at the front corners, N_BACK at the tap side); the middle (drain, lower walls where shards rest)
  stays: the change fades in between RHO_KEEP and RHO_FULL.
- Lip: quarter round of LIP_R from the basin wall onto the rim top.
The result goes into mesh 'Sink_pre019' (the intact sink every later edit starts from).
Idempotent: the original is kept as mesh 'Sink_pre039' (fake user); the profile is always read from it.

Run once, then re-run 019 (Sink, chunk and cracks are rebuilt from Sink_pre019) and 023 (sink break):
  blender -b --factory-startup --python blender/scripts/edits/039_sink_basin_square.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

CENTRE = Vector((1.105, 0.425))   # basin centre (world plan)
HALF = (0.1187, 0.1682)           # half axes of the old elliptic basin at the rim (x, y)
BOX_C, BOX_HALF = Vector((1.125, 0.425)), (0.175, 0.225)
Z_BOT, Z_TOP, BOX_R = 0.70, 0.85, 0.025
N_FRONT, N_BACK = 6.0, 3.4        # superellipse exponents (2 = old ellipse); back = towards the wall (+x)
RHO_KEEP = 0.50                   # inside this (normalized) radius nothing moves
RHO_FULL = 0.95                   # from here on the full squarer shape
LIP_R, LIP_SEG = 0.012, 8         # rounding of the edge between basin wall and rim top
N = 256                           # points around


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def square_factor(u, v):
    """Radial factor that takes the ellipse of radius rho to the superellipse of radius rho."""
    h = math.hypot(u, v)
    c, s = abs(u) / h, abs(v) / h
    w = 0.5 + 0.5 * (u / h)                         # 0 at the front, 1 at the wall
    n = N_FRONT + (N_BACK - N_FRONT) * smoothstep(0.0, 1.0, w)
    return 1.0 / (c ** n + s ** n) ** (1.0 / n)


def basin_point(t, rho, z):
    """Point of the squarer basin: old ellipse direction t, old normalized radius rho, height z."""
    u, v = math.cos(t) * rho, math.sin(t) * rho
    k = 1.0 + (square_factor(math.cos(t), math.sin(t)) - 1.0) * smoothstep(RHO_KEEP, RHO_FULL, rho)
    return Vector((CENTRE.x + HALF[0] * u * k, CENTRE.y + HALF[1] * v * k, z))


def profile(src, mw):
    """[(z, rho)] of the original basin rings, top (rho ~ 1) to bottom."""
    bins = {}
    for vert in src.vertices:
        p = mw @ vert.co
        rho = math.hypot((p.x - CENTRE.x) / HALF[0], (p.y - CENTRE.y) / HALF[1])
        if p.z < Z_TOP - 0.0005 and rho < 1.02 and p.z > 0.745:
            bins.setdefault(round(p.z, 4), []).append(rho)
    rings = sorted(((z, sum(r) / len(r)) for z, r in bins.items() if len(r) >= 24), reverse=True)
    return [(Z_TOP, 1.0)] + rings


def rho_at(prof, z):
    for (z0, r0), (z1, r1) in zip(prof, prof[1:]):
        if z1 <= z <= z0:
            return r1 + (r0 - r1) * (z - z1) / max(z0 - z1, 1e-9)
    return prof[-1][1]


def box_sdf(p):
    qx = abs(p.x - BOX_C.x) - (BOX_HALF[0] - BOX_R)
    qy = abs(p.y - BOX_C.y) - (BOX_HALF[1] - BOX_R)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - BOX_R


def box_ray(d, inset):
    """Point where the ray from CENTRE in direction d meets the box outline moved inward by inset."""
    lo, hi = 0.0, 0.6
    for _ in range(40):
        m = (lo + hi) / 2
        if box_sdf(CENTRE + d * m) < -inset:
            lo = m
        else:
            hi = m
    return CENTRE + d * lo


def quarter(h, r):
    return r - math.sqrt(max(0.0, r * r - (r - h) ** 2)) if h < r else 0.0


def build(prof):
    ts = [2 * math.pi * i / N for i in range(N)]
    top = [basin_point(t, 1.0, Z_TOP) for t in ts]
    dirs = [(q.xy - CENTRE).normalized() for q in top]
    rings = []
    # outer body, bottom to top (inset by the rounded bottom / top edges)
    zs = [Z_BOT + BOX_R * (1 - math.cos(math.pi / 2 * k / 6)) for k in range(7)]
    zs += [Z_TOP - BOX_R * math.cos(math.pi / 2 * k / 6) for k in range(7)]
    for z in zs:
        inset = quarter(z - Z_BOT, BOX_R) + quarter(Z_TOP - z, BOX_R)
        rings.append([box_ray(d, inset).to_3d() + Vector((0, 0, z)) for d in dirs])
    # lip radius per point: where the rim is narrow (front) it may not reach past the rounded outer edge
    outer = rings[-1]
    radii = [min(LIP_R, 0.55 * ((o.xy - q.xy).length)) for o, q in zip(outer, top)]
    lip_out = [Vector((q.x, q.y, Z_TOP)) + (d * r).to_3d() for q, d, r in zip(top, dirs, radii)]
    wall = [basin_point(t, rho_at(prof, Z_TOP - r), Z_TOP - r) for t, r in zip(ts, radii)]
    # rim top: from the outer edge to the start of the lip
    for k in (1, 2, 3):
        rings.append([a.lerp(b, k / 4) for a, b in zip(outer, lip_out)])
    # lip: quarter round from the rim top down onto the wall
    for k in range(LIP_SEG + 1):
        phi = math.pi / 2 * k / LIP_SEG                 # 0 = on the rim top, 90 deg = on the wall
        f = 1 - math.sin(phi)
        rings.append([Vector((w.x + (o.x - w.x) * f, w.y + (o.y - w.y) * f, w.z + r * math.cos(phi)))
                      for o, w, r in zip(lip_out, wall, radii)])
    z_w = Z_TOP - LIP_R
    # basin: the original rings below the lip
    for z, rho in prof:
        if z < z_w - 0.003:
            rings.append([basin_point(t, rho, z) for t in ts])
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(N):
            bm.faces.new((a[i], a[(i + 1) % N], b[(i + 1) % N], b[i]))
    for centre, ring in ((Vector((BOX_C.x, BOX_C.y, Z_BOT)), vs[0]), (Vector((CENTRE.x, CENTRE.y, prof[-1][0])), vs[-1])):
        c = bm.verts.new(centre)
        for i in range(N):
            bm.faces.new((c, ring[(i + 1) % N], ring[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    return bm


def main():
    C.open_master()
    sink = C.obj("Sink")
    src = bpy.data.meshes.get("Sink_pre039")
    if src is None:
        src = bpy.data.meshes["Sink_pre019"].copy()
        src.name = "Sink_pre039"
        src.use_fake_user = True
    mw = sink.matrix_world
    prof = profile(src, mw)
    C.log("basin profile rings", len(prof), "bottom z", round(prof[-1][0], 4), "rho", round(prof[-1][1], 3))
    bm = build(prof)
    bm.transform(mw.inverted())
    me = bpy.data.meshes.new("Sink_new")
    bm.to_mesh(me)
    bm.free()
    for m in src.materials:
        me.materials.append(m)
    old = bpy.data.meshes["Sink_pre019"]
    fake = old.use_fake_user
    old.name = "Sink_pre019_old"
    old.use_fake_user = False
    me.name = "Sink_pre019"
    me.use_fake_user = fake
    if old.users == 0:
        bpy.data.meshes.remove(old)
    C.log("sink verts", len(me.vertices), "faces", len(me.polygons))
    soap = bpy.data.objects.get("Soap")
    if soap is not None:
        inside = 0
        for v in soap.data.vertices:
            p = soap.matrix_world @ v.co
            u, w = (p.x - CENTRE.x) / HALF[0], (p.y - CENTRE.y) / HALF[1]
            if math.hypot(u, w) > 1e-6 and math.hypot(u, w) < square_factor(u, w) * 1.0 + LIP_R / HALF[0]:
                inside += 1
        C.log("soap verts over the basin or lip:", inside, "of", len(soap.data.vertices))
    C.save_master()
    C.export_gltf()


main()
