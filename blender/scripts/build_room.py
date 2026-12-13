"""
ToiletEscape - INITIAL room mockup generator (historical).

!! toilet_room.blend is now the master file. Later changes are applied with
!! scripts in blender/scripts/edits/ and are NOT reflected here. Running this
!! script rebuilds the scene from scratch and overwrites the master - it
!! refuses unless "--force" is passed.

Run headless:
  blender -b --factory-startup --python blender/scripts/build_room.py -- --force

Coordinate system (Blender): X = east, Y = north, Z = up. Units = meters.
Room interior spans x 0..1.3, y 0..1.3, z 0..2.4.
Door on south wall (y = 0), toilet on north wall, sink + mirror on east wall.

Outputs (relative to blender/):
  toilet_room.blend
  export/toilet_room.glb
  renders/*.png
"""

import bpy
import math
import os
import sys
from mathutils import Vector

BLENDER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RENDER_DIR = os.path.join(BLENDER_DIR, "renders")
EXPORT_DIR = os.path.join(BLENDER_DIR, "export")
os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)

# Optional: "--no-render" after "--" skips renders
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DO_RENDER = "--no-render" not in ARGS

ROOM_W = 1.3   # x
ROOM_D = 1.3   # y
ROOM_H = 2.4   # z
WALL_T = 0.1


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


COLLECTIONS = {}


def coll(name):
    if name not in COLLECTIONS:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
        COLLECTIONS[name] = c
    return COLLECTIONS[name]


def move_to(obj, cname):
    for uc in list(obj.users_collection):
        uc.objects.unlink(obj)
    coll(cname).objects.link(obj)


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def smooth(obj, angle=35):
    activate(obj)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    except Exception:
        bpy.ops.object.shade_smooth()


def finish(obj, name, mat, cname, props=None):
    obj.name = name
    if mat is not None:
        obj.data.materials.clear()
        obj.data.materials.append(mat)
    move_to(obj, cname)
    if props:
        for k, v in props.items():
            obj[k] = v
    return obj


def box(name, mn, mx, mat=None, cname="Room", bevel=0.0, segments=3, props=None, smooth_it=False):
    mn, mx = Vector(mn), Vector(mx)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(mn + mx) / 2)
    o = bpy.context.active_object
    o.scale = mx - mn
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width = bevel
        m.segments = segments
        m.limit_method = "ANGLE"
        m.harden_normals = False
        smooth_it = True
    if smooth_it:
        smooth(o)
    return finish(o, name, mat, cname, props)


def cyl(name, p0, p1, r, mat=None, cname="Props", verts=32, props=None, bevel=0.0):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d.length, location=(p0 + p1) / 2)
    o = bpy.context.active_object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.normalized().to_track_quat("Z", "Y")
    if bevel > 0:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width = bevel
        m.segments = 2
        m.limit_method = "ANGLE"
    smooth(o)
    return finish(o, name, mat, cname, props)


def sphere(name, center, scale, mat=None, cname="Props", props=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=center)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    smooth(o, 80)
    return finish(o, name, mat, cname, props)


def boolean_cut(target, cutter):
    m = target.modifiers.new("Cut_" + cutter.name, "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.object = cutter
    cutter.display_type = "WIRE"
    cutter.hide_render = True
    cutter.hide_viewport = False
    move_to(cutter, "Cutters")


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------

def _principled(m):
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs[0])
    return bsdf


