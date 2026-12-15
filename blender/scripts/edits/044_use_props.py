"""
Edit 044: items are seen where they are used.
Copies of the item meshes, posed at the place of use, all initially_hidden (the runtime shows them):

Lasting (state visuals):
- Door_HolderMounted   holder piece pressed onto the square spindle, plate turned sideways as a lever (child of Door)
- Door_HairTie         hair tie wound round the spindle, six turns (child of Door)
- Toilet_StuffedPaper  wad of toilet paper in the toilet drain (copy of Sink_Clog, larger)
- Toilet_StuffedTowels crumpled paper towels in the toilet drain (from TrashBin_Contents)

Short uses ('flash' visual: slides in along flash_move, stays, slides back out, hidden again):
- Use_BrushVent, Use_PlungerVent, Use_RodVent   pushed up into the open vent shaft
- Use_CoinVent, Use_ShardVent                   edge in the slot of vent screw 0
- Use_SoapFaucet                                under the running tap
- Use_SoapSpindle, Use_RodSpindle               rubbed on / put onto the square spindle (children of Door)
- Use_RodWedge, Use_SplinterWedge, Use_ShardWedge, Use_BrushWedge, Use_PlungerWedge, Use_HolderWedge
                                                on the floor, pushed against / under the door at the wedge
- Use_MugBail                                   the mug tipping its water into the toilet

Inventory-only items (splinter, shard) come from render_icons' procedural models.
Idempotent: removes and rebuilds its own objects.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/044_use_props.py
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

SPINDLE = Vector((0.0, 0.405, 0.92))      # axis along +x, starts at the door face (x 0.006)
VENT = Vector((0.65, 1.05, 2.388))        # centre of the vent hole, ceiling height
SCREW0 = Vector((0.533, 0.933, 2.384))
TOILET_DRAIN = Vector((0.65, 0.863, 0.20))
SINK_DRAIN = Vector((1.105, 0.425, 0.75))
WEDGE_Y = 0.66
NAMES = []


# --- helpers ---------------------------------------------------------------------------------------------

def world_mesh(names, materials=None, name="tmp"):
    """Joined world-space copy (modifiers applied) of scene objects; optionally only faces of some materials."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for n in names:
        src = C.obj(n)
        me = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
        me.transform(src.matrix_world)
        part = bmesh.new()
        part.from_mesh(me)
        if materials:
            drop = [f for f in part.faces
                    if not (me.materials and me.materials[f.material_index]
                            and me.materials[f.material_index].name in materials)]
            bmesh.ops.delete(part, geom=drop, context="FACES")
            bmesh.ops.delete(part, geom=[v for v in part.verts if not v.link_faces], context="VERTS")
        for f in part.faces:
            m = me.materials[f.material_index] if me.materials else None
            if m not in mats:
                mats.append(m)
            f.material_index = mats.index(m)
        tmp = bpy.data.meshes.new("tmp_part")
        part.to_mesh(tmp)
        part.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    return out


def bounds(me):
    xs = [v.co for v in me.vertices]
    mn = Vector((min(p.x for p in xs), min(p.y for p in xs), min(p.z for p in xs)))
    mx = Vector((max(p.x for p in xs), max(p.y for p in xs), max(p.z for p in xs)))
    return mn, mx


def place(me, rot, ref, dst):
    """Rotate about the mesh centre, then move the reference point of the bounds to dst.
    ref: 'center', or a dict of axis -> 'min' / 'max' / 'mid' (missing axes: mid)."""
    mn, mx = bounds(me)
    me.transform(Matrix.Translation(-(mn + mx) / 2))
    me.transform(rot.to_4x4())
    mn, mx = bounds(me)
    p = (mn + mx) / 2
    if ref != "center":
        for i, ax in enumerate("xyz"):
            how = ref.get(ax, "mid")
            p[i] = mn[i] if how == "min" else mx[i] if how == "max" else (mn[i] + mx[i]) / 2
    me.transform(Matrix.Translation(Vector(dst) - p))


def R(x=0.0, y=0.0, z=0.0):
    """Rotation, degrees, applied x then y then z."""
    return (Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
            @ Matrix.Rotation(math.radians(x), 3, "X"))


def add(name, me, like, parent=None, interactable=None):
    me.name = name
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    for c in C.obj(like).users_collection:
        c.objects.link(o)
    if parent is not None:
        par = C.obj(parent)
        o.parent = par
        o.matrix_parent_inverse = par.matrix_world.inverted()
    o["initially_hidden"] = True
    if interactable:
        o["interactable"] = interactable
    NAMES.append(name)
    return o


