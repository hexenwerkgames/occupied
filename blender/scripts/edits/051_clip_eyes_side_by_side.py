"""
Edit 051: the googly eyes of the paperclip at the flush button sat one above the other (along the clip's long
axis, as on the lying inventory icon - but the clip stands upright). Now side by side across the clip, sticking
out over the wire on both sides (not realistic, but reads as a face). Pupils slid down, a little cross-eyed.
Rebuilds FlushClip via edit 043 with new eye positions (local clip plane: +x points down once posed, y across).

Run once:
  blender -b --factory-startup --python blender/scripts/edits/051_clip_eyes_side_by_side.py
"""

import importlib.util
import os

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("flush_clip_043", os.path.join(HERE, "043_flush_clip.py"))
clip = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clip)

clip.EYES = ((-0.5, -4.6, 1.3, 0.6), (-0.5, 4.6, 0.9, -0.7))
clip.main()
