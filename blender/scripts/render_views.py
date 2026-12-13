"""
Render preview images from the master file (read-only, does not save).
Viewpoint positions and default look targets are read from the VP_* empties.

  blender -b --factory-startup --python blender/scripts/render_views.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as C  # noqa: E402
import build_room as B  # noqa: E402  (render helpers only; main() is guarded)


def vp(name, target=None):
    e = C.obj(name)
    return tuple(e.location), tuple(target or e["look_target"])


def main():
    C.open_master()
    sc = C.bpy.context.scene
    B.setup_cycles(sc)
    cam = C.obj("RenderCam")
    sc.camera = cam

    for f in os.listdir(C.RENDER_DIR):
        if f.endswith(".png"):
            os.remove(os.path.join(C.RENDER_DIR, f))

    cut = ("Wall_South", "Ceiling", "Lamp_Panel", "Vent")
    B.render_view(cam, "00_overview_cutaway", (0.65, -2.0, 3.1), (0.65, 0.75, 0.6), hfov=50, hide=cut)
    B.render_view(cam, "01_center_north_toilet", *vp("VP_Center"))
    B.render_view(cam, "02_center_east_sink", *vp("VP_Center", (1.3, 0.45, 1.15)))
    B.render_view(cam, "03_center_west_door", *vp("VP_Center", (0.0, 0.70, 1.0)))
    B.render_view(cam, "04_center_south_corners", *vp("VP_Center", (0.65, 0.0, 0.55)))
    B.render_view(cam, "05_sink_mirror", *vp("VP_Sink"))
    B.render_view(cam, "06_toiletlid_vent", *vp("VP_ToiletLid"))
    B.render_view(cam, "07_doorgap", *vp("VP_DoorGap"))


main()
