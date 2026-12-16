"""
Edit 043: the googly-eye paperclip wedged at the big flush button (state toilet_flush: jammed).
- FlushClip: one mesh (wire + two eye whites + two pupils), same shape as the inventory icon
  (render_icons.paperclip), 1.2x so the eyes read from the crouch view. Stands nearly upright on the front of
  the pressed big button, its upper loop hooked behind the top rim of the plate: that is what holds the
  button down. Eyes look into the room (and a little down, at the player).
  initially_hidden, interactable 'flush_plate'. The runtime shows it and keeps FlushButton_Big pressed in
  (5 mm towards the wall) while the flush is jammed.
Idempotent: rebuilds its own object.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/043_flush_clip.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

NAME = "FlushClip"
PREWALL_Y = 1.12
CX = 0.65                       # toilet / flush plate centre x
PRESS = 0.005                   # big button pressed in while jammed (runtime)
SCALE = 1.2
mm = 0.001
# googly eyes: (x, y) of the white on the clip plane, (px, py) pupil offset, in mm (edit 051 overrides)
EYES = ((-2.5, 0.2, 0.9, -1.1), (3.8, 0.2, -0.6, -1.3))


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    m.diffuse_color = (*color, 1.0)
    return m


def clip_path():
    """Paperclip centre line in its own x-y plane (as render_icons.paperclip)."""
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
    return path


def tube(bm, path, radius, segs, mat_index):
    rings = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        n = Vector((0, 0, 1)) - t * t.z
        n.normalize()
        b = t.cross(n)
        rings.append([bm.verts.new(p + (n * math.cos(a) + b * math.sin(a)) * radius)
                      for a in (2 * math.pi * k / segs for k in range(segs))])
    faces = []
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(segs):
            faces.append(bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k])))
    for ring, flip in ((rings[0], True), (rings[-1], False)):
        f = bm.faces.new(ring[::-1] if flip else ring)
        faces += bmesh.ops.poke(bm, faces=[f])["faces"]
    for f in faces:
        f.material_index = mat_index


def main():
    C.open_master()
    old = bpy.data.objects.get(NAME)
    if old:
        me_old = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me_old.users == 0:
            bpy.data.meshes.remove(me_old)

    chrome = bpy.data.materials["M_Chrome"]
    white = material("M_EyeWhite", (0.95, 0.95, 0.93), 0.25)
    black = material("M_EyePupil", (0.01, 0.01, 0.01), 0.3)

    bm = bmesh.new()
    tube(bm, clip_path(), 0.45 * mm, 10, 0)
    # googly eyes on the +z side (pupils fallen down-ish, a little cross-eyed)
    for x, y, px, py in EYES:
        before = set(bm.faces)
        bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=4.2 * mm, radius2=4.0 * mm, depth=1.4 * mm,
                              matrix=Matrix.Translation(Vector((x, y, 1.1)) * mm))
        for f in bm.faces:
            if f not in before:
                f.material_index = 1
        before = set(bm.faces)
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=2.0 * mm,
                                  matrix=Matrix.Translation(Vector((x + px, y + py, 1.85)) * mm)
                                  @ Matrix.Diagonal((1, 1, 0.3, 1)))
        for f in bm.faces:
            if f not in before:
                f.material_index = 2

    # pose: clip plane facing the room (+z -> -y), long axis nearly upright and a bit crooked,
    # eyes tipped slightly down towards the player
    front = PREWALL_Y - 0.014 + PRESS               # front face of the pressed button
    pose = (Matrix.Translation(Vector((CX - 0.035, front - 0.0012, 1.088)))
            @ Matrix.Rotation(math.radians(-8), 4, "X")
            @ Matrix.Rotation(math.radians(78), 4, "Y")
            @ Matrix.Rotation(math.radians(90), 4, "X")
            @ Matrix.Scale(SCALE, 4))
    # rotation order applied right to left: scale, plane to the wall, upright, tip down
    bmesh.ops.transform(bm, matrix=pose, verts=bm.verts)

    me = bpy.data.meshes.new(NAME)
    bm.to_mesh(me)
    bm.free()
    for m in (chrome, white, black):
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(NAME, me)
    plate = C.obj("FlushPlate")
    for c in plate.users_collection:
        c.objects.link(o)
    o["initially_hidden"] = True
    o["interactable"] = "flush_plate"
    pts = [v.co for v in me.vertices]
    C.log(NAME, "x", round(min(p.x for p in pts), 4), round(max(p.x for p in pts), 4),
          "y", round(min(p.y for p in pts), 4), round(max(p.y for p in pts), 4),
          "z", round(min(p.z for p in pts), 4), round(max(p.z for p in pts), 4))
    C.save_master()
    C.export_gltf()


if __name__ == "__main__":
    main()
