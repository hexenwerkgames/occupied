"""
Edit 033: the crumpled paper towels in the bin get more detail - crumpled, but no longer low-poly.
- TrashBin_Contents: every paper ball (connected island of M_CrumpledPaper faces, from edit 011's
  ico spheres with 1 subdivision) is replaced by a fine sphere shaped like crumpled paper: many flat
  patches (soft minimum over random tangent planes, so the edges between them are rounded), a few folds
  pressed in as narrow grooves, fine wrinkle noise. Smooth shaded. The mug and cup faces stay untouched.
Idempotent: the original ball centres / radii are stored on the object ('paper_balls') on the first run;
the paper faces are rebuilt from them on every run (same seed, same result).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/033_crumpled_paper_detail.py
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

SUBDIV = 5          # bmesh ico level (1 = 20 faces): 2562 verts / 5120 tris per ball
FACETS = 70         # flat patches per ball (the crumpled planes)
FACET_SHARP = 45.0  # soft-min sharpness: higher = crisper edges between patches
GROOVES = 9         # folds pressed into the ball (concave creases across patches)
GROOVE_DEPTH = 0.05
GROOVE_W = 0.035

def islands(bm, faces):
    faces = set(faces)
    out = []
    while faces:
        stack = [faces.pop()]
        isl = set(stack)
        while stack:
            f = stack.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if g in faces:
                        faces.remove(g)
                        isl.add(g)
                        stack.append(g)
        out.append(isl)
    return out


def crumpled_ball(bm, centre, radius, rnd, mat_index):
    """Ico sphere at centre, displaced into a crumpled paper ball. Adds faces to bm."""
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=SUBDIV, radius=1.0)
    # facets: tangent planes at random heights; the radius is the soft minimum over the planes a ray hits
    planes = []
    for _ in range(FACETS):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        planes.append((d, rnd.uniform(0.86, 1.0)))
    grooves = []
    for _ in range(GROOVES):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        grooves.append((d, rnd.uniform(-0.5, 0.5), rnd.uniform(0.5, 1.0)))
    squash = Vector((rnd.uniform(0.85, 1.1), rnd.uniform(0.85, 1.1), rnd.uniform(0.75, 1.0)))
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
        nf.material_index = mat_index
        nf.smooth = True
    tmp.free()


def main():
    C.open_master()
    o = C.obj("TrashBin_Contents")
    me = o.data
    paper_idx = [i for i, m in enumerate(me.materials) if m and m.name == "M_CrumpledPaper"][0]
    bm = bmesh.new()
    bm.from_mesh(me)
    paper = [f for f in bm.faces if f.material_index == paper_idx]
    if "paper_balls" in o:
        # later runs: reuse the original centres / radii, so the balls do not drift
        flat = list(o["paper_balls"])
        balls = [(Vector(flat[i:i + 3]), flat[i + 3]) for i in range(0, len(flat), 4)]
    else:
        balls = []
        for isl in islands(bm, paper):
            pts = list({v.co.copy().freeze() for f in isl for v in f.verts})
            c = sum(pts, Vector()) / len(pts)
            r = sum((p - c).length for p in pts) / len(pts)
            balls.append((c, r))
        o["paper_balls"] = [x for c, r in balls for x in (*c, r)]
    bmesh.ops.delete(bm, geom=paper, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    rnd = random.Random(33)
    # the object is scaled/rotated: radii were measured in local space, so they stay consistent
    for c, r in balls:
        crumpled_ball(bm, c, r, rnd, paper_idx)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    C.log("paper balls", len(balls), "faces", len(me.polygons))
    C.save_master()
    C.export_gltf()


main()
