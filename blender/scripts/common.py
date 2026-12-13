"""Shared helpers for scripts that work on the master file blender/toilet_room.blend."""

import bpy
import math
import os
import sys
from mathutils import Matrix, Vector

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(SCRIPTS_DIR)
BLEND_PATH = os.path.join(BLENDER_DIR, "toilet_room.blend")
RENDER_DIR = os.path.join(BLENDER_DIR, "renders")
EXPORT_DIR = os.path.join(BLENDER_DIR, "export")

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def log(*a):
    print("[toilet]", *a)


def open_master():
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)


def save_master():
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    log("saved", BLEND_PATH)


def obj(name):
    o = bpy.data.objects.get(name)
    if o is None:
        raise KeyError(f"object '{name}' not found in master file")
    return o


def transform(objects, matrix):
    """Apply a world-space matrix to objects (no parents assumed)."""
    for o in objects:
        o.matrix_world = matrix @ o.matrix_world


def pivot_matrix(old_pivot, new_pivot, rot_z_deg=0.0):
    return (Matrix.Translation(Vector(new_pivot))
            @ Matrix.Rotation(math.radians(rot_z_deg), 4, "Z")
            @ Matrix.Translation(-Vector(old_pivot)))


def box(name, mn, mx, material_name, collection_name):
    mn, mx = Vector(mn), Vector(mx)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(mn + mx) / 2)
    o = bpy.context.active_object
    o.scale = mx - mn
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.name = name
    o.data.materials.append(bpy.data.materials[material_name])
    for c in list(o.users_collection):
        c.objects.unlink(o)
    bpy.data.collections[collection_name].objects.link(o)
    return o


def delete(names):
    for n in names:
        o = bpy.data.objects.get(n)
        if o:
            bpy.data.objects.remove(o, do_unlink=True)


def principled(mat):
    """Principled BSDF node of a material (creates the node tree if needed)."""
    try:
        mat.use_nodes = True
    except Exception:
        pass
    nt = mat.node_tree
    b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None) or nt.nodes.new("ShaderNodeOutputMaterial")
        b = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs[0], out.inputs[0])
    return b


def smooth(o, angle=35):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(angle))
    except Exception:
        bpy.ops.object.shade_smooth()


def look_quat(pos, target):
    return (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y")


def set_viewpoint(name, pos, target):
    e = obj(name)
    e.location = pos
    e.rotation_mode = "QUATERNION"
    e.rotation_quaternion = look_quat(pos, target)
    e["look_target"] = list(target)


def export_gltf():
    os.makedirs(EXPORT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in bpy.data.objects:
        if o.name.startswith("CUT_") or o.name == "RenderCam":
            continue
        o.select_set(True)
    path = os.path.join(EXPORT_DIR, "toilet_room.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_extras=True,
                              export_apply=True, export_lights=True, export_yup=True,
                              export_animation_mode="NLA_TRACKS")
    log("exported", path)
    copy_to_web(path)


WEB_ASSETS_DIR = os.path.join(os.path.dirname(BLENDER_DIR), "src", "ToiletEscape.Web", "wwwroot", "assets")


def copy_to_web(path):
    """Keep the web viewer in sync with the latest export."""
    import shutil
    os.makedirs(WEB_ASSETS_DIR, exist_ok=True)
    dst = os.path.join(WEB_ASSETS_DIR, os.path.basename(path))
    shutil.copy2(path, dst)
    log("copied to", dst)