def mat(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    b = _principled(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = emit_strength
    m.diffuse_color = (*color, 1)
    return m


def tile_mat(name, tile, tile_col, mortar_col, horizontal=False, paint_col=None, split_z=None):
    """Procedural tile grid in world space. Preview only - glTF gets the flat base color."""
    m = mat(name, tile_col, 0.2)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = next(n for n in N if n.type == "BSDF_PRINCIPLED")

    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs[0])
    comb = N.new("ShaderNodeCombineXYZ")
    if horizontal:
        L.new(sep.outputs[0], comb.inputs[0])
        L.new(sep.outputs[1], comb.inputs[1])
    else:
        add = N.new("ShaderNodeMath")
        add.operation = "ADD"
        L.new(sep.outputs[0], add.inputs[0])
        L.new(sep.outputs[1], add.inputs[1])
        L.new(add.outputs[0], comb.inputs[0])
        L.new(sep.outputs[2], comb.inputs[1])

    brick = N.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.squash = 1.0
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Brick Width"].default_value = tile
    brick.inputs["Row Height"].default_value = tile
    brick.inputs["Mortar Size"].default_value = 0.0025
    brick.inputs["Mortar Smooth"].default_value = 0.3
    brick.inputs["Color1"].default_value = (*tile_col, 1)
    brick.inputs["Color2"].default_value = tuple(c * 0.97 for c in tile_col) + (1,)
    brick.inputs["Mortar"].default_value = (*mortar_col, 1)
    L.new(comb.outputs[0], brick.inputs["Vector"])

    rough = N.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.12
    rough.inputs["To Max"].default_value = 0.8
    L.new(brick.outputs["Fac"], rough.inputs["Value"])

    col_out = brick.outputs["Color"]
    rough_out = rough.outputs["Result"]

    if paint_col is not None:
        gt = N.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = split_z
        L.new(sep.outputs[2], gt.inputs[0])

        mixc = N.new("ShaderNodeMix")
        mixc.data_type = "RGBA"
        L.new(gt.outputs[0], mixc.inputs[0])
        L.new(col_out, mixc.inputs[6])
        mixc.inputs[7].default_value = (*paint_col, 1)
        col_out = mixc.outputs[2]

        mixr = N.new("ShaderNodeMix")
        mixr.data_type = "FLOAT"
        L.new(gt.outputs[0], mixr.inputs[0])
        L.new(rough_out, mixr.inputs[2])
        mixr.inputs[3].default_value = 0.75
        rough_out = mixr.outputs[0]

    L.new(col_out, bsdf.inputs["Base Color"])
    L.new(rough_out, bsdf.inputs["Roughness"])
    return m


def build_materials():
    M = {}
    M["wall"] = tile_mat("M_WallTiles", 0.2, (0.82, 0.83, 0.80), (0.55, 0.55, 0.52),
                         paint_col=(0.62, 0.64, 0.58), split_z=1.2)
    M["floor"] = tile_mat("M_FloorTiles", 0.3, (0.33, 0.33, 0.34), (0.18, 0.18, 0.18), horizontal=True)
    M["shelf"] = tile_mat("M_ShelfTiles", 0.2, (0.82, 0.83, 0.80), (0.55, 0.55, 0.52), horizontal=True)
    M["ceiling"] = mat("M_CeilingTile", (0.78, 0.78, 0.75), 0.9)
    M["tbar"] = mat("M_CeilingGrid", (0.85, 0.85, 0.85), 0.4, 0.3)
    M["ceramic"] = mat("M_Ceramic", (0.92, 0.92, 0.90), 0.08)
    M["plastic_white"] = mat("M_PlasticWhite", (0.88, 0.88, 0.86), 0.35)
    M["chrome"] = mat("M_Chrome", (0.9, 0.9, 0.9), 0.12, 1.0)
    M["steel"] = mat("M_BrushedSteel", (0.6, 0.6, 0.6), 0.35, 1.0)
    M["mirror"] = mat("M_Mirror", (0.95, 0.95, 0.95), 0.02, 1.0)
    M["door"] = mat("M_DoorLaminate", (0.55, 0.57, 0.6), 0.45)
    M["frame"] = mat("M_DoorFrame", (0.45, 0.46, 0.48), 0.35, 0.6)
    M["rubber"] = mat("M_PlungerRubber", (0.45, 0.05, 0.04), 0.5)
    M["wood"] = mat("M_Wood", (0.42, 0.26, 0.13), 0.6)
    M["paper"] = mat("M_ToiletPaper", (0.95, 0.94, 0.9), 0.85)
    M["soap"] = mat("M_Soap", (0.75, 0.85, 0.55), 0.3)
    M["dark"] = mat("M_DrainDark", (0.03, 0.03, 0.03), 0.5)
    M["lamp"] = mat("M_LampPanel", (1, 1, 1), 0.5, emit=(1.0, 0.97, 0.9), emit_strength=6.0)
    M["vent"] = mat("M_VentGrille", (0.8, 0.8, 0.8), 0.5, 0.2)
    M["brush"] = mat("M_BrushHolder", (0.25, 0.27, 0.3), 0.4)
    return M


# ---------------------------------------------------------------------------
# Room
# ---------------------------------------------------------------------------

DOOR_X0, DOOR_X1, DOOR_H = 0.40, 1.15, 2.0
PREWALL_Y = 1.12      # front face of the installation pre-wall (hides cistern)
PREWALL_H = 1.2


def build_room(M):
    t = WALL_T
    # Floor & walls
    box("Floor", (-t, -t, -0.05), (ROOM_W + t, ROOM_D + t, 0), M["floor"])
    box("Wall_North", (-t, ROOM_D, 0), (ROOM_W + t, ROOM_D + t, ROOM_H), M["wall"])
    box("Wall_West", (-t, 0, 0), (0, ROOM_D, ROOM_H), M["wall"])
    box("Wall_East", (ROOM_W, 0, 0), (ROOM_W + t, ROOM_D, ROOM_H), M["wall"])
    box("Wall_South_L", (-t, -t, 0), (DOOR_X0, 0, ROOM_H), M["wall"])
    box("Wall_South_R", (DOOR_X1, -t, 0), (ROOM_W + t, 0, ROOM_H), M["wall"])
    box("Wall_South_Top", (DOOR_X0, -t, DOOR_H), (DOOR_X1, 0, ROOM_H), M["wall"])

    # Installation pre-wall along north wall (concealed cistern)
    box("PreWall", (0, PREWALL_Y, 0), (ROOM_W, ROOM_D, PREWALL_H), M["wall"])
    box("PreWall_Shelf", (0, PREWALL_Y - 0.01, PREWALL_H), (ROOM_W, ROOM_D, PREWALL_H + 0.02), M["shelf"],
        bevel=0.004)

    # Suspended ceiling
    box("Ceiling", (0, 0, ROOM_H), (ROOM_W, ROOM_D, ROOM_H + 0.02), M["ceiling"], cname="Ceiling")
    bar = 0.024
    for i, x in enumerate([0.0, 0.35, 0.95, ROOM_W]):
        box(f"CeilingGrid_X{i}", (x - bar / 2, 0, ROOM_H - 0.01), (x + bar / 2, ROOM_D, ROOM_H),
            M["tbar"], cname="Ceiling")
    for i, y in enumerate([0.0, 0.2, 0.8, ROOM_D]):
        box(f"CeilingGrid_Y{i}", (0, y - bar / 2, ROOM_H - 0.01), (ROOM_W, y + bar / 2, ROOM_H),
            M["tbar"], cname="Ceiling")


def build_door(M):
    # Inner frame trims
    box("DoorFrame_L", (DOOR_X0 - 0.04, 0, 0), (DOOR_X0, 0.015, DOOR_H + 0.04), M["frame"], cname="Door")
    box("DoorFrame_R", (DOOR_X1, 0, 0), (DOOR_X1 + 0.04, 0.015, DOOR_H + 0.04), M["frame"], cname="Door")
    box("DoorFrame_T", (DOOR_X0 - 0.04, 0, DOOR_H), (DOOR_X1 + 0.04, 0.015, DOOR_H + 0.04), M["frame"],
        cname="Door")
    # Leaf: opens outward, 15 mm gap at the floor
    box("Door", (DOOR_X0 + 0.005, -0.045, 0.015), (DOOR_X1 - 0.005, -0.005, DOOR_H - 0.005), M["door"],
        cname="Door", bevel=0.003,
        props={"interactable": "door", "state": "locked", "note": "opens outward, wedge outside"})

    hx = DOOR_X1 - 0.08
    # Lever handle
    cyl("Door_HandleRose", (hx, -0.005, 1.05), (hx, 0.005, 1.05), 0.026, M["chrome"], cname="Door")
    cyl("Door_HandleNeck", (hx, 0.005, 1.05), (hx, 0.055, 1.05), 0.009, M["chrome"], cname="Door")
    cyl("Door_HandleLever", (hx + 0.008, 0.055, 1.05), (hx - 0.12, 0.055, 1.05), 0.010, M["chrome"],
        cname="Door", props={"interactable": "door_handle"})
    # Lock rosette with the bare square spindle (thumb-turn removed)
    cyl("Door_LockRose", (hx, -0.005, 0.92), (hx, 0.006, 0.92), 0.026, M["chrome"], cname="Door")
    box("Door_SquareSpindle", (hx - 0.004, 0.006, 0.916), (hx + 0.004, 0.02, 0.924), M["steel"], cname="Door",
        props={"interactable": "square_spindle", "state": "knob_missing", "needs": "turn_tool"})


def build_toilet(M):
    cx = 0.65
    # Wall-hung bowl, rounded block (mockup shape)
    body = box("Toilet_Bowl", (cx - 0.19, PREWALL_Y - 0.54, 0.10), (cx + 0.19, PREWALL_Y, 0.40), M["ceramic"],
               cname="Props", bevel=0.09, segments=6,
               props={"interactable": "toilet", "state": "clogged", "hides": "door_knob"})
    body.modifiers["Bevel"].limit_method = "NONE"
    box("Toilet_Seat", (cx - 0.185, PREWALL_Y - 0.52, 0.40), (cx + 0.185, PREWALL_Y - 0.06, 0.425),
        M["plastic_white"], cname="Props", bevel=0.012,
        props={"interactable": "toilet_seat"})
    box("Toilet_Lid", (cx - 0.18, PREWALL_Y - 0.515, 0.425), (cx + 0.18, PREWALL_Y - 0.065, 0.445),
        M["plastic_white"], cname="Props", bevel=0.01,
        props={"interactable": "toilet_lid", "state": "closed", "viewpoint_link": "VP_ToiletLid"})
    box("Toilet_Hinge", (cx - 0.12, PREWALL_Y - 0.065, 0.415), (cx + 0.12, PREWALL_Y - 0.02, 0.45),
        M["plastic_white"], cname="Props", bevel=0.008)
    # Flush plate on pre-wall
    box("FlushPlate", (cx - 0.12, PREWALL_Y - 0.008, 0.95), (cx + 0.12, PREWALL_Y, 1.11), M["chrome"],
        cname="Props", bevel=0.004,
        props={"interactable": "flush_plate", "hides": "cistern_valve"})
    box("FlushButton_Big", (cx - 0.105, PREWALL_Y - 0.014, 0.965), (cx + 0.02, PREWALL_Y - 0.008, 1.095),
        M["plastic_white"], cname="Props", bevel=0.004)
    box("FlushButton_Small", (cx + 0.03, PREWALL_Y - 0.014, 0.965), (cx + 0.105, PREWALL_Y - 0.008, 1.095),
        M["plastic_white"], cname="Props", bevel=0.004)


def build_sink(M):
    x0, x1 = ROOM_W - 0.35, ROOM_W
    y0, y1 = 0.20, 0.65
    yc = (y0 + y1) / 2
    sink = box("Sink", (x0, y0, 0.70), (x1, y1, 0.85), M["ceramic"], cname="Props", bevel=0.025, segments=4,
               props={"interactable": "sink", "state": "attached"})
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1, location=(x0 + 0.155, yc, 0.86))
    cutter = bpy.context.active_object
    cutter.scale = (0.12, 0.17, 0.11)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cutter.name = "CUT_SinkBasin"
    boolean_cut(sink, cutter)

    cyl("Sink_Drain", (x0 + 0.155, yc, 0.749), (x0 + 0.155, yc, 0.752), 0.02, M["chrome"])
    # Faucet
    cyl("Faucet_Base", (x1 - 0.06, yc, 0.85), (x1 - 0.06, yc, 0.97), 0.022, M["chrome"],
        props={"interactable": "faucet", "state": "off"})
    cyl("Faucet_Spout", (x1 - 0.06, yc, 0.955), (x1 - 0.17, yc, 0.955), 0.012, M["chrome"])
    cyl("Faucet_Lever", (x1 - 0.06, yc, 0.975), (x1 - 0.06, yc, 0.99), 0.012, M["chrome"])
    box("Faucet_LeverArm", (x1 - 0.065, yc - 0.006, 0.983), (x1 - 0.02, yc + 0.006, 0.991), M["chrome"])
    # Siphon + supply pipe + angle valve
    cyl("Sink_Siphon", (x0 + 0.155, yc, 0.70), (x0 + 0.155, yc, 0.47), 0.02, M["chrome"],
        props={"interactable": "siphon", "state": "intact"})
    cyl("Sink_SiphonOut", (x0 + 0.155, yc, 0.47), (x1, yc, 0.47), 0.02, M["chrome"])
    cyl("AngleValve", (x1, y0 + 0.10, 0.55), (x1 - 0.05, y0 + 0.10, 0.55), 0.015, M["chrome"],
        props={"interactable": "angle_valve", "state": "open", "needs": "screw_tool"})
    cyl("AngleValve_Knob", (x1 - 0.03, y0 + 0.10, 0.55), (x1 - 0.03, y0 + 0.10, 0.52), 0.012, M["chrome"])
    cyl("SupplyHose", (x1 - 0.05, y0 + 0.10, 0.55), (x1 - 0.06, yc - 0.01, 0.70), 0.005, M["steel"])
    # Soap bar on the sink rim
    box("Soap", (x1 - 0.10, y0 + 0.025, 0.85), (x1 - 0.03, y0 + 0.075, 0.872), M["soap"], cname="Props",
        bevel=0.008, props={"interactable": "soap", "state": "on_sink", "pickup": True})
    # Mirror above the sink - hangs crooked
    mirror = box("Mirror", (x1 - 0.008, y0 + 0.01, 1.10), (x1 - 0.002, y1 - 0.01, 1.66), M["mirror"],
                 cname="Props",
                 props={"interactable": "mirror", "state": "crooked", "cascade": "mirror_fall"})
    frame = box("Mirror_Frame", (x1 - 0.006, y0 + 0.0, 1.09), (x1 - 0.001, y1 - 0.0, 1.67), M["steel"],
                cname="Props")
    for o in (mirror, frame):
        activate(o)
        pivot = Vector((x1, yc, 1.66))  # hangs from a screw near the top
        bpy.context.scene.cursor.location = pivot
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        o.rotation_euler = (math.radians(-7.0), 0, 0)
    mirror.parent = None


