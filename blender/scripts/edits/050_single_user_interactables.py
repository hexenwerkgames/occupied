"""
Edit 050: interactable objects get their own mesh data. Objects sharing a mesh (PaperHolder_RodFloor was a
copy of PaperHolder_Rod) are loaded by Babylon as InstancedMesh; the focus glow only takes real meshes, so
the spring rod on the floor never lit up.
- Every mesh object with an 'interactable' property whose data has more than one user: data copied.
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/050_single_user_interactables.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy


def main():
    C.open_master()
    for o in bpy.data.objects:
        if o.type == "MESH" and "interactable" in o.keys() and o.data.users > 1:
            o.data = o.data.copy()
            o.data.name = o.name
            C.log("own mesh:", o.name)
    C.save_master()
    C.export_gltf()


main()
