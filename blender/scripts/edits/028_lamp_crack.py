"""
Edit 028: the damaged ceiling lamp shows it - crack and splinters in the diffuser.
- LampBreak_Cracks: dark crack ribbons on the underside of Lamp_Panel, radiating from where the brush stick hit.
- LampBreak_Hole: a chipped-out hole at the hit point (dark inside), plus LampBreak_Chip_<k>: smaller chipped spots.
  All of these are children of Lamp_Panel, so they tilt with it when it hangs crooked.
- LampBreak_Frag_<k>: small pieces of the diffuser falling to the floor (NLA track 'LampBreak').
Everything is initially_hidden; the runtime shows LampBreak_* and plays LampBreak with the 'damaged' state.
Idempotent: removes and rebuilds its own objects and actions.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/028_lamp_crack.py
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

TRACK = "LampBreak"
PREFIX = "LampBreak_"
HIDDEN = 1e-4
G = Vector((0, 0, -9.81))
HIT = Vector((0.57, 0.46))          # where the stick hit the diffuser (south of the toilet: pieces miss it)
PANEL = ((0.36, 0.21), (0.94, 0.79))
DOWN = Vector((0, 0, -1))
FRAG_T = 0.003


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def crack_ribbons(bm, start, rnd, z, branches, length, clip):
    """Random-walk cracks in the plane z (seen from below)."""
    for b in range(branches):
        a = 2 * math.pi * b / branches + rnd.uniform(-0.35, 0.35)
        stack = [(start.copy(), Vector((math.cos(a), math.sin(a), 0)), rnd.uniform(*length), 0.0022)]
        while stack:
            p, d, rest, w = stack.pop()
            prev = None
            while rest > 0 and w > 0.0003:
                if not clip(p):
                    side = Vector((-d.y, d.x, 0))
                    pair = (bm.verts.new((p.x + side.x * w / 2, p.y + side.y * w / 2, z)),
                            bm.verts.new((p.x - side.x * w / 2, p.y - side.y * w / 2, z)))
                    if prev is not None:
                        f = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                        if f.normal.z > 0:
                            f.normal_flip()
                    prev = pair
                else:
                    prev = None
                d = (Matrix.Rotation(rnd.uniform(-0.4, 0.4), 3, "Z") @ d).normalized()
                p = p + d * 0.005
                rest -= 0.005
                w *= 0.99
                if rnd.random() < 0.05 and w > 0.0006:
                    turn = rnd.choice((-1, 1)) * rnd.uniform(0.5, 1.0)
                    stack.append((p.copy(), (Matrix.Rotation(turn, 3, "Z") @ d).normalized(), rest * 0.6, w * 0.7))


def jagged(bm, centre, rnd, r0, r1, z, count):
    verts = []
    for i in range(count):
        a = 2 * math.pi * i / count + rnd.uniform(-0.2, 0.2)
        r = rnd.uniform(r0, r1)
        verts.append(bm.verts.new((centre.x + math.cos(a) * r, centre.y + math.sin(a) * r, z)))
    f = bm.faces.new(verts)
    if f.normal.z > 0:
        f.normal_flip()


def child_obj(name, bm, mat, panel):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    # mesh in world coords -> panel-local
    me.transform(panel.matrix_world.inverted())
    o = bpy.data.objects.new(name, me)
    for c in panel.users_collection:
        c.objects.link(o)
    o.parent = panel
    o.matrix_parent_inverse = Matrix.Identity(4)
    o["initially_hidden"] = True
    o["interactable"] = "ceiling_lamp"
    return o


def frag_mesh(name, rnd, mat):
    bm = bmesh.new()
    count = rnd.randint(3, 5)
    ring = []
    for i in range(count):
        a = 2 * math.pi * i / count + rnd.uniform(-0.3, 0.3)
        r = rnd.uniform(0.006, 0.016)
        ring.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, -FRAG_T / 2)))
    bottom = bm.faces.new(ring)
    ext = bmesh.ops.extrude_face_region(bm, geom=[bottom])
    for v in ext["geom"]:
        if isinstance(v, bmesh.types.BMVert):
            v.co.z += FRAG_T
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    o["interactable"] = "ceiling_lamp"
    return o


def fall_path(start, rnd, fps):
    """Drops from the diffuser, tumbling, lands flat with a short skid. Per-frame (loc, rot)."""
    v = Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.3), rnd.uniform(-0.3, 0.0)))
    axis = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
    rate = rnd.uniform(10, 25)
    q = Quaternion((0, 0, 1), rnd.uniform(0, 6))
    p, dt, out = start.copy(), 1.0 / fps, []
    while p.z > FRAG_T / 2:
        out.append((p.copy(), q.copy()))
        v = v + G * dt
        p = p + v * dt
        q = (Quaternion(axis, rate * dt) @ q).normalized()
    p.z = FRAG_T / 2
    flat = Quaternion((0, 0, 1), rnd.uniform(0, 6))
    if flat.dot(q) < 0:
        flat.negate()
    h = Vector((v.x, v.y, 0)) * 0.15
    for k in range(5):
        p = p + h * dt
        h *= 0.5
        out.append((p.copy(), q.slerp(flat, min(1.0, (k + 1) / 2))))
    return out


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
    o.animation_data_clear()
    o.rotation_mode = "QUATERNION"
    prev = None
    for f in range(1, last + 1):
        loc, q = poses[min(max(f - appear, 0), len(poses) - 1)]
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
    rnd = random.Random(28)

    panel = C.obj("Lamp_Panel")
    bottom = min((panel.matrix_world @ v.co).z for v in panel.data.vertices)
    crack_mat = material("M_LampCrack", (0.10, 0.10, 0.09), 0.7)
    dark = bpy.data.materials["M_DrainDark"]
    diffuser = material("M_LampFrag", (0.92, 0.92, 0.88), 0.4)
    hit = Vector((HIT.x, HIT.y, 0))
    (x0, y0), (x1, y1) = PANEL

    def clip(p):
        return not (x0 + 0.004 < p.x < x1 - 0.004 and y0 + 0.004 < p.y < y1 - 0.004) or (p - hit).length < 0.02

    bm = bmesh.new()
    crack_ribbons(bm, hit, rnd, bottom - 0.0004, branches=7, length=(0.12, 0.30), clip=clip)
    child_obj(PREFIX + "Cracks", bm, crack_mat, panel)
    bm = bmesh.new()
    jagged(bm, hit, rnd, 0.016, 0.027, bottom - 0.0006, 13)
    child_obj(PREFIX + "Hole", bm, dark, panel)
    chips = []
    for k in range(4):
        a = rnd.uniform(0, 2 * math.pi)
        c = hit + Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0.04, 0.09)
        bm = bmesh.new()
        jagged(bm, c, rnd, 0.004, 0.009, bottom - 0.0006, 6)
        child_obj(f"{PREFIX}Chip_{k}", bm, dark, panel)
        chips.append(c)

    keyed = []
    starts = [hit + Vector((rnd.uniform(-0.015, 0.015), rnd.uniform(-0.015, 0.015), 0)) for _ in range(3)] + chips[:3]
    for k, s in enumerate(starts):
        frag = frag_mesh(f"{PREFIX}Frag_{k}", rnd, diffuser)
        path = fall_path(Vector((s.x, s.y, bottom - 0.004)), rnd, fps)
        keyed.append((frag, path, 1 + k // 2))
        end = path[-1][0]
        C.log(frag.name, "lands at", tuple(round(v, 3) for v in end))
    last = max(appear + len(p) - 1 for _, p, appear in keyed)
    for o, p, appear in keyed:
        key_motion(o, p, appear, last)
    C.log("frames", last, "=", round(last / fps, 2), "s")

    sc.frame_end = max(sc.frame_end, last)
    sc.frame_set(sc.frame_end)
    C.save_master()
    C.export_gltf()


main()
