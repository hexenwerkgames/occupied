"""
Edit 036: the cracks around the soap stuck in the south wall grow with every pull; no round hole any more.
- SoapShot_Soap: gets the soap's bevel modifier (edit 021 copied only the 8-vertex base mesh, so the soap in
  the wall had sharp edges while the one on the sink is rounded).
- SoapShot_Hole / SoapShot_Hole_Ring (edit 021's round hole + plaster ring): removed - the soap's own
  rectangular section is the impact.
- SoapShot_Hole_Cracks: keeps its object and its appear-at-impact animation, but its mesh becomes stage 0 of
  the crack network below (short hairlines at the soap's edges).
- SoapCrack_1 .. SoapCrack_9 (new, initially_hidden, interactable 'soap_wall'): the same crack network cut at
  growing lengths, a little wider each time; pull k shows stage k and hides stage k-1. The network starts at
  the outline of the soap where it enters the wall and runs mostly towards the plaster patch that falls on
  pull 10 (edit 030), clipped to that patch.
- PlasterCrack_1 / _2 (edit 030): removed, replaced by the stages.
Cracks are jagged (straight runs, sharp kinks; parameters from cracks.py).
Idempotent: rebuilds its own objects. Re-run after 021 and 030 (both rebuild the parts this script changes).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/036_soap_cracks_grow.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import rb_sim as R  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

STAGES = 9                       # pulls 1..9; pull 10 brings the plaster down
STAGE0_LEN = 0.012               # hairlines visible right at the impact
MAX_LEN = 0.30                   # longest crack at stage 9
STEP = 0.004
SURFACE_Y = 0.0006               # just in front of the south wall (room side)

# edit 030's plaster patch (same seed -> same outline): cracks stay on the part that falls
PATCH_SEED = 30
CENTRE = Vector((0.655, 1.74))
RX, RZ = 0.325, 0.51
Z_MIN = 1.232


def patch_outline():
    rnd = random.Random(PATCH_SEED)
    a1, a2 = rnd.uniform(0, 6.28), rnd.uniform(0, 6.28)
    pts = []
    n = 72
    for i in range(n):
        t = 2 * math.pi * i / n
        r = 1 + 0.09 * math.sin(3 * t + a1) + 0.06 * math.sin(7 * t + a2) + rnd.uniform(-0.035, 0.035)
        c, s = math.cos(t), math.sin(t)
        x = CENTRE.x + RX * r * math.copysign(abs(c) ** (2 / 3), c)
        z = CENTRE.y + RZ * r * math.copysign(abs(s) ** (2 / 3), s)
        pts.append(Vector((min(0.985, max(0.33, x)), max(Z_MIN, z))))
    return pts


def length_of(stage):
    return STAGE0_LEN + (MAX_LEN - STAGE0_LEN) * (stage / STAGES) ** 0.85


def width_of(stage):
    return 0.0011 + 0.0017 * stage / STAGES


def soap_section(soap):
    """Outline (x, z) of the soap where it passes through the wall plane y = 0, at the end of its flight."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(soap.evaluated_get(dg))
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(soap.matrix_world)
    bpy.data.meshes.remove(me)
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                                 plane_co=(0, 0, 0), plane_no=(0, 1, 0))
    pts = [Vector((v.co.x, v.co.z)) for v in res["geom_cut"] if isinstance(v, bmesh.types.BMVert)]
    bm.free()
    c = sum(pts, Vector((0.0, 0.0))) / len(pts)
    pts.sort(key=lambda p: math.atan2(p.y - c.y, p.x - c.x))
    return c, pts


def grow_network(c, section, poly, rnd):
    """Polylines [(point, t)], t = crack length from the soap; branches start at their parent's t."""
    paths = []
    n = len(section)
    # seeds: the four 'corners' of the section (farthest points per quadrant) plus one mid-edge point
    quads = {}
    for p in section:
        d = p - c
        q = (d.x > 0, d.y > 0)
        if q not in quads or d.length > (quads[q] - c).length:
            quads[q] = p
    seeds = list(quads.values()) + [section[rnd.randrange(n)]]
    to_patch = (CENTRE - c).normalized()

    def walk(p, d, t0, max_len, depth):
        """Jagged like split plaster: straight runs, sharp kinks, heading kept near the base direction."""
        path = [(p.copy(), t0)]
        t, base, theta = t0, d.copy(), 0.0
        while t - t0 < max_len:
            side = -1 if theta > 0 else 1
            if rnd.random() < 0.3:
                side = -side
            theta = max(-K.MAX_DEV, min(K.MAX_DEV, theta * 0.3 + side * rnd.uniform(*K.TURN)))
            d = (Matrix.Rotation(theta, 2) @ base).normalized()
            run = rnd.uniform(*K.RUN) * 1.5          # plaster: longer straight runs than ceramic
            stop = False
            for _ in range(max(1, round(run / STEP))):
                if not R.point_in_poly(p + d * STEP, poly):
                    # at the patch edge the crack turns inwards instead of stopping: every pull adds length
                    inward = (CENTRE - p).normalized()
                    base = (base * 0.3 + inward * 0.7).normalized()
                    d, theta = base.copy(), 0.0
                    if not R.point_in_poly(p + d * STEP, poly):
                        stop = True
                        break
                p = p + d * STEP
                t += STEP
                path.append((p.copy(), t))
                if t - t0 >= max_len:
                    break
            if stop:
                break
            if depth < 1 and t - t0 > 0.03 and rnd.random() < 0.14:
                bd = (Matrix.Rotation(rnd.choice((-1, 1)) * rnd.uniform(0.55, 1.1), 2) @ d).normalized()
                walk(p.copy(), bd, t, max_len * rnd.uniform(0.25, 0.45), depth + 1)
        paths.append(path)

    for i, s in enumerate(seeds):
        out = (s - c).normalized()
        bias = 0.45 if i % 2 == 0 else 0.15
        d = (out * (1 - bias) + to_patch * bias).normalized()
        walk(s + out * 0.0015, d, 0.0, MAX_LEN * (1.0 if i < 3 else rnd.uniform(0.6, 0.9)), 0)
    return paths


