"""
Render inventory icons from the master file (read-only, does not save).
Every item is rebuilt from its scene meshes (evaluated copies in world space) or, for items that only exist
in the inventory (paperclip, hair tie, printout, stick splinter), from a small procedural model.
Long items (brush, plunger, splinter, spring rod) lie diagonally and recede from a close perspective
camera, so their heads stay large in the square slot.

Output:
  blender/renders/items/<item id>.png   transparent, ICON_PX square; retouch here
  src/ToiletEscape.Web/wwwroot/img/items/<item id>.png   WEB_PX copy used by the web build
  blender/item_icons.blend   one collection + camera per item (staged pose), for tweaking and re-rendering
                             by hand; overwritten by every run

  blender -b --factory-startup --python blender/scripts/render_icons.py [-- item_id ...]
"""

import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import build_room as B  # noqa: E402  (render helpers only; main() is guarded)
import coin as COIN  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Euler, Matrix, Vector  # noqa: E402

ICON_PX = 512
WEB_PX = 192          # 64 px slot at 3x device pixel ratio
SRC_DIR = os.path.join(C.RENDER_DIR, "items")          # renders to retouch
WEB_DIR = os.path.join(os.path.dirname(C.BLENDER_DIR), "src", "ToiletEscape.Web", "wwwroot", "img", "items")
ICON_BLEND = os.path.join(C.BLENDER_DIR, "item_icons.blend")
PREFIX = "ICON_"

# camera looks from the front (-y), a little from above
VIEW_DIR = Vector((0.0, 1.0, -0.55)).normalized()
# long items: head near the camera (bottom left), the stick runs away to the top right
LONG_DIR = Vector((0.40, 0.90, 0.30)).normalized()


# --- geometry helpers --------------------------------------------------------------------------------

CURRENT = {"name": "Items"}


def coll():
    name = PREFIX + CURRENT["name"]
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def add_mesh(name, me):
    o = bpy.data.objects.new(PREFIX + name, me)
    coll().objects.link(o)
    return o


def from_scene(name, materials=None):
    """World-space copy of a scene object (modifiers applied), optionally only faces of some materials."""
    src = C.obj(name)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    me.transform(src.matrix_world)
    if materials:
        keep = {i for i, m in enumerate(me.materials) if m and m.name in materials}
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        bm.to_mesh(me)
        bm.free()
    return add_mesh(name, me)


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(PREFIX + name) or bpy.data.materials.new(PREFIX + name)
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    return m


def recolored(objs, name, color, roughness):
    """Icon-only material: under the bright icon lights the pale scene colour reads almost white."""
    m = material(name, color, roughness)
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(m)
    return objs


def bm_to_obj(name, bm, mats, smooth=True):
    me = bpy.data.meshes.new(PREFIX + name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    return add_mesh(name, me)


def world_verts(objs):
    return [o.matrix_world @ v.co for o in objs for v in o.data.vertices]


def centroid(pts):
    return sum(pts, Vector()) / len(pts)


def transform_all(objs, m):
    for o in objs:
        o.matrix_world = m @ o.matrix_world


def long_axis(pts):
    """Approximate main axis: farthest point from the centroid, then the farthest point from that one."""
    c = centroid(pts)
    a = max(pts, key=lambda p: (p - c).length)
    b = max(pts, key=lambda p: (p - a).length)
    return a, b


# --- procedural items ----------------------------------------------------------------------------------

def tube_along(bm, path, radius, segs=12):
    """Sweep a circle along a polyline (closed ends not needed for a wire)."""
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n = t.orthogonal().normalized()
        if n.dot(Vector((0, 0, 1))) < 0:
            n.negate()
        if abs(t.z) < 0.9:
            n = Vector((0, 0, 1)) - t * t.z
            n.normalize()
        b = t.cross(n)
        ring = [bm.verts.new(p + (n * math.cos(a) + b * math.sin(a)) * radius)
                for a in (2 * math.pi * k / segs for k in range(segs))]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(ring[::-1] if flip else ring)
        bmesh.ops.poke(bm, faces=[f])


def paperclip():
    mm = 0.001
    path = []

    def line(a, b, n=6):
        for k in range(n):
            t = k / n
            path.append(Vector((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, 0)) * mm)

    def arc(c, r, a0, a1, n=14):
        for k in range(n):
            a = math.radians(a0 + (a1 - a0) * k / n)
            path.append(Vector((c[0] + r * math.cos(a), c[1] + r * math.sin(a), 0)) * mm)

    line((3, -4), (-12, -4))
    arc((-12, 0), 4, 270, 90)
    line((-12, 4), (12, 4))
    arc((12, 0.5), 3.5, 90, -90)
    line((12, -3), (-8, -3))
    arc((-8, -0.5), 2.5, 270, 90)
    line((-8, 2), (8, 2), n=5)
    path.append(Vector((8, 2, 0)) * mm)

    bm = bmesh.new()
    tube_along(bm, path, 0.45 * mm, segs=10)
    clip = bm_to_obj("paperclip", bm, [bpy.data.materials["M_Chrome"]])

    white = material("EyeWhite", (0.95, 0.95, 0.93), 0.25)
    black = material("EyePupil", (0.01, 0.01, 0.01), 0.3)
    objs = [clip]
    # as on the clip at the flush button (edit 051): side by side across the clip, pupils slid down (+x)
    for i, (x, y, px, py) in enumerate(((-0.5, -4.6, 1.3, 0.6), (-0.5, 4.6, 0.9, -0.7))):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=4.2 * mm, radius2=4.0 * mm, depth=1.4 * mm,
                              matrix=Matrix.Translation(Vector((x, y, 1.1)) * mm))
        objs.append(bm_to_obj(f"eye{i}", bm, [white]))
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=2.0 * mm,
                                  matrix=Matrix.Translation(Vector((x + px, y + py, 1.85)) * mm)
                                  @ Matrix.Diagonal((1, 1, 0.3, 1)))
        objs.append(bm_to_obj(f"pupil{i}", bm, [black]))
    return objs