def build_paper_holder(M):
    x, z = 1.00, 0.70
    y = PREWALL_Y
    box("PaperHolder_Plate", (x - 0.09, y - 0.008, z - 0.03), (x + 0.09, y, z + 0.03), M["chrome"],
        cname="Props", bevel=0.003, props={"interactable": "paper_holder", "state": "mounted"})
    cyl("PaperHolder_ArmL", (x - 0.075, y - 0.008, z), (x - 0.075, y - 0.068, z), 0.006, M["chrome"])
    cyl("PaperHolder_ArmR", (x + 0.075, y - 0.008, z), (x + 0.075, y - 0.068, z), 0.006, M["chrome"])
    cyl("PaperHolder_Rod", (x - 0.075, y - 0.065, z), (x + 0.075, y - 0.065, z), 0.006, M["chrome"],
        props={"interactable": "paper_holder_rod", "yields": "spring_rod"})
    roll = cyl("ToiletPaperRoll", (x - 0.05, y - 0.065, z), (x + 0.05, y - 0.065, z), 0.055, M["paper"],
               verts=48, props={"interactable": "toilet_paper", "state": "stuck"})
    core = cyl("CUT_RollCore", (x - 0.06, y - 0.065, z), (x + 0.06, y - 0.065, z), 0.02, None, verts=24)
    boolean_cut(roll, core)


