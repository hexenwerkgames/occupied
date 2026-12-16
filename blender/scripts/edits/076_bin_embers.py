"""
Edit 076: the glowing ember bed in the bin (bin_fire embers): after the flames collapse there are no
flames any more, only dark, charred lumps glowing red-orange from inside.
- TrashFire_Embers: a heap of ~70 small blunt charcoal chunks on the ash bed of edit 069 (dropped onto it
  by ray cast), material M_EmberLump: mottled glow like coal (baked fbm T_EmberGlow - deep red to yellow-
  orange hot cores, dead black crust between), grey ash film on the cold crust (T_EmberCrust); one planar
  projection per chunk at a random spot (per-face box projection gave hard shard edges). Plus ~9 curled, burnt paper fragments whose ragged edges still glow
  (M_EmberPaper, T_EmberEdge). The first version (Voronoi crack lines on spherical UVs) read as wire roses.
  Procedural nodes do not survive the glTF export: everything is baked. Interactable 'trash_bin', hidden at
  start; shown only in the embers state.
Idempotent: removes and rebuilds its own objects.

Run after 069:
  blender -b --factory-startup --python blender/scripts/edits/076_bin_embers.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

NAME = "TrashFire_Embers"
BIN_C = Vector((0.18, 0.18))
R_IN = 0.1          # lumps stay inside this radius (bin inner radius ~0.112)


def _noise(rnd, n):
    """Tileable value-noise lattice n x n -> smooth sampler f(x, y) (x, y in tiles)."""
    g = [[rnd.random() for _ in range(n)] for _ in range(n)]

    def f(x, y):
        x, y = x * n, y * n
        i0, j0 = int(math.floor(x)), int(math.floor(y))
        fx, fy = x - i0, y - j0
        sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = g[j0 % n][i0 % n], g[j0 % n][(i0 + 1) % n]
        c, d = g[(j0 + 1) % n][i0 % n], g[(j0 + 1) % n][(i0 + 1) % n]
        return (a + (b - a) * sx) + ((c + (d - c) * sx) - (a + (b - a) * sx)) * sy
    return f


def _fbm(octaves):
    def f(x, y):
        return sum(w * o(x, y) for o, w in octaves) / sum(w for _, w in octaves)
    return f


def _heat_colour(h):
    """Glow ramp: black -> deep red -> orange -> yellow-orange (embers, coal)."""
    stops = [(0.0, (0, 0, 0)), (0.38, (0, 0, 0)), (0.55, (0.32, 0.03, 0.0)), (0.72, (0.85, 0.16, 0.02)),
             (0.88, (1.0, 0.36, 0.05)), (1.0, (1.0, 0.55, 0.16))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if h <= b:
            t = (h - a) / (b - a)
            return tuple(x + (y - x) * t for x, y in zip(ca, cb))
    return stops[-1][1]


def _image(name, w, h, px, alpha=False):
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(name, w, h, alpha=alpha)
    img.pixels = px
    img.pack()
    return img


def ember_images():
    """Charcoal: mottled glow (soft fbm, hot cores between dark crust) + grey ash patches on the crust.
    A large-scale octave makes some lumps (they sample random spots) hot and others nearly dead."""
    rnd = random.Random(76)
    heat = _fbm([(_noise(rnd, 2), 1.0), (_noise(rnd, 5), 0.8), (_noise(rnd, 11), 0.45), (_noise(rnd, 23), 0.2)])
    ash = _fbm([(_noise(rnd, 7), 1.0), (_noise(rnd, 19), 0.5)])
    w = h = 256
    emis, base = [], []
    for j in range(h):
        y = (j + 0.5) / h
        for i in range(w):
            x = (i + 0.5) / w
            t = heat(x, y)
            t = max(0.0, min(1.0, (t - 0.5) * 1.7 + 0.5))     # contrast
            r, g, b = _heat_colour(t)
            # crust: black char, grey ash film where it is cold (ash on burning coal is pale grey)
            a = max(0.0, min(1.0, (ash(x, y) - 0.52) * 5.0)) * (1.0 - min(1.0, t * 1.6))
            c = 0.02 + 0.1 * a
            base += [c, c * 0.97, c * 0.94, 1.0]
            # the lumps get no scene light (see main.ts): the ash film shows by a faint glow of its own,
            # as if lit by the embers around it
            emis += [max(r, 0.05 * a), max(g, 0.022 * a), max(b, 0.016 * a), 1.0]
    return _image("T_EmberGlow", w, h, emis), _image("T_EmberCrust", w, h, base)


def edge_image():
    """Burnt paper fragment: x = along the outline, y = 0 centre .. 1 edge. Black sheet, a thin glowing rim
    (red, orange, yellow hot spots) creeping inwards in places, dead stretches between them."""
    rnd = random.Random(77)
    along = _fbm([(_noise(rnd, 3), 1.0), (_noise(rnd, 9), 0.6), (_noise(rnd, 21), 0.3)])
    w, h = 256, 32
    px = []
    for j in range(h):
        y = (j + 0.5) / h
        for i in range(w):
            x = (i + 0.5) / w
            k = along(x, 0.37)
            live = max(0.0, min(1.0, (k - 0.38) * 3.5))          # dead stretches of the rim
            width = 0.12 + 0.16 * k                                # glow creeps inwards by this much
            band = max(0.0, min(1.0, (y - (0.97 - width)) / width))
            band *= max(0.0, min(1.0, (1.0 - y) / 0.04 + 0.3))     # the very edge is burnt away (darker)
            t = band ** 1.3 * live * (0.75 + 0.35 * along(x * 3.0, 0.81))
            r, g, b = _heat_colour(min(1.0, 0.45 + 0.6 * t)) if t > 0.01 else (0, 0, 0)
            px += [r * min(1, t * 3), g * min(1, t * 3), b * min(1, t * 3), 1.0]
    return _image("T_EmberEdge", w, h, px)


def glow_material(name, emis_img, strength, base_img=None, base=(0.02, 0.017, 0.015)):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = C.principled(m)
    for nd in [nd for nd in nt.nodes if nd.type == "TEX_IMAGE"]:
        nt.nodes.remove(nd)
    p.inputs["Base Color"].default_value = (*base, 1.0)
    p.inputs["Roughness"].default_value = 0.95
    p.inputs["Metallic"].default_value = 0.0
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = emis_img
    emis = p.inputs.get("Emission Color") or p.inputs.get("Emission")
    nt.links.new(tex.outputs["Color"], emis)
    p.inputs["Emission Strength"].default_value = strength
    m.use_backface_culling = False       # curled paper: seen from both sides
    if base_img:
        bt = nt.nodes.new("ShaderNodeTexImage")
        bt.image = base_img
        nt.links.new(bt.outputs["Color"], p.inputs["Base Color"])
    return m


def lump(bm, uv, centre, size, rnd):
    """An angular charcoal chunk: coarse icosphere, jittered, flat shaded; box-projected UVs at a random
    spot of the glow texture (no spherical swirls)."""
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    vs = res["verts"]
    sx, sy, sz = rnd.uniform(0.9, 1.5), rnd.uniform(0.7, 1.05), rnd.uniform(0.5, 0.75)
    rot = Matrix.Rotation(rnd.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rnd.uniform(-0.4, 0.4), 3, "X")
    ph = [rnd.uniform(0, math.tau) for _ in range(4)]
    for v in vs:
        d = v.co.normalized()
        # blunt, broken chunk: smooth bumps plus a few flattened sides (cleaved charcoal)
        k = 1 + 0.12 * math.sin(4 * d.x + ph[0]) * math.sin(4 * d.y + ph[1]) + 0.08 * math.sin(6 * d.z + ph[2])
        k = min(k, 0.93 + 0.1 * math.sin(2 * d.x + ph[3])) if d.y > 0.4 else k
        d = d * k
        v.co = centre + rot @ Vector((d.x * sx, d.y * sy, d.z * sz)) * size
    # one projection per lump (lump-local, along its axes): no seams between faces
    off = Vector((rnd.random(), rnd.random()))
    scale = 1 / 0.06                     # texture tile = 6 cm: a lump spans a quarter to half of it
    inv = rot.inverted()
    for f in {f for v in vs for f in v.link_faces}:
        f.smooth = True
        f.material_index = 0
        for loop in f.loops:
            q = inv @ (loop.vert.co - centre)
            loop[uv].uv = (off.x + (q.x + 0.4 * q.z) * scale, off.y + (q.y - 0.4 * q.z) * scale)


def fragment(bm, uv, at, size, rnd):
    """A curled, burnt paper fragment with a ragged outline: polar disc, UV y = 0 centre .. 1 rim."""
    rings, segs = 4, 18
    rot = Matrix.Rotation(rnd.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rnd.uniform(-0.5, 0.5), 3, "X")
    curl = rnd.uniform(0.8, 2.2)
    ragged = [rnd.uniform(0.7, 1.15) for _ in range(segs)]
    off = rnd.random()
    centre = bm.verts.new(at + rot @ Vector((0, 0, 0)))
    prev = None
    rings_v = []
    for i in range(1, rings + 1):
        t = i / rings
        ring = []
        for k in range(segs):
            a = math.tau * k / segs
            rr = size * t * (1 + (ragged[k] - 1) * t)
            x, y = math.cos(a) * rr * 1.2, math.sin(a) * rr * 0.8
            z = curl * (x * x + y * y * 0.3) / max(size, 1e-3) + rnd.uniform(-0.0008, 0.0008)
            ring.append(bm.verts.new(at + rot @ Vector((x, y, z))))
        rings_v.append(ring)
    for i, ring in enumerate(rings_v):
        for k in range(segs):
            k2 = (k + 1) % segs
            vs = (centre, ring[k], ring[k2]) if i == 0 else (rings_v[i - 1][k], ring[k], ring[k2], rings_v[i - 1][k2])
            f = bm.faces.new(vs)
            f.material_index = 1
            f.smooth = True
            for loop in f.loops:
                v = loop.vert
                if v is centre:
                    ri, kk = 0, k + 0.5
                else:
                    ri = next(n + 1 for n, rg in enumerate(rings_v) if v in rg)
                    kk = rings_v[ri - 1].index(v)
                    if kk == 0 and k == segs - 1:
                        kk = segs
                loop[uv].uv = (off + kk / segs * size / 0.04, ri / rings)


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith(NAME)]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name.startswith(NAME) and m.users == 0]:
        bpy.data.meshes.remove(me)
    char = C.obj("TrashFire_Char")
    inv = char.matrix_world.inverted()
    rnd = random.Random(7676)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    def drop(x, y):
        hit, loc, _n, _i = char.ray_cast(inv @ Vector((x, y, 0.5)), (inv.to_3x3() @ Vector((0, 0, -1))).normalized())
        return (char.matrix_world @ loc).z if hit else None

    placed = []
    tries = 0
    while len(placed) < 70 and tries < 3000:
        tries += 1
        a, r = rnd.uniform(0, math.tau), R_IN * math.sqrt(rnd.random()) * 0.9
        x, y = BIN_C.x + math.cos(a) * r, BIN_C.y + math.sin(a) * r
        size = rnd.uniform(0.007, 0.017)
        z = drop(x, y)
        if z is None:
            continue
        # a heap: they may lie on each other
        under = [s for q, s in placed if (Vector((x, y)) - q).length < (size + s) * 0.8]
        if len(under) > 1:
            continue
        z += size * 0.3 + (under[0] * 0.9 if under else 0.0)
        lump(bm, uv, Vector((x, y, z)), size, rnd)
        placed.append((Vector((x, y)), size))
    heap = max(v.co.z for v in bm.verts)
    frags = 0
    while frags < 9 and tries < 5000:
        tries += 1
        a, r = rnd.uniform(0, math.tau), R_IN * math.sqrt(rnd.random()) * 0.75
        x, y = BIN_C.x + math.cos(a) * r, BIN_C.y + math.sin(a) * r
        z = drop(x, y)
        if z is None:
            continue
        # on top of the heap (under it they did not show)
        fz = max(z + 0.01, heap - 0.012 * (r / R_IN) - rnd.uniform(0, 0.006))
        fragment(bm, uv, Vector((x, y, fz)), rnd.uniform(0.016, 0.028), rnd)
        frags += 1
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    glow, crust = ember_images()
    me.materials.append(glow_material("M_EmberLump", glow, 2.6, crust))
    me.materials.append(glow_material("M_EmberPaper", edge_image(), 3.5))
    o = bpy.data.objects.new(NAME, me)
    bpy.data.collections["Props"].objects.link(o)
    o["interactable"] = "trash_bin"
    o["initially_hidden"] = True
    print(f"[076] {len(placed)} ember lumps, {frags} glowing paper fragments")
    C.save_master()
    C.export_gltf()


main()
