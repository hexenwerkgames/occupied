"""
Edit 001: move the door from the south wall (opposite the toilet) to the west wall
(opposite the sink). Brush and plunger stood in front of the new door and move to the
east side. Everything else stays untouched.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/001_door_west_wall.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

DOOR_W = 0.75
DOOR_H = 2.0
OLD_CENTER = (0.775, 0.0, 0.0)   # center of the old south opening (x 0.40..1.15)
NEW_CENTER_Y = 0.70              # west opening y 0.325..1.075 (frame stays clear of the pre-wall)


def main():
    C.open_master()

    if C.bpy.data.objects.get("Wall_West_Top"):
        C.log("edit 001 already applied - nothing to do")
        return

    # Door, frame and fittings: rotate -90 deg about Z (inside normal +Y -> +X), onto the west wall.
    # Handle side ends up at the south end of the opening.
    door_objs = [o for o in C.bpy.data.objects if o.name.startswith("Door")]
    C.transform(door_objs, C.pivot_matrix(OLD_CENTER, (0.0, NEW_CENTER_Y, 0.0), -90))
    C.log("moved", len(door_objs), "door objects")

    # Walls: close the south wall, open the west wall
    C.delete(["Wall_South_L", "Wall_South_R", "Wall_South_Top", "Wall_West"])
    t = 0.1
    y0, y1 = NEW_CENTER_Y - DOOR_W / 2, NEW_CENTER_Y + DOOR_W / 2
    C.box("Wall_South", (-t, -t, 0), (1.3 + t, 0, 2.4), "M_WallTiles", "Room")
    C.box("Wall_West_S", (-t, 0, 0), (0, y0, 2.4), "M_WallTiles", "Room")
    C.box("Wall_West_N", (-t, y1, 0), (0, 1.3, 2.4), "M_WallTiles", "Room")
    C.box("Wall_West_Top", (-t, y0, DOOR_H), (0, y1, 2.4), "M_WallTiles", "Room")

    # Plunger: from the west wall to the south-east corner, now leaning toward the east wall
    plunger = [C.obj("Plunger_Cup"), C.obj("Plunger_Stick")]
    C.transform(plunger, C.pivot_matrix((0.11, 0.70, 0.0), (1.19, 0.09, 0.0), 180))

    # Brush holder: from the north-west corner to the right of the toilet, below the paper holder
    brush = [C.obj("BrushHolder"), C.obj("Brush_Handle"), C.obj("Brush_Knob")]
    C.transform(brush, C.pivot_matrix((0.22, 1.02, 0.0), (1.18, 1.0, 0.0), 0))

    # Door-gap viewpoint follows the door
    C.set_viewpoint("VP_DoorGap", (0.28, NEW_CENTER_Y, 0.12), (-0.3, NEW_CENTER_Y, 0.0))

    C.save_master()
    C.export_gltf()


main()