def hair_tie():
    rnd = random.Random(7)
    R, r = 0.017, 0.0032
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    path = []
    n = 96
    for k in range(n + 1):
        a = 2 * math.pi * k / n
        rad = R * (1 + 0.10 * math.sin(2 * a + ph[0]) + 0.05 * math.sin(3 * a + ph[1]))
        z = 0.002 * math.sin(2 * a + ph[2])
        path.append(Vector((rad * math.cos(a) * 1.15, rad * math.sin(a) * 0.9, z)))
    bm = bmesh.new()
    tube_along(bm, path, r, segs=14)
    # weld the seam
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    return [bm_to_obj("hair_tie", bm, [material("HairTie", (0.10, 0.05, 0.09), 0.85)])]


def printout_image():
    w, h = 128, 180
    img = bpy.data.images.get(PREFIX + "printout") or bpy.data.images.new(PREFIX + "printout", w, h)
    px = [0.82, 0.82, 0.80, 1.0] * (w * h)      # printer paper, not pure white: keeps the creases visible
    rnd = random.Random(3)

    def rect(x0, y0, x1, y1, col):
        for y in range(max(0, y0), min(h, y1)):
            for x in range(max(0, x0), min(w, x1)):
                i = (y * w + x) * 4
                px[i:i + 3] = col

    rect(10, 70, 118, 170, (0.32, 0.30, 0.28))          # photo
    rect(44, 100, 84, 150, (0.62, 0.50, 0.42))          # a face in it
    rect(14, 74, 114, 92, (0.20, 0.21, 0.24))           # table / dark lower part of the photo
    for row in range(5):                                # caption lines
        y = 52 - row * 10
        rect(12, y, 12 + rnd.randint(70, 104), y + 4, (0.08, 0.08, 0.08))
    img.pixels = px
    return img


