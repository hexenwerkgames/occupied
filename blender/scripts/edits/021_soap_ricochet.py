"""
Edit 021: the wet soap slips out of the player's fingers and ricochets through the room.
- SoapShot_Soap: copy of the soap, flies along ballistic segments between fixed impact points
  (south wall, west wall beside the door, floor, pre-wall left of the toilet) and ends half stuck in
  a hole it punches into the plaster of the south wall, above the tiles. Short wobble like a dart.
- At every tile impact: SoapShot_Crack_<i> (crack ribbons, clipped to the hit tile), SoapShot_Crater_<i>
  (patch of exposed mortar) and SoapShot_Chip_<i>_<k> (tile chips falling to the floor).
- SoapShot_Hole (dark hole + broken plaster ring + hairline cracks) and SoapShot_Crumb_<k>.
- Everything is initially_hidden, scaled away until its impact frame and keyed into NLA track 'SoapShot'
  (one glTF animation). Paths avoid the props and the player's standing spots (VP_Sink, VP_Center).
Prints the impact times: the runtime watch delay (interactions.de.json, wall_hole) is taken from them.
Idempotent: removes and rebuilds its own objects and actions.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/021_soap_ricochet.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

TRACK = "SoapShot"
PREFIX = "SoapShot_"
HIDDEN = 1e-4          # glTF has no visibility track: hidden = scaled to (almost) nothing
G = Vector((0, 0, -9.81))
SPEED = 3.6            # m/s along each segment (chord / flight time)
SOAP_HALF_T = 0.011    # half the soap's thickness: its centre stays this far off the surface at a hit
WOBBLE_S = 0.7
CHIP_T = 0.005

# impact point, surface normal, tile cell (min, max in the surface's 2D coords) or None for the hole
START = Vector((1.12, 0.40, 0.92))   # in the player's hands under the tap
IMPACTS = [
    (Vector((0.95, 0.0, 0.95)), Vector((0, 1, 0)), ((0.80, 0.80), (1.00, 1.00))),    # south wall
    (Vector((0.0, 0.15, 0.70)), Vector((1, 0, 0)), ((0.00, 0.60), (0.20, 0.80))),    # west wall, beside the door
    (Vector((0.45, 0.80, 0.0)), Vector((0, 0, 1)), ((0.30, 0.60), (0.60, 0.90))),    # floor tile (0.3 m)
    (Vector((0.25, 1.12, 0.55)), Vector((0, -1, 0)), ((0.20, 0.40), (0.40, 0.60))),  # pre-wall, left of the toilet
    (Vector((0.45, 0.0, 1.45)), Vector((0, 1, 0)), None),                            # plaster: stuck
]

# props the chips and the soap must not pass through: (min, max) boxes, Blender coords
OBSTACLES = [
    ((0.46, 0.58, 0.0), (0.84, 1.12, 0.45)),    # toilet
    ((0.05, 0.05, 0.0), (0.31, 0.31, 0.43)),    # bin
    ((1.13, 0.95, 0.0), (1.23, 1.05, 0.26)),    # brush holder
    ((1.12, 0.02, 0.0), (1.29, 0.16, 0.63)),    # plunger
    ((1.08, 0.40, 0.44), (1.30, 0.45, 0.71)),   # siphon
    ((0.95, 0.20, 0.69), (1.30, 0.65, 0.87)),   # sink
    ((0.00, 1.12, 0.0), (1.30, 1.30, 1.23)),    # pre-wall + shelf
]
PLAYERS = [((0.82, 0.42), 0.18), ((0.62, 0.38), 0.18)]   # standing spots (x, y), radius


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def blocked(p, margin=0.005):
    for mn, mx in OBSTACLES:
        if all(mn[i] - margin < p[i] < mx[i] + margin for i in range(3)):
            return True
    return False


def hits_player(p):
    return any(math.hypot(p.x - c[0], p.y - c[1]) < r and p.z < 1.75 for c, r in PLAYERS)


def frame_basis(n):
    """Two tangents of a surface with normal n (u, v) and the 2D coords used for its tile cell."""
    if abs(n.z) > 0.5:
        return Vector((1, 0, 0)), Vector((0, 1, 0)), lambda p: (p.x, p.y)
    if abs(n.x) > 0.5:
        return Vector((0, 1, 0)), Vector((0, 0, 1)), lambda p: (p.y, p.z)
    return Vector((1, 0, 0)), Vector((0, 0, 1)), lambda p: (p.x, p.z)


# --- meshes ------------------------------------------------------------------

def new_obj(name, bm, mat):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    return o


def jagged_disc(bm, centre, n, rnd, r0, r1, lift, count=11):
    u, v, _ = frame_basis(n)
    verts = []
    for i in range(count):
        a = 2 * math.pi * i / count + rnd.uniform(-0.15, 0.15)
        r = rnd.uniform(r0, r1)
        verts.append(bm.verts.new(centre + (u * math.cos(a) + v * math.sin(a)) * r + n * lift))
    f = bm.faces.new(verts)
    if f.normal.dot(n) < 0:
        f.normal_flip()


def crack_ribbons(bm, start, normal, rnd, branches, length, clip, lift=0.0004):
    """Random-walk cracks on a flat surface (same look as edit 019)."""
    t0 = normal.orthogonal().normalized()
    for b in range(branches):
        a = 2 * math.pi * b / branches + rnd.uniform(-0.4, 0.4)
        stack = [(start.copy(), (Matrix.Rotation(a, 3, normal) @ t0).normalized(), rnd.uniform(*length), 0.0017)]
        while stack:
            p, d, rest, w = stack.pop()
            prev = None
            while rest > 0 and w > 0.00025:
                if not clip(p):
                    side = normal.cross(d).normalized()
                    pair = (bm.verts.new(p + side * w / 2 + normal * lift), bm.verts.new(p - side * w / 2 + normal * lift))
                    if prev is not None:
                        f = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                        if f.normal.dot(normal) < 0:
                            f.normal_flip()
                    prev = pair
                else:
                    prev = None
                d = (Matrix.Rotation(rnd.uniform(-0.45, 0.45), 3, normal) @ d).normalized()
                p = p + d * 0.004
                rest -= 0.004
                w *= 0.99
                if rnd.random() < 0.04 and w > 0.0005:
                    stack.append((p.copy(), (Matrix.Rotation(rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.0), 3, normal) @ d)
                                  .normalized(), rest * 0.6, w * 0.7))


def chip_mesh(name, rnd, r0, r1, mat):
    """Small jagged slab, origin at its centre, lying flat (thickness along z)."""
    bm = bmesh.new()
    count = rnd.randint(4, 6)
    ring = []
    for i in range(count):
        a = 2 * math.pi * i / count + rnd.uniform(-0.3, 0.3)
        r = rnd.uniform(r0, r1)
        ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, -CHIP_T / 2)))
    bottom = bm.faces.new(ring)
    ext = bmesh.ops.extrude_face_region(bm, geom=[bottom])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += CHIP_T
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = new_obj(name, bm, mat)
    return o


# --- motion ------------------------------------------------------------------

def ballistic(p0, p1, t):
    """Start velocity that brings a body from p0 to p1 in t seconds under gravity."""
    return (p1 - p0) / t - G * (0.5 * t)


def spin(q, axis, rate, dt):
    return (Quaternion(axis, rate * dt) @ q).normalized()


def soap_path(fps, rnd):
    """Per-frame (location, rotation) of the soap and the frame of each impact."""
    dt = 1.0 / fps
    pts = [START] + [p + n * SOAP_HALF_T for p, n, _ in IMPACTS]
    poses, hit_frames = [], []
    q = Quaternion((0, 0, 1), 0.2)
    t_total = 0.0
    for i in range(len(pts) - 1):
        p0, p1 = pts[i], pts[i + 1]
        t = max(0.12, (p1 - p0).length / SPEED)
        v0 = ballistic(p0, p1, t)
        axis = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
        rate = rnd.uniform(20, 32)
        last = i == len(pts) - 2
        if last:
            # the soap goes in tip first: long axis (x) along the flight direction at the hit
            d = (v0 + G * t).normalized()
            final = d.to_track_quat("X", "Z") @ Quaternion((1, 0, 0), 0.5)
        n_frames = max(2, round(t * fps))
        for k in range(n_frames):
            s = k / n_frames * t
            loc = p0 + v0 * s + G * (0.5 * s * s)
            if blocked(loc, 0.0) or hits_player(loc):
                C.log("WARNING soap path blocked at segment", i, tuple(round(c, 3) for c in loc))
            q = spin(q, axis, rate, dt)
            rot = q
            if last:
                w = max(0.0, (k / n_frames - 0.45) / 0.55)
                rot = q.slerp(final, w * w)
                if rot.dot(poses[-1][1]) < 0:
                    rot.negate()
            poses.append((loc, rot))
        t_total += t
        hit_frames.append(len(poses) + 1)
    # stuck: half in the wall, wobbling about the hole like a dart
    hole, n, _ = IMPACTS[-1]
    centre = hole + n * 0.004
    side = n.cross(d).normalized() if abs(n.dot(d)) < 0.99 else Vector((0, 0, 1))
    for k in range(round(WOBBLE_S * fps)):
        s = k / fps
        a = math.radians(7) * math.exp(-s * 6) * math.sin(s * 2 * math.pi * 9)
        r = Quaternion(side, a)
        poses.append((hole + r @ (centre - hole), r @ final))
    return poses, hit_frames


def chip_path(start, v, fps, rnd, rest_yaw):
    """Falls to the floor, skids a little, ends flat. None if it hits a prop on the way."""
    dt = 1.0 / fps
    p, q = start.copy(), Quaternion((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)), rnd.uniform(0, 3))
    q.normalize()
    axis = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
    rate = rnd.uniform(15, 30)
    out = []
    while p.z > CHIP_T / 2:
        out.append((p.copy(), q.copy()))
        v = v + G * dt
        p = p + v * dt
        q = spin(q, axis, rate, dt)
        if blocked(p) or len(out) > 3 * fps:
            return None
    p.z = CHIP_T / 2
    flat = Quaternion((0, 0, 1), rest_yaw)
    if flat.dot(q) < 0:
        flat.negate()
    h = Vector((v.x, v.y, 0)) * 0.3
    for k in range(6):
        p = p + h * dt
        h *= 0.6
        out.append((p.copy(), q.slerp(flat, min(1.0, (k + 1) / 3))))
    if not (0.012 < p.x < 1.288 and 0.012 < p.y < 1.288) or blocked(p) or hits_player(p):
        return None
    return out


def launch(o, start, n, fps, rnd, out_speed, spread):
    u, w, _ = frame_basis(n)
    for _ in range(200):
        v = (n * rnd.uniform(*out_speed) + u * rnd.uniform(-spread, spread) + w * rnd.uniform(-spread, spread)
             + Vector((0, 0, rnd.uniform(0.0, 0.5))))
        path = chip_path(start + n * 0.006, v, fps, rnd, rnd.uniform(0, 6.28))
        if path:
            return path
    raise RuntimeError(f"no free landing spot for {o.name}")


# --- keys --------------------------------------------------------------------

def to_nla(o):
    ad = o.animation_data
    action = ad.action
    action.name = f"{TRACK}_{o.name}"
    track = ad.nla_tracks.new()
    track.name = TRACK
    strip = track.strips.new(TRACK, 1, action)
    if hasattr(strip, "action_slot") and hasattr(ad, "action_slot") and ad.action_slot:
        strip.action_slot = ad.action_slot
    ad.action = None


def key_motion(o, poses, appear, last):
    """poses start at frame `appear`; before it the object is scaled away, after it it holds the last pose."""
    o.animation_data_clear()
    o.rotation_mode = "QUATERNION"
    prev = None
    for f in range(1, last + 1):
        i = min(max(f - appear, 0), len(poses) - 1)
        loc, q = poses[i]
        q = q.copy()
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q
        o.location, o.rotation_quaternion = loc, q
        o.scale = (1, 1, 1) if f >= appear else (HIDDEN,) * 3
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_quaternion", frame=f)
        o.keyframe_insert("scale", frame=f)
    to_nla(o)


def key_appear(o, frame, last):
    """Static decal: scaled away until `frame`."""
    o.animation_data_clear()
    for f in sorted({1, max(1, frame - 1), frame, last}):
        o.scale = (1, 1, 1) if f >= frame else (HIDDEN,) * 3
        o.keyframe_insert("scale", frame=f)
    for fc in o.animation_data.action.fcurves if hasattr(o.animation_data.action, "fcurves") else []:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    to_nla(o)


def pivot_at(o, centre):
    """Moves the mesh so the object origin sits at `centre` (scaling away then shrinks it in place)."""
    o.data.transform(Matrix.Translation(-centre))
    o.location = centre


# --- main --------------------------------------------------------------------

def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIX)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIX) and m.users == 0]:
        bpy.data.meshes.remove(me)
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    rnd = random.Random(21)

    crack_mat = material("M_Crack", (0.05, 0.05, 0.05), 0.8)
    mortar = material("M_Mortar", (0.36, 0.35, 0.33), 0.95)
    chip_mat = material("M_TileChip", (0.83, 0.84, 0.80), 0.25)
    plaster = material("M_Plaster", (0.56, 0.57, 0.53), 0.95)
    dark = bpy.data.materials["M_DrainDark"]

    # the soap: same mesh as on the sink, origin at its centre, long axis = x
    src = C.obj("Soap")
    me = src.data.copy()
    me.name = PREFIX + "Soap"
    me.transform(src.matrix_world)
    pts = [Vector(v.co) for v in me.vertices]
    me.transform(Matrix.Translation(-(sum(pts, Vector()) / len(pts))))
    soap = bpy.data.objects.new(PREFIX + "Soap", me)
    bpy.data.collections["Props"].objects.link(soap)
    soap["initially_hidden"] = True
    soap["interactable"] = "soap_wall"

    poses, hits = soap_path(fps, rnd)
    keyed = [(soap, poses, 1)]
    decals = []

    for i, ((p, n, cell), f) in enumerate(zip(IMPACTS, hits)):
        u, w, to2d = frame_basis(n)
        if cell is not None:
            (a0, b0), (a1, b1) = cell
            crater_r = rnd.uniform(0.010, 0.014)

            def clip(q, a0=a0, b0=b0, a1=a1, b1=b1, p=p, r=crater_r):
                a, b = to2d(q)
                return not (a0 + 0.003 < a < a1 - 0.003 and b0 + 0.003 < b < b1 - 0.003) or (q - p).length < r * 0.8

            bm = bmesh.new()
            crack_ribbons(bm, p, n, rnd, branches=rnd.randint(5, 7), length=(0.07, 0.16), clip=clip)
            crack = new_obj(f"{PREFIX}Crack_{i}", bm, crack_mat)
            bm = bmesh.new()
            jagged_disc(bm, p, n, rnd, crater_r * 0.7, crater_r, 0.0006)
            crater = new_obj(f"{PREFIX}Crater_{i}", bm, mortar)
            for o in (crack, crater):
                o["interactable"] = "tile_cracks"
                pivot_at(o, p)
                decals.append((o, f))
            for k in range(3 if n.z < 0.5 else 2):
                chip = chip_mesh(f"{PREFIX}Chip_{i}_{k}", rnd, 0.006, 0.014, chip_mat)
                chip["interactable"] = "tile_cracks"
                speed = (0.5, 1.3) if n.z < 0.5 else (0.3, 0.6)
                keyed.append((chip, launch(chip, p, n, fps, rnd, speed, 0.7), f))
        else:
            bm = bmesh.new()
            jagged_disc(bm, p, n, rnd, 0.030, 0.052, 0.0005, count=23)
            ring = new_obj(f"{PREFIX}Hole_Ring", bm, plaster)
            bm = bmesh.new()
            jagged_disc(bm, p, n, rnd, 0.026, 0.031, 0.0008, count=12)
            hole = new_obj(f"{PREFIX}Hole", bm, dark)
            bm = bmesh.new()
            crack_ribbons(bm, p, n, rnd, branches=4, length=(0.05, 0.11), clip=lambda q, p=p: (q - p).length < 0.04)
            hair = new_obj(f"{PREFIX}Hole_Cracks", bm, crack_mat)
            for o in (ring, hole, hair):
                o["interactable"] = "soap_wall"
                pivot_at(o, p)
                decals.append((o, f))
            for k in range(4):
                crumb = chip_mesh(f"{PREFIX}Crumb_{k}", rnd, 0.004, 0.009, plaster)
                crumb["interactable"] = "soap_wall"
                keyed.append((crumb, launch(crumb, p, n, fps, rnd, (0.1, 0.4), 0.3), f))

    last = max(appear + len(ps) - 1 for _, ps, appear in keyed)
    for o, ps, appear in keyed:
        key_motion(o, ps, appear, last)
    for o, f in decals:
        key_appear(o, f, last)

    sc.frame_end = max(sc.frame_end, last)
    sc.frame_set(sc.frame_end)
    C.log("fps", fps, "frames", last, "impact frames", hits,
          "impact times (s)", [round((f - 1) / fps, 2) for f in hits])
    C.save_master()
    C.export_gltf()


main()