def material(name, color, roughness, metallic=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = roughness
    b.inputs["Metallic"].default_value = metallic
    m.diffuse_color = (*color, 1.0)
    return m


def remove_old():
    for o in list(bpy.data.objects):
        if o.name in OWN or o.name.startswith("Use_"):
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)


OWN = {"Door_HolderMounted", "Door_HairTie", "Toilet_StuffedPaper", "Toilet_StuffedTowels"}


def procedural(builder):
    """Model from render_icons (it creates ICON_ objects in an ICON_ collection): take the mesh, drop the rest."""
    import render_icons as RI
    objs = builder()
    bm = bmesh.new()
    mats = []
    for o in objs:
        me = o.data.copy()
        me.transform(o.matrix_world)
        part = bmesh.new()
        part.from_mesh(me)
        for f in part.faces:
            m = me.materials[f.material_index] if me.materials else None
            if m not in mats:
                mats.append(m)
            f.material_index = mats.index(m)
        tmp = bpy.data.meshes.new("tmp_part")
        part.to_mesh(tmp)
        part.free()
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new("tmp")
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    for o in objs:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for c in list(bpy.data.collections):
        if c.name.startswith(RI.PREFIX) and not c.objects:
            bpy.data.collections.remove(c)
    return out


# --- builders --------------------------------------------------------------------------------------------

def holder_piece():
    """L piece: half the holder plate with its arm (as built in build_room / edit 034)."""
    chrome = bpy.data.materials["M_Chrome"]
    bm = bmesh.new()
    # arm along +x from the door, round tube, r 6.5 mm (widened on the spindle)
    arm = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=0.0065, radius2=0.0065, depth=0.056,
                                matrix=Matrix.Translation((0.032, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"))
    # plate: 9 x 6 cm, 8 mm thick, at the arm's end; the arm sits 1.5 cm from one end -> turned it is a lever
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.064, 0.030, 0)) @ Matrix.Diagonal((0.008, 0.09, 0.06, 1)))
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(chrome)
    return me


def hair_tie_coil():
    bm = bmesh.new()
    for i in range(6):
        x = 0.0075 + i * 0.0019
        bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=0.0068, radius2=0.0068, depth=0.0016,
                              matrix=Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
                              @ Matrix.Rotation(i * 0.4, 4, "Z"))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(material("M_HairTie", (0.03, 0.03, 0.035), 0.55))
    return me


def small_shard():
    """A thumb-sized triangle of mirror glass (the lying shard is far too big to hold at a screw)."""
    glass = bpy.data.materials.get("M_MirrorGlass") or C.obj("MirrorShard").data.materials[0]
    bm = bmesh.new()
    pts = [(0, 0), (0.042, 0.006), (0.012, 0.024)]
    top = [bm.verts.new((x, y, 0.0015)) for x, y in pts]
    bot = [bm.verts.new((x, y, -0.0015)) for x, y in pts]
    bm.faces.new(top)
    bm.faces.new(bot[::-1])
    for k in range(3):
        bm.faces.new((bot[k], bot[(k + 1) % 3], top[(k + 1) % 3], top[k]))
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(glass)
    return me


def mug_upright():
    me = world_mesh(["TrashBin_Contents"], {"M_MugClay", "M_MugGlaze"})
    mn, mx = bounds(me)
    me.transform(Matrix.Translation(-(mn + mx) / 2))
    # edit 025 tossed the upright mug on its side with this turn (see render_icons): undo it
    rot = Matrix.Rotation(0.9, 4, "Z") @ Matrix.Rotation(1.35, 4, "Y") @ Matrix.Rotation(-1.2, 4, "Z")
    me.transform(rot.inverted())
    return me


# --- main ------------------------------------------------------------------------------------------------