def build_bin(M):
    c = Vector((0.18, 0.18, 0))
    r, h = 0.125, 0.40
    cyl("TrashBin", (c.x, c.y, 0.0), (c.x, c.y, h), r, M["steel"], verts=48,
        props={"interactable": "trash_bin", "state": "closed",
               "contents": "paper_towels,coffee_cup,paperclip,hair_tie,crumpled_printout,coin_under_liner"})
    cyl("TrashBin_Lid", (c.x, c.y, h), (c.x, c.y, h + 0.025), r + 0.004, M["steel"], verts=48, bevel=0.008,
        props={"interactable": "trash_lid"})
    box("TrashBin_Pedal", (c.x + r - 0.01, c.y - 0.04, 0.01), (c.x + r + 0.06, c.y + 0.04, 0.03), M["steel"],
        cname="Props", bevel=0.004, props={"interactable": "trash_pedal", "cascade": "bin_lid_flip"})


def build_brush_and_plunger(M):
    # Toilet brush holder in the corner left of the toilet
    bx, by = 0.22, 1.02
    cyl("BrushHolder", (bx, by, 0.0), (bx, by, 0.33), 0.05, M["brush"], verts=32)
    cyl("Brush_Handle", (bx, by, 0.25), (bx, by, 0.72), 0.011, M["brush"],
        props={"interactable": "toilet_brush", "pickup": True, "yields": "stick"})
    sphere("Brush_Knob", (bx, by, 0.725), (0.016, 0.016, 0.016), M["brush"])

    # Plunger leaning against the west wall
    base = Vector((0.11, 0.70, 0.075))
    top = Vector((0.025, 0.70, 0.62))
    cup = sphere("Plunger_Cup", (base.x, base.y, 0.045), (0.07, 0.07, 0.05), M["rubber"],
                 props={"interactable": "plunger", "pickup": True, "yields": "stick"})
    cyl("Plunger_Stick", base, top, 0.012, M["wood"])


