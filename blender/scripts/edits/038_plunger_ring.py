"""
Edit 038: under the plunger cup the floor was never cleaned - a dirty ring (old urine) where the rim stood.
- PlungerRing (no interactable, always visible; hidden by the cup until the plunger is pulled off): a flat
  disc just above the floor, centred under Plunger_Cup, with a generated RGBA texture: yellow-brown ring at
  the rim radius with frayed edges and blotches, a faint dull film inside, transparent outside.
  The image is packed into the .blend, so the glTF export carries it (alpha blend).
Idempotent: rebuilds the object, mesh, material and image.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/038_plunger_ring.py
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

NAME = "PlungerRing"
RIM_R = 0.069          # rim radius of the cup (edit 035: 0.07 outer, 4 mm wall)
DISC_R = 0.085
Z = 0.0004             # above the floor, below the coin (0.001)
TEX = 256
COLOR = (0.47, 0.36, 0.12)      # dried urine: yellow-brown
FILM = (0.40, 0.36, 0.26)       # dull film inside the ring


def make_image():
    img = bpy.data.images.get(NAME) or bpy.data.images.new(NAME, TEX, TEX, alpha=True)
    if img.size[0] != TEX:
        img.scale(TEX, TEX)
    rnd = random.Random(38)
    seed = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))
    px = [0.0] * (TEX * TEX * 4)
    ring = RIM_R / DISC_R
    for j in range(TEX):
        for i in range(TEX):
            x, y = (i + 0.5) / TEX * 2 - 1, (j + 0.5) / TEX * 2 - 1
            r = math.hypot(x, y)
            p = Vector((x * 4, y * 4, 0)) + seed
            fray = 0.035 * noise(p * 2.0) + 0.015 * noise(p * 7.0)
            d = abs(r - ring - fray)
            a_ring = max(0.0, 1 - d / 0.055) ** 1.6 * (0.75 + 0.25 * noise(p * 3.0 + Vector((7, 0, 0))))
            a_film = 0.22 * max(0.0, min(1.0, (ring - r) / 0.25)) * (0.7 + 0.3 * noise(p * 1.5))
            blot = max(0.0, noise(p * 1.2 + Vector((0, 9, 0))) - 0.35) * 0.5 * (r < ring + 0.05)
            a = min(1.0, max(a_ring, a_film) + blot)
            if r > 0.995:
                a = 0.0
            t = min(1.0, a_ring * 1.2)
            col = [FILM[k] + (COLOR[k] - FILM[k]) * t for k in range(3)]
            k = (j * TEX + i) * 4
            px[k:k + 4] = (*col, max(0.0, a))
    img.pixels = px
    img.pack()
    return img


def make_material(img):
    m = bpy.data.materials.get(NAME) or bpy.data.materials.new(NAME)
    m.use_nodes = True
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL")]:
        nt.nodes.remove(n)
    b = C.principled(m)
    b.inputs["Roughness"].default_value = 0.85
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], b.inputs["Alpha"])
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    return m


def main():
    C.open_master()
    old = bpy.data.objects.get(NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    cup = C.obj("Plunger_Cup")
    c = cup.matrix_world.translation
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=DISC_R)
    for f in bm.faces:
        for loop in f.loops:
            loop[uv].uv = (loop.vert.co.x / (2 * DISC_R) + 0.5, loop.vert.co.y / (2 * DISC_R) + 0.5)
    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(make_material(make_image()))
    o = bpy.data.objects.new(NAME, me)
    bpy.data.collections["Props"].objects.link(o)
    o.location = (c.x, c.y, Z)
    C.log(NAME, "at", round(c.x, 3), round(c.y, 3))
    C.save_master()
    C.export_gltf()


main()
