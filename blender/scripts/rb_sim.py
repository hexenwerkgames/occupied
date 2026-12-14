"""Rigid body helpers for baked break-and-fall animations (edits 023, 024; edit 013 has its own copy).

Workflow: build pieces -> setup_world -> add_body / glue -> bake -> freeze_jitter -> settle_frame ->
remove_world -> key_track (one NLA track per animation; the glTF exporter merges a track name into one
animation)."""

import math

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import common as C

HIDDEN = 1e-4   # glTF has no visibility track: hidden = scaled to (almost) nothing


def layers(*idx):
    return [i in idx for i in range(20)]


def setup_world(frames, substeps=40):
    sc = bpy.context.scene
    if sc.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    w = sc.rigidbody_world
    w.substeps_per_frame = substeps
    w.solver_iterations = 40
    w.point_cache.frame_start = 1
    w.point_cache.frame_end = frames
    coll = bpy.data.collections.get("RigidBodyWorld") or bpy.data.collections.new("RigidBodyWorld")
    w.collection = coll
    cons = bpy.data.collections.get("RigidBodyConstraints") or bpy.data.collections.new("RigidBodyConstraints")
    w.constraints = cons
    return coll, cons


def add_body(o, coll, kind, shape, mass=1.0, cl=(0, 1), friction=0.6, bounce=0.1, margin=0.0008):
    coll.objects.link(o)
    rb = o.rigid_body
    rb.type = kind
    rb.collision_shape = shape
    rb.mass = mass
    rb.friction = friction
    rb.restitution = bounce
    rb.use_margin = True
    rb.collision_margin = margin
    rb.collision_collections = layers(*cl)
    rb.linear_damping = 0.05
    rb.angular_damping = 0.1
    return rb


def glue(a, b, threshold, cons):
    e = bpy.data.objects.new(f"RBC_{a.name}_{b.name}", None)
    bpy.context.scene.collection.objects.link(e)
    e.location = (a.location + b.location) / 2
    cons.objects.link(e)
    c = e.rigid_body_constraint
    c.type = "FIXED"
    c.object1, c.object2 = a, b
    c.use_breaking = True
    c.breaking_threshold = threshold
    c.disable_collisions = True
    return e


def kick(objs, pivot, rot, move, frames=3):
    """Kinematic frames 1..frames: the bodies turn by rot about pivot and shift by move, then fall freely."""
    delta = Matrix.Translation(Vector(pivot) + Vector(move)) @ rot.to_matrix().to_4x4() @ Matrix.Translation(-Vector(pivot))
    for o in objs:
        o.rotation_mode = "QUATERNION"
        o.rigid_body.kinematic = True
        o.keyframe_insert("location", frame=1)
        o.keyframe_insert("rotation_quaternion", frame=1)
        o.rigid_body.keyframe_insert("kinematic", frame=frames)
        m = delta @ o.matrix_world
        o.location = m.translation
        o.rotation_quaternion = m.to_quaternion()
        o.keyframe_insert("location", frame=frames)
        o.keyframe_insert("rotation_quaternion", frame=frames)
        o.rigid_body.kinematic = False
        o.rigid_body.keyframe_insert("kinematic", frame=frames + 1)


def bake(objs, frames):
    sc = bpy.context.scene
    poses = {o.name: [] for o in objs}
    for f in range(1, frames + 1):
        sc.frame_set(f)
        for o in objs:
            poses[o.name].append(o.matrix_world.copy())
    return poses


def freeze_jitter(poses, dist=0.004, angle=math.radians(4)):
    """From the first frame after which a body never strays more than a few mm / degrees again, hold it."""
    frozen = 0
    for name, ps in poses.items():
        n = len(ps)
        hold = 0
        for f in range(n - 1, 0, -1):
            bt, bq = ps[f - 1].translation, ps[f - 1].to_quaternion()
            if any((ps[g].translation - bt).length > dist or ps[g].to_quaternion().rotation_difference(bq).angle > angle
                   for g in range(f, n)):
                hold = f
                break
        for g in range(hold + 1, n):
            ps[g] = ps[hold].copy()
        frozen += max(0, n - 1 - hold)
    return frozen


def settle_frame(poses, frames):
    """First frame after which nothing moves more than 0.5 mm per frame."""
    for f in range(frames - 1, 4, -1):
        if any((ps[f].translation - ps[f - 1].translation).length > 0.0005 for ps in poses.values()):
            return min(frames, f + 2)
    return 5


