"""
Edit 068: second stage of the ceiling lamp - the LED panel shatters and its guts hang out ("Medusa").
- LampShatter_Frag_<k>: diffuser shards falling from the whole panel area (NLA track 'LampShatter'); they land
  on the floor, in the toilet bowl (under the water) or in the sink - never on the seat / lid: a shard headed
  there is steered (initial drift) into the bowl or off onto the floor. Matte milky plastic, not bright.
- LampMedusa_Hole: ragged dark hole in the ceiling tile where the panel was fixed (does not move).
- LampMedusa: one object, origin at the hole (the runtime sways it slowly): a bundle of overdone, colourful
  cables of different lengths curling down like snakes, most ending in a small G4 LED stick (emissive
  M_MedusaLed - the runtime dims it with the room light / power), a few in bare copper ends; a white
  terminal block on one cable; the LED board (aluminium heat sink with fins, white PCB with LED dots) and
  the driver box hanging askew on their own cables.
Everything is initially_hidden, interactable 'ceiling_lamp'.
Idempotent: removes and rebuilds its own objects and actions.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/068_lamp_medusa.py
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

TRACK = "LampShatter"
PREFIXES = ("LampShatter_", "LampMedusa")
HIDDEN = 1e-4
G = Vector((0, 0, -9.81))
CEIL = 2.3995
HOLE = Vector((0.62, 0.47, CEIL))
PANEL = ((0.37, 0.22), (0.93, 0.78))
FRAG_T = 0.003
LOWEST = 1.78          # no cable end below this (it would hang into the player's face)

CABLE_COLOURS = [("red", (0.7, 0.04, 0.03)), ("blue", (0.04, 0.18, 0.75)), ("yellow", (0.85, 0.75, 0.04)),
                 ("green", (0.06, 0.55, 0.12)), ("brown", (0.35, 0.17, 0.07)), ("black", (0.03, 0.03, 0.03)),
                 ("grey", (0.42, 0.42, 0.42)), ("orange", (0.95, 0.42, 0.04)), ("purple", (0.42, 0.08, 0.6)),
                 ("white", (0.88, 0.88, 0.86)), ("pink", (0.95, 0.42, 0.62)), ("teal", (0.05, 0.58, 0.58))]


def material(name, color, roughness, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    if emission is not None:
        key = "Emission Color" if "Emission Color" in p.inputs else "Emission"
        p.inputs[key].default_value = (*emission, 1.0)
        p.inputs["Emission Strength"].default_value = strength
    return m


# --- shards (as edit 028, bigger and from the whole panel) ------------------------------------------------

# toilet: bowl opening (ellipse a little inside the water surface) and the footprint of bowl + seat
BOWL_C, BOWL_A, BOWL_B = Vector((0.65, 0.80)), 0.11, 0.145
BOWL_Z = 0.335                           # under the water surface (0.365)
TOILET = ((0.44, 0.56), (0.86, 1.14))


def in_bowl(x, y):
    return ((x - BOWL_C.x) / BOWL_A) ** 2 + ((y - BOWL_C.y) / BOWL_B) ** 2 < 1.0


def on_toilet(x, y):
    (x0, y0), (x1, y1) = TOILET
    return x0 < x < x1 and y0 < y < y1


def ground(x, y):
    if in_bowl(x, y):
        return BOWL_Z
    if 0.95 < x < 1.3 and 0.2 < y < 0.65:
        return 0.76                      # in the sink basin (roughly)
    return 0.0


def landing_target(end):
    """A landing spot on the seat / lid is not allowed: into the bowl if close to it, else onto the floor
    just beside the toilet (out along the line from the bowl centre)."""
    d = Vector((end.x, end.y)) - BOWL_C
    e = math.sqrt((d.x / BOWL_A) ** 2 + (d.y / BOWL_B) ** 2)
    if e < 1.6:
        return BOWL_C + d / max(e, 1e-3) * 0.7
    (x0, y0), (x1, y1) = TOILET
    out = d.normalized()
    t = min(((x1 if out.x > 0 else x0) - BOWL_C.x) / out.x if abs(out.x) > 1e-6 else 9,
            ((y1 if out.y > 0 else y0) - BOWL_C.y) / out.y if abs(out.y) > 1e-6 else 9)
    p = BOWL_C + out * (t + 0.04)
    return Vector((min(max(p.x, 0.04), 1.26), min(max(p.y, 0.04), 1.07)))


def frag_mesh(name, rnd, mat):
    bm = bmesh.new()
    count = rnd.randint(3, 6)
    size = rnd.uniform(0.02, 0.06)
    ring = []
    for i in range(count):
        a = 2 * math.pi * i / count + rnd.uniform(-0.35, 0.35)
        r = size * rnd.uniform(0.45, 1.0)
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
    v = Vector((rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.4), rnd.uniform(-0.4, 0.0)))
    axis = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
    rate = rnd.uniform(8, 22)
    q0 = Quaternion((0, 0, 1), rnd.uniform(0, 6))
    flat_yaw = rnd.uniform(0, 6)
    out = simulate(start, v, axis, rate, q0, flat_yaw, fps)
    end = out[-1][0]
    if on_toilet(end.x, end.y) and not in_bowl(end.x, end.y):
        # steer: a little extra sideways drift from the start, so it lands where it may
        for _ in range(3):
            end = out[-1][0]
            target = landing_target(end) if on_toilet(end.x, end.y) and not in_bowl(end.x, end.y) else None
            if target is None:
                break
            t = len(out) / fps
            v = v + Vector((target.x - end.x, target.y - end.y, 0)) / t
            out = simulate(start, v, axis, rate, q0, flat_yaw, fps)
    return out


def simulate(start, v, axis, rate, q, flat_yaw, fps):
    p, dt, out = start.copy(), 1.0 / fps, []
    while p.z > ground(p.x, p.y) + FRAG_T / 2:
        out.append((p.copy(), q.copy()))
        v = v + G * dt
        p = p + v * dt
        p.x = min(max(p.x, 0.03), 1.27)
        p.y = min(max(p.y, 0.03), 1.08)
        q = (Quaternion(axis, rate * dt) @ q).normalized()
    p.z = ground(p.x, p.y) + FRAG_T / 2
    flat = Quaternion((0, 0, 1), flat_yaw)
    if flat.dot(q) < 0:
        flat.negate()
    h = Vector((v.x, v.y, 0)) * 0.12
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


def shards(rnd, fps):
    # milky diffuser plastic: matte and not too light (it read as glowing white on the floor)
    mat = material("M_LampFrag", (0.42, 0.44, 0.41), 0.7, emission=(0.0, 0.0, 0.0), strength=0.0)
    (x0, y0), (x1, y1) = PANEL
    keyed = []
    for k in range(16):
        s = Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), 2.384))
        o = frag_mesh(f"LampShatter_Frag_{k}", rnd, mat)
        keyed.append((o, fall_path(s, rnd, fps), 1 + k // 4))
    last = max(appear + len(p) - 1 for _, p, appear in keyed)
    for o, p, appear in keyed:
        key_motion(o, p, appear, last)
    C.log("shards: frames", last)
    return last


# --- the Medusa ---------------------------------------------------------------------------------------------

def tube(bm, pts, r, mi, segs=8):
    rings = []
    prev_u = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized() if prev_u is None else (prev_u - d * prev_u.dot(d)).normalized()
        prev_u = u
        w = d.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(t) + w * math.sin(t)) * r)
                      for t in [2 * math.pi * k / segs for k in range(segs)]])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            f = bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
            f.material_index = mi
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(list(reversed(ring)) if flip else ring)
        f.material_index = mi
    return rings


def snake(rnd, start, length, splay):
    """Cable path: out of the hole, splaying outward, sagging down, wriggling like a snake."""
    a = rnd.uniform(0, 2 * math.pi)
    out = Vector((math.cos(a), math.sin(a), 0))
    side = Vector((-out.y, out.x, 0))
    d = (out * splay + Vector((0, 0, -1))).normalized()
    p = start.copy()
    pts = [p.copy()]
    step = 0.012
    phase, freq, amp = rnd.uniform(0, 6), rnd.uniform(10, 18), rnd.uniform(0.25, 0.6)
    s = 0.0
    while s < length:
        s += step
        d = (d + Vector((0, 0, -0.06)) + side * math.sin(phase + s * freq) * amp * step * 6).normalized()
        p = p + d * step
        if p.z < LOWEST:
            p.z = LOWEST
            d.z = max(d.z, 0.0)
        pts.append(p.copy())
    return pts


def led_stick(bm, tip, d, mi_led, mi_metal):
    """G4 LED stick (12 x 33 mm capsule) continuing the cable direction, two pins into the cable end."""
    d = d.normalized()
    q = Vector((0, 0, 1)).rotation_difference(d)
    m = Matrix.Translation(tip + d * 0.022) @ q.to_matrix().to_4x4()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.006, radius2=0.006, depth=0.03, matrix=m)
    # round the far end a little
    for v in res["verts"]:
        lv = m.inverted() @ v.co
        if lv.z > 0.012:
            v.co = m @ Vector((lv.x * 0.8, lv.y * 0.8, lv.z))
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi_led
    for off in (-0.0019, 0.0019):
        pm = Matrix.Translation(tip + d * 0.004) @ q.to_matrix().to_4x4() @ Matrix.Translation((off, 0, 0))
        r2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0005, radius2=0.0005, depth=0.008, matrix=pm)
        for f in {f for v in r2["verts"] for f in v.link_faces}:
            f.material_index = mi_metal


def copper_end(bm, tip, d, mi_copper, rnd):
    d = d.normalized()
    for k in range(5):
        w = (d + Vector((rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5)))).normalized()
        pts = [tip, tip + w * 0.008, tip + (w + d * 0.5).normalized() * 0.014]
        tube(bm, pts, 0.00035, mi_copper, segs=4)


def box(bm, centre, size, rot, mi):
    res = bmesh.ops.create_cube(bm, size=1.0)
    m = Matrix.Translation(centre) @ rot @ Matrix.Diagonal((*size, 1))
    for v in res["verts"]:
        v.co = m @ v.co
    for f in {f for v in res["verts"] for f in v.link_faces}:
        f.material_index = mi


def led_board(bm, centre, rot, mi_alu, mi_pcb, mi_led):
    """Heat sink (square plate, fins round the edge) with the white PCB and its LED dots underneath."""
    box(bm, centre, (0.2, 0.2, 0.006), rot, mi_alu)
    for k in range(22):
        t = -0.1 + 0.2 * (k + 0.5) / 22
        for pos, size in (((t, 0.104, 0.012), (0.004, 0.012, 0.03)), ((t, -0.104, 0.012), (0.004, 0.012, 0.03)),
                          ((0.104, t, 0.012), (0.012, 0.004, 0.03)), ((-0.104, t, 0.012), (0.012, 0.004, 0.03))):
            box(bm, centre + rot.to_3x3() @ Vector(pos), size, rot, mi_alu)
    box(bm, centre + rot.to_3x3() @ Vector((0, 0, -0.0045)), (0.17, 0.17, 0.003), rot, mi_pcb)
    for i in range(6):
        for j in range(6):
            p = Vector((-0.07 + 0.028 * i, -0.07 + 0.028 * j, -0.0065))
            box(bm, centre + rot.to_3x3() @ p, (0.008, 0.008, 0.0015), rot, mi_led)


def medusa(rnd):
    mats = [material(f"M_Cable_{n}", c, 0.45) for n, c in CABLE_COLOURS]
    i_led = len(mats)
    # toxic green LEDs: the broken lamp lights the room in sickly green (user: creepier than white)
    mats.append(material("M_MedusaLed", (0.1, 0.9, 0.55), 0.3, emission=(0.0, 1.0, 0.5), strength=2.5))
    i_metal = len(mats)
    mats.append(bpy.data.materials["M_Chrome"])
    i_copper = len(mats)
    mats.append(material("M_Copper", (0.85, 0.45, 0.25), 0.3, metallic=1.0))
    i_alu = len(mats)
    mats.append(material("M_HeatSink", (0.62, 0.62, 0.6), 0.4, metallic=1.0))
    i_white = len(mats)
    mats.append(bpy.data.materials["M_PlasticWhite"])

    bm = bmesh.new()
    ends = []
    for k in range(13):
        colour = k % len(CABLE_COLOURS)
        start = HOLE + Vector((rnd.uniform(-0.025, 0.025), rnd.uniform(-0.02, 0.02), -0.003))
        pts = snake(rnd, start, rnd.uniform(0.3, 0.75), rnd.uniform(0.4, 1.4))
        tube(bm, pts, 0.0022, colour)
        tip, d = pts[-1], pts[-1] - pts[-2]
        if k % 5 == 3:
            copper_end(bm, tip, d, i_copper, rnd)
        else:
            led_stick(bm, tip, d, i_led, i_metal)
        ends.append(tip)
        if k == 6:
            mid = pts[len(pts) // 2]
            box(bm, mid, (0.022, 0.012, 0.01), Matrix.Rotation(rnd.uniform(0, 3), 4, "Z"), i_white)   # terminal block
    # LED board on two short cables (red/black), hanging askew
    board_c = HOLE + Vector((0.09, -0.05, -0.32))
    rot = Matrix.Rotation(math.radians(55), 4, "X") @ Matrix.Rotation(math.radians(20), 4, "Z")
    for off, col in ((Vector((-0.07, 0.07, 0.03)), 0), (Vector((0.07, 0.07, 0.03)), 5)):
        a = board_c + rot.to_3x3() @ off
        pts = [HOLE + Vector((0.01, 0, -0.003))]
        for t in range(1, 13):
            f = t / 12
            pts.append(pts[0].lerp(a, f) + Vector((0, 0, -0.04 * math.sin(math.pi * f))))
        tube(bm, pts, 0.0019, col)
    led_board(bm, board_c, rot, i_alu, i_white, i_led)
    # driver box on a grey cable
    drv = HOLE + Vector((-0.08, 0.06, -0.22))
    pts = [HOLE + Vector((-0.01, 0.01, -0.003))]
    for t in range(1, 10):
        f = t / 9
        pts.append(pts[0].lerp(drv + Vector((0, 0, 0.015)), f) + Vector((0, 0, -0.03 * math.sin(math.pi * f))))
    tube(bm, pts, 0.0019, 6)
    box(bm, drv, (0.075, 0.04, 0.025), Matrix.Rotation(math.radians(70), 4, "Y") @ Matrix.Rotation(0.4, 4, "Z"), i_white)

    me = bpy.data.meshes.new("LampMedusa")
    bm.to_mesh(me)
    bm.free()
    me.transform(Matrix.Translation(-HOLE))
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("LampMedusa", me)
    o.location = HOLE
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    o["interactable"] = "ceiling_lamp"
    C.smooth(o, 50)
    C.log("medusa ends lowest z", round(min(e.z for e in ends), 3))

    # ragged hole in the ceiling tile
    bm = bmesh.new()
    vs = []
    for i in range(16):
        a = 2 * math.pi * i / 16
        r = rnd.uniform(0.035, 0.06)
        vs.append(bm.verts.new((HOLE.x + math.cos(a) * r * 1.3, HOLE.y + math.sin(a) * r, CEIL - 0.0006)))
    f = bm.faces.new(vs)
    if f.normal.z > 0:
        f.normal_flip()
    me = bpy.data.meshes.new("LampMedusa_Hole")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials["M_DrainDark"])
    h = bpy.data.objects.new("LampMedusa_Hole", me)
    bpy.data.collections["Props"].objects.link(h)
    h["initially_hidden"] = True
    h["interactable"] = "ceiling_lamp"


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(PREFIXES)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for a in [a for a in bpy.data.actions if a.name.startswith(TRACK)]:
        bpy.data.actions.remove(a)
    for me in [m for m in bpy.data.meshes if m.name.startswith(PREFIXES) and m.users == 0]:
        bpy.data.meshes.remove(me)
    sc = bpy.context.scene
    fps = sc.render.fps / sc.render.fps_base
    rnd = random.Random(68)
    last = shards(rnd, fps)
    medusa(rnd)
    sc.frame_end = max(sc.frame_end, last)
    sc.frame_set(sc.frame_end)
    C.save_master()
    C.export_gltf()


main()
