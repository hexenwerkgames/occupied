"""
Edit 075: the socket blackened by the burning paper wad (socket_paper burnt).
- Socket_Soot: a soot film over the plate front (ring round the recessed insert) and the insert face -
  dense and black round the holes, thinning out irregularly towards the plate edge and upward - plus a
  wide soot plume up the wall above the socket (M_Soot / T_SootPlume of edit 066). Hidden at start.
Socket_Scorch (edit 067: burn marks of the short circuit, narrow plume) stays as it is; both can show.

Run after 067 (067 removes every object named Socket*):
  blender -b --factory-startup --python blender/scripts/edits/075_socket_soot.py
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402

# socket geometry (edit 067)
WALL_X = 1.3
CY, CZ = 0.8, 1.1
HALF = 0.04
PLATE_T = 0.009
FRONT = WALL_X - PLATE_T
INSERT_R = 0.021
INSERT_X = FRONT + 0.004

# soot blotch texture covers this area of the plate (y, z), centre a little above the holes
U0, U1 = CY - 0.05, CY + 0.05
V0, V1 = CZ - 0.05, CZ + 0.05


def value_noise(rnd, n):
    g = [[rnd.random() for _ in range(n + 1)] for _ in range(n + 1)]

    def f(x, y):
        x, y = x * n, y * n
        i, j = min(int(x), n - 1), min(int(y), n - 1)
        fx, fy = x - i, y - j
        sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a = g[i][j] + (g[i + 1][j] - g[i][j]) * sx
        b = g[i][j + 1] + (g[i + 1][j + 1] - g[i][j + 1]) * sx
        return a + (b - a) * sy
    return f


def blotch_image():
    name = "T_SocketSoot"
    img = bpy.data.images.get(name)
    if img:
        bpy.data.images.remove(img)
    w = h = 128
    img = bpy.data.images.new(name, w, h, alpha=True)
    rnd = random.Random(75)
    n1, n2, n3 = value_noise(rnd, 4), value_noise(rnd, 9), value_noise(rnd, 23)
    px = []
    for j in range(h):
        y = j / (h - 1)
        for i in range(w):
            x = i / (w - 1)
            # distance from the centre (holes slightly below), stretched upward: the soot rose
            dx, dy = x - 0.5, y - 0.45
            d = math.hypot(dx, dy * (0.62 if dy > 0 else 1.15))
            n = 0.5 * n1(x, y) + 0.32 * n2(x, y) + 0.18 * n3(x, y)
            edge = 0.34 + 0.14 * (n - 0.5) * 2
            a = 1.0 - min(1.0, max(0.0, (d - edge * 0.35) / (edge * 0.8)))
            a = a ** 1.4 * (0.75 + 0.35 * n)
            a = max(0.0, min(0.96, a))
            px += [0.022, 0.019, 0.017, a]
    img.pixels = px
    img.pack()
    return img


def blotch_material():
    img = blotch_image()
    m = bpy.data.materials.get("M_SocketSoot") or bpy.data.materials.new("M_SocketSoot")
    m.use_nodes = True
    nt = m.node_tree
    p = C.principled(m)
    for n in [n for n in nt.nodes if n.type == "TEX_IMAGE"]:
        nt.nodes.remove(n)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = "CLIP"
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], p.inputs["Alpha"])
    p.inputs["Roughness"].default_value = 1.0
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    else:
        m.blend_method = "BLEND"
    return m


def main():
    C.open_master()
    for o in [o for o in bpy.data.objects if o.name.startswith("Socket_Soot")]:
        bpy.data.objects.remove(o, do_unlink=True)
    for me in [m for m in bpy.data.meshes if m.name.startswith("Socket_Soot") and m.users == 0]:
        bpy.data.meshes.remove(me)

    blotch = blotch_material()
    plume = bpy.data.materials["M_Soot"]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()

    def face(vs, mat, uvf):
        f = bm.faces.new(vs)
        if f.normal.x > 0:
            f.normal_flip()
        f.material_index = mat
        for loop in f.loops:
            loop[uv].uv = uvf(loop.vert.co)

    def plate_uv(co):
        return ((U1 - co.y) / (U1 - U0), (co.z - V0) / (V1 - V0))

    # plate front: a ring round the insert (the insert sits 4 mm deeper)
    segs, x = 32, FRONT - 0.0012
    outer = []
    for k in range(segs):
        a = 2 * math.pi * k / segs
        c, s = math.cos(a), math.sin(a)
        # square plate edge in the direction a
        t = HALF / max(abs(c), abs(s))
        outer.append((CY + c * t, CZ + s * t))
    inner = [(CY + math.cos(2 * math.pi * k / segs) * INSERT_R, CZ + math.sin(2 * math.pi * k / segs) * INSERT_R)
             for k in range(segs)]
    vo = [bm.verts.new((x, y, z)) for y, z in outer]
    vi = [bm.verts.new((x, y, z)) for y, z in inner]
    for k in range(segs):
        k1 = (k + 1) % segs
        face([vo[k], vo[k1], vi[k1], vi[k]], 0, plate_uv)
    # insert face
    face([bm.verts.new((INSERT_X - 0.0009, y, z)) for y, z in inner], 0, plate_uv)

    # wide plume up the wall (lower part behind the plate)
    z0, z1, half = CZ - 0.02, CZ + 0.5, 0.13
    xw = WALL_X - 0.0009
    face([bm.verts.new((xw, CY + half, z0)), bm.verts.new((xw, CY - half, z0)),
          bm.verts.new((xw, CY - half, z1)), bm.verts.new((xw, CY + half, z1))], 1,
         lambda co: ((CY + half - co.y) / (2 * half), (co.z - z0) / (z1 - z0)))

    me = bpy.data.meshes.new("Socket_Soot")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(blotch)
    me.materials.append(plume)
    o = bpy.data.objects.new("Socket_Soot", me)
    bpy.data.collections["Props"].objects.link(o)
    o["interactable"] = "socket"
    o["initially_hidden"] = True
    C.save_master()
    C.export_gltf()


main()
