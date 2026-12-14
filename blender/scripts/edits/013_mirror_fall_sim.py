"""
Edit 013: the mirror falls - rigid body simulation, baked to keyframes, exported as glTF animation
'MirrorFall' (NLA track name; all fall parts share it, the exporter merges them into one animation).

Replaces edit 012's static broken mirror (MirrorBroken_*, MirrorShard). The fall parts start exactly where
the hanging mirror is (crooked, hinge state 'closed'):
- MirrorFall_Plate: invisible carrier during the simulation only (deleted after the bake): the glass is glued
  to it until the first hit, so the mirror falls as one pane.
- MirrorFall_Pane: the intact glass, shown until the first hit.
- MirrorFall_Glass_NNx: glass wedges around the impact point, each split in four (a-d); at the first hit every
  glue breaks and all pieces fall on their own - nothing of the mirror stays in one piece.
- MirrorFall_Chip_NN: small chips at the impact point.
- MirrorShard: one long wedge - the shard to pick up.
- Soap_Floor is reset to edit 012's static pose (the soap is not part of the fall: it was hardly ever hit).
The mirror gets a kick in the first frames (kinematic, the plunger stick hitting its lower corner);
everything else is gravity, friction and collisions against the room (sink, faucet, siphon, walls,
floor, toilet). Glass does not collide with the plate or other glass (avoids exploding overlaps).
After the bake the rigid body world is removed; the scene frame is left on the last frame, so the
static node transforms in the glTF are the final resting pose.

Idempotent: removes and rebuilds its own objects and actions.

Run once (after 012):
  blender -b --factory-startup --python blender/scripts/edits/013_mirror_fall_sim.py [-- <seed>] [dry]
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bmesh  # noqa: E402
import common as C  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

bpy = C.bpy
SEED = int(C.ARGS[0]) if C.ARGS and C.ARGS[0].isdigit() else 11   # chosen: big shard on the floor by the south wall, coin clear
DRY = "dry" in C.ARGS
RENDER = "render" in C.ARGS   # with dry: workbench frames of the fall into blender/renders
KICK_DEG = 4.0
KICK_OUT = 0.012     # simulate and report only, do not save/export
rnd = random.Random(SEED)

TRACK = "MirrorFall"
FPS = 24
SIM_FRAMES = 168         # 7 s, the bake is cut where everything rests
GLASS_DENSITY = 2500.0   # kg/m3
GLASS_T = 0.003
OLD = ["MirrorBroken_Plate", "MirrorBroken_Glass", "MirrorBroken_FloorShards", "MirrorShard"]

# passive colliders: name -> collision shape
COLLIDERS = {
    "Floor": "BOX", "Wall_East": "BOX", "Wall_South": "BOX", "Wall_North": "BOX", "PreWall": "BOX",
    "Wall_West_S": "BOX", "Wall_West_N": "BOX", "Door": "BOX",
    "Sink": "MESH", "Faucet_Base": "CONVEX_HULL", "Faucet_Spout": "CONVEX_HULL", "Faucet_Lever": "CONVEX_HULL",
    "Faucet_LeverArm": "BOX", "Sink_Siphon": "CONVEX_HULL", "Sink_SiphonOut": "CONVEX_HULL",
    "AngleValve": "CONVEX_HULL", "SupplyHose": "CONVEX_HULL",
    "Toilet_Bowl": "MESH", "Toilet_Seat": "MESH", "Toilet_Lid": "BOX",
    # the plunger is still there while the mirror falls (when it fell first) or just being yanked up -
    # either way the pieces must not end up on the coin underneath it
    "Plunger_Cup": "CONVEX_HULL", "Plunger_Stick": "CONVEX_HULL",
    "BrushHolder": "CONVEX_HULL", "TrashBin": "CONVEX_HULL", "TrashBin_Lid": "CONVEX_HULL",
}


def layers(*idx):
    return [i in idx for i in range(20)]


def new_object(name, bm, mat, matrix):
    """Object from a bmesh given in world space; origin moved to the vertex centroid."""
    centre = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    rot = matrix.to_quaternion()
    inv = rot.to_matrix().inverted()
    for v in bm.verts:
        v.co = inv @ (v.co - centre)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat:
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = rot
    o.location = centre
    o["initially_hidden"] = True
    return o


def prism(bm, pts, x0, x1, to_world):
    """Triangle/polygon (mirror-local y,z) extruded between local x0..x1, in world space."""
    front = [bm.verts.new(to_world @ Vector((x0, p[0], p[1]))) for p in pts]
    back = [bm.verts.new(to_world @ Vector((x1, p[0], p[1]))) for p in pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(pts)
    for k in range(n):
        bm.faces.new([front[(k + 1) % n], front[k], back[k], back[(k + 1) % n]])


def inset(tri, d):
    c = sum(tri, Vector((0, 0))) / 3
    return [p + (c - p).normalized() * d for p in tri]


def area(tri):
    a, b, c = tri
    return abs((b - a).x * (c - a).y - (b - a).y * (c - a).x) / 2


def build_parts():
    mirror = C.obj("Mirror")
    frame = C.obj("Mirror_Frame")
    hook = mirror.matrix_world.copy()          # mirror-local -> world (origin = hanging point)
    chrome = frame.active_material
    glass_mat = bpy.data.materials.get("M_MirrorShard")

    # backing plate = the frame
    bm = bmesh.new()
    prism(bm, [(-0.225, -0.57), (0.225, -0.57), (0.225, 0.01), (-0.225, 0.01)], -0.006, -0.001, hook)
    plate = new_object("MirrorFall_Plate", bm, chrome, hook)
    plate["interactable"] = "mirror"

    # glass: wedges around the impact point (lower left, where the plunger stick hit)
    gw, z_lo, z_hi = 0.213, -0.558, -0.002
    impact = Vector((-0.08, -0.43))
    outline = []
    for i in range(13):
        a = 2 * math.pi * i / 13 + rnd.uniform(-0.15, 0.15)
        d = Vector((math.cos(a), math.sin(a)))
        ts = []
        if abs(d.x) > 1e-6:
            ts.append(((gw if d.x > 0 else -gw) - impact.x) / d.x)
        if abs(d.y) > 1e-6:
            ts.append(((z_hi if d.y > 0 else z_lo) - impact.y) / d.y)
        p = impact + d * min(ts)
        outline.append(Vector((max(-gw, min(gw, p.x)), max(z_lo, min(z_hi, p.y)))))

    parts = []   # (object, glue impulse threshold)
    shard_i = max(range(len(outline)), key=lambda i: (outline[i] - impact).length)   # longest wedge = pickup
    chip_r = 0.06
    for i in range(len(outline)):
        p0, p1 = outline[i], outline[(i + 1) % len(outline)]
        if i == shard_i:
            bm = bmesh.new()
            prism(bm, inset([impact, p0, p1], 0.003), -0.009, -0.006, hook)
            o = new_object("MirrorShard", bm, glass_mat, hook)
            o["interactable"] = "mirror_shard"
            parts.append((o, 0.03))
            continue
        # split each wedge: small chip at the impact point, the rest stays glued harder
        q0 = impact + (p0 - impact).normalized() * chip_r
        q1 = impact + (p1 - impact).normalized() * chip_r
        bm = bmesh.new()
        prism(bm, inset([impact, q0, q1], 0.0025), -0.009, -0.006, hook)
        chip = new_object(f"MirrorFall_Chip_{i:02d}", bm, glass_mat, hook)
        chip["interactable"] = "mirror"
        parts.append((chip, 0.02))
        # the rest of the wedge in four (half as wide, half as long): shards about half the size
        r0, r1 = (q0 + p0) / 2, (q1 + p1) / 2
        qm = impact + ((q0 + q1) / 2 - impact).normalized() * chip_r
        pm = (p0 + p1) / 2
        rm = (qm + pm) / 2
        for k, quad in enumerate(([q0, r0, rm, qm], [qm, rm, r1, q1], [r0, p0, pm, rm], [rm, pm, p1, r1])):
            c = sum(quad, Vector((0, 0))) / 4
            quad = [p + (c - p).normalized() * 0.003 for p in quad]
            bm = bmesh.new()
            prism(bm, quad, -0.009, -0.006, hook)
            o = new_object(f"MirrorFall_Glass_{i:02d}{'abcd'[k]}", bm, glass_mat, hook)
            o["interactable"] = "mirror"
            parts.append((o, rnd.uniform(0.03, 0.15)))
    # intact glass for the fall until the first hit; it is swapped for the pieces in the impact frame
    bm = bmesh.new()
    prism(bm, [(-gw, z_lo), (gw, z_lo), (gw, z_hi), (-gw, z_hi)], -0.009, -0.006, hook)
    pane = new_object("MirrorFall_Pane", bm, glass_mat, hook)
    pane["interactable"] = "mirror"
    return plate, parts, pane


def mass_of(o, thickness):
    me = o.data
    a = sum(p.area for p in me.polygons) / 2      # front + back faces dominate
    return max(0.005, a * thickness * GLASS_DENSITY)


def setup_world():
    sc = bpy.context.scene
    if sc.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.substeps_per_frame = 40
    w.solver_iterations = 40
    w.point_cache.frame_start = 1
    w.point_cache.frame_end = SIM_FRAMES
    sc.frame_start, sc.frame_end = 1, SIM_FRAMES
    coll = bpy.data.collections.get("RigidBodyWorld") or bpy.data.collections.new("RigidBodyWorld")
    w.collection = coll
    cons = bpy.data.collections.get("RigidBodyConstraints") or bpy.data.collections.new("RigidBodyConstraints")
    w.constraints = cons
    return coll, cons


def add_body(o, coll, kind, shape, mass=1.0, cl=(0, 1), friction=0.6, bounce=0.1):
    coll.objects.link(o)
    rb = o.rigid_body
    rb.type = kind
    rb.collision_shape = shape
    rb.mass = mass
    rb.friction = friction
    rb.restitution = bounce
    rb.use_margin = True
    rb.collision_margin = 0.0008
    rb.collision_collections = layers(*cl)
    rb.linear_damping = 0.05
    rb.angular_damping = 0.1
    return rb


def glue(a, b, threshold, cons):
    e = bpy.data.objects.new(f"RBC_{b.name}", None)
    bpy.context.scene.collection.objects.link(e)
    e.location = b.location
    cons.objects.link(e)
    c = e.rigid_body_constraint
    c.type = "FIXED"
    c.object1, c.object2 = a, b
    c.use_breaking = True
    c.breaking_threshold = threshold
    c.disable_collisions = True
    return e


def kick(objs, plate):
    """Kinematic frames 1-3: the plunger stick knocks the lower corner up and out."""
    pivot = plate.matrix_world.translation.copy() + Vector((0, 0, 0.29))   # roughly the hook
    rot = (Quaternion((0, 1, 0), math.radians(KICK_DEG)) @ Quaternion((1, 0, 0), math.radians(-4)))
    move = Vector((-KICK_OUT, 0.006, 0.012))
    delta = Matrix.Translation(pivot + move) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-pivot)
    for o in objs:
        o.rigid_body.kinematic = True
        o.keyframe_insert("location", frame=1)
        o.keyframe_insert("rotation_quaternion", frame=1)
        o.rigid_body.keyframe_insert("kinematic", frame=3)
        m = delta @ o.matrix_world
        o.location = m.translation
        o.rotation_quaternion = m.to_quaternion()
        o.keyframe_insert("location", frame=3)
        o.keyframe_insert("rotation_quaternion", frame=3)
        o.rigid_body.kinematic = False
        o.rigid_body.keyframe_insert("kinematic", frame=4)


def bake(objs):
    sc = bpy.context.scene
    poses = {o.name: [] for o in objs}
    for f in range(1, SIM_FRAMES + 1):
        sc.frame_set(f)
        for o in objs:
            poses[o.name].append(o.matrix_world.copy())
    return poses


UNBREAKABLE = 1e9
HIDDEN = 1e-4   # glTF has no visibility track: hidden = scaled to (almost) nothing


def write_animation(objs, poses, last, visible_from=None, visible_until=None):
    """Keys every frame. visible_from/until: name -> Blender frame; outside it the part is scaled away."""
    visible_from, visible_until = visible_from or {}, visible_until or {}
    for o in objs:
        o.animation_data_clear()
        o.rotation_mode = "QUATERNION"
        prev = None
        for f, m in enumerate(poses[o.name][:last], start=1):
            loc, q = m.translation, m.to_quaternion()
            if prev is not None and q.dot(prev) < 0:
                q.negate()        # keep the quaternion path continuous
            prev = q
            o.location, o.rotation_quaternion = loc, q
            shown = visible_from.get(o.name, 0) <= f < visible_until.get(o.name, last + 1)
            o.scale = (1, 1, 1) if shown else (HIDDEN,) * 3
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_quaternion", frame=f)
            if o.name in visible_from or o.name in visible_until:
                o.keyframe_insert("scale", frame=f)
        ad = o.animation_data
        action = ad.action
        action.name = f"{TRACK}_{o.name}"
        track = ad.nla_tracks.new()
        track.name = TRACK
        strip = track.strips.new(TRACK, 1, action)
        if hasattr(strip, "action_slot") and hasattr(ad, "action_slot") and ad.action_slot:
            strip.action_slot = ad.action_slot
        ad.action = None


def impact_frame(plate, poses):
    """First frame where the plate stops falling freely (its acceleration differs from gravity)."""
    g = Vector((0, 0, -9.81 / FPS ** 2))
    ps = [m.translation for m in poses[plate.name]]
    for f in range(5, len(ps) - 1):        # frame index f = Blender frame f + 1; kick ends at frame 4
        acc = ps[f + 1] - 2 * ps[f] + ps[f - 1]
        if (acc - g).length > 0.003:
            return f + 1                     # Blender frame of the first contact
    return len(ps)


def first_breaks(plate, parts, poses):
    """Blender frame at which each part first moved > 2 mm relative to the plate."""
    out = []
    p0 = poses[plate.name][0].inverted()
    for o, _ in parts:
        rel0 = p0 @ poses[o.name][0].translation
        for f, (pm, om) in enumerate(zip(poses[plate.name], poses[o.name]), start=1):
            if (pm.inverted() @ om.translation - rel0).length > 0.002:
                out.append((f, o.name))
                break
    return sorted(out)


def report(plate, parts, poses, last):
    """How many glass parts came off the plate (moved > 3 cm relative to it)."""
    p_end = poses[plate.name][last - 1]
    p_start = poses[plate.name][0]
    loose = 0
    for o, _ in parts:
        rel0 = p_start.inverted() @ poses[o.name][0].translation
        rel1 = p_end.inverted() @ poses[o.name][last - 1].translation
        loose += (rel1 - rel0).length > 0.03
    end = {o: poses[o][last - 1].translation for o in poses}
    C.log("seed", SEED, "loose parts", loose, "of", len(parts), "frames", last)
    for n in ("MirrorShard",):
        t = end[n]
        C.log("  end", n, round(t.x, 3), round(t.y, 3), round(t.z, 3))
    lo = min(t.z for n, t in end.items() if n != "MirrorFall_Plate")
    out = [n for n, t in end.items() if n != "MirrorFall_Plate" and not (-0.01 < t.x < 1.31 and -0.01 < t.y < 1.31) or t.z < -0.01]
    C.log("  lowest z", round(lo, 4), "outside room:", out)
    # nothing may end up where the plunger stands / the coin lies (the plunger is still there if the
    # mirror fell first; the coin must stay reachable)
    blocked = []
    for n in end:
        if n == "MirrorFall_Plate":
            continue
        o = bpy.data.objects[n]
        pts = [poses[n][last - 1] @ Vector(c) for c in o.bound_box]
        # the coin itself (1.19..1.214, 0.07..0.094) plus 1.5 cm: it must stay visible and clickable
        if (min(p.x for p in pts) < 1.229 and max(p.x for p in pts) > 1.175 and min(p.y for p in pts) < 0.109
                and max(p.y for p in pts) > 0.055 and min(p.z for p in pts) < 0.03):
            blocked.append(n)
    C.log("  in plunger/coin zone:", blocked)


SETTLE_FROM = 40      # frame index: everything has landed by then (~1.7 s)
SETTLE_K = 10         # frames: time constant of the slow-down; motion converges to the pose at SETTLE_FROM + K


def settle_time(poses):
    """Bullet keeps thin shards jittering on the basin mesh for seconds. From SETTLE_FROM on the baked time
    runs slower and slower (tau = T0 + K (1 - e^-(f-T0)/K), same speed at T0), so every leftover motion
    eases out into a rest pose instead of buzzing."""
    for name, ps in poses.items():
        out = list(ps[:SETTLE_FROM + 1])
        for i in range(SETTLE_FROM + 1, len(ps)):
            tau = SETTLE_FROM + SETTLE_K * (1 - math.exp(-(i - SETTLE_FROM) / SETTLE_K))
            a, k = int(tau), tau - int(tau)
            m0, m1 = ps[a], ps[min(a + 1, len(ps) - 1)]
            loc = m0.translation.lerp(m1.translation, k)
            rot = m0.to_quaternion().slerp(m1.to_quaternion(), k)
            out.append(Matrix.Translation(loc) @ rot.to_matrix().to_4x4())
        poses[name] = out


FREEZE_DIST = 0.004                  # m
FREEZE_ANGLE = math.radians(4)


def freeze_jitter(poses):
    """Bullet lets thin shards rock on the curved basin for seconds. From the first frame after which a
    part never strays more than a few mm / degrees again, hold that pose. Returns the frozen frame count."""
    frozen = 0
    for name, ps in poses.items():
        n = len(ps)
        # walk backwards: remember the spread of all later poses relative to frame f
        for f in range(n - 1, 0, -1):
            base_t, base_q = ps[f - 1].translation, ps[f - 1].to_quaternion()
            if any((ps[g].translation - base_t).length > FREEZE_DIST
                   or ps[g].to_quaternion().rotation_difference(base_q).angle > FREEZE_ANGLE
                   for g in range(f, n)):
                hold = f                 # 0-based index of the first pose to hold
                break
        else:
            hold = 0
        if DRY:
            C.log("   rest from frame", hold + 1, name, "total drift after %.0f%% of the time" % (100 * hold / n))
        if hold < n - 1:
            for g in range(hold + 1, n):
                ps[g] = ps[hold].copy()
            frozen += n - 1 - hold
    return frozen


def settle_frame(poses):
    """First frame after which nothing moves more than 0.5 mm per frame."""
    last = SIM_FRAMES
    for f in range(SIM_FRAMES - 1, 4, -1):
        moving = any((ps[f].translation - ps[f - 1].translation).length > 0.0005 for ps in poses.values())
        if moving:
            last = min(SIM_FRAMES, f + 2)
            break
    return last


def render_frames(last):
    sc = bpy.context.scene
    cam = C.obj("RenderCam")
    cam.location = (0.25, 0.55, 1.45)
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = C.look_quat(cam.location, (1.1, 0.42, 0.55))
    cam.data.lens = 18
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 640, 480
    for o in bpy.data.objects:
        if o.get("initially_hidden") and not o.name.startswith(("MirrorFall", "MirrorShard", "Soap_Floor")):
            o.hide_render = True
    for n in ("Mirror", "Mirror_Frame", "Soap", "Ceiling", "Lamp_Panel"):
        C.obj(n).hide_render = True
    os.makedirs(C.RENDER_DIR, exist_ok=True)
    for f in sorted({1, 4, 7, 10, 13, 16, 20, 26, last}):
        sc.frame_set(min(f, last))
        sc.render.filepath = os.path.join(C.RENDER_DIR, f"fall_{SEED}_{f:03d}.png")
        bpy.ops.render.render(write_still=True)


def main():
    C.open_master()
    for n in OLD + [o.name for o in bpy.data.objects if o.name.startswith(("MirrorFall_", "RBC_"))]:
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_set(1)

    soap = C.obj("Soap_Floor")
    soap.animation_data_clear()
    soap.rotation_mode = "QUATERNION"
    soap.location = (0.97, 0.17, C.obj("Soap").dimensions.z / 2)
    soap.rotation_quaternion = Quaternion((0, 0, 1), 0.6)

    plate, parts, pane = build_parts()
    coll, cons = setup_world()
    for name, shape in COLLIDERS.items():
        add_body(C.obj(name), coll, "PASSIVE", shape, friction=0.5, bounce=0.15)
    add_body(plate, coll, "ACTIVE", "BOX", mass=1.4, cl=(0,), friction=0.45, bounce=0.1)
    glues = []
    for o, threshold in parts:
        add_body(o, coll, "ACTIVE", "CONVEX_HULL", mass=mass_of(o, GLASS_T), cl=(1,), friction=0.5, bounce=0.2)
        glues.append((glue(plate, o, UNBREAKABLE, cons), threshold))
    moving = [plate] + [o for o, _ in parts]
    kick(moving, plate)

    # pass 1: unbreakable glass -> frame of the first hit (faucet or sink)
    poses = bake(moving)
    hit = impact_frame(plate, poses)
    # pass 2: identical up to the hit; then every glue breaks: the mirror shatters completely
    for e, threshold in glues:
        c = e.rigid_body_constraint
        c.breaking_threshold = UNBREAKABLE
        c.keyframe_insert("breaking_threshold", frame=hit - 1)
        c.breaking_threshold = 0.0
        c.keyframe_insert("breaking_threshold", frame=hit)
    sc.rigidbody_world.point_cache.frame_end = SIM_FRAMES   # property touch -> cache reset
    bpy.context.view_layer.update()
    sc.frame_set(1)
    poses = bake(moving)
    settle_time(poses)
    C.log("held frames (jitter removed):", freeze_jitter(poses))
    last = settle_frame(poses)
    report(plate, parts, poses, last)
    hit2 = impact_frame(plate, poses)
    assert hit2 == hit, (hit, hit2)
    breaks = first_breaks(plate, parts, poses)
    C.log("impact frame", hit, "first breaks", breaks[:6])
    if DRY:
        corners = [Vector(c) for c in plate.bound_box]
        for f in range(2, 12):
            m = poses[plate.name][f - 1]
            w = [m @ c for c in corners]
            C.log("  f", f, "min x %.3f max x %.3f min z %.3f" % (min(v.x for v in w), max(v.x for v in w), min(v.z for v in w)))

    # remove the simulation, keep the motion as keyframes in NLA track 'MirrorFall'
    statics = list(COLLIDERS)
    for name in statics:
        o = C.obj(name)
        if o.rigid_body:
            bpy.context.view_layer.objects.active = o
            o.select_set(True)
    for o in list(cons.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for o in moving:
        o.animation_data_clear()
    bpy.ops.rigidbody.world_remove()
    for c in (coll, cons):
        bpy.data.collections.remove(c)
    for name in statics:
        o = C.obj(name)
        assert o.rigid_body is None, name
    # the pane rides on the plate until the first hit, then the glass pieces take over
    offset = poses[plate.name][0].inverted() @ pane.matrix_world
    poses[pane.name] = [m @ offset for m in poses[plate.name]]
    visible_from = {o.name: hit for o, _ in parts}
    write_animation([o for o, _ in parts] + [pane], poses, last, visible_from, {pane.name: hit})
    pane.scale = (HIDDEN,) * 3
    bpy.data.objects.remove(plate, do_unlink=True)   # the carrier is not part of the scene
    sc.frame_start, sc.frame_end = 1, last
    sc.frame_set(last)
    if DRY:
        if RENDER:
            render_frames(last)
        return
    C.save_master()
    C.export_gltf()


main()
