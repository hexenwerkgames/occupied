"""
Jagged crack ribbons for hard materials (ceramic, tiles, plaster): straight runs between sharp kinks, the
heading stays close to the branch's base direction (no curling), side branches split off at kinks.
Used by edits 019, 021, 036 and 040.
"""

import math

from mathutils import Matrix, Vector

STEP = 0.004          # resolution along a run (for projection onto curved surfaces)
RUN = (0.006, 0.026)  # length of a straight run between kinks
TURN = (0.22, 0.75)   # kink angle (radians)
MAX_DEV = 0.85        # max deviation from the base direction
TAPER = 0.988         # width factor per STEP


def jagged_paths(rnd, start, normal, base, length, width, project=None, branch_p=0.28, depth=0, out=None):
    """Polylines [(point, normal, width)] of one crack and its branches."""
    out = [] if out is None else out
    p, n = start.copy(), normal.normalized()
    base = (base - n * base.dot(n)).normalized()
    theta, rest, w = 0.0, length, width
    pts = [(p.copy(), n.copy(), w)]
    while rest > 0 and w > 0.00025:
        run = min(rest, rnd.uniform(*RUN))
        # kink: mostly to the other side of the base direction, so the crack zigzags but keeps its course
        side = -1 if theta > 0 else 1
        if rnd.random() < 0.3:
            side = -side
        theta = max(-MAX_DEV, min(MAX_DEV, theta * 0.3 + side * rnd.uniform(*TURN)))
        d = (Matrix.Rotation(theta, 3, n) @ base).normalized()
        k = max(1, round(run / STEP))
        for _ in range(k):
            p = p + d * (run / k)
            if project is not None:
                p, n = project(p)
                d = (d - n * d.dot(n)).normalized()
                base = (base - n * base.dot(n)).normalized()
            w *= TAPER ** (run / k / STEP)
            pts.append((p.copy(), n.copy(), w))
        rest -= run
        if depth < 2 and w > 0.0005 and rest > 0.01 and rnd.random() < branch_p:
            bd = (Matrix.Rotation(rnd.choice((-1, 1)) * rnd.uniform(0.55, 1.1), 3, n) @ d).normalized()
            jagged_paths(rnd, p, n, bd, rest * rnd.uniform(0.35, 0.6), w * 0.65, project, branch_p * 0.7,
                         depth + 1, out)
    out.append(pts)
    return out


def ribbons(bm, paths, clip=None, lift=0.0004):
    """Flat strips along the polylines (mitred at the kinks); clip(p) -> True leaves a gap."""
    for pts in paths:
        prev = None
        for i, (p, n, w) in enumerate(pts):
            if clip is not None and clip(p):
                prev = None
                continue
            a, b = pts[max(i - 1, 0)][0], pts[min(i + 1, len(pts) - 1)][0]
            d = b - a
            if d.length < 1e-9:
                continue
            d.normalize()
            side = n.cross(d).normalized()
            miter = 1.0
            if 0 < i < len(pts) - 1 and (p - a).length > 1e-9:
                miter = 1.0 / max(0.5, n.cross((p - a).normalized()).normalized().dot(side))
            off = side * (w * miter / 2)
            pair = (bm.verts.new(p + off + n * lift), bm.verts.new(p - off + n * lift))
            if prev is not None:
                f = bm.faces.new((prev[0], prev[1], pair[1], pair[0]))
                if f.normal.dot(n) < 0:
                    f.normal_flip()
            prev = pair


def star(bm, rnd, start, normal, branches, length, width, clip=None, project=None, lift=0.0004, branch_p=0.28):
    """Cracks radiating from an impact point."""
    t0 = normal.orthogonal().normalized()
    paths = []
    for b in range(branches):
        a = 2 * math.pi * b / branches + rnd.uniform(-0.4, 0.4)
        base = (Matrix.Rotation(a, 3, normal) @ t0).normalized()
        jagged_paths(rnd, start, normal, base, rnd.uniform(*length), width, project, branch_p, out=paths)
    ribbons(bm, paths, clip, lift)
    return paths
