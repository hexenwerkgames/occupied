"""
Edit 012: scene parts for the first escalations and for water. Everything new starts hidden
('initially_hidden'); the runtime shows it when the game state says so.

- Sink_Water: water surface in the basin. Its level table (level_z / level_rx / level_ry, Blender
  units) is sampled by ray casts against the basin, so the surface always meets the basin wall.
- Sink_Clog: wad of paper stuffed into the drain.
- Floor_Water: irregular puddle under the sink front that spreads over the floor (level table).
- Mirror + Mirror_Frame: hinge on the hanging point (origin), 'open' = crooked the other way.
- MirrorBroken_*: the mirror after the fall - backing plate leaning in the basin, cracked glass,
  shards on the floor, one large shard to pick up (MirrorShard).
  Superseded by edit 013 (simulated fall): re-run 013 after this script.
- Soap_Floor: the soap after it was knocked off the sink.
- Paper holder ripped out: PaperHolder_Fallen (plate + arms on the floor), PaperHolder_RodFloor
  (the spring rod that jumped away), PaperHolder_Holes (dowel holes in the wall).
Idempotent: removes and rebuilds its own objects.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/012_escalation_props.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bmesh  # noqa: E402
import common as C  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

bpy = C.bpy
rnd = random.Random(12)

OWN = ["Sink_Water", "Sink_Clog", "Floor_Water", "MirrorBroken_Plate", "MirrorBroken_Glass", "MirrorBroken_FloorShards",
       "MirrorShard", "Soap_Floor", "PaperHolder_Fallen", "PaperHolder_RodFloor", "PaperHolder_Holes"]


def material(name, color, roughness, metallic=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Alpha"].default_value = alpha
    if alpha < 1 and hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    return m


def new_object(name, bm, mat, location=(0, 0, 0), rotation=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    o.location = location
    o.rotation_euler = rotation
    o.data.materials.append(mat)
    bpy.data.collections["Props"].objects.link(o)
    o["initially_hidden"] = True
    return o


def disc(bm, radius_fn, segments=96, z=0.0):
    """Flat n-gon in the XY plane; radius_fn(angle) gives the outline."""
    verts = [bm.verts.new((radius_fn(a) * math.cos(a), radius_fn(a) * math.sin(a), z))
             for a in (2 * math.pi * i / segments for i in range(segments))]
    bm.faces.new(verts)


def ray(obj, origin, direction):
    inv = obj.matrix_world.inverted()
    hit, loc, _, _ = obj.ray_cast(inv @ Vector(origin), (inv.to_3x3() @ Vector(direction)).normalized())
    return (obj.matrix_world @ loc) if hit else None


# --- water -----------------------------------------------------------------

def build_sink_water():
    sink = C.obj("Sink")
    drain = C.obj("Sink_Drain")
    cx, cy = drain.matrix_world.translation.x, drain.matrix_world.translation.y
    floor = ray(sink, (cx, cy, 1.2), (0, 0, -1)).z
    top = sink.matrix_world.translation.z + sink.dimensions.z / 2
    zs, rxs, rys = [], [], []
    steps = 10
    for i in range(steps + 1):
        z = floor + 0.003 + (top - 0.012 - floor - 0.003) * i / steps
        hits = {}
        for name, d in {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0)}.items():
            h = ray(sink, (cx, cy, z), d)
            hits[name] = (h - Vector((cx, cy, z))).length if h else 0.0
        zs.append(round(z, 4))
        # stay a hair inside the wall; the surface is centred on the drain axis
        rxs.append(round(min(hits["+x"], hits["-x"]) * 0.99, 4))
        rys.append(round(min(hits["+y"], hits["-y"]) * 0.99, 4))
    bm = bmesh.new()
    disc(bm, lambda a: 1.0)
    w = new_object("Sink_Water", bm, material("M_Water", (0.82, 0.9, 1.0), 0.03, alpha=0.5), (cx, cy, zs[0]))
    w.scale = (rxs[0], rys[0], 1)
    w["interactable"] = "sink"
    w["level_z"], w["level_rx"], w["level_ry"] = zs, rxs, rys
    C.log("sink water levels", zs[0], "..", zs[-1], "radii", rxs[-1], rys[-1])

    # half a roll stuffed into the drain: a few crumpled lumps piled over it
    bm = bmesh.new()
    for off, r in (((0, 0, 0.006), 0.026), ((0.02, -0.012, 0.004), 0.019), ((-0.016, 0.016, 0.004), 0.017),
                   ((0.004, 0.006, 0.02), 0.016)):
        lump = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)["verts"]
        for v in lump:   # crumpled, squashed
            v.co *= rnd.uniform(0.82, 1.12)
            v.co.z *= 0.6
            v.co += Vector(off)
    clog = new_object("Sink_Clog", bm, material("M_CrumpledPaper", (0.93, 0.92, 0.88), 0.9),
                      (cx, cy, drain.matrix_world.translation.z))
    clog["interactable"] = "sink"


def build_floor_water():
    bm = bmesh.new()
    phases = [rnd.uniform(0, 2 * math.pi) for _ in range(3)]
    disc(bm, lambda a: 1 + 0.12 * math.sin(3 * a + phases[0]) + 0.07 * math.sin(5 * a + phases[1])
         + 0.04 * math.sin(9 * a + phases[2]), segments=128)
    w = new_object("Floor_Water", bm, material("M_FloorWater", (0.7, 0.8, 0.9), 0.02, alpha=0.42), (1.0, 0.42, 0.0015))
    w["interactable"] = "floor_water"
    # puddle under the sink front -> whole floor (beyond the walls it is hidden, except under the door)
    w["level_z"] = [0.0015, 0.003, 0.03]
    w["level_rx"] = [0.06, 0.55, 1.8]
    w["level_ry"] = [0.05, 0.5, 1.8]
    w.scale = (0.06, 0.05, 1)


# --- mirror ------------------------------------------------------------------

def build_broken_mirror():
    for n in ("Mirror", "Mirror_Frame"):
        o = C.obj(n)
        o["hinge_axis"] = "x"
        o["open_deg"] = 14.0   # from -7 deg crooked to +7 deg crooked

    frame_mat = C.obj("Mirror_Frame").active_material
    shard_mat = material("M_MirrorShard", (0.97, 0.97, 0.97), 0.06, metallic=1.0)

    # fell off the wall, bounced off the basin and landed on the floor: it stands on its bottom edge
    # in front of the sink, the top leaning against the siphon under the basin (glass faces the room)
    half_w, half_h, lean, twist = 0.225, 0.29, math.radians(18), 0.04
    rot = Euler((twist, lean, 0), "XYZ")
    bottom = Vector((1.085 - 2 * half_h * math.sin(lean), 0.425, 0.003))
    centre = bottom + rot.to_matrix() @ Vector((0, 0, half_h))
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.005, 2 * half_w, 2 * half_h), verts=bm.verts)
    plate = new_object("MirrorBroken_Plate", bm, frame_mat, centre, rot)
    plate["interactable"] = "mirror"

    # cracked glass: triangle fan around an impact point, gaps between the pieces, one piece missing
    gw, gh = half_w - 0.012, half_h - 0.012
    impact = Vector((0.0, 0.05, -0.08))
    outline = []
    for i in range(14):
        a = 2 * math.pi * i / 14 + rnd.uniform(-0.12, 0.12)
        d = Vector((0, math.cos(a), math.sin(a)))
        t = min(gw / abs(d.y) if abs(d.y) > 1e-6 else 9, gh / abs(d.z) if abs(d.z) > 1e-6 else 9)
        outline.append(Vector((0, impact.y + d.y * t, impact.z + d.z * t)))
        outline[-1].y = max(-gw, min(gw, outline[-1].y))
        outline[-1].z = max(-gh, min(gh, outline[-1].z))
    bm = bmesh.new()
    missing = rnd.randrange(len(outline))
    for i in range(len(outline)):
        if i == missing:
            continue
        tri = [impact, outline[i], outline[(i + 1) % len(outline)]]
        c = sum(tri, Vector()) / 3
        verts = []
        for p in tri:
            q = c + (p - c) * 0.97                 # gap = crack
            q.x = -0.0035 - rnd.uniform(0, 0.0015)  # slightly uneven pieces catch the light differently
            verts.append(bm.verts.new(q))
        bm.faces.new(verts)
    glass = new_object("MirrorBroken_Glass", bm, shard_mat, centre, rot)
    glass["interactable"] = "mirror"

    # small shards on the floor in front of the mirror, and a few in the basin around the drain
    bm = bmesh.new()
    centres = [Vector((rnd.uniform(0.6, 0.86), rnd.uniform(0.1, 0.75), 0.0012)) for _ in range(9)]
    for k in range(4):
        a, r = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.028, 0.05)
        centres.append(Vector((1.105 + r * math.cos(a), 0.425 + r * math.sin(a), 0.7545)))
    for c in centres:
        s = rnd.uniform(0.008, 0.02)
        a0 = rnd.uniform(0, 2 * math.pi)
        verts = [bm.verts.new(c + Vector((s * math.cos(a0 + k * 2.1 + rnd.uniform(-0.3, 0.3)),
                                          s * math.sin(a0 + k * 2.1 + rnd.uniform(-0.3, 0.3)), 0)))
                 for k in range(3)]
        bm.faces.new(verts)
    new_object("MirrorBroken_FloorShards", bm, shard_mat)

    # the large shard to pick up (a little thickness so it reads from the side)
    bm = bmesh.new()
    pts = [Vector((0, 0, 0)), Vector((0.09, 0.015, 0)), Vector((0.03, 0.06, 0))]
    top_v = [bm.verts.new(p + Vector((0, 0, 0.002))) for p in pts]
    bot_v = [bm.verts.new(p) for p in pts]
    bm.faces.new(top_v)
    bm.faces.new(list(reversed(bot_v)))
    for k in range(3):
        bm.faces.new([bot_v[k], bot_v[(k + 1) % 3], top_v[(k + 1) % 3], top_v[k]])
    shard = new_object("MirrorShard", bm, shard_mat, (0.74, 0.36, 0.0005), (0, 0, 0.7))
    shard["interactable"] = "mirror_shard"


# --- soap on the floor ----------------------------------------------------------

def build_soap_floor():
    soap = C.obj("Soap")
    o = soap.copy()          # shares the mesh
    o.name = "Soap_Floor"
    for k in list(o.keys()):
        del o[k]
    bpy.data.collections["Props"].objects.link(o)
    o.location = (0.97, 0.17, soap.dimensions.z / 2)
    o.rotation_euler = (0, 0, 0.6)
    o["interactable"] = "soap"
    o["initially_hidden"] = True


# --- paper holder ripped out -------------------------------------------------------

def build_ripped_holder():
    parts = []
    for n in ("PaperHolder_Plate", "PaperHolder_ArmL", "PaperHolder_ArmR"):
        src = C.obj(n)
        o = src.copy()
        o.data = src.data.copy()
        for k in list(o.keys()):
            del o[k]
        bpy.data.collections["Props"].objects.link(o)
        parts.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    fallen = bpy.context.active_object
    fallen.name = "PaperHolder_Fallen"
    # pivot to the plate centre, then lay it on the floor face up (arms pointing up)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    fallen.rotation_euler = (math.radians(-90), 0, 0.5)
    fallen.location = (0.88, 0.92, 0.0045)
    fallen["interactable"] = "paper_holder"
    fallen["initially_hidden"] = True

    rod_src = C.obj("PaperHolder_Rod")
    rod = rod_src.copy()
    for k in list(rod.keys()):
        del rod[k]
    bpy.data.collections["Props"].objects.link(rod)
    rod.name = "PaperHolder_RodFloor"
    rod.location = (0.36, 0.72, 0.006)
    rod.rotation_euler = (0, 0, 1.1)
    rod["interactable"] = "spring_rod"
    rod["initially_hidden"] = True

    bm = bmesh.new()
    for x in (0.94, 1.06):
        ring = [bm.verts.new((x + 0.004 * math.cos(a), 1.1195, 0.7 + 0.004 * math.sin(a)))
                for a in (2 * math.pi * i / 16 for i in range(16))]
        bm.faces.new(list(reversed(ring)))
    holes = new_object("PaperHolder_Holes", bm, bpy.data.materials["M_DrainDark"])
    holes["interactable"] = "paper_holder"


def main():
    C.open_master()
    for n in OWN:
        o = bpy.data.objects.get(n)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    build_sink_water()
    build_floor_water()
    build_broken_mirror()
    build_soap_floor()
    build_ripped_holder()
    C.log("escalation props built")
    C.save_master()
    C.export_gltf()


main()
