"""
Edit 026: the toilet brush is stuck in its holder; when it finally comes out with a jerk, brown muck
sprays from the bristles against every wall of the room.
- BrushSplat_Drop_<i>: small brown drops, launched from the brush head as it is ripped upwards,
  flying ballistically to a point on a wall (south, east, west beside / above the door, pre-wall front,
  north wall above the shelf). Scaled away before launch and after impact.
- BrushSplat_Splat_<i>: irregular brown decal at each impact (0.5 mm off the wall), stretched along the
  drop's sliding direction, with a few satellite dots. Scaled away until the impact frame.
- Everything is initially_hidden and keyed into NLA track 'BrushSplat' (one glTF animation).
  Paths avoid the props, the door leaf and the player's crouching spots (VP_CrouchToilet, VP_CrouchBin).
Idempotent: removes and rebuilds its own objects and actions.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/026_brush_splatter.py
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

TRACK = "BrushSplat"
PREFIX = "BrushSplat_"
HIDDEN = 1e-4
G = Vector((0, 0, -9.81))
DROPS = 60
LAUNCH_FRAMES = 5           # the jerk: drops leave the bristles over these frames
LIFT = 0.0005
DRY = "dry" in C.ARGS

# surfaces: (name, weight, normal, fixed coord index, fixed value, 2D axes, 2D range, excluded 2D rects)
SURFACES = [
    ("south", 0.30, Vector((0, 1, 0)), 1, 0.0, (0, 2), ((0.02, 0.10), (1.28, 2.05)),
     [((0.37, 1.37), (0.53, 1.53)),   # soap hole
      ((0.78, 0.78), (1.02, 1.02)),   # soap tile cracks
      ((0.0, 0.0), (0.34, 0.47)),     # bin
      ((1.08, 0.0), (1.3, 0.66))]),   # plunger
    ("east", 0.14, Vector((-1, 0, 0)), 0, 1.3, (1, 2), ((0.02, 0.10), (1.10, 2.05)),
     [((0.11, 1.05), (0.67, 1.72)),   # mirror
      ((0.18, 0.44), (0.67, 1.00)),   # sink, faucet
      ((0.26, 0.48), (0.34, 0.58)),   # angle valve
      ((0.0, 0.0), (0.18, 0.66)),     # plunger
      ((0.93, 0.0), (1.10, 0.28))]),  # brush holder
    ("west", 0.14, Vector((1, 0, 0)), 0, 0.0, (1, 2), ((0.02, 0.10), (1.28, 2.30)),
     [((0.24, 0.0), (1.15, 2.08)),    # door leaf + frame
      ((0.0, 0.58), (0.22, 0.82)),    # soap tile cracks
      ((0.0, 0.0), (0.34, 0.47)),     # bin
      ((1.10, 0.0), (1.3, 1.24))]),   # behind the pre-wall
    ("prewall", 0.30, Vector((0, -1, 0)), 1, 1.12, (0, 2), ((0.02, 0.05), (1.28, 1.17)),
     [((0.44, 0.0), (0.86, 0.47)),    # toilet
      ((0.50, 0.92), (0.80, 1.14)),   # flush plate
      ((0.88, 0.60), (1.12, 0.79)),   # paper holder
      ((0.18, 0.38), (0.42, 0.62)),   # soap tile cracks
      ((1.11, 0.0), (1.25, 0.28))]),  # brush holder
    ("north", 0.12, Vector((0, -1, 0)), 1, 1.3, (0, 2), ((0.02, 1.26), (1.28, 2.05)), []),
]

OBSTACLES = [
    ((0.46, 0.58, 0.0), (0.84, 1.12, 0.45)),    # toilet
    ((0.05, 0.05, 0.0), (0.31, 0.31, 0.43)),    # bin
    ((1.12, 0.02, 0.0), (1.29, 0.16, 0.63)),    # plunger
    ((1.08, 0.40, 0.44), (1.30, 0.46, 0.71)),   # siphon
    ((0.95, 0.20, 0.69), (1.30, 0.65, 0.87)),   # sink
    ((1.13, 0.39, 0.84), (1.30, 0.46, 1.00)),   # faucet
    ((1.28, 0.12, 1.06), (1.30, 0.66, 1.71)),   # mirror
    ((0.00, 1.12, 0.0), (1.30, 1.30, 1.23)),    # pre-wall + shelf
    ((-0.06, 0.27, 0.0), (0.03, 1.12, 2.05)),   # door
    ((0.90, 1.04, 0.62), (1.10, 1.12, 0.77)),   # paper holder
    ((0.0, 0.0, 2.39), (1.3, 1.3, 2.5)),        # ceiling
]
PLAYERS = [(Vector((0.65, 0.30, 0.90)), 0.24), (Vector((0.48, 0.42, 0.85)), 0.24)]   # crouching eyes


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def blocked(p, margin=0.004):
    for mn, mx in OBSTACLES:
        if all(mn[i] - margin < p[i] < mx[i] + margin for i in range(3)):
            return True
    for eye, r in PLAYERS:
        d = p - eye
        if d.length < r or (math.hypot(d.x, d.y) < r * 0.8 and p.z < eye.z):
            return True
    return False


def pick_target(rnd):
    s = rnd.choices(SURFACES, weights=[w for _, w, *_ in SURFACES])[0]
    name, _, n, fixed_i, fixed_v, axes, ((a0, b0), (a1, b1)), excl = s
    for _ in range(100):
        a, b = rnd.uniform(a0, a1), rnd.uniform(b0, b1)
        if any(e0[0] < a < e1[0] and e0[1] < b < e1[1] for e0, e1 in excl):
            continue
        p = Vector((0, 0, 0))
        p[fixed_i] = fixed_v
        p[axes[0]], p[axes[1]] = a, b
        return name, p, n
    return None


def flight(start, target, rnd, fps):
    """Per-frame positions from start to target (ballistic), None if blocked or too fast."""
    dist = (target - start).length
    for _ in range(8):
        t = max(0.12, dist / rnd.uniform(3.0, 5.5))
        v0 = (target - start) / t - G * (0.5 * t)
        if v0.length > 8.0:
            continue
        frames = max(2, round(t * fps))
        pts = [start + v0 * s + G * (0.5 * s * s) for s in (k / frames * t for k in range(frames + 1))]
        fine = [start + v0 * s + G * (0.5 * s * s) for s in (k / 40 * t for k in range(4, 38))]
        if any(blocked(p) for p in fine):
            continue
        return pts, v0 + G * t
    return None


def splat_mesh(name, centre, n, v_hit, rnd, mat):
    """Brown blob on the wall plane, stretched along the drop's sliding direction, plus satellite dots."""
    tang = v_hit - n * v_hit.dot(n)
    u = tang.normalized() if tang.length > 1e-3 else n.orthogonal().normalized()
    w = n.cross(u).normalized()
    graze = min(1.0, tang.length / max(v_hit.length, 1e-6))
    stretch = 1.0 + 1.6 * graze
    r = rnd.uniform(0.007, 0.022)
    bm = bmesh.new()

    def blob(c, rad, st, count):
        verts = []
        for k in range(count):
            a = 2 * math.pi * k / count
            rr = rad * rnd.uniform(0.65, 1.15)
            x = math.cos(a) * rr * (st if math.cos(a) > 0 else 1.0)
            verts.append(bm.verts.new(c + u * x + w * math.sin(a) * rr + n * LIFT))
        f = bm.faces.new(verts)
        if f.normal.dot(n) < 0:
            f.normal_flip()

    blob(centre, r, stretch, 14)
    for _ in range(rnd.randint(2, 6)):
        along = rnd.uniform(0.8, 2.4) * r * (stretch if rnd.random() < 0.7 else 1.0)
        side = rnd.uniform(-1.2, 1.2) * r
        blob(centre + u * along + w * side, r * rnd.uniform(0.12, 0.3), 1.0, 7)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Translation(-centre))
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = centre
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    return o


