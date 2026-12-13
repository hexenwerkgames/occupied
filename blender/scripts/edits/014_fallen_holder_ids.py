"""
Edit 014: own interactables for the ripped-out paper holder parts, so they get their own tooltip and menu:
- PaperHolder_Fallen -> 'paper_holder_fallen' (can be picked up)
- PaperHolder_Holes  -> 'wall_holes'

Run once:
  blender -b --factory-startup --python blender/scripts/edits/014_fallen_holder_ids.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402


def main():
    C.open_master()
    C.obj("PaperHolder_Fallen")["interactable"] = "paper_holder_fallen"
    C.obj("PaperHolder_Holes")["interactable"] = "wall_holes"
    C.log("holder interactables set")
    C.save_master()
    C.export_gltf()


main()