def build_vent(M):
    cx, cy, s = 0.65, 1.05, 0.25
    z = ROOM_H
    box("Vent_Frame", (cx - s / 2, cy - s / 2, z - 0.012), (cx + s / 2, cy + s / 2, z), M["vent"], cname="Props",
        bevel=0.003, props={"interactable": "vent_grille", "state": "screwed", "needs": "screw_tool"})
    box("Vent_Hole", (cx - s / 2 + 0.015, cy - s / 2 + 0.015, z - 0.013), (cx + s / 2 - 0.015, cy + s / 2 - 0.015,
                                                                           z - 0.0115),
        M["dark"], cname="Props")
    n = 7
    inner = s - 0.03
    for i in range(n):
        y = cy - inner / 2 + inner * (i + 0.5) / n
        box(f"Vent_Slat{i}", (cx - inner / 2, y - 0.004, z - 0.02), (cx + inner / 2, y + 0.004, z - 0.012),
            M["vent"], cname="Props")
    for i, (dx, dy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):
        cyl(f"Vent_Screw{i}", (cx + dx * (s / 2 - 0.008), cy + dy * (s / 2 - 0.008), z - 0.012),
            (cx + dx * (s / 2 - 0.008), cy + dy * (s / 2 - 0.008), z - 0.016), 0.004, M["chrome"], verts=12)


