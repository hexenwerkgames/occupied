"""
Edit 024: the toilet lid gives way under the player's weight (after fishing the note out of the vent the
player hurries down, then it cracks). Star cracks from where the foot stood; the push of the jump throws the
pieces outwards, they tip over the seat edge and land on the floor around the toilet - the bowl stays free
(the plunger still has to fit in). A short stump stays at the hinge.
- LidBreak_Back (initially_hidden, static): the strip at the hinge.
- LidBreak_Wedge_N (initially_hidden): rigid body pieces, baked to NLA track 'LidBreak'.
Toilet_Lid itself is unchanged (the runtime hides it when the lid is broken; it must be closed then).
Idempotent: rebuilds its own objects and actions.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/024_lid_break.py [-- dry]
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import rb_sim as R  # noqa: E402

bpy = C.bpy
from mathutils import Quaternion, Vector  # noqa: E402

DRY = "dry" in C.ARGS
SEED = int(C.ARGS[0]) if C.ARGS and C.ARGS[0].isdigit() else 26
TRACK = "LidBreak"
PREFIX = "LidBreak_"
FRAMES = 72
FOOT = Vector((0.655, 0.80))
BACK_Y = 1.0
WEDGES = 4
THROW = 0.07          # m outwards during the kinematic kick (frames 1-3): ~0.6 m/s
LIFT = 0.03
TILT_DEG = 14         # outer edge down
rnd = random.Random(SEED)
BOWL = (Vector((0.65, 0.82)), 0.16, 0.21)   # opening ellipse: centre, half axes x / y

COLLIDERS = {"Toilet_Seat": "MESH", "Toilet_Bowl": "MESH", "Toilet_Hinge": "BOX", "PreWall": "BOX", "Floor": "BOX"}


def remove_own():
    for o in list(bpy.data.objects):
        if o.name.startswith((PREFIX, "RBC_", "CUT_")):
            bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    for me in [m for m in bpy.data.meshes if m.users == 0]:
        bpy.data.meshes.remove(me)


def seat_edge(d):
    """Inner edge of the seat ring along direction d from the foot (2D)."""
    seat = C.obj("Toilet_Seat")
    inv = seat.matrix_world.inverted()
    origin = Vector((FOOT.x, FOOT.y, 0.418))
    hit, loc, _, _ = seat.ray_cast(inv @ origin, (inv.to_3x3() @ Vector((d.x, d.y, 0))).normalized())
    return (seat.matrix_world @ loc).to_2d() if hit else FOOT + d * 0.13


def main():
    C.open_master()
    remove_own()
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    lid = C.obj("Toilet_Lid")
    z0, z1 = 0.40, 0.47

    back_line = R.jagged_line((0.40, BACK_Y), (0.90, BACK_Y - 0.01), rnd, step=0.025, amp=0.006)
    front_poly = [Vector((0.40, 0.55))] + [Vector((0.90, 0.55))] + list(reversed(back_line))
    back = R.cut_copy(lid, PREFIX + "Back", front_poly, z0, z1, op="DIFFERENCE")
    back["interactable"] = "toilet_lid"
    back["initially_hidden"] = True
    front = R.cut_copy(lid, PREFIX + "Front", front_poly, z0, z1, op="INTERSECT")

    # star cracks from the foot, ending beyond the lid
    angles = sorted(2 * math.pi * i / WEDGES + rnd.uniform(-0.3, 0.3) for i in range(WEDGES))
    rays = [R.jagged_line(FOOT, FOOT + Vector((math.cos(a), math.sin(a))) * 0.45, rnd, step=0.02, amp=0.007)
            for a in angles]
    wedges = []
    for i in range(WEDGES):
        a, b = rays[i], rays[(i + 1) % WEDGES]
        mid = (angles[i] + (angles[(i + 1) % WEDGES] + (2 * math.pi if i == WEDGES - 1 else 0))) / 2
        far = FOOT + Vector((math.cos(mid), math.sin(mid))) * 0.9
        poly = a + [far] + list(reversed(b))[:-1]
        w = R.cut_copy(front, f"{PREFIX}Wedge_{i}", poly, z0, z1, op="INTERSECT")
        if len(w.data.vertices) < 6:
            bpy.data.objects.remove(w, do_unlink=True)
            continue
        w["interactable"] = "toilet_lid"
        w["initially_hidden"] = True
        R.origin_to_centre(w)
        wedges.append(w)
    bpy.data.objects.remove(front, do_unlink=True)
    C.log("wedges", [w.name for w in wedges])

    old_end = sc.frame_end
    coll, cons = R.setup_world(FRAMES)
    sc.frame_start, sc.frame_end = 1, FRAMES
    sc.frame_set(1)
    statics = []
    for name, shape in COLLIDERS.items():
        o = C.obj(name)
        R.add_body(o, coll, "PASSIVE", shape, cl=tuple(range(WEDGES + 1)), friction=0.6, bounce=0.1)
        statics.append(o)
    for i, w in enumerate(wedges):
        # own collision group each: the hulls of jagged neighbours overlap and would push each other away
        w.location.z += 0.004
        R.add_body(w, coll, "ACTIVE", "CONVEX_HULL", mass=0.25, cl=(i + 1,), friction=0.55, bounce=0.15,
                   margin=0.0008)
    # the jump pushes the pieces apart: each one is thrown outwards, outer edge first
    for w in wedges:
        c = w.matrix_world.translation
        d = c.to_2d() - FOOT
        if d.y > 0:          # the tank is behind: the back pieces go sideways
            d.y *= 0.2
        d.normalize()
        R.kick([w], c, Quaternion((-d.y, d.x, 0), math.radians(TILT_DEG)),
               Vector((d.x * THROW, d.y * THROW, LIFT)))
    poses = R.bake(wedges, FRAMES)
    if DRY:
        for w in wedges[:2]:
            C.log(w.name, "dims", tuple(round(x, 3) for x in w.dimensions), [tuple(round(x, 3) for x in m.translation)
                                                                          for m in poses[w.name][:12]])
    C.log("frozen frames:", R.freeze_jitter(poses))
    last = R.settle_frame(poses, FRAMES)
    for w in wedges:
        R.log_pose(w.name, poses[w.name][last - 1])
    in_bowl = []
    for w in wedges:
        t = poses[w.name][last - 1].translation
        q = (t.to_2d() - BOWL[0])
        if (q.x / BOWL[1]) ** 2 + (q.y / BOWL[2]) ** 2 < 1 and t.z < 0.45:
            in_bowl.append(w.name)
    C.log("seed", SEED, "frames", last, "=", round(last / fps, 2), "s; in the bowl:", in_bowl,
          "on the floor:", sum(poses[w.name][last - 1].translation.z < 0.05 for w in wedges), "of", len(wedges))

    R.remove_world(wedges, coll, cons)
    for o in statics:
        assert o.rigid_body is None, o.name
    # the back strip keeps its place: origin/transform as cut
    for w in wedges:
        R.key_track(w, poses[w.name], last, TRACK)
    sc.frame_end = max(last, old_end)
    sc.frame_set(sc.frame_end)
    if DRY:
        return
    C.save_master()
    C.export_gltf()


main()
