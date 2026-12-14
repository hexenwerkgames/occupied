"""
Edit 022: toilet as a second water source.
- Toilet_DrainHole: dark opening on the sloped back of the bowl floor (the trap), following the surface.
- Toilet_Water: origin moved to the centre of the surface, level table (level_z / level_rx / level_ry):
  t = 0 normal standing water (drain free), 0.5 = clogged (the current height), 1 = brim-full.
- Floor_WaterToilet: puddle that spreads from the toilet front over the floor (level table like Floor_Water).
Idempotent: removes and rebuilds its own objects; Toilet_Water is re-centred only once.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/022_toilet_drain_water.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bmesh  # noqa: E402
import common as C  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

bpy = C.bpy
rnd = random.Random(22)

DRAIN_XY = (0.65, 0.865)
DRAIN_R = 0.034
CENTRE = Vector((0.65, 0.80))
Z_FREE, Z_CLOGGED, Z_RIM = 0.335, 0.365, 0.396


def ray(obj, origin, direction):
    inv = obj.matrix_world.inverted()
    hit, loc, nor, _ = obj.ray_cast(inv @ Vector(origin), (inv.to_3x3() @ Vector(direction)).normalized())
    if not hit:
        return None, None
    return obj.matrix_world @ loc, (obj.matrix_world.to_3x3().inverted().transposed() @ nor).normalized()


def new_object(name, bm, mat, location=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    o.location = location
    bpy.data.collections["Props"].objects.link(o)
    return o


def drain_hole(bowl):
    p, n = ray(bowl, (DRAIN_XY[0], DRAIN_XY[1], 0.36), (0, 0, -1))
    u = n.orthogonal().normalized()
    v = n.cross(u).normalized()
    bm = bmesh.new()
    ring = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        q = p + (u * math.cos(a) + v * math.sin(a)) * DRAIN_R
        # drape onto the curved bowl: project each rim point back onto the surface
        hit, _ = ray(bowl, q + n * 0.03, -n)
        ring.append(bm.verts.new((hit if hit else q) + n * 0.0012))
    centre = bm.verts.new(p + n * 0.0012)
    for i in range(len(ring)):
        bm.faces.new((centre, ring[i], ring[(i + 1) % len(ring)]))
    o = new_object("Toilet_DrainHole", bm, bpy.data.materials["M_DrainDark"])
    o["interactable"] = "toilet"
    C.log("drain hole at", tuple(round(c, 3) for c in p), "normal", tuple(round(c, 2) for c in n))


def toilet_water(bowl):
    w = C.obj("Toilet_Water")
    pts = [w.matrix_world @ v.co for v in w.data.vertices]
    z_mesh = sum(p.z for p in pts) / len(pts)
    if w.location.length < 1e-6:   # still at the world origin: put the origin on the surface centre
        c = Vector((CENTRE.x, CENTRE.y, z_mesh))
        w.data.transform(Matrix.Translation(-c))
        w.location = c
    mesh_rx = max(abs(p.x - CENTRE.x) for p in pts)
    mesh_ry = max(abs(p.y - CENTRE.y) for p in pts)
    zs, rxs, rys = [], [], []
    for z in (Z_FREE, Z_CLOGGED, Z_RIM):
        r = {}
        for k, d in {"x": (1, 0, 0), "-x": (-1, 0, 0), "y": (0, 1, 0), "-y": (0, -1, 0)}.items():
            hit, _ = ray(bowl, (CENTRE.x, CENTRE.y, z), d)
            r[k] = (hit - Vector((CENTRE.x, CENTRE.y, z))).length if hit else None
        zs.append(round(z, 4))
        # scale relative to the mesh as modelled (it was made for the clogged height)
        rxs.append(round(min(r["x"], r["-x"]) * 0.99 / (mesh_rx / 0.985), 4))
        rys.append(round(min(r["y"], r["-y"]) * 0.99 / (mesh_ry / 0.985), 4))
    w["level_z"], w["level_rx"], w["level_ry"] = zs, rxs, rys
    C.log("toilet water", "z", zs, "rx", rxs, "ry", rys, "mesh z", round(z_mesh, 4))


def floor_puddle():
    bm = bmesh.new()
    ph = [rnd.uniform(0, 2 * math.pi) for _ in range(3)]
    segs = 128
    verts = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        r = 1 + 0.13 * math.sin(3 * a + ph[0]) + 0.08 * math.sin(5 * a + ph[1]) + 0.04 * math.sin(9 * a + ph[2])
        verts.append(bm.verts.new((r * math.cos(a), r * math.sin(a), 0)))
    bm.faces.new(verts)
    w = new_object("Floor_WaterToilet", bm, bpy.data.materials["M_FloorWater"], (0.65, 0.56, 0.0025))
    w["interactable"] = "floor_water"
    w["initially_hidden"] = True
    w["level_z"] = [0.0025, 0.0025, 0.0028]
    w["level_rx"] = [0.08, 0.5, 1.7]
    w["level_ry"] = [0.05, 0.42, 1.7]
    w.scale = (0.08, 0.05, 1)


def main():
    C.open_master()
    C.delete(["Toilet_DrainHole", "Floor_WaterToilet"])
    bowl = C.obj("Toilet_Bowl")
    drain_hole(bowl)
    toilet_water(bowl)
    floor_puddle()
    C.save_master()
    C.export_gltf()


main()
