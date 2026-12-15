"""
Edit 045: the crumpled paper towels in the bin no longer cut through the mug.
TrashBin_Contents holds seven paper balls (M_CrumpledPaper) and the mug (M_MugClay / M_MugGlaze) in one mesh.
Each ball that intersects the mug (BVH overlap) is moved away from the mug in small steps (sideways from the
mug, a little down), kept inside the bin wall and above the bin's fill; if it cannot get free it shrinks.
Ball-ball overlap stays (crumpled paper squashes).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/045_bin_no_clip.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

BIN_C = Vector((0.18, 0.18))
BIN_R = 0.112          # inner wall radius, minus a little
FLOOR_Z = 0.235
GAP = 0.002            # extra step after the last overlap
STEP = 0.002


def components(bm, faces):
    left = set(faces)
    out = []
    while left:
        f0 = left.pop()
        comp, stack = {f0}, [f0]
        while stack:
            f = stack.pop()
            for e in f.edges:
                for g in e.link_faces:
                    if g in left:
                        left.discard(g)
                        comp.add(g)
                        stack.append(g)
        out.append(comp)
    return out


def main():
    C.open_master()
    o = C.obj("TrashBin_Contents")
    me = o.data
    mw, inv = o.matrix_world, o.matrix_world.inverted()
    names = [m.name if m else "" for m in me.materials]
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(mw)
    mug_faces = [f for f in bm.faces if names[f.material_index] in ("M_MugClay", "M_MugGlaze")]
    paper = [f for f in bm.faces if names[f.material_index] == "M_CrumpledPaper"]

    def tree(faces):
        vs = sorted({v for f in faces for v in f.verts}, key=lambda v: v.index)
        idx = {v: i for i, v in enumerate(vs)}
        return BVHTree.FromPolygons([v.co.copy() for v in vs], [[idx[v] for v in f.verts] for f in faces])

    mug = tree(mug_faces)
    mug_c = sum((v.co for f in mug_faces for v in f.verts), Vector()) / sum(len(f.verts) for f in mug_faces)

    for n, comp in enumerate(components(bm, paper)):
        verts = list({v for f in comp for v in f.verts})
        moved, shrunk = Vector(), 1.0
        for it in range(200):
            if not mug.overlap(tree(comp)):
                break
            c = sum((v.co for v in verts), Vector()) / len(verts)
            d = Vector((c.x - mug_c.x, c.y - mug_c.y, 0))
            d = d.normalized() if d.length > 1e-6 else Vector((-1, 0, 0))
            step = d * STEP + Vector((0, 0, -STEP * 0.5))
            for v in verts:
                v.co += step
            moved += step
            # keep inside the bin and above the fill
            far = max((Vector((v.co.x, v.co.y)) - BIN_C).length for v in verts)
            low = min(v.co.z for v in verts)
            c = sum((v.co for v in verts), Vector()) / len(verts)
            if far > BIN_R:
                back = (Vector((c.x, c.y)) - BIN_C).normalized() * (far - BIN_R)
                for v in verts:
                    v.co.x -= back.x
                    v.co.y -= back.y
                moved -= back.to_3d()
            if low < FLOOR_Z:
                for v in verts:
                    v.co.z += FLOOR_Z - low
                moved.z += FLOOR_Z - low
            if it % 20 == 19:      # stuck between mug and wall: squash it a little
                for v in verts:
                    v.co = c + (v.co - c) * 0.93
                shrunk *= 0.93
        else:
            C.log("ball", n, "still overlaps")
        if moved.length > 0:
            c = sum((v.co for v in verts), Vector()) / len(verts)
            d = Vector((c.x - mug_c.x, c.y - mug_c.y, 0)).normalized()
            for v in verts:
                v.co += d * GAP
        C.log("ball", n, "moved", tuple(round(x, 3) for x in moved), "scale", round(shrunk, 3))

    bm.transform(inv)
    bm.to_mesh(me)
    bm.free()
    me.update()
    C.save_master()
    C.export_gltf()


main()
