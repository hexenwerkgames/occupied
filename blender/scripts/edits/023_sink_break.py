"""
Edit 023: the cracked sink breaks - the back half (where the mirror hit, towards the brush) snaps off along
the cracks, tips down, hits the floor and shatters. Rigid body simulation, baked to NLA track 'SinkBreak'.
Replaces edit 019's small rim chunk (Sink_Chunk / Sink_ChunkFloor are removed, Sink is whole again).
- Sink (whole, from Sink_pre019) and Sink_Cracks: the intact, cracked sink (unchanged look).
- Sink_Broken / Sink_BrokenCracks (initially_hidden): what stays on the wall.
- SinkBreak_Frag_N (initially_hidden): the piece, glued from fragments that tear apart on impact; the crack
  ribbons that lay on it ride along (second material).
- Soap_SinkFall (initially_hidden, interactable 'soap'): copy of the soap on the rim (edit 032 put it on the
  part that breaks off); it falls with the piece. The runtime swaps it in only if the soap is still there.
- Mirror shards lying in the basin (end of 'MirrorFall') lose their support and fall too: they get a
  second NLA track 'SinkBreak' (their 'MirrorFall' track is muted during the simulation only).
After the bake the rigid body world is removed. Prints the floor impact time (runtime watch delay).
Idempotent: rebuilds its own objects, tracks and actions.

Run once (after 019, 021, 022):
  blender -b --factory-startup --python blender/scripts/edits/023_sink_break.py [-- dry]
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import rb_sim as R  # noqa: E402

bpy = C.bpy
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

DRY = "dry" in C.ARGS
TRACK = "SinkBreak"
PREFIX = "SinkBreak_"
FRAMES = 96
CERAMIC_DENSITY = 2300.0
SHARD_LIFT = 0.003
GLUE = 1.2              # breaking impulse between fragments (tuned: survive the tip, tear on the floor)
rnd = random.Random(23)
SEED = int(C.ARGS[0]) if C.ARGS and C.ARGS[0].isdigit() else 5    # chosen: nothing at the brush, nothing hanging
kick_rnd = random.Random(SEED)       # only the snap varies with the seed, the cut stays the same
# brush + holder column: nothing may come to rest on it or lean against it (the brush can be taken)
BRUSH_XY, BRUSH_R, BRUSH_TOP = Vector((1.18, 1.0)), 0.06, 0.76

# break line across the basin (x from the front edge to the wall), the piece is north of it
BREAK_FROM, BREAK_TO = (0.93, 0.50), (1.32, 0.455)
FRAG_X = (1.065, 1.19)   # two jagged cuts across the piece -> three fragments
Y_OUT, X_LO, X_HI = 0.70, 0.90, 1.36

ALL_LAYERS = tuple(range(20))
COLLIDERS = {
    "Floor": "BOX", "Wall_East": "BOX", "Wall_North": "BOX", "PreWall": "BOX", "Wall_South": "BOX",
    "Sink_Siphon": "CONVEX_HULL", "Sink_SiphonOut": "CONVEX_HULL", "AngleValve": "CONVEX_HULL",
    "SupplyHose": "CONVEX_HULL", "Faucet_Base": "CONVEX_HULL", "Faucet_Spout": "CONVEX_HULL",
    "BrushHolder": "CONVEX_HULL", "Toilet_Bowl": "MESH", "MirrorShard": "BOX",
}


def remove_own():
    for o in list(bpy.data.objects):
        if o.name.startswith((PREFIX, "RBC_", "CUT_")) or o.name in ("Sink_Broken", "Sink_BrokenCracks", "Sink_Chunk",
                                                                      "Sink_ChunkFloor", "Soap_SinkFall"):
            bpy.data.objects.remove(o, do_unlink=True)
    for o in bpy.data.objects:
        R.remove_track(o, TRACK)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    for me in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(me)


def restore_sink():
    sink = C.obj("Sink")
    old = sink.data
    sink.data = bpy.data.meshes["Sink_pre019"].copy()
    sink.data.name = old.name
    bpy.data.meshes.remove(old)
    C.smooth(sink, angle=40)
    return sink


def regions():
    line = R.jagged_line(BREAK_FROM, BREAK_TO, rnd, step=0.02, amp=0.01)
    piece = line + [Vector((X_HI, Y_OUT)), Vector((X_LO, Y_OUT))]
    piece[0] = Vector((X_LO, line[0].y))
    piece[len(line) - 1] = Vector((X_HI, line[-1].y))
    rest = [Vector((X_LO, 0.1)), Vector((X_HI, 0.1))] + list(reversed(piece[:len(line)]))
    # fragments: strips between jagged cuts that run across the piece (from below the break line to beyond y)
    cuts = [R.jagged_line((x + rnd.uniform(-0.01, 0.01), 0.40), (x + rnd.uniform(-0.02, 0.02), Y_OUT), rnd,
                          step=0.02, amp=0.012) for x in FRAG_X]
    bounds = [[Vector((X_LO, 0.40)), Vector((X_LO, Y_OUT))]] + cuts + [[Vector((X_HI, 0.40)), Vector((X_HI, Y_OUT))]]
    strips = [bounds[i] + list(reversed(bounds[i + 1])) for i in range(len(bounds) - 1)]
    return piece, rest, strips


def basin_shards():
    """Mirror pieces resting in the basin at the end of the mirror fall: (object, end matrix)."""
    sc = bpy.context.scene
    out = []
    for o in bpy.data.objects:
        if not (o.name.startswith("MirrorFall_") or o.name == "MirrorShard") or not o.animation_data:
            continue
        tr = next((t for t in o.animation_data.nla_tracks if t.name == "MirrorFall"), None)
        if tr is None or not tr.strips:
            continue
        sc.frame_set(int(tr.strips[0].frame_end))
        m = o.matrix_world.copy()
        if m.to_scale().x < 0.01:
            continue
        t = m.translation
        # lowest point decides: a plate leaning in the basin has its centre far above the rim
        low = min((m @ v.co).z for v in o.data.vertices)
        if 0.94 < t.x < 1.31 and 0.19 < t.y < 0.66 and 0.69 < low < 0.95:
            out.append((o, m))
    return out


def mass_of(o):
    bm_vol = 0.0
    me = o.data
    for p in me.polygons:   # signed volume of a closed-ish shell
        a, b, c = (me.vertices[i].co for i in p.vertices[:3])
        bm_vol += a.dot(b.cross(c)) / 6
    return max(0.05, min(3.0, abs(bm_vol) * CERAMIC_DENSITY))


def main():
    C.open_master()
    remove_own()
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    sink = restore_sink()
    cracks = C.obj("Sink_Cracks")
    crack_mat = cracks.active_material
    piece_poly, rest_poly, strips = regions()
    z0, z1 = 0.6, 0.95

    broken = R.cut_copy(sink, "Sink_Broken", piece_poly, z0, z1, op="DIFFERENCE")
    broken["interactable"] = "sink"
    broken["initially_hidden"] = True
    C.smooth(broken, angle=40)

    piece = R.cut_copy(sink, PREFIX + "Piece", piece_poly, z0, z1, op="INTERSECT")
    frags = []
    for i, strip in enumerate(strips):
        f = R.cut_copy(piece, f"{PREFIX}Frag_{i}", strip, z0, z1, op="INTERSECT")
        if len(f.data.vertices) < 8:
            bpy.data.objects.remove(f, do_unlink=True)
            continue
        f["interactable"] = "sink_chunk"
        f["initially_hidden"] = True
        frags.append(f)
    bpy.data.objects.remove(piece, do_unlink=True)

    # crack ribbons: what lies on the piece goes with its fragment, the rest stays on the wall
    groups = R.split_faces(cracks, strips, mask=piece_poly)
    rest_bm = groups.pop(-1, None)
    for i, f in enumerate(frags):
        if i in groups:
            R.append_faces(f, groups.pop(i), crack_mat)
    if rest_bm is not None:
        me = bpy.data.meshes.new("Sink_BrokenCracks")
        rest_bm.to_mesh(me)
        rest_bm.free()
        me.materials.append(crack_mat)
        bc = bpy.data.objects.new("Sink_BrokenCracks", me)
        bpy.data.collections["Props"].objects.link(bc)
        bc["interactable"] = "sink"
        bc["initially_hidden"] = True
    for f in frags:
        C.smooth(f, angle=40)
        R.origin_to_centre(f)

    shards = basin_shards()
    for o, m in shards:
        for t in o.animation_data.nla_tracks:
            t.mute = True
        o.rotation_mode = "QUATERNION"
        o.matrix_world = Matrix.Translation((0, 0, SHARD_LIFT)) @ m   # no start overlap: would shoot them away
    C.log("shards in the basin:", [o.name for o, _ in shards])

    src = C.obj("Soap")
    soap = src.copy()
    soap.animation_data_clear()
    for k in list(soap.keys()):
        del soap[k]
    soap.name = "Soap_SinkFall"
    for c in src.users_collection:
        c.objects.link(soap)
    soap["interactable"] = "soap"
    soap["initially_hidden"] = True
    soap.rotation_mode = "QUATERNION"
    soap.matrix_world = Matrix.Translation((0, 0, 0.001)) @ src.matrix_world

    old_end = sc.frame_end
    coll, cons = R.setup_world(FRAMES)
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.frame_set(1)
    statics = []
    for name, shape in COLLIDERS.items():
        o = bpy.data.objects.get(name)
        if o is None:
            continue
        R.add_body(o, coll, "PASSIVE", shape, friction=0.6, bounce=0.1, cl=ALL_LAYERS)
        statics.append(o)
    # the part left on the wall only carries the shards: the fragments share its cut faces, and touching
    # it at the start pushes them away - they just drop
    R.add_body(broken, coll, "PASSIVE", "MESH", friction=0.6, bounce=0.1, cl=(1,))
    statics.append(broken)
    bpy.ops.mesh.primitive_cylinder_add(radius=BRUSH_R, depth=BRUSH_TOP, location=(BRUSH_XY.x, BRUSH_XY.y, BRUSH_TOP / 2))
    keep_out = bpy.context.active_object
    keep_out.name = "CUT_BrushKeepOut"
    R.add_body(keep_out, coll, "PASSIVE", "CONVEX_HULL", friction=0.2, bounce=0.2, cl=ALL_LAYERS)
    # layer 0: room + fragments (they stack), layer 1: the part left on the wall + shards. Fragments must not
    # touch the wall part: they share its cut faces and would be shot across the room
    frag_layers = ()
    for f in frags:
        R.add_body(f, coll, "ACTIVE", "CONVEX_HULL", mass=mass_of(f), friction=0.8, bounce=0.02, margin=0.001,
                   cl=(0,))
        f.rigid_body.linear_damping = 0.35
        f.rigid_body.angular_damping = 0.7
    # dry, cracked soap: grips and does not slide across the floor
    R.add_body(soap, coll, "ACTIVE", "BOX", mass=0.11, friction=1.0, bounce=0.0, margin=0.0005,
               cl=(0, 1) + frag_layers)
    soap.rigid_body.linear_damping = 0.6
    soap.rigid_body.angular_damping = 0.9
    for o, _ in shards:
        R.add_body(o, coll, "ACTIVE", "CONVEX_HULL", mass=0.12, friction=0.7, bounce=0.02, margin=0.0005,
                   cl=(0, 1) + frag_layers)
        o.rigid_body.linear_damping = 0.3
        o.rigid_body.angular_damping = 0.5
    for i in range(len(frags)):
        for j in range(i + 1, len(frags)):
            R.glue(frags[i], frags[j], GLUE * rnd.uniform(0.8, 1.2), cons)
    # snap: the piece tips about the break line, its free edge going down
    pivot = Vector(((BREAK_FROM[0] + BREAK_TO[0]) / 2, (BREAK_FROM[1] + BREAK_TO[1]) / 2, 0.80))
    # the piece just drops (a hint of tilt so it does not land perfectly flat): no throw, no tipping over
    R.kick(frags, pivot, Quaternion((1, 0, 0), math.radians(-kick_rnd.uniform(0.3, 1.0))) @
           Quaternion((0, 0, 1), math.radians(kick_rnd.uniform(-1, 1))),
           Vector((0.0, 0.0, -0.002)))

    bodies = frags + [o for o, _ in shards] + [soap]
    poses = R.bake(bodies, FRAMES)
    C.log("frozen frames:", R.freeze_jitter(poses))
    last = R.settle_frame(poses, FRAMES)

    # first floor contact of any fragment -> watch delay
    hit = next((k + 1 for k in range(FRAMES) for f in frags
                if min((poses[f.name][k] @ v.co).z for v in f.data.vertices) < 0.004), FRAMES)
    for f in frags:
        R.log_pose(f.name, poses[f.name][last - 1])
    for o, _ in shards:
        R.log_pose(o.name, poses[o.name][last - 1])
    sep = max((poses[a.name][last - 1].translation - poses[b.name][last - 1].translation).length
              - (poses[a.name][0].translation - poses[b.name][0].translation).length
              for a in frags for b in frags if a != b)
    C.log("frames", last, "floor hit frame", hit, "=", round((hit - 1) / fps, 2), "s; max fragment separation",
          round(sep, 3))

    # nothing may rest near the brush column, and nothing may hang in the air outside the basin
    bad = []
    for o in bodies:
        m = poses[o.name][last - 1]
        pts = [m @ v.co for v in o.data.vertices]
        c = sum(pts, Vector()) / len(pts)
        near = min((Vector((p.x, p.y)) - BRUSH_XY).length for p in pts) < BRUSH_R + 0.02
        in_basin = 0.94 < c.x < 1.31 and 0.19 < c.y < 0.52 and c.z > 0.6
        if near or (min(p.z for p in pts) > 0.03 and not in_basin):
            bad.append(o.name)
    C.log("seed", SEED, "at the brush / hanging:", bad)
    R.remove_world(frags + [soap], coll, cons)
    bpy.data.objects.remove(keep_out, do_unlink=True)
    for o in statics:
        assert o.rigid_body is None, o.name
    for f in frags:
        R.key_track(f, poses[f.name], last, TRACK)
    R.key_track(soap, poses[soap.name], last, TRACK)
    R.log_pose(soap.name, poses[soap.name][last - 1])
    for o, m in shards:
        for t in o.animation_data.nla_tracks:
            t.mute = False
        R.key_track(o, poses[o.name], last, TRACK, keep_existing=True)
    sc.frame_end = max(last, old_end)
    sc.frame_set(sc.frame_end)
    if DRY:
        return
    C.save_master()
    C.export_gltf()


main()
