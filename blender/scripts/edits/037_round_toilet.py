"""
Edit 037: the wall-hung toilet is rebuilt procedurally with a D shape in plan view - straight at the wall,
an oval front - and rounded edges everywhere (it was a box; since edit 011's boolean its bevel modifier
clamped to nothing, so the edges were sharp; bending the old meshes gave broken geometry).
- Toilet_Bowl: outer shell tapering towards the bottom (rounded bottom edge, rounded top edge), flat back
  against the wall, rim surface, basin = the old half ellipsoid (0.13 x 0.17 x 0.22 m), so water level,
  drain, plunger, brush and knob keep fitting. Bevel modifier removed.
- Toilet_Seat: D-shaped ring with an oval hole, rounded-rectangle cross section. Bevel modifier removed.
- Toilet_Lid: D-shaped slab, rounded top edge, softer bottom edge. Bevel modifier removed.
- Toilet_Water: oval disc fitting the basin at the clogged height (re-run 022 for the level table).
Object transforms (hinge origins, water origin) stay; only the mesh data is replaced.
Idempotent: everything is generated from constants. Removes the '__pre037' meshes of earlier versions.

Run once, then re-run 022 (drain hole / water levels follow the basin) and 024 (lid pieces):
  blender -b --factory-startup --python blender/scripts/edits/037_round_toilet.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

XC, YC = 0.65, 0.80            # basin centre (plan); the straight sides start at YC
HALF_W = 0.19                  # half width of the bowl at the top
FRONT_LEN = 0.22               # front oval: from YC forward to the front edge
FRONT_EXP = 2.3                # superellipse exponent of the front (2 = ellipse, higher = fuller)
WALL_Y = 1.12
Z_BOT, Z_TOP = 0.10, 0.40
BASIN = (0.13, 0.17, 0.22)     # half axes of the basin ellipsoid, its top at Z_TOP
N = 192                        # points around

BOWL_R_TOP, BOWL_TAPER, BOWL_R_BOT = 0.014, 0.035, 0.07
SEAT_BACK, SEAT_INSET, SEAT_CORNER = 1.06, 0.006, 0.035
SEAT_Z, SEAT_T, SEAT_R = 0.400, 0.025, 0.009
SEAT_HOLE = (0.12, 0.16)
LID_BACK, LID_INSET = 1.055, 0.004
LID_Z, LID_T, LID_R_TOP, LID_R_BOT = 0.425, 0.020, 0.010, 0.004
WATER_Z = 0.365


# ---------------------------------------------------------------- plan outline

def d_outline(back_y, inset, corner_r):
    """Closed D outline, counter-clockwise seen from above, evenly resampled to N points."""
    hw, fl, r = HALF_W - inset, FRONT_LEN - inset, corner_r
    xr, xl = XC + hw, XC - hw
    pts = []
    for i in range(60):                                         # right side, towards the wall
        pts.append(Vector((xr, YC + (back_y - r - YC) * i / 60)))
    for i in range(13):                                         # back right corner
        a = math.pi / 2 * i / 12
        pts.append(Vector((xr - r + r * math.cos(a), back_y - r + r * math.sin(a))))
    for i in range(1, 60):                                      # back edge
        pts.append(Vector((xr - r - (xr - xl - 2 * r) * i / 60, back_y)))
    for i in range(13):                                         # back left corner
        a = math.pi / 2 + math.pi / 2 * i / 12
        pts.append(Vector((xl + r + r * math.cos(a), back_y - r + r * math.sin(a))))
    for i in range(1, 60):                                      # left side, away from the wall
        pts.append(Vector((xl, back_y - r - (back_y - r - YC) * i / 60)))
    for i in range(400):                                        # front: superellipse left -> right
        a = math.pi + math.pi * i / 400
        c, s = math.cos(a), math.sin(a)
        pts.append(Vector((XC + hw * math.copysign(abs(c) ** (2 / FRONT_EXP), c),
                           YC + fl * math.copysign(abs(s) ** (2 / FRONT_EXP), s))))
    seg = [(pts[(i + 1) % len(pts)] - pts[i]).length for i in range(len(pts))]
    total = sum(seg)
    res, acc, j = [], 0.0, 0
    for k in range(N):
        t = total * k / N
        while acc + seg[j] < t:
            acc += seg[j]
            j += 1
        res.append(pts[j].lerp(pts[(j + 1) % len(pts)], (t - acc) / seg[j] if seg[j] else 0.0))
    return res


def offset(ring, d):
    """Move a closed CCW outline inward by d along its normals."""
    n = len(ring)
    res = []
    for i, p in enumerate(ring):
        t = (ring[(i + 1) % n] - ring[i - 1]).normalized()
        res.append(p - Vector((t.y, -t.x)) * d)
    return res


def offset_bowl(ring, d):
    """Inward offset that keeps the back against the wall: behind YC only x shrinks."""
    off = offset(ring, d)
    return [Vector((XC + (p.x - XC) * (HALF_W - d) / HALF_W, p.y)) if p.y >= YC else q
            for p, q in zip(ring, off)]


def ellipse_angle(p, a, b):
    return math.atan2((p.y - YC) / b, (p.x - XC) / a)


# ---------------------------------------------------------------- mesh helpers

def bridge_rings(bm, rings, close_first=None, close_last=None):
    """Quads between consecutive rings of equal length, optional triangle fans to centre points."""
    vs = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(rings[0])
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for centre, ring in ((close_first, vs[0]), (close_last, vs[-1])):
        if centre is not None:
            c = bm.verts.new(centre)
            for i in range(n):
                bm.faces.new((c, ring[(i + 1) % n], ring[i]))
    return vs


def finish(o, bm, face_up=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if face_up and sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.transform(o.matrix_world.inverted())
    old = o.data
    me = bpy.data.meshes.new(o.name)
    bm.to_mesh(me)
    bm.free()
    for m in old.materials:
        me.materials.append(m)
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    for m in [m for m in o.modifiers if m.type == "BEVEL"]:
        o.modifiers.remove(m)
    C.log(o.name, "verts", len(me.vertices), "faces", len(me.polygons))


def v3(p, z):
    return Vector((p.x, p.y, z))


def quarter(h, r):
    """Inset of a quarter-circle edge of radius r at distance h from the edge."""
    return r - math.sqrt(max(0.0, r * r - (r - h) ** 2)) if h < r else 0.0


# ---------------------------------------------------------------- parts

def build_bowl():
    o = C.obj("Toilet_Bowl")
    top = d_outline(WALL_Y, 0.0, 0.0)
    z_taper_end = Z_BOT + BOWL_R_BOT
    z_taper_top = Z_TOP - BOWL_R_TOP

    def inset(z):
        d = BOWL_TAPER * max(0.0, min(1.0, (z_taper_top - z) / (z_taper_top - z_taper_end)))
        return d + quarter(Z_TOP - z, BOWL_R_TOP) + quarter(z - Z_BOT, BOWL_R_BOT)

    zs = [Z_BOT + BOWL_R_BOT * (1 - math.cos(math.pi / 2 * k / 10)) for k in range(10)]
    zs += [z_taper_end + (z_taper_top - z_taper_end) * k / 8 for k in range(8)]
    zs += [Z_TOP - BOWL_R_TOP * math.cos(math.pi / 2 * k / 6) for k in range(7)]
    rings = [[v3(p, z) for p in offset_bowl(top, inset(z))] for z in zs]
    # rim: from the outer top ring to the basin edge
    a, b, depth = BASIN
    ang = [ellipse_angle(p, a, b) for p in top]
    lip = [Vector((XC + a * math.cos(t), YC + b * math.sin(t), Z_TOP)) for t in ang]
    outer_top = rings[-1]
    for k in (1, 2, 3):
        rings.append([p.lerp(q, k / 4) for p, q in zip(outer_top, lip)])
    # basin: half ellipsoid, the first ring is the rim edge
    K = 22
    for k in range(K):
        phi = math.pi / 2 * 0.985 * (k / (K - 1)) ** 0.9
        s, z = math.cos(phi), Z_TOP - depth * math.sin(phi)
        rings.append([Vector((XC + a * s * math.cos(t), YC + b * s * math.sin(t), z)) for t in ang])
    bm = bmesh.new()
    bridge_rings(bm, rings, close_first=Vector((XC, 0.90, Z_BOT)), close_last=Vector((XC, YC, Z_TOP - depth)))
    finish(o, bm)


def build_seat():
    o = C.obj("Toilet_Seat")
    outer = d_outline(SEAT_BACK, SEAT_INSET, SEAT_CORNER)
    inner = [Vector((XC + SEAT_HOLE[0] * math.cos(t), YC + SEAT_HOLE[1] * math.sin(t)))
             for t in (ellipse_angle(p, *SEAT_HOLE) for p in outer)]
    z0, z1, r, arc = SEAT_Z, SEAT_Z + SEAT_T, SEAT_R, 7
    prof = []      # rounded rectangle: (0 = measured from the hole edge / 1 = from the outer edge, dw, z)
    for i in range(arc):
        a = -math.pi / 2 - math.pi / 2 * i / (arc - 1)         # inner bottom corner
        prof.append((0, r + r * math.cos(a), z0 + r + r * math.sin(a)))
    for i in range(arc):
        a = math.pi - math.pi / 2 * i / (arc - 1)              # inner top corner
        prof.append((0, r + r * math.cos(a), z1 - r + r * math.sin(a)))
    for i in range(arc):
        a = math.pi / 2 - math.pi / 2 * i / (arc - 1)          # outer top corner
        prof.append((1, r - r * math.cos(a), z1 - r + r * math.sin(a)))
    for i in range(arc):
        a = -math.pi / 2 * i / (arc - 1)                       # outer bottom corner
        prof.append((1, r - r * math.cos(a), z0 + r + r * math.sin(a)))
    bm = bmesh.new()
    cols = []
    for op, ip in zip(outer, inner):
        d = (op - ip).normalized()
        cols.append([bm.verts.new(v3(ip + d * dw if side == 0 else op - d * dw, z)) for side, dw, z in prof])
    n, m = len(cols), len(prof)
    for i in range(n):
        a, b = cols[i], cols[(i + 1) % n]
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    finish(o, bm)


def build_lid():
    o = C.obj("Toilet_Lid")
    base = d_outline(LID_BACK, LID_INSET, SEAT_CORNER)
    z0, z1 = LID_Z, LID_Z + LID_T
    steps = []                                                  # (inset, z) bottom centre -> top centre
    for i in range(5):
        a = -math.pi / 2 + math.pi / 2 * i / 4
        steps.append((LID_R_BOT - LID_R_BOT * math.cos(a), z0 + LID_R_BOT + LID_R_BOT * math.sin(a)))
    for i in range(1, 9):
        a = math.pi / 2 * i / 8
        steps.append((LID_R_TOP - LID_R_TOP * math.cos(a), z1 - LID_R_TOP + LID_R_TOP * math.sin(a)))
    rings = [[v3(p, z) for p in offset(base, d)] for d, z in steps]
    cy = (LID_BACK + YC - FRONT_LEN) / 2
    bm = bmesh.new()
    bridge_rings(bm, rings, close_first=Vector((XC, cy, z0)), close_last=Vector((XC, cy, z1)))
    finish(o, bm)


def build_water():
    o = C.obj("Toilet_Water")
    a, b, depth = BASIN
    s = math.sqrt(1 - ((Z_TOP - WATER_Z) / depth) ** 2) * 0.985
    rings = [[Vector((XC + a * s * k / 12 * math.cos(t), YC + b * s * k / 12 * math.sin(t), WATER_Z))
              for t in (2 * math.pi * i / 64 for i in range(64))] for k in range(1, 13)]
    bm = bmesh.new()
    bridge_rings(bm, rings, close_first=Vector((XC, YC, WATER_Z)))
    finish(o, bm, face_up=True)


def purge_old_backups():
    for me in list(bpy.data.meshes):
        if "__pre037" in me.name:
            me.use_fake_user = False
            if me.users == 0:
                bpy.data.meshes.remove(me)


def main():
    C.open_master()
    for name in ("Toilet_Seat", "Toilet_Lid"):
        m = C.obj(name).modifiers.get("RoundPlan")
        if m is not None:
            C.obj(name).modifiers.remove(m)
    build_bowl()
    build_seat()
    build_lid()
    build_water()
    purge_old_backups()
    C.save_master()
    C.export_gltf()


main()