def remove_world(kicked, coll, cons):
    """kicked: bodies whose kinematic kick keys must go (only those: others may carry NLA tracks)."""
    for o in list(cons.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for o in kicked:
        o.animation_data_clear()
    bpy.ops.rigidbody.world_remove()
    for c in (coll, cons):
        bpy.data.collections.remove(c)


def key_track(o, poses, last, track, visible_from=None, keep_existing=False):
    """Keys every frame into a new NLA track. visible_from: frame before which the body is scaled away.
    keep_existing: keep the object's other NLA tracks (e.g. a shard that already has its fall)."""
    if not keep_existing:
        o.animation_data_clear()
    o.rotation_mode = "QUATERNION"
    prev = None
    for f, m in enumerate(poses[:last], start=1):
        loc, q = m.translation, m.to_quaternion()
        if prev is not None and q.dot(prev) < 0:
            q.negate()
        prev = q
        o.location, o.rotation_quaternion = loc, q
        if visible_from is not None:
            o.scale = (1, 1, 1) if f >= visible_from else (HIDDEN,) * 3
            o.keyframe_insert("scale", frame=f)
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_quaternion", frame=f)
    ad = o.animation_data
    action = ad.action
    action.name = f"{track}_{o.name}"
    t = ad.nla_tracks.new()
    t.name = track
    strip = t.strips.new(track, 1, action)
    if hasattr(strip, "action_slot") and hasattr(ad, "action_slot") and ad.action_slot:
        strip.action_slot = ad.action_slot
    ad.action = None


def remove_track(o, track):
    ad = o.animation_data
    if ad is None:
        return
    for t in [t for t in ad.nla_tracks if t.name == track]:
        ad.nla_tracks.remove(t)
    for a in [a for a in bpy.data.actions if a.name == f"{track}_{o.name}"]:
        bpy.data.actions.remove(a)


# --- cutting -------------------------------------------------------------------

def jagged_line(p0, p1, rnd, step=0.018, amp=0.008):
    """Polyline from p0 to p1 (2D) with random sideways offsets (ends fixed)."""
    p0, p1 = Vector(p0), Vector(p1)
    n = max(2, round((p1 - p0).length / step))
    side = Vector((-(p1 - p0).y, (p1 - p0).x)).normalized()
    pts = []
    for i in range(n + 1):
        t = i / n
        off = 0 if i in (0, n) else rnd.uniform(-amp, amp)
        pts.append(p0.lerp(p1, t) + side * off)
    return pts


def prism_object(name, poly, z0, z1):
    """Vertical prism over a 2D polygon (counter-clockwise or not), world space."""
    bm = bmesh.new()
    bot = [bm.verts.new((p.x, p.y, z0)) for p in poly]
    top = [bm.verts.new((p.x, p.y, z1)) for p in poly]
    bm.faces.new(bot)
    bm.faces.new(list(reversed(top)))
    n = len(poly)
    for k in range(n):
        bm.faces.new((bot[k], bot[(k + 1) % n], top[(k + 1) % n], top[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def boolean(target, cutter, op):
    mod = target.modifiers.new("CUT", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def cut_copy(src, name, poly, z0, z1, op="INTERSECT"):
    """Copy of src (same transform) cut by a vertical prism over poly."""
    o = bpy.data.objects.new(name, src.data.copy())
    o.data.name = name
    bpy.data.collections["Props"].objects.link(o)
    o.matrix_world = src.matrix_world.copy()
    cutter = prism_object("CUT_" + name, poly, z0, z1)
    boolean(o, cutter, op)
    bpy.data.objects.remove(cutter, do_unlink=True)
    if "sharp_edge" in o.data.attributes:
        o.data.attributes.remove(o.data.attributes["sharp_edge"])
    return o


def origin_to_centre(o):
    """Origin at the vertex centroid (world), rotation identity: what the rigid body solver expects."""
    mw = o.matrix_world.copy()
    o.data.transform(mw)
    pts = [v.co for v in o.data.vertices]
    c = sum(pts, Vector()) / len(pts)
    o.data.transform(Matrix.Translation(-c))
    o.matrix_world = Matrix.Translation(c)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Quaternion()


def point_in_poly(p, poly):
    inside = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a.y > p.y) != (b.y > p.y):
            x = a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y)
            if p.x < x:
                inside = not inside
    return inside


def split_faces(src_obj, polys, mask=None):
    """Faces of src_obj (world space) grouped by the 2D polygon containing their centre; -1 = none
    (also when the centre lies outside the optional mask polygon).
    Returns {index: bmesh} with the faces copied, in world space."""
    me = src_obj.data
    mw = src_obj.matrix_world
    out = {}
    for poly in me.polygons:
        pts = [mw @ me.vertices[i].co for i in poly.vertices]
        c = sum(pts, Vector()) / len(pts)
        idx = -1
        if mask is None or point_in_poly(c.to_2d(), mask):
            idx = next((i for i, pl in enumerate(polys) if point_in_poly(c.to_2d(), pl)), -1)
        bm = out.setdefault(idx, bmesh.new())
        bm.faces.new([bm.verts.new(p) for p in pts])
    return out


def append_faces(o, bm_world, material):
    """Adds the faces of a world-space bmesh to object o with an extra material slot."""
    if material.name not in [m.name for m in o.data.materials if m]:
        o.data.materials.append(material)
    slot = [m.name if m else "" for m in o.data.materials].index(material.name)
    inv = o.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for f in bm_world.faces:
        nf = bm.faces.new([bm.verts.new(inv @ v.co) for v in f.verts])
        nf.material_index = slot
    bm.to_mesh(o.data)
    bm.free()
    bm_world.free()


def log_pose(name, m):
    t = m.translation
    C.log("  end", name, round(t.x, 3), round(t.y, 3), round(t.z, 3))
