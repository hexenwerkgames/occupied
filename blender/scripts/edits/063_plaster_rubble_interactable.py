"""
Edit 063: the plaster chunks lying on the floor after the fall (PlasterFall_Chunk_<k>, edit 030) were tagged
'brick_wall' - the player could knock on rubble as if it were the wall. They become 'plaster_rubble' (own
label, comments and actions). PlasterFall_BrickCracks (edit 062) lie on the bricks: tagged 'brick_wall'.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/063_plaster_rubble_interactable.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    n = 0
    for o in bpy.data.objects:
        if o.name.startswith("PlasterFall_Chunk_"):
            o["interactable"] = "plaster_rubble"
            n += 1
    C.obj("PlasterFall_BrickCracks")["interactable"] = "brick_wall"
    C.log("plaster_rubble:", n, "chunks")
    C.save_master()
    C.export_gltf()


main()
