"""
Edit 003: the 50-cent coin moves from under the bin liner to under the plunger cup.
The plunger is stuck to the floor by suction; yanking it loose triggers the lamp cascade.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/003_coin_under_plunger.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    if bpy.data.objects.get("Coin_50ct"):
        C.log("edit 003 already applied - nothing to do")
        return

    cup = C.obj("Plunger_Cup")
    cx, cy = cup.matrix_world.translation.x, cup.matrix_world.translation.y

    # 50 euro cent: 24.25 mm diameter, 2.38 mm thick, Nordic gold. Slightly off-centre under the cup.
    mat = bpy.data.materials.get("M_NordicGold") or bpy.data.materials.new("M_NordicGold")
    bsdf = C.principled(mat)
    bsdf.inputs["Base Color"].default_value = (0.78, 0.56, 0.22, 1)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.35
    mat.diffuse_color = (0.78, 0.56, 0.22, 1)

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.012125, depth=0.00238,
                                        location=(cx + 0.012, cy - 0.008, 0.00119))
    coin = bpy.context.active_object
    coin.name = "Coin_50ct"
    coin.data.materials.append(mat)
    bev = coin.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.0004
    bev.segments = 2
    C.smooth(coin)
    for c in list(coin.users_collection):
        c.objects.unlink(coin)
    bpy.data.collections["Props"].objects.link(coin)
    coin["interactable"] = "coin"
    coin["pickup"] = True
    coin["state"] = "hidden"
    coin["hidden_under"] = "plunger"
    coin["use"] = "screw_tool"

    cup["state"] = "stuck_suction"
    cup["hides"] = "coin"
    cup["cascade"] = "plunger_yank"

    bin_ = C.obj("TrashBin")
    bin_["contents"] = "paper_towels,coffee_cup,paperclip,hair_tie,crumpled_printout"

    C.log("coin placed under plunger at", round(cx, 3), round(cy, 3))
    C.save_master()
    C.export_gltf()


main()