def build_lamp(M):
    box("Lamp_Panel", (0.36, 0.21, ROOM_H - 0.012), (0.94, 0.79, ROOM_H - 0.002), M["lamp"], cname="Ceiling",
        props={"interactable": "ceiling_lamp", "state": "mounted", "motion_sensor_timeout": 40})
    bpy.ops.object.light_add(type="AREA", location=(0.65, 0.5, ROOM_H - 0.02))
    light = bpy.context.active_object
    light.name = "Light_Ceiling"
    light.data.shape = "SQUARE"
    light.data.size = 0.56
    light.data.energy = 70
    light.data.color = (1.0, 0.96, 0.9)
    move_to(light, "Lights")

    # Fake floor/wall bounce: soft area light pointing up, lifts the dark ceiling
    bpy.ops.object.light_add(type="AREA", location=(0.65, 0.65, 0.9), rotation=(math.pi, 0, 0))
    bounce = bpy.context.active_object
    bounce.name = "Light_Bounce"
    bounce.data.shape = "SQUARE"
    bounce.data.size = 1.1
    bounce.data.energy = 18
    bounce.data.color = (1.0, 0.97, 0.92)
    try:
        bounce.data.use_shadow = False
    except Exception:
        pass
    move_to(bounce, "Lights")


def add_probe(types, **kw):
    for t in types:
        try:
            bpy.ops.object.lightprobe_add(type=t, **kw)
            return bpy.context.active_object
        except TypeError:
            continue
    return None