def printout():
    rnd = random.Random(11)
    W, H, nx, ny = 0.06, 0.085, 72, 102
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    grid = [[bm.verts.new(((i / nx - 0.5) * W, (j / ny - 0.5) * H, 0)) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            for loop, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                loop[uv].uv = (a / nx, b / ny)
    # creases: random fold lines, each raises/lowers a narrow ridge along the line
    folds = []
    for _ in range(22):
        p = Vector((rnd.uniform(-W / 2, W / 2), rnd.uniform(-H / 2, H / 2), 0))
        a = rnd.uniform(0, math.pi)
        folds.append((p, Vector((math.cos(a), math.sin(a), 0)), rnd.uniform(-1.1, 1.1)))
    for v in bm.verts:
        z = 0.0
        for p, d, k in folds:
            nrm = Vector((-d.y, d.x, 0))
            t = (v.co - p).dot(nrm)
            a = math.sqrt(t * t + 0.0006 ** 2)          # soft abs: crease, but rounded
            z += k * 0.006 * (1 - math.exp(-a / 0.006))  # local ridge, flat away from the fold
        v.co.z = z
        # curl the edges up a little: a sheet smoothed out again after being crumpled
        v.co.z += 0.6 * (v.co.x ** 2 + 0.5 * v.co.y ** 2)
    m = bpy.data.materials.get(PREFIX + "Printout") or bpy.data.materials.new(PREFIX + "Printout")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = C.principled(m)
    bsdf.inputs["Roughness"].default_value = 0.8
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = printout_image()
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    o = bm_to_obj("printout", bm, [m], smooth=True)
    o.modifiers.new("solid", "SOLIDIFY").thickness = 0.0004
    return [o]


def wood_splinter():
    rnd = random.Random(5)
    L, r, segs, rows = 0.30, 0.0115, 16, 12
    bm = bmesh.new()
    rings = []
    for j in range(rows + 1):
        t = j / rows
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            z = L * t
            rr = r
            if j == rows:      # broken end: ragged spikes of different lengths
                z += rnd.choice((0.0, 0.004, 0.012, 0.03, 0.05)) * rnd.uniform(0.6, 1.0)
                rr = r * rnd.uniform(0.25, 0.8)
            elif j == rows - 1:
                z += rnd.uniform(0.0, 0.006)
                rr = r * rnd.uniform(0.85, 1.0)
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
    bm.faces.new(rings[0][::-1])
    top = bm.faces.new(rings[-1])
    bmesh.ops.poke(bm, faces=[top])
    o = bm_to_obj("wood_splinter", bm, [bpy.data.materials["M_Wood"]], smooth=True)
    # the clean end is the one that sat in the rubber cup; the broken end stays faceted
    for p in o.data.polygons:
        p.use_smooth = p.center.z < L * (rows - 1) / rows
    return [o]


def mirror_shard():
    o = from_scene("MirrorShard")
    edge = material("GlassEdge", (0.35, 0.55, 0.48), 0.15)
    o.data.materials.append(edge)
    sol = o.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.003
    sol.material_offset_rim = len(o.data.materials) - 1
    return [o]


def reflection_strip(cam, objs):
    """A bright panel only the mirror sees: its edge runs diagonally through the reflected view."""
    o = objs[0]
    me = o.data
    big = max(me.polygons, key=lambda p: p.area)
    n = (o.matrix_world.to_3x3() @ big.normal).normalized()
    c = centroid(world_verts(objs))
    v = (c - cam.location).normalized()
    if n.dot(v) > 0:
        n = -n
    r = v - 2 * v.dot(n) * n
    size = 2.0
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
    m = material("Strip", (1, 1, 1), 1.0)
    m.node_tree.nodes.new("ShaderNodeEmission")
    b = C.principled(m)
    b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    b.inputs["Emission Strength"].default_value = 3.0
    strip = bm_to_obj("Strip", bm, [m])
    rot = (-r).to_track_quat("Z", "Y") @ Euler((0, 0, math.radians(35))).to_quaternion()
    side = rot @ Vector((size / 2 + 0.002, 0, 0))   # panel edge passes just beside the centre
    strip.matrix_world = Matrix.Translation(c + r * 0.6 + side) @ rot.to_matrix().to_4x4()
    strip.visible_camera = False
    strip.visible_diffuse = False
    strip.visible_shadow = False
    return strip


def coin_icon():
    """Modelled coin (rim, raised border, stamped 50) at the scene coin's place, so staging stays the same."""
    o = COIN.build(PREFIX + "Coin", bpy.data.materials["M_NordicGold"])
    coll().objects.link(o)
    o.matrix_world = Matrix.Translation(C.obj("Coin_50ct").matrix_world.translation)
    C.smooth(o, 40)
    return [o]


def plunger_icon():
    """In the room the stick leans against the wall, ~9 deg off the cup's axis: in the icon it sits straight."""
    cup, stick = from_scene("Plunger_Cup"), from_scene("Plunger_Stick")
    bpy.context.view_layer.update()
    a, b = long_axis(world_verts([stick]))
    bottom, top = (a, b) if a.z < b.z else (b, a)
    c = centroid(world_verts([cup]))
    q = (top - bottom).normalized().rotation_difference(Vector((0, 0, 1)))
    seat = Vector((c.x, c.y, bottom.z))
    transform_all([stick], Matrix.Translation(seat) @ q.to_matrix().to_4x4() @ Matrix.Translation(-bottom))
    return [cup, stick]


def lighter_icon():
    """The lighter from the ashtray (edit 066), stood upright again (its local frame is upright)."""
    o = from_scene("Ashtray_Lighter")
    bpy.context.view_layer.update()
    transform_all([o], C.obj("Ashtray_Lighter").matrix_world.inverted())
    return [o]


# --- item table ----------------------------------------------------------------------------------------
# build: () -> objects; rot: extra euler (deg) after centring; long: head-part name (or True) for the
# diagonal long-item pose; elev: camera elevation override (deg); fov: lens angle (deg)

ITEMS = {
    "coin":          dict(build=coin_icon, rot=(38, -12, 0), elev=30),   # face towards the camera, not mirroring the key light
    # flat, turned diagonally (the scene soap is already turned -30 deg, edit 032) and tipped up a little:
    # top face and rounded edges read as a bar of soap
    "soap":          dict(build=lambda: recolored([from_scene("Soap")], "Soap", (0.30, 0.52, 0.16), 0.35),
                          flat=True, rot=(-12, 8, 70), elev=42),
    "wood_splinter": dict(build=wood_splinter, long="start"),
    "toilet_brush":  dict(build=lambda: [from_scene("Brush_Handle"), from_scene("Brush_Knob"),
                                         from_scene("Brush_Head")], long="ICON_Brush_Head"),
    "plunger":       dict(build=plunger_icon,
                          long="ICON_Plunger_Cup"),
    "paper_towels":  dict(build=lambda: [from_scene("TrashBin_Contents", {"M_CrumpledPaper"})], rot=(0, 0, 0)),
    "coffee_cup":    dict(build=lambda: [from_scene("TrashBin_Contents", {"M_MugClay", "M_MugGlaze"})],
                          rot=(0, 0, 0), upright=True, elev=22),
    "paperclip":     dict(build=paperclip, rot=(0, 0, -78), elev=62),   # upright, loop end at the top
    "hair_tie":      dict(build=hair_tie, rot=(0, 0, 0), elev=60),
    "toilet_paper":  dict(build=lambda: [from_scene("ToiletPaperRoll")], rot=(0, 0, 30)),
    "mirror_shard":  dict(build=mirror_shard, rot=(0, 0, 35), flat=True, elev=75, fov=36, mirror=True),
    "spring_rod":    dict(build=lambda: [from_scene("PaperHolder_RodFloor")], long=True),
    "paper_holder":  dict(build=lambda: [from_scene("PaperHolder_Fallen")], rot=(0, 0, 0)),
    "door_knob":     dict(build=lambda: [from_scene("Toilet_DoorKnob")], rot=(0, -90, 0), elev=24),
    "printout":      dict(build=printout, rot=(0, 0, -12), elev=55),
    "lighter":       dict(build=lighter_icon, rot=(0, -18, 28), elev=18),
}


# --- staging -------------------------------------------------------------------------------------------

def lay_flat(objs):
    """Rotate so the thinnest extent is vertical (for flat pieces lying somewhere in the room)."""
    pts = world_verts(objs)
    c = centroid(pts)
    # normal of the best plane: smallest spread among a few candidate axes
    cands = [Vector((math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t))).normalized()
             for t in [i * math.pi / 12 for i in range(13)] for p in [j * math.pi / 12 for j in range(24)]]
    n = min(cands, key=lambda d: max((q - c).dot(d) for q in pts) - min((q - c).dot(d) for q in pts))
    if n.z < 0:
        n = -n
    return n.rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4()


def stage(cfg, objs):
    pts = world_verts(objs)
    transform_all(objs, Matrix.Translation(-centroid(pts)))
    if cfg.get("flat"):
        transform_all(objs, lay_flat(objs))
    if cfg.get("upright"):
        # edit 025 built the mug upright and tossed it on its side with this turn: undo it
        rot = Matrix.Rotation(0.9, 4, "Z") @ Matrix.Rotation(1.35, 4, "Y") @ Matrix.Rotation(-1.2, 4, "Z")
        transform_all(objs, rot.inverted())
    long = cfg.get("long")
    if long:
        pts = world_verts(objs)
        a, b = long_axis(pts)
        if isinstance(long, str):
            if long == "start":
                head = min(pts, key=lambda p: p.z)
            else:
                head = centroid(world_verts([o for o in objs if o.name.startswith(long)]))
            if (b - head).length < (a - head).length:
                a, b = b, a
        q = (b - a).normalized().rotation_difference(LONG_DIR)
        transform_all(objs, q.to_matrix().to_4x4())
    rot = cfg.get("rot")
    if rot:
        transform_all(objs, Euler([math.radians(v) for v in rot]).to_matrix().to_4x4())
    pts = world_verts(objs)
    transform_all(objs, Matrix.Translation(-centroid(pts)))


def setup_scene(sc):
    B.setup_cycles(sc)
    sc.cycles.samples = 64
    sc.render.resolution_x = sc.render.resolution_y = ICON_PX
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.view_settings.exposure = -0.6     # metals (coin) washed out to white otherwise
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    for o in bpy.data.objects:
        o.hide_render = True
    w = bpy.data.worlds.new(PREFIX + "World")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Strength"].default_value = 0.6
    # studio gradient (dark floor, bright ceiling, a bright band at the horizon): chrome and the mirror
    # shard need something to reflect; the background itself stays transparent
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.35, (0.16, 0.16, 0.17, 1)
    els[1].position, els[1].color = 1.0, (0.55, 0.55, 0.56, 1)
    e = els.new(0.52)
    e.color = (0.75, 0.75, 0.75, 1)
    e = els.new(0.6)
    e.color = (0.25, 0.25, 0.27, 1)
    sc.world = w

    lights = []
    for name, pos, energy, size in (("Key", (-0.6, -0.8, 0.9), 30, 0.5),
                                    ("Fill", (0.9, -0.5, 0.2), 8, 0.8),
                                    ("Rim", (0.2, 0.9, 0.7), 22, 0.4)):
        ld = bpy.data.lights.new(PREFIX + name, "AREA")
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(PREFIX + name, ld)
        sc.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_mode = "QUATERNION"
        lo.rotation_quaternion = C.look_quat(pos, (0, 0, 0))
        lights.append(lo)

    cd = bpy.data.cameras.new(PREFIX + "Cam")
    cam = bpy.data.objects.new(PREFIX + "Cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


def frame(cam, objs, cfg):
    sc = bpy.context.scene
    elev = cfg.get("elev")
    d = VIEW_DIR.copy()
    if elev is not None:
        e = math.radians(elev)
        d = Vector((0, math.cos(e), -math.sin(e)))
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = d.to_track_quat("-Z", "Y")
    fov = cfg.get("fov", 62 if cfg.get("long") else 26)
    margin = 0.84
    cam.data.sensor_fit = "AUTO"
    # fit with a narrower lens, render with the real one: leaves an even margin around the item
    cam.data.angle = 2 * math.atan(math.tan(math.radians(fov) / 2) * margin)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    coords = [c for p in world_verts(objs) for c in p]
    loc, _ = cam.camera_fit_coords(dg, coords)
    cam.location = loc
    cam.data.angle = math.radians(fov)
    cam.data.clip_start = 0.001


def web_copy(src, dst):
    img = bpy.data.images.load(src)
    img.scale(WEB_PX, WEB_PX)
    img.filepath_raw = dst
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def keep_camera(cam, item):
    """Freeze the framing of this item as its own camera inside its collection."""
    c = cam.copy()
    c.data = cam.data.copy()
    c.name = c.data.name = PREFIX + "Cam_" + item
    coll().objects.link(c)
    for o in coll().objects:
        o.hide_render = True
    coll().hide_render = True


def save_icon_blend(cam):
    """Strip the room, keep items, lights and per-item cameras, save as a separate file."""
    for o in list(bpy.data.objects):
        if not o.name.startswith(PREFIX):
            bpy.data.objects.remove(o, do_unlink=True)
    for c in list(bpy.data.collections):
        if not c.name.startswith(PREFIX):
            bpy.data.collections.remove(c)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=ICON_BLEND, copy=True)
    C.log("saved", ICON_BLEND)


def main():
    C.open_master()
    sc = bpy.context.scene
    cam = setup_scene(sc)
    os.makedirs(SRC_DIR, exist_ok=True)
    os.makedirs(WEB_DIR, exist_ok=True)
    wanted = C.ARGS or list(ITEMS)
    for item in wanted:
        cfg = dict(ITEMS[item])
        if os.environ.get("ICON_ROT"):        # tuning aid: ICON_ROT="rx,ry,rz" [ICON_ELEV] [ICON_OUT]
            cfg["rot"] = tuple(float(v) for v in os.environ["ICON_ROT"].split(","))
        if os.environ.get("ICON_ELEV"):
            cfg["elev"] = float(os.environ["ICON_ELEV"])
        CURRENT["name"] = item
        objs = cfg["build"]()
        bpy.context.view_layer.update()
        stage(cfg, objs)
        bpy.context.view_layer.update()
        frame(cam, objs, cfg)
        if cfg.get("mirror"):
            reflection_strip(cam, objs)
        path = os.environ.get("ICON_OUT") or os.path.join(SRC_DIR, item + ".png")
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if not os.environ.get("ICON_OUT"):
            web_copy(path, os.path.join(WEB_DIR, item + ".png"))
        C.log("icon", item)
        keep_camera(cam, item)
    if not C.ARGS:
        save_icon_blend(cam)


if __name__ == "__main__":   # importable: edits reuse the procedural item models
    main()