def ribbons(paths, stage):
    """Mesh of all crack polylines cut at the stage length, tapering towards every tip."""
    L, w0 = length_of(stage), width_of(stage)
    bm = bmesh.new()
    for path in paths:
        pts = [(p, t) for p, t in path if t <= L]
        if len(pts) < 2:
            continue
        t_end = pts[-1][1]
        prev = None
        for i, (p, t) in enumerate(pts):
            a = pts[max(i - 1, 0)][0]
            b = pts[min(i + 1, len(pts) - 1)][0]
            d = (b - a).normalized()
            side = Vector((-d.y, d.x))
            # thick at the soap, thin at the tips (of this stage and of the branch)
            w = w0 * (0.25 + 0.75 * (1 - t / max(L, 1e-6))) * (0.35 + 0.65 * (1 - (t - path[0][1]) / max(t_end - path[0][1] + STEP, 1e-6)))
            w = max(w, 0.0003)
            pair = (bm.verts.new((p.x + side.x * w / 2, SURFACE_Y, p.y + side.y * w / 2)),
                    bm.verts.new((p.x - side.x * w / 2, SURFACE_Y, p.y - side.y * w / 2)))
            if prev is not None:
                f = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                if f.normal.y < 0:
                    f.normal_flip()
            prev = pair
    return bm


def copy_modifier(src_mod, dst):
    m = dst.modifiers.new(src_mod.name, src_mod.type)
    for prop in src_mod.bl_rna.properties:
        if prop.is_readonly or prop.identifier in ("name", "type"):
            continue
        try:
            setattr(m, prop.identifier, getattr(src_mod, prop.identifier))
        except (AttributeError, TypeError):
            pass
    return m


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(("SoapCrack_", "PlasterCrack_"))
              or o.name in ("SoapShot_Hole", "SoapShot_Hole_Ring")]:
        bpy.data.objects.remove(o, do_unlink=True)

    soap = C.obj("SoapShot_Soap")
    for m in list(soap.modifiers):
        soap.modifiers.remove(m)
    for m in C.obj("Soap").modifiers:
        copy_modifier(m, soap)

    # end of the SoapShot flight: the soap's resting pose in the wall
    saved_frame = bpy.context.scene.frame_current   # the export takes static poses from this frame
    strip_end = max(s.frame_end for t in soap.animation_data.nla_tracks for s in t.strips)
    bpy.context.scene.frame_set(int(strip_end))
    bpy.context.view_layer.update()
    c, section = soap_section(soap)
    C.log("soap section centre", round(c.x, 3), round(c.y, 3), "points", len(section))

    poly = patch_outline()
    paths = grow_network(c, section, poly, random.Random(36))
    crack_mat = bpy.data.materials["M_Crack"]
    coll = soap.users_collection[0]

    # stage 0 into the existing hairline-crack object (keeps its appear-at-impact animation)
    hair = C.obj("SoapShot_Hole_Cracks")
    bm = ribbons(paths, 0)
    bm.transform(hair.matrix_world.inverted())   # matrix at the end frame = scale 1
    bm.to_mesh(hair.data)
    bm.free()
    hair.data.materials.clear()
    hair.data.materials.append(crack_mat)

    for k in range(1, STAGES + 1):
        bm = ribbons(paths, k)
        me = bpy.data.meshes.new(f"SoapCrack_{k}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(crack_mat)
        o = bpy.data.objects.new(f"SoapCrack_{k}", me)
        coll.objects.link(o)
        o["initially_hidden"] = True
        o["interactable"] = "soap_wall"
        C.log(o.name, len(me.polygons), "faces, length", round(length_of(k), 3))
    bpy.context.scene.frame_set(saved_frame)
    C.save_master()
    C.export_gltf()


main()
