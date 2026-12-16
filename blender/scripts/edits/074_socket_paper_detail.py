"""
Edit 074: the paper wad stuffed into the socket was a low-poly ico sphere (subdivision 2, flat shaded).
It now uses the crumpled paper shape of edit 033 (flat patches with rounded edges between them, folds,
fine wrinkles, smooth shaded), flattened towards the wall like a wad pressed against the socket.
Object, props and material of Socket_Paper are kept; only its mesh is replaced, at the same place and size.

Run once (after 067):
  blender -b --factory-startup --python blender/scripts/edits/074_socket_paper_detail.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.noise import noise  # noqa: E402

# same recipe as edit 033 (kept in step by hand: importing that script would run it)
SUBDIV = 4
FACETS = 60
FACET_SHARP = 45.0
GROOVES = 8
GROOVE_DEPTH = 0.05
GROOVE_W = 0.035


def crumpled_ball(bm, centre, radius, squash, rnd):
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=SUBDIV, radius=1.0)
    planes = []
    for _ in range(FACETS):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        planes.append((d, rnd.uniform(0.86, 1.0)))
    grooves = []
    for _ in range(GROOVES):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        grooves.append((d, rnd.uniform(-0.5, 0.5), rnd.uniform(0.5, 1.0)))
    seed = Vector((rnd.uniform(0, 100), rnd.uniform(0, 100), rnd.uniform(0, 100)))
    for v in tmp.verts:
        n = v.co.normalized()
        hits = [h / c for d, h in planes if (c := n.dot(d)) > 0.15]
        lo = min(hits)
        r = lo - math.log(sum(math.exp(-FACET_SHARP * (x - lo)) for x in hits)) / FACET_SHARP
        for d, off, k in grooves:
            t = (n.dot(d) - off) / GROOVE_W
            r -= GROOVE_DEPTH * k * math.exp(-t * t)
        r += 0.012 * noise(n * 9.0 + seed) + 0.004 * noise(n * 30.0 + seed)
        v.co = Vector((n.x * squash.x, n.y * squash.y, n.z * squash.z)) * (r * radius) + centre
    vmap = {v: bm.verts.new(v.co) for v in tmp.verts}
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.smooth = True
    tmp.free()


def main():
    C.open_master()
    o = C.obj("Socket_Paper")
    ws = [o.matrix_world @ v.co for v in o.data.vertices]
    mn = Vector((min(v.x for v in ws), min(v.y for v in ws), min(v.z for v in ws)))
    mx = Vector((max(v.x for v in ws), max(v.y for v in ws), max(v.z for v in ws)))
    centre = (mn + mx) / 2
    radius = max(mx.y - mn.y, mx.z - mn.z) / 2
    bm = bmesh.new()
    # pressed against the socket (wall along y/z, room towards -x): flat in x
    crumpled_ball(bm, Vector(), radius, Vector((0.68, 1.0, 0.95)), random.Random(74))
    bmesh.ops.transform(bm, verts=bm.verts, matrix=o.matrix_world.inverted())
    bmesh.ops.translate(bm, verts=bm.verts, vec=o.matrix_world.inverted().to_3x3() @ centre)
    old = o.data
    me = bpy.data.meshes.new("Socket_Paper")
    bm.to_mesh(me)
    bm.free()
    for m in old.materials:
        me.materials.append(m)
    o.data = me
    if old.users == 0:
        bpy.data.meshes.remove(old)
    C.log("socket paper rebuilt at", tuple(round(v, 3) for v in centre), "r", round(radius, 3),
          "verts", len(me.vertices))
    C.save_master()
    C.export_gltf()


main()
