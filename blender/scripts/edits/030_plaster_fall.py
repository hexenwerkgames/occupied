"""
Edit 030: pulling the stuck soap ten times brings down a big patch of plaster on the south wall: behind it,
old red bricks. The soap stays stuck - now between two bricks.
- PlasterCrack_1 / PlasterCrack_2: cracks running out from the soap hole (shown after pull 7 / 8).
- Wall_South_Stripped: copy of Wall_South with the patch cut out 3.1 cm deep (name starts with Wall_, so the
  runtime gives it the wall material); the runtime swaps it for Wall_South.
- PlasterFall_Bricks: old red bricks (running bond, 240 x 71 mm, 10 mm joints, five shades, chamfered faces)
  in the cavity, PlasterFall_Mortar behind the joints.
- PlasterFall_Chunk_<i>: the plaster patch broken into slabs (Delaunay triangles grouped around random
  seeds), peeling off from the soap outwards and falling to the floor - rigid body, NLA track 'PlasterFall'.
Everything is initially_hidden. Prints the brush splats on the patch: the runtime must hide them with it.
Idempotent: removes and rebuilds its own objects and actions.

Run once (after 021 and 026):
  blender -b --factory-startup --python blender/scripts/edits/030_plaster_fall.py [-- <seed>] [dry]
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import rb_sim as R  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402
from mathutils.geometry import delaunay_2d_cdt  # noqa: E402

TRACK = "PlasterFall"
DRY = "dry" in C.ARGS
SEED = int(C.ARGS[0]) if C.ARGS and C.ARGS[0].isdigit() else 30
HOLE = Vector((0.45, 1.45))          # soap hole (x, z) on the south wall, edit 021
CENTRE = Vector((0.655, 1.74))
RX, RZ = 0.325, 0.51                 # patch half extents (x .33-.98, z 1.23-2.25: bin and sink stay clear)
Z_MIN = 1.232                        # a strip of plaster stays above the tiles (top at 1.2)
PLASTER_T = 0.015
CUT_DEPTH = 0.031
BRICK = (0.24, 0.071, 0.010)         # length, height, joint
CHUNKS = 18
FRAMES = 84
PREFIXES = ("PlasterFall_", "PlasterCrack_", "Wall_South_Stripped", "CUT_PlasterFall")


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def outline(rnd):
    """Jagged blob around CENTRE, squarish (exponent 3), in (x, z)."""
    a1, a2 = rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)
    pts = []
    n = 72
    for i in range(n):
        t = 2 * math.pi * i / n
        r = 1 + 0.09 * math.sin(3 * t + a1) + 0.06 * math.sin(7 * t + a2) + rnd.uniform(-0.035, 0.035)
        c, s = math.cos(t), math.sin(t)
        x = CENTRE.x + RX * r * math.copysign(abs(c) ** (2 / 3), c)
        z = CENTRE.y + RZ * r * math.copysign(abs(s) ** (2 / 3), s)
        pts.append(Vector((min(0.985, max(0.33, x)), max(Z_MIN, z))))
    return pts


def inside(p, poly):
    return R.point_in_poly(p, poly)


def prism_y(name, poly, y0, y1):
    """Prism over a polygon in (x, z), from y0 to y1."""
    bm = bmesh.new()
    a = [bm.verts.new((p.x, y0, p.y)) for p in poly]
    b = [bm.verts.new((p.x, y1, p.y)) for p in poly]
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    n = len(poly)
    for k in range(n):
        bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def new_obj(name, me, collection="Props"):
    o = bpy.data.objects.new(name, me)
    bpy.data.collections[collection].objects.link(o)
    o["initially_hidden"] = True
    return o


def stripped_wall(poly):
    src = C.obj("Wall_South")
    o = bpy.data.objects.new("Wall_South_Stripped", src.data.copy())
    o.data.name = "Wall_South_Stripped"
    for c in src.users_collection:
        c.objects.link(o)
    o.matrix_world = src.matrix_world.copy()
    cutter = prism_y("CUT_PlasterFall", poly, -CUT_DEPTH, 0.01)
    R.boolean(o, cutter, "DIFFERENCE")
    bpy.data.objects.remove(cutter, do_unlink=True)
    for k in list(o.keys()):
        del o[k]
    o["initially_hidden"] = True
    return o


def bricks(poly, rnd, mats):
    """Running bond behind the patch (only bricks near the opening), one object, five shades."""
    xs = [p.x for p in poly]
    zs = [p.y for p in poly]
    x0, x1, z0, z1 = min(xs) - 0.03, max(xs) + 0.03, min(zs) - 0.03, max(zs) + 0.03
    L, H, J = BRICK
    bm = bmesh.new()
    course = 0
    z = 1.2 - 3 * (H + J)
    while z < z1:
        off = (L + J) / 2 if course % 2 else 0.0
        x = -off
        while x < 1.3:
            bx0, bx1, bz0, bz1 = x, x + L, z, z + H
            if bx1 > x0 and bx0 < x1 and bz1 > z0 and bz0 < z1:
                front = -0.015 - rnd.uniform(0.0, 0.0025)
                ch = rnd.uniform(0.0015, 0.0035)          # worn, rounded-off edges
                jit = lambda: rnd.uniform(-0.0008, 0.0008)  # noqa: E731
                back = [bm.verts.new((bx0, -0.03, bz0)), bm.verts.new((bx1, -0.03, bz0)),
                        bm.verts.new((bx1, -0.03, bz1)), bm.verts.new((bx0, -0.03, bz1))]
                mid = [bm.verts.new((bx0 + jit(), front - ch, bz0 + jit())), bm.verts.new((bx1 + jit(), front - ch, bz0 + jit())),
                       bm.verts.new((bx1 + jit(), front - ch, bz1 + jit())), bm.verts.new((bx0 + jit(), front - ch, bz1 + jit()))]
                fr = [bm.verts.new((bx0 + ch, front + jit() * 0.5, bz0 + ch)), bm.verts.new((bx1 - ch, front + jit() * 0.5, bz0 + ch)),
                      bm.verts.new((bx1 - ch, front + jit() * 0.5, bz1 - ch)), bm.verts.new((bx0 + ch, front + jit() * 0.5, bz1 - ch))]
                faces = [bm.faces.new(fr)]
                for ring_a, ring_b in ((mid, fr), (back, mid)):
                    for k in range(4):
                        faces.append(bm.faces.new((ring_a[k], ring_a[(k + 1) % 4], ring_b[(k + 1) % 4], ring_b[k])))
                shade = rnd.choices(range(len(mats)), weights=[5, 3, 3, 2, 1])[0]
                for f in faces:
                    f.material_index = shade
            x += L + J
        z += H + J
        course += 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:                       # all faces look into the room (-y is the wall side)
        if f.normal.y < -0.9:
            f.normal_flip()
    me = bpy.data.meshes.new("PlasterFall_Bricks")
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = new_obj("PlasterFall_Bricks", me)
    o["interactable"] = "brick_wall"

    bm = bmesh.new()
    q = [bm.verts.new((x0, -0.024, z0)), bm.verts.new((x1, -0.024, z0)), bm.verts.new((x1, -0.024, z1)), bm.verts.new((x0, -0.024, z1))]
    f = bm.faces.new(q)
    if f.normal.y < 0:
        f.normal_flip()
    me = bpy.data.meshes.new("PlasterFall_Mortar")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("M_OldMortar", (0.50, 0.46, 0.38), 0.95))
    o = new_obj("PlasterFall_Mortar", me)
    o["interactable"] = "brick_wall"


def chunks(poly, rnd, paint, plaster):
    """Plaster slabs: constrained Delaunay over the patch, triangles grouped around random seeds."""
    pts = [Vector(p) for p in poly]
    xs = [p.x for p in poly]
    zs = [p.y for p in poly]
    step = 0.035
    z = min(zs) + step / 2
    while z < max(zs):
        x = min(xs) + step / 2
        while x < max(xs):
            p = Vector((x + rnd.uniform(-0.012, 0.012), z + rnd.uniform(-0.012, 0.012)))
            if inside(p, poly) and min((p - q).length for q in poly) > 0.012:
                pts.append(p)
            x += step
        z += step
    n = len(poly)
    verts, _, faces, *_ = delaunay_2d_cdt([tuple(p) for p in pts], [(i, (i + 1) % n) for i in range(n)],
                                         [list(range(n))], 1, 1e-6)
    verts = [Vector(v) for v in verts]
    seeds = []
    while len(seeds) < CHUNKS:
        p = Vector((rnd.uniform(min(xs), max(xs)), rnd.uniform(min(zs), max(zs))))
        if inside(p, poly) and all((p - s).length > 0.11 for s in seeds):
            seeds.append(p)
    groups = {}
    for f in faces:
        c = sum((verts[i] for i in f), Vector((0, 0))) / len(f)
        if (c - HOLE).length < 0.058:        # around the soap: crumbled away, the soap stays in the bricks
            continue
        k = min(range(len(seeds)), key=lambda s: (c - seeds[s]).length)
        groups.setdefault(k, []).append(f)
    out = []
    for k, fs in sorted(groups.items()):
        bm = bmesh.new()
        vmap = {}
        for f in fs:
            vs = []
            for i in f:
                if i not in vmap:
                    vmap[i] = bm.verts.new((verts[i].x, 0.0, verts[i].y))
                vs.append(vmap[i])
            face = bm.faces.new(vs)
            if face.normal.y < 0:
                face.normal_flip()
        ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
        for v in ext["geom"]:
            if isinstance(v, bmesh.types.BMVert):
                v.co.y -= PLASTER_T
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            f.material_index = 0 if f.normal.y > 0.9 else 1
        centre = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-centre)
        me = bpy.data.meshes.new(f"PlasterFall_Chunk_{k:02d}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(paint)
        me.materials.append(plaster)
        o = new_obj(f"PlasterFall_Chunk_{k:02d}", me)
        o.location = centre
        o["interactable"] = "brick_wall"
        out.append(o)
    return out


def crack_obj(name, poly, rnd, length, mat):
    """Cracks from the soap hole into the plaster (on the patch only)."""
    bm = bmesh.new()
    for b in range(4):
        a = 2 * math.pi * b / 4 + rnd.uniform(-0.5, 0.5)
        p = Vector((HOLE.x, HOLE.y)) + Vector((math.cos(a), math.sin(a))) * 0.05
        d = Vector((math.cos(a), math.sin(a)))
        w, rest, prev = 0.0022, rnd.uniform(*length), None
        while rest > 0 and w > 0.0004:
            if inside(p, poly):
                side = Vector((-d.y, d.x))
                pair = (bm.verts.new((p.x + side.x * w / 2, 0.0006, p.y + side.y * w / 2)),
                        bm.verts.new((p.x - side.x * w / 2, 0.0006, p.y - side.y * w / 2)))
                if prev is not None:
                    f = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                    if f.normal.y < 0:
                        f.normal_flip()
                prev = pair
            else:
                prev = None
            d = (Matrix.Rotation(rnd.uniform(-0.4, 0.4), 2) @ d).normalized()
            p = p + d * 0.006
            rest -= 0.006
            w *= 0.985
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = new_obj(name, me)
    o["interactable"] = "soap_wall"
    return o


def splats_on(poly):
    out = []
    for o in bpy.data.objects:
        if not (o.name.startswith("BrushSplat_Splat") and o.type == "MESH"):
            continue
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        if max(abs(p.y) for p in pts) > 0.003:
            continue
        if any(inside(Vector((p.x, p.z)), poly) for p in pts):
            out.append(o.name)
    return sorted(out)


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIXES)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIXES) and m.users == 0]:
        bpy.data.meshes.remove(me)
    sc = bpy.context.scene
    sc.frame_set(1)
    rnd = random.Random(SEED)

    poly = outline(rnd)
    paint = material("M_PlasterPaint", (0.62, 0.64, 0.58), 0.9)
    plaster = material("M_PlasterRaw", (0.47, 0.45, 0.40), 0.95)
    crack_mat = material("M_Crack", (0.05, 0.05, 0.05), 0.8)
    brick_mats = [material(f"M_OldBrick{i}", c, 0.92) for i, c in enumerate(
        [(0.36, 0.11, 0.06), (0.45, 0.16, 0.08), (0.28, 0.09, 0.05), (0.52, 0.22, 0.11), (0.20, 0.08, 0.06)])]

    crack_obj("PlasterCrack_1", poly, rnd, (0.06, 0.12), crack_mat)
    crack_obj("PlasterCrack_2", poly, rnd, (0.15, 0.32), crack_mat)
    stripped_wall(poly)
    bricks(poly, rnd, brick_mats)
    pieces = chunks(poly, rnd, paint, plaster)

    coll, cons = R.setup_world(FRAMES)
    for name in ("Floor", "TrashBin", "Sink"):
        R.add_body(C.obj(name), coll, "PASSIVE", "BOX" if name == "Floor" else "CONVEX_HULL",
                   friction=0.7, bounce=0.05, cl=range(CHUNKS + 1))
    # the brick face behind the plaster (Wall_South itself would overlap the slabs at the start)
    backstop = C.box("CUT_PlasterFall_Back", (-0.1, -0.2, 0.0), (1.4, -PLASTER_T - 0.001, 2.4), "M_PlasterRaw", "Props")
    R.add_body(backstop, coll, "PASSIVE", "BOX", friction=0.5, bounce=0.05, cl=range(CHUNKS + 1))
    for i, o in enumerate(pieces):
        area = sum(p.area for p in o.data.polygons if p.material_index == 0)
        R.add_body(o, coll, "ACTIVE", "CONVEX_HULL", mass=max(0.05, area * PLASTER_T * 1400),
                   cl=(i + 1,), friction=0.8, bounce=0.05, margin=0.001)
    # peel off from the soap outwards: near the hole first, top edge tips into the room
    for o in pieces:
        c = o.location
        dist = (Vector((c.x, c.z)) - HOLE).length
        frames = 3 + int(dist * 16 + rnd.uniform(0, 3))
        bottom = min((o.matrix_world @ v.co).z for v in o.data.vertices)
        R.kick([o], Vector((c.x, 0.0, bottom)), Quaternion((1, 0, 0), math.radians(-rnd.uniform(4, 9))),
               Vector((0, rnd.uniform(0.004, 0.012), 0)), frames=frames)
    poses = R.bake(pieces, FRAMES)
    R.freeze_jitter(poses)
    last = R.settle_frame(poses, FRAMES)
    R.remove_world(pieces, coll, cons)
    bpy.data.objects.remove(backstop, do_unlink=True)
    for name in ("Floor", "TrashBin", "Sink"):
        assert C.obj(name).rigid_body is None, name
    for o in pieces:
        R.key_track(o, poses[o.name], last, TRACK)

    ends = [poses[o.name][last - 1].translation for o in pieces]
    bad = [o.name for o, t in zip(pieces, ends) if t.z > 0.06 or not (0.0 < t.y < 1.29 and 0.0 < t.x < 1.29)]
    C.log("seed", SEED, "chunks", len(pieces), "frames", last, "=", round(last / 24, 2), "s; not on the floor:", bad)
    C.log("chunk ends (x, y):", [(round(t.x, 2), round(t.y, 2)) for t in ends])
    C.log("splats on the patch (hide with it):", splats_on(poly))
    sc.frame_end = max(sc.frame_end, last)
    sc.frame_set(sc.frame_end)
    if DRY:
        return
    C.save_master()
    C.export_gltf()


main()
