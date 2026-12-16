"""
Edit 070: the bin pedal gets a visible mechanism, so the broken-off pedal reads as part of the bin.
- TrashBin_PedalHinge (always visible, interactable 'trash_pedal'): steel bracket on the foot of the bin with
  two hinge lugs and a pin, and a dark slot in the bin wall above it where the lever goes in.
- TrashBin_Pedal (rebuilt mesh, object and props kept): tread plate, two arms around the pin, and the lever
  tongue that sits in the slot.
- TrashBin_PedalStub (initially hidden, shown when the pedal breaks): one arm torn off, still hanging bent
  on the pin. The slot is then an empty dark hole.
- TrashBin_PedalBroken (rebuilt): the pedal with one arm (ending in its torn eye), no tongue, lying on the
  floor right in front of the bin instead of half a metre away.
Idempotent: rebuilds its own objects.

Run once (after 027/042):
  blender -b --factory-startup --python blender/scripts/edits/070_pedal_mechanism.py
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

PIN_X, PIN_Z = 0.316, 0.022          # hinge pin axis (along y) in front of the bin wall (x ~0.305)
Y0, Y1 = 0.145, 0.215                # bracket width
ARM_Y = ((0.154, 0.160), (0.200, 0.206))
BROKEN_SPOT = Vector((0.385, 0.255))  # floor, just in front of / beside the hinge
BROKEN_YAW = math.radians(28)
BROKEN_TILT = math.radians(5)


def box(bm, mn, mx, mi, bevel=0.0):
    r = bmesh.ops.create_cube(bm, size=1.0)
    vs = r["verts"]
    size = Vector(mx) - Vector(mn)
    centre = (Vector(mx) + Vector(mn)) / 2
    bmesh.ops.scale(bm, vec=size, verts=vs)
    bmesh.ops.translate(bm, vec=centre, verts=vs)
    faces = {f for v in vs for f in v.link_faces}
    for f in faces:
        f.material_index = mi
    if bevel:
        edges = list({e for v in vs for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", profile=0.5)
    return vs


def cyl_y(bm, x, z, y0, y1, r, mi, segs=16):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=y1 - y0)
    vs = res["verts"]
    bmesh.ops.rotate(bm, verts=vs, cent=Vector(), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
    bmesh.ops.translate(bm, vec=Vector((x, (y0 + y1) / 2, z)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = mi
    return vs


def arm(bm, ya, yb, mi, eye=True):
    """Flat strip from the plate back to the pin, ending in an eye around it."""
    box(bm, (PIN_X, ya, PIN_Z - 0.004), (0.330, yb, PIN_Z + 0.004), mi)
    if eye:
        cyl_y(bm, PIN_X, PIN_Z, ya, yb, 0.0065, mi)


def plate(bm, mi):
    box(bm, (0.328, 0.150, 0.014), (0.372, 0.210, 0.030), mi, bevel=0.0035)
    # tread ribs
    for k in range(4):
        x = 0.335 + k * 0.01
        box(bm, (x, 0.155, 0.030), (x + 0.004, 0.205, 0.0325), mi)


def obj(name, bm, mats, props, hidden=False):
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    bpy.data.collections["Props"].objects.link(o)
    for k, v in props.items():
        o[k] = v
    if hidden:
        o["initially_hidden"] = True
    return o


def main():
    C.open_master()
    steel = bpy.data.materials["M_BrushedSteel"]
    dark = bpy.data.materials["M_DrainDark"]

    # what lies on the floor near the new spot (log only, to check for overlaps)
    for o in bpy.data.objects:
        if o.type != "MESH" or o.name.startswith("TrashBin") or o.name.startswith(("Wall", "Floor")):
            continue
        ws = [o.matrix_world @ Vector(c) for c in o.bound_box]
        mn = Vector((min(v.x for v in ws), min(v.y for v in ws), min(v.z for v in ws)))
        mx = Vector((max(v.x for v in ws), max(v.y for v in ws), max(v.z for v in ws)))
        if mn.z < 0.06 and mx.x > 0.31 and mn.x < 0.47 and mx.y > 0.15 and mn.y < 0.36:
            C.log("near pedal spot:", o.name, tuple(round(v, 3) for v in mn), tuple(round(v, 3) for v in mx))

    # bracket on the bin: plate, lugs, pin + lever slot (dark)
    bm = bmesh.new()
    box(bm, (0.299, Y0, 0.004), (0.309, Y1, 0.040), 0, bevel=0.002)
    for ya, yb in ((Y0 + 0.002, Y0 + 0.008), (Y1 - 0.008, Y1 - 0.002)):
        box(bm, (0.307, ya, PIN_Z - 0.008), (0.321, yb, PIN_Z + 0.008), 0, bevel=0.0015)
    cyl_y(bm, PIN_X, PIN_Z, Y0 + 0.001, Y1 - 0.001, 0.0032, 0)
    box(bm, (0.299, 0.171, 0.045), (0.3053, 0.189, 0.060), 1)
    obj("TrashBin_PedalHinge", bm, [steel, dark], {"interactable": "trash_pedal"})

    # intact pedal: plate, both arms, tongue in the slot
    ped = C.obj("TrashBin_Pedal")
    props = {k: ped[k] for k in ped.keys() if k not in ("_RNA_UI",)}
    bm = bmesh.new()
    plate(bm, 0)
    for ya, yb in ARM_Y:
        arm(bm, ya, yb, 0)
    # lever: from the pin up into the slot
    box(bm, (0.302, 0.173, PIN_Z), (0.314, 0.187, 0.057), 0)
    new = obj("TrashBin_Pedal_new", bm, [steel], {})
    old_me = ped.data
    ped.data = new.data
    ped.data.name = "TrashBin_Pedal"
    ped.matrix_world = Matrix.Identity(4)
    bpy.data.objects.remove(new, do_unlink=True)
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    for k, v in props.items():
        ped[k] = v

    # torn arm still on the pin: bent down and out, ragged end
    bm = bmesh.new()
    ya, yb = ARM_Y[1]
    vs = box(bm, (PIN_X, ya, PIN_Z - 0.0035), (0.334, yb, PIN_Z + 0.0035), 0)
    bmesh.ops.rotate(bm, verts=vs, cent=Vector((PIN_X, 0, PIN_Z)),
                     matrix=Matrix.Rotation(math.radians(32), 3, "Y"))      # tip down towards the floor
    far = [v for v in vs if v.co.x > PIN_X + 0.01]
    for i, v in enumerate(far):                                             # ragged tear
        v.co.x += (0.003 if i % 2 else -0.002)
        v.co.y += (0.001 if i % 3 else -0.001)
    cyl_y(bm, PIN_X, PIN_Z, ya, yb, 0.0065, 0)
    obj("TrashBin_PedalStub", bm, [steel], {"interactable": "trash_pedal"}, hidden=True)

    # the broken-off pedal: plate + the other arm with its eye, no tongue (stayed... snapped off in the slot)
    br = C.obj("TrashBin_PedalBroken")
    bprops = {k: br[k] for k in br.keys()}
    bm = bmesh.new()
    plate(bm, 0)
    arm(bm, *ARM_Y[0], 0)
    ya, yb = ARM_Y[1]
    stub = box(bm, (0.326, ya, PIN_Z - 0.004), (0.331, yb, PIN_Z + 0.004), 0)   # torn root of the other arm
    for i, v in enumerate(stub):
        if v.co.x < 0.328:
            v.co.x -= 0.002 if i % 2 else 0.0
    pts = [v.co.copy() for v in bm.verts]
    centre = sum(pts, Vector()) / len(pts)
    bmesh.ops.transform(bm, verts=bm.verts, matrix=Matrix.Rotation(BROKEN_YAW, 4, "Z")
                        @ Matrix.Rotation(BROKEN_TILT, 4, "X") @ Matrix.Translation(-centre))
    low = min(v.co.z for v in bm.verts)
    o = obj("TrashBin_PedalBroken", bm, [steel], bprops)
    o.location = (BROKEN_SPOT.x, BROKEN_SPOT.y, -low + 0.0005)
    C.log("broken pedal at", tuple(round(v, 3) for v in o.location))

    C.save_master()
    C.export_gltf()


main()
