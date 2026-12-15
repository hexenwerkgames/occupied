"""
Edit 019: damage where the falling mirror hits (from the baked fall of edit 013).
- Contact points: first frame in which a vertex of the plate / glass comes within a few mm of the Sink,
  and the plate's first contact with the floor.
- Sink_Cracks / Floor_Cracks (initially_hidden): thin dark crack ribbons on the surface (decal-like,
  0.4 mm above it), branching from the contact point.
- Sink_Chunk: a jagged piece of the rim at the sink contact, cut out of the Sink (Sink keeps the hole,
  the chunk fills it while intact). Sink_ChunkFloor (initially_hidden): the same piece lying on the floor.
- Lamp_Panel: hinge extras so the runtime can let it hang a few degrees askew when it is damaged.
Prints the contact frames: the runtime delays (interactions.de.json) are taken from them.
Idempotent: Sink is restored from Sink_pre019 before cutting; crack objects are rebuilt.

Run once (after 013):
  blender -b --factory-startup --python blender/scripts/edits/019_impact_cracks.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import cracks as K  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

CONTACT = 0.004
CHUNK_R = 0.032
CHUNK_FLOOR = Vector((0.84, 0.50))


def material(name, color, roughness):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    p = C.principled(m)
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = roughness
    return m


def remove(name):
    o = bpy.data.objects.get(name)
    if o is not None:
        bpy.data.objects.remove(o, do_unlink=True)


def restore_sink():
    sink = C.obj("Sink")
    key = "Sink_pre019"
    if key in bpy.data.meshes:
        old = sink.data
        sink.data = bpy.data.meshes[key].copy()
        sink.data.name = old.name
        bpy.data.meshes.remove(old)
    else:
        b = sink.data.copy()
        b.name = key
        b.use_fake_user = True
    return sink


def world_bvh(o):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    t = BVHTree.FromBMesh(bm)
    bm.free()
    return t


def mirror_parts():
    return [o for o in bpy.data.objects
            if o.type == "MESH" and (o.name.startswith("MirrorFall_") or o.name == "MirrorShard")]


def find_contacts(sink_bvh):
    """All contacts (frame, point, normal, part) with the sink and of the plate with the floor."""
    sc = bpy.context.scene
    plate = bpy.data.objects.get("MirrorFall_Plate")   # gone since 013 shatters the whole mirror
    sink_hits, floor_hits, debris_hits = [], [], []
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        for o in mirror_parts():
            if o.matrix_world.to_scale().x < 0.01:   # hidden part (scaled to 1e-4)
                continue
            mw = o.matrix_world
            for v in o.data.vertices:
                p = mw @ v.co
                hit = sink_bvh.find_nearest(p)
                if hit[0] is not None and hit[3] < CONTACT:
                    sink_hits.append((f, hit[0].copy(), hit[1].copy(), o.name))
                if p.z < 0.003 and 0.02 < p.x < 1.28 and 0.02 < p.y < 1.28:
                    (floor_hits if o == plate else debris_hits).append((f, Vector((p.x, p.y, 0.0)), Vector((0, 0, 1)), o.name))
    sc.frame_set(sc.frame_end)
    # the plate may end leaning in the basin: then the first glass piece that hits the floor cracks it
    return sink_hits, floor_hits or debris_hits


def visible_contact(hits, clearance, prefer=None):
    """Earliest contact that is not covered by debris at the end (the player has to see the damage)."""
    sc = bpy.context.scene
    sc.frame_set(sc.frame_end)
    debris = []
    for o in mirror_parts():
        if o.matrix_world.to_scale().x < 0.01:
            continue
        debris += [o.matrix_world @ v.co for v in o.data.vertices]
    from mathutils.kdtree import KDTree
    kd = KDTree(len(debris))
    for i, q in enumerate(debris):
        kd.insert(q, i)
    kd.balance()
    for strict in (True, False):
        for h in hits:
            if prefer and strict and not prefer(h):
                continue
            # covered = debris within the clearance radius, a little above the surface
            near = kd.find_range(h[1] + h[2] * 0.01, clearance)
            if not near:
                return h
    return hits[0]


def crack_ribbons(bm, start, normal, rnd, project=None, branches=5, length=(0.05, 0.11), clip=None):
    """Jagged cracks like split ceramic (shared generator, see cracks.py); project keeps them on curved surfaces."""
    K.star(bm, rnd, start, normal, branches, length, 0.0019, clip=clip, project=project)


def chunk_seam(chunk, cutter_bvh, sink_bvh, p, n, tol=0.0009):
    """Break line of the chunk on the sink surface: [(point, radius in the tangent plane)], sorted round p."""
    u = n.orthogonal().normalized()
    w = n.cross(u)
    pts = []
    for v in chunk.data.vertices:
        q = chunk.matrix_world @ v.co
        if cutter_bvh.find_nearest(q)[3] < tol and sink_bvh.find_nearest(q)[3] < tol:
            d = q - p
            pts.append((math.atan2(d.dot(w), d.dot(u)), q, (d - n * d.dot(n)).length))
    pts.sort(key=lambda t: t[0])
    res, last = [], None
    for _, q, r in pts:                       # thin out to ~2.5 mm spacing
        if last is None or (q - last).length > 0.0025:
            res.append((q, r))
            last = q
    C.log("chunk seam points", len(res))
    return res if len(res) >= 6 else []


def new_obj(name, bm, mat, coll="Props"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections[coll].objects.link(o)
    return o


def jagged_cutter(centre, rnd):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=CHUNK_R)
    for v in bm.verts:
        v.co *= rnd.uniform(0.75, 1.15)
    bm.transform(Matrix.Translation(centre))
    me = bpy.data.meshes.new("CUT_Chunk")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("CUT_Chunk", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def boolean(target, cutter, op):
    mod = target.modifiers.new("CUT", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.select_all(action="DESELECT")
    target.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)


def main():
    C.open_master()
    for n in ("Sink_Cracks", "Floor_Cracks", "Sink_Chunk", "Sink_ChunkFloor"):
        remove(n)
    sink = restore_sink()
    rnd = random.Random(19)
    crack_mat = material("M_Crack", (0.05, 0.05, 0.05), 0.8)
    bvh = world_bvh(sink)
    # only the mirror fall counts: edit 023's later 'SinkBreak' track would move the debris at the end frame
    muted = [t for o in bpy.data.objects if o.animation_data for t in o.animation_data.nla_tracks
             if t.name == "SinkBreak" and not t.mute]
    for t in muted:
        t.mute = True
    sink_hits, floor_hits = find_contacts(bvh)
    sink_top = max((sink.matrix_world @ v.co).z for v in sink.data.vertices)
    soap = bpy.data.objects.get("Soap")
    soap_xy = (sum((soap.matrix_world @ v.co for v in soap.data.vertices), Vector()) / len(soap.data.vertices)).xy \
        if soap else Vector((9.0, 9.0))
    # on the rim, and not where the soap lies (the chunk would break out under it)
    sink_hit = visible_contact(sink_hits, 0.07, prefer=lambda h: h[1].z > sink_top - 0.02
                               and (h[1].xy - soap_xy).length > 0.065)
    floor_hit = visible_contact(floor_hits, 0.09)
    for t in muted:
        t.mute = False
    fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
    C.log("fps", fps, "sink contact", sink_hit and (sink_hit[0], tuple(round(x, 3) for x in sink_hit[1]), sink_hit[3]),
          "floor contact", floor_hit and (floor_hit[0], tuple(round(x, 3) for x in floor_hit[1])))

    # --- sink: chunk out of the rim at the contact, cracks running away from it
    f, p, n, _ = sink_hit
    n = n.normalized()
    centre = p - n * (CHUNK_R * 0.35)
    cutter = jagged_cutter(centre, rnd)
    chunk = bpy.data.objects.new("Sink_Chunk", sink.data.copy())
    chunk.data.name = "Sink_Chunk"
    bpy.data.collections["Props"].objects.link(chunk)
    chunk.matrix_world = sink.matrix_world.copy()
    boolean(chunk, cutter, "INTERSECT")
    boolean(sink, cutter, "DIFFERENCE")
    seam = chunk_seam(chunk, world_bvh(cutter), bvh, p, n)
    bpy.data.objects.remove(cutter, do_unlink=True)
    for o in (sink, chunk):
        me = o.data
        if "sharp_edge" in me.attributes:
            me.attributes.remove(me.attributes["sharp_edge"])
        C.smooth(o, angle=40)
    chunk["interactable"] = "sink"

    def project(q):
        hit = bvh.find_nearest(q)
        return hit[0], hit[1].normalized()

    bm = bmesh.new()
    if seam:
        # the break line round the chunk is the hub: a jagged closed crack, the others run out from it
        ring = [(q, project(q)[1], 0.0021) for q, _ in seam]
        K.ribbons(bm, [ring + ring[:1]])
        u = n.orthogonal().normalized()
        w = n.cross(u)
        angs = sorted((math.atan2((q - p).dot(w), (q - p).dot(u)), r) for q, r in seam)

        def seam_r(a):
            for (a0, r0), (a1, r1) in zip(angs, angs[1:] + [(angs[0][0] + 2 * math.pi, angs[0][1])]):
                if a0 <= a <= a1 or a0 <= a + 2 * math.pi <= a1:
                    aa = a if a0 <= a <= a1 else a + 2 * math.pi
                    return r0 + (r1 - r0) * (aa - a0) / max(a1 - a0, 1e-9)
            return angs[0][1]

        def clip(q):
            d = q - p
            d = d - n * d.dot(n)
            return d.length < seam_r(math.atan2(d.dot(w), d.dot(u))) - 0.0008
    else:
        def clip(q):
            return (q - centre).length < CHUNK_R * 0.8
    state = rnd.getstate()
    K.star(bm, rnd, p, n, 5, (0.22, 0.42), 0.0024, clip=clip, project=project, branch_p=0.15)
    # keep the floor cracks as approved: advance the random stream exactly as the earlier sink cracks did
    rnd.setstate(state)
    # (the random use of star() depends only on lengths, widths and branching, not on clip or projection)
    K.star(bmesh.new(), rnd, p, n, 5, (0.22, 0.42), 0.0019, project=project)
    cracks = new_obj("Sink_Cracks", bm, crack_mat)
    cracks["interactable"] = "sink"
    cracks["initially_hidden"] = True

    # chunk on the floor: same piece, tumbled, resting on the tiles in front of the sink
    lying = bpy.data.objects.new("Sink_ChunkFloor", chunk.data.copy())
    lying.data.name = "Sink_ChunkFloor"
    bpy.data.collections["Props"].objects.link(lying)
    rot = Matrix.Rotation(2.1, 4, "X") @ Matrix.Rotation(0.7, 4, "Z")
    lying.matrix_world = rot @ chunk.matrix_world
    bpy.context.view_layer.update()
    pts = [lying.matrix_world @ v.co for v in lying.data.vertices]
    c = sum(pts, Vector()) / len(pts)
    lying.matrix_world = Matrix.Translation((CHUNK_FLOOR.x - c.x, CHUNK_FLOOR.y - c.y,
                                             -min(q.z for q in pts))) @ lying.matrix_world
    lying["interactable"] = "sink_chunk"
    lying["initially_hidden"] = True

    # --- floor tile under the plate's first contact
    bm = bmesh.new()
    crack_ribbons(bm, floor_hit[1], Vector((0, 0, 1)), rnd, branches=6, length=(0.25, 0.55),
                  clip=lambda q: not (0.0 < q.x < 1.3 and 0.0 < q.y < 1.3))
    fc = new_obj("Floor_Cracks", bm, crack_mat)
    fc["interactable"] = "floor_cracks"
    fc["initially_hidden"] = True

    lamp = C.obj("Lamp_Panel")
    lamp["hinge_axis"] = "y"
    lamp["open_deg"] = 4

    C.log("delays after play start: sink", round(f / fps, 2), "s, floor", round(floor_hit[0] / fps, 2), "s")
    C.save_master()
    C.export_gltf()


main()