def build_probes():
    # Planar reflection for the mirror (east wall, normal -X)
    p = add_probe(("PLANE", "PLANAR"), location=(ROOM_W - 0.006, 0.425, 1.38), rotation=(0, math.pi / 2, 0))
    if p:
        p.name = "Probe_MirrorPlanar"
        p.scale = (0.32, 0.26, 1.0)
        move_to(p, "Lights")
    # Sphere probe for general reflections (chrome, ceramic)
    s = add_probe(("SPHERE", "CUBEMAP"), location=(0.65, 0.5, 1.3))
    if s:
        s.name = "Probe_RoomSphere"
        try:
            s.data.influence_distance = 1.2
        except Exception:
            pass
        move_to(s, "Lights")


# ---------------------------------------------------------------------------
# Viewpoints (fixed standing positions, free look)
# ---------------------------------------------------------------------------

VIEWPOINTS = {
    # name: (eye position, default look target, extra props)
    "VP_Center": ((0.62, 0.38, 1.60), (0.65, 1.2, 0.7), {"start": True}),
    "VP_Sink": ((0.82, 0.42, 1.55), (1.3, 0.42, 1.1), {}),
    "VP_CrouchBin": ((0.48, 0.42, 0.85), (0.18, 0.18, 0.3), {}),
    "VP_CrouchToilet": ((0.65, 0.30, 0.90), (0.65, 0.85, 0.35), {}),
    "VP_DoorGap": ((0.75, 0.25, 0.12), (0.75, -0.2, 0.02), {"pose": "lying"}),
    "VP_ToiletLid": ((0.65, 0.82, 0.445 + 1.55), (0.65, 1.05, ROOM_H), {"requires": "toilet_lid_intact"}),
}


def look_quat(pos, target):
    return (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y")


def build_viewpoints():
    for name, (pos, target, props) in VIEWPOINTS.items():
        e = bpy.data.objects.new(name, None)
        e.empty_display_type = "ARROWS"
        e.empty_display_size = 0.1
        e.location = pos
        e.rotation_mode = "QUATERNION"
        e.rotation_quaternion = look_quat(pos, target)
        e["viewpoint"] = True
        e["look_target"] = list(target)
        for k, v in props.items():
            e[k] = v
        coll("Viewpoints").objects.link(e)


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------

def setup_cycles(sc):
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    # Cycles has real GI - the fake bounce light would overexpose
    bounce = bpy.data.objects.get("Light_Bounce")
    if bounce:
        bounce.hide_render = True
    ceiling = bpy.data.objects.get("Light_Ceiling")
    if ceiling:
        ceiling.data.energy = 32
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    sc.cycles.device = "GPU"
                    print("[build_room] Cycles GPU:", dev_type)
                    return
            except TypeError:
                continue
    except Exception as ex:
        print("[build_room] GPU setup failed:", ex)
    print("[build_room] Cycles CPU")


def setup_render():
    sc = bpy.context.scene
    engine_set = False
    if "--eevee" in ARGS:
        for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                sc.render.engine = eng
                engine_set = True
                break
            except TypeError:
                continue
    if not engine_set:
        setup_cycles(sc)
    try:
        sc.eevee.use_raytracing = True
        sc.eevee.taa_render_samples = 64
    except Exception:
        pass
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("World")
    sc.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.02, 0.02, 0.02, 1)
        bg.inputs["Strength"].default_value = 1.0

    cam_data = bpy.data.cameras.new("RenderCam")
    cam = bpy.data.objects.new("RenderCam", cam_data)
    coll("Helpers").objects.link(cam)
    sc.camera = cam
    cam_data.clip_start = 0.01
    cam_data.sensor_fit = "HORIZONTAL"
    return cam