def main():
    C.open_master()
    remove_old()
    sp = SPINDLE

    # lasting
    me = holder_piece()
    me.transform(Matrix.Translation((sp.x + 0.004, sp.y, sp.z)))
    add("Door_HolderMounted", me, "Door_SquareSpindle", parent="Door", interactable="square_spindle")
    me = hair_tie_coil()
    me.transform(Matrix.Translation((sp.x, sp.y, sp.z)))
    add("Door_HairTie", me, "Door_SquareSpindle", parent="Door", interactable="square_spindle")

    me = world_mesh(["Sink_Clog"])
    mn, mx = bounds(me)
    me.transform(Matrix.Translation(TOILET_DRAIN) @ Matrix.Scale(1.5, 4)
                 @ Matrix.Translation(-Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))))
    add("Toilet_StuffedPaper", me, "Toilet_DrainHole", interactable="toilet")
    me = world_mesh(["TrashBin_Contents"], {"M_CrumpledPaper"})
    mn, mx = bounds(me)
    me.transform(Matrix.Translation(TOILET_DRAIN + Vector((0, 0, -0.01))) @ Matrix.Scale(0.42, 4)
                 @ Matrix.Translation(-Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z))))
    add("Toilet_StuffedTowels", me, "Toilet_DrainHole", interactable="toilet")

    # vent: pushed up into the shaft
    me = world_mesh(["Brush_Handle", "Brush_Knob", "Brush_Head"])
    place(me, R(x=180, z=20), {"z": "max"}, VENT + Vector((0.0, 0.0, 0.09)))
    add("Use_BrushVent", me, "Vent_Frame")
    me = world_mesh(["Plunger_Cup", "Plunger_Stick"])
    place(me, R(x=180), {"z": "max"}, VENT + Vector((0.0, 0.0, -0.002)))
    add("Use_PlungerVent", me, "Vent_Frame")
    me = world_mesh(["PaperHolder_RodFloor"])
    place(me, R(y=90), {"z": "max"}, VENT + Vector((0.02, 0.01, 0.07)))
    add("Use_RodVent", me, "Vent_Frame")
    # screw: coin / shard edge-on in the slot
    me = world_mesh(["Coin_50ct"])
    place(me, R(x=90), {"z": "max"}, SCREW0 + Vector((0, 0, -0.0005)))
    add("Use_CoinVent", me, "Vent_Frame")
    me = small_shard()
    place(me, R(x=90, y=-70), {"z": "max"}, SCREW0 + Vector((0, 0, -0.0005)))
    add("Use_ShardVent", me, "Vent_Frame")

    # soap under the tap / on the spindle
    me = world_mesh(["Soap"])
    place(me, R(x=-25, z=15), "center", (1.145, 0.43, 0.885))
    add("Use_SoapFaucet", me, "Faucet_Spout")
    me = world_mesh(["Soap"])
    place(me, R(y=90, z=30), {"x": "min"}, (sp.x + 0.021, sp.y, sp.z))
    add("Use_SoapSpindle", me, "Door_SquareSpindle", parent="Door")
    me = world_mesh(["PaperHolder_RodFloor"])
    place(me, R(), {"x": "min"}, (sp.x + 0.004, sp.y, sp.z))
    add("Use_RodSpindle", me, "Door_SquareSpindle", parent="Door")

    # wedge: from the inside, along the floor, against / under the door (door inner face x -0.005)
    me = world_mesh(["PaperHolder_RodFloor"])
    place(me, R(), {"x": "min", "z": "min"}, (-0.012, WEDGE_Y, 0.0))
    add("Use_RodWedge", me, "Door_Wedge")
    import render_icons as RI
    me = procedural(RI.wood_splinter)          # along +z, broken end at the top
    place(me, R(y=-90), {"x": "min", "z": "min"}, (-0.016, WEDGE_Y, 0.0))
    add("Use_SplinterWedge", me, "Door_Wedge")
    me = small_shard()
    place(me, R(z=180), {"x": "min", "z": "min"}, (-0.02, WEDGE_Y, 0.0))
    add("Use_ShardWedge", me, "Door_Wedge")
    me = world_mesh(["Brush_Handle", "Brush_Knob", "Brush_Head"])
    place(me, R(y=-90), {"x": "min", "z": "min"}, (0.0, WEDGE_Y, 0.0))      # head against the door: too thick
    add("Use_BrushWedge", me, "Door_Wedge")
    me = world_mesh(["Plunger_Cup", "Plunger_Stick"])
    place(me, R(y=-90), {"x": "min", "z": "min"}, (0.0, WEDGE_Y, 0.0))
    add("Use_PlungerWedge", me, "Door_Wedge")
    me = world_mesh(["PaperHolder_Fallen"])
    place(me, R(z=90), {"x": "min", "z": "min"}, (0.0, WEDGE_Y, 0.0))
    add("Use_HolderWedge", me, "Door_Wedge")

    # mug: tipped over the toilet, pouring
    me = mug_upright()
    place(me, R(x=-75), "center", (0.65, 0.66, 0.52))
    add("Use_MugBail", me, "Toilet_Bowl")

    for n in NAMES:
        mn, mx = bounds(C.obj(n).data)
        C.log(n, "min", tuple(round(v, 3) for v in mn), "max", tuple(round(v, 3) for v in mx))
    C.save_master()
    C.export_gltf()


main()
