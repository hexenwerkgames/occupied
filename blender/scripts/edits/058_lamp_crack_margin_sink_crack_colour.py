"""
Edit 058:
- LampBreak_Cracks stay well inside the diffuser: with the panel hanging askew, the ceiling T-bar covers
  its edge, and cracks reaching the very edge stuck out over the bar. Rebuilt with edit 057's lamp() and a
  2 cm margin.
- Sink_Cracks / Sink_BrokenCracks: a crack in white ceramic reads grey-brown, not black -> own material
  M_SinkCrack (M_Crack stays for the dark floor and the plaster).
Idempotent.

Run once:
  blender -b --factory-startup --python blender/scripts/edits/058_lamp_crack_margin_sink_crack_colour.py
"""

import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C  # noqa: E402

bpy = C.bpy
HERE = os.path.dirname(os.path.abspath(__file__))
SINK_CRACK = (0.30, 0.27, 0.23)


def edit_057():
    spec = importlib.util.spec_from_file_location("edit_057", os.path.join(HERE, "057_tile_break_cracks.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    C.open_master()
    e57 = edit_057()
    e57.LAMP_JOINT = 0.04
    e57.lamp()

    m = bpy.data.materials.get("M_SinkCrack") or bpy.data.materials["M_Crack"].copy()
    m.name = "M_SinkCrack"
    b = C.principled(m)
    b.inputs["Base Color"].default_value = (*SINK_CRACK, 1)
    b.inputs["Roughness"].default_value = 0.6
    for n in ("Sink_Cracks", "Sink_BrokenCracks"):
        o = C.obj(n)
        o.data.materials.clear()
        o.data.materials.append(m)
        C.log(n, "->", m.name)
    C.save_master()
    C.export_gltf()


main()