def drop_mesh(name, rnd, mat):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rnd.uniform(0.003, 0.006))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    return o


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


def key_drop(o, pts, launch, last):
    o.animation_data_clear()
    hit = launch + len(pts) - 1
    for f in range(1, last + 1):
        i = min(max(f - launch, 0), len(pts) - 1)
        o.location = pts[i]
        o.scale = (1, 1, 1) if launch <= f < hit else (HIDDEN,) * 3
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("scale", frame=f)
    to_nla(o)
    return hit


def key_appear(o, frame, last):
    o.animation_data_clear()
    for f in sorted({1, max(1, frame - 1), frame, last}):
        o.scale = (1, 1, 1) if f >= frame else (HIDDEN,) * 3
        o.keyframe_insert("scale", frame=f)
    to_nla(o)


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
    rnd = random.Random(26)
    muck = material("M_BrushMuck", (0.20, 0.12, 0.05), 0.35)

    shots = []
    per_surface = {}
    tries = 0
    while len(shots) < DROPS:
        tries += 1
        if tries > 5000:
            raise RuntimeError(f"only {len(shots)} free drop paths")
        launch = 1 + rnd.randrange(LAUNCH_FRAMES)
        # the head rises out of the holder during the jerk
        start = Vector((1.18 + rnd.uniform(-0.035, 0.035), 1.0 + rnd.uniform(-0.035, 0.035),
                        0.27 + 0.05 * launch + rnd.uniform(-0.02, 0.02)))
        tgt = pick_target(rnd)
        if tgt is None:
            continue
        name, target, n = tgt
        fl = flight(start, target + n * LIFT, rnd, fps)
        if fl is None:
            continue
        pts, v_hit = fl
        shots.append((launch, pts, v_hit, target, n))
        per_surface[name] = per_surface.get(name, 0) + 1
    C.log("drops per surface", per_surface, "tries", tries)

    last = max(launch + len(pts) - 1 for launch, pts, *_ in shots) + 1
    for i, (launch, pts, v_hit, target, n) in enumerate(shots):
        drop = drop_mesh(f"{PREFIX}Drop_{i:02d}", rnd, muck)
        hit = key_drop(drop, pts, launch, last)
        splat = splat_mesh(f"{PREFIX}Splat_{i:02d}", target, n, v_hit, rnd, muck)
        key_appear(splat, hit, last)
    C.log("frames", last, "=", round(last / fps, 2), "s")

    sc.frame_end = max(sc.frame_end, last)
    sc.frame_set(sc.frame_end)
    if DRY:
        return
    C.save_master()
    C.export_gltf()


main()
