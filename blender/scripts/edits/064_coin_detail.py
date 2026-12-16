"""
Edit 064: the 50-cent coin under the plunger read as a flat egg. Coin_50ct gets the modelled coin from
coin.py (scalloped edge, raised rim on both faces, lowered field, stamped "50" and "EURO CENT" on top).
Same object, place, custom props and material; the bevel modifier goes (the profile has its own edges).
The inventory icon (render_icons) uses the same model. Use_CoinVent (edit 044) keeps its simple copy: only
its edge shows in the screw slot.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/064_coin_detail.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402
import coin as COIN  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    o = C.obj("Coin_50ct")
    old = o.data
    tmp = COIN.build("Coin_50ct_tmp", bpy.data.materials["M_NordicGold"])
    me = tmp.data
    bpy.data.objects.remove(tmp, do_unlink=True)
    o.data = me
    me.name = "Coin_50ct"
    if old.users == 0:
        bpy.data.meshes.remove(old)
    for m in list(o.modifiers):
        o.modifiers.remove(m)
    C.smooth(o, 40)
    C.log("Coin_50ct verts", len(me.vertices), "at", tuple(round(v, 4) for v in o.matrix_world.translation))
    C.save_master()
    C.export_gltf()


main()