def use_cycles_fallback():
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    print("[build_room] EEVEE failed, falling back to Cycles")


def render_view(cam, name, pos, target, hfov=75, hide=()):
    cam.location = pos
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = look_quat(pos, target)
    cam.data.angle = math.radians(hfov)
    hidden = []
    for o in bpy.data.objects:
        if any(o.name.startswith(h) for h in hide):
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(RENDER_DIR, name + ".png")
    try:
        bpy.ops.render.render(write_still=True)
    except Exception as ex:
        print("[build_room] render error:", ex)
        if sc.render.engine != "CYCLES":
            use_cycles_fallback()
            bpy.ops.render.render(write_still=True)
        else:
            raise
    for o in hidden:
        o.hide_render = False
    print("[build_room] rendered", sc.render.filepath)


def render_all(cam):
    cut = ("Wall_South", "Wall_West", "Ceiling", "Lamp_Panel", "Door", "Vent")
    render_view(cam, "00_overview_cutaway", (-1.25, -1.55, 2.75), (0.70, 0.72, 0.55), hfov=55, hide=cut)
    render_view(cam, "01_center_north_toilet", *VIEWPOINTS["VP_Center"][:2])
    render_view(cam, "02_center_east_sink", VIEWPOINTS["VP_Center"][0], (1.3, 0.45, 1.15))
    render_view(cam, "03_center_south_door", VIEWPOINTS["VP_Center"][0], (0.78, 0.0, 1.0))
    render_view(cam, "04_center_west_bin", VIEWPOINTS["VP_Center"][0], (0.0, 0.45, 0.6))
    render_view(cam, "05_sink_mirror", *VIEWPOINTS["VP_Sink"][:2])
    render_view(cam, "06_toiletlid_vent", *VIEWPOINTS["VP_ToiletLid"][:2])


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_gltf():
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        if o.name.startswith("CUT_") or o.name == "RenderCam":
            continue
        o.select_set(True)
    path = os.path.join(EXPORT_DIR, "toilet_room.glb")
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_extras=True,
        export_apply=True,
        export_lights=True,
        export_yup=True,
    )
    print("[build_room] exported", path)


# ---------------------------------------------------------------------------

def main():
    blend_path = os.path.join(BLENDER_DIR, "toilet_room.blend")
    if os.path.exists(blend_path) and "--force" not in ARGS:
        print("[build_room] toilet_room.blend exists and is the master file - refusing to overwrite. "
              "Use edit scripts in blender/scripts/edits/, or pass '-- --force'.")
        return
    reset_scene()
    M = build_materials()
    build_room(M)
    build_door(M)
    build_toilet(M)
    build_sink(M)
    build_paper_holder(M)
    build_bin(M)
    build_brush_and_plunger(M)
    build_vent(M)
    build_lamp(M)
    build_probes()
    build_viewpoints()
    cam = setup_render()

    blend_path = os.path.join(BLENDER_DIR, "toilet_room.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("[build_room] saved", blend_path)

    export_gltf()
    if DO_RENDER:
        render_all(cam)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)


if __name__ == "__main__":
    main()
