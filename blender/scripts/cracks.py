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


# --- tiles -------------------------------------------------------------------
# How glazed tiles break (reference photos): few long, gently curved cracks that run from the impact
# right through to the tile edge; the joint stops them (a crack may restart in the neighbour tile, offset
# and with a new heading); cracks end on the edge or on another crack (T-junction) instead of fading out
# mid-tile, so the tile falls into closed shards; secondary cracks link the radial ones roughly across;
# wide and chipped near the impact (flakes broken out of the glaze), a hairline further out.

TILE_STEP = 0.003


def _seg_hit(a, b, c, d):
    """Intersection parameter t on a->b with segment c->d, or None (2D tuples)."""
    r = (b[0] - a[0], b[1] - a[1])
    s = (d[0] - c[0], d[1] - c[1])
    den = r[0] * s[1] - r[1] * s[0]
    if abs(den) < 1e-12:
        return None
    qa = (c[0] - a[0], c[1] - a[1])
    t = (qa[0] * s[1] - qa[1] * s[0]) / den
    u = (qa[0] * r[1] - qa[1] * r[0]) / den
    return t if 0 <= t <= 1 and 0 <= u <= 1 else None


class TileBreak:
    """2D crack web on a tile grid (tile size, joint width); bounds = (min, max) of the whole surface."""

    def __init__(self, rnd, tile, joint, bounds, w0, w_min, falloff, curve=0.9, wobble=0.00035):
        self.rnd, self.tile, self.joint, self.bounds = rnd, tile, joint, bounds
        self.w0, self.w_min, self.falloff, self.curve, self.wobble = w0, w_min, falloff, curve, wobble
        self.segs = []      # (a, b) of every crack so far
        self.paths = []     # [(a, b, width)]
        self.flakes = []    # polygons [(a, b)]

    def cell(self, p):
        return (math.floor(p[0] / self.tile), math.floor(p[1] / self.tile))

    def rect(self, c):
        g = self.joint / 2
        (bx0, by0), (bx1, by1) = self.bounds
        return (max(c[0] * self.tile + g, bx0 + g), max(c[1] * self.tile + g, by0 + g),
                min((c[0] + 1) * self.tile - g, bx1 - g), min((c[1] + 1) * self.tile - g, by1 - g))

    def width(self, dist):
        return max(self.w_min, self.w0 * math.exp(-dist / self.falloff))

    def trace(self, start, heading, dist0, cell, max_len, spill, skip=0.0, depth=0):
        """One crack from start; returns its points. dist0 = distance from the impact (sets the width)."""
        rnd = self.rnd
        x0, y0, x1, y1 = self.rect(cell)
        p = start
        pts = [(p, self.width(dist0))]
        bend = rnd.uniform(-1, 1) * self.curve        # rad per metre, slowly drifting
        run, end = 0.0, None
        while run < max_len:
            bend += rnd.uniform(-1, 1) * self.curve * 0.25
            bend = max(-self.curve * 1.6, min(self.curve * 1.6, bend))
            heading += bend * TILE_STEP
            jit = rnd.uniform(-1, 1) * self.wobble
            q = (p[0] + math.cos(heading) * TILE_STEP - math.sin(heading) * jit,
                 p[1] + math.sin(heading) * TILE_STEP + math.cos(heading) * jit)
            # the joint stops the crack
            t_edge, side = None, None
            for k, (lo, hi) in enumerate(((x0, x1), (y0, y1))):
                t = None
                if q[k] < lo:
                    t, sd = (p[k] - lo) / max(1e-12, p[k] - q[k]), -1
                elif q[k] > hi:
                    t, sd = (hi - p[k]) / max(1e-12, q[k] - p[k]), 1
                if t is not None:
                    t = max(0.0, min(1.0, t))
                    if t_edge is None or t < t_edge:
                        t_edge, side = t, (k, sd)
            # another crack stops it (T-junction)
            t_hit = None
            if run >= skip:
                for a, b in self.segs:
                    t = _seg_hit(p, q, a, b)
                    if t is not None and (t_hit is None or t < t_hit):
                        t_hit = t
            if t_hit is not None and (t_edge is None or t_hit <= t_edge):
                q = (p[0] + (q[0] - p[0]) * t_hit, p[1] + (q[1] - p[1]) * t_hit)
                end = "crack"
            elif t_edge is not None:
                q = (p[0] + (q[0] - p[0]) * t_edge, p[1] + (q[1] - p[1]) * t_edge)
                end = side
            run += math.dist(p, q)
            pts.append((q, self.width(dist0 + run)))
            p = q
            if end is not None:
                break
        if end is None:          # ran out of energy mid-tile: thin out over the last few cm
            n = min(len(pts), 12)
            for i in range(n):
                a, w = pts[-n + i]
                pts[-n + i] = (a, w * (1 - 0.75 * i / max(1, n - 1)))
        for i in range(len(pts) - 1):
            self.segs.append((pts[i][0], pts[i + 1][0]))
        self.paths.append(pts)
        # restart in the neighbour tile, offset and turned
        rest = max_len - run
        if isinstance(end, tuple) and depth < 3 and rest > 0.04 and rnd.random() < spill:
            k, sd = end
            nc = list(cell)
            nc[k] += sd
            nc = tuple(nc)
            nx0, ny0, nx1, ny1 = self.rect(nc)
            if nx0 < nx1 - 0.01 and ny0 < ny1 - 0.01:
                s = list(p)
                s[k] += sd * (self.joint + 0.0004)
                s[1 - k] += rnd.uniform(-0.004, 0.004)
                h = heading + rnd.uniform(-0.3, 0.3)
                self.trace(tuple(s), h, dist0 + run + self.joint, nc, rest * rnd.uniform(0.5, 0.85),
                           spill * 0.6, 0.0, depth + 1)
        return pts

    def secondaries(self, parents, count, r_range, dist_scale=1.0):
        """Cracks that branch off radial ones roughly across them and run until they meet something."""
        rnd = self.rnd
        order = rnd.sample(parents, len(parents))     # spread over different radial cracks
        for k in range(count):
            pts = order[k % len(order)]
            if len(pts) < 8:
                continue
            i = int(len(pts) * rnd.uniform(*r_range))
            i = max(2, min(len(pts) - 3, i))
            (a, w), (b, _) = pts[i], pts[i + 1]
            h = math.atan2(b[1] - a[1], b[0] - a[0]) + rnd.choice((-1, 1)) * rnd.uniform(1.15, 1.75)
            dist = self.dist_along(pts, i) * dist_scale
            self.trace(a, h, dist + 0.02, self.cell(a), 0.4, 0.0, skip=0.004)

    @staticmethod
    def dist_along(pts, i):
        return sum(math.dist(pts[j][0], pts[j + 1][0]) for j in range(i))

    def impact(self, centre, primaries, crush_r, spill, flake_r, max_len=0.6, crushed=True):
        """Radial cracks from an impact point plus a crushed spot and glaze flakes near it."""
        rnd = self.rnd
        cell = self.cell(centre)
        a0 = rnd.uniform(0, 2 * math.pi)
        radial = []
        for i in range(primaries):
            h = a0 + 2 * math.pi * i / primaries + rnd.uniform(-0.35, 0.35)
            s = (centre[0] + math.cos(h) * crush_r * 0.6, centre[1] + math.sin(h) * crush_r * 0.6)
            radial.append(self.trace(s, h, 0.0, cell, max_len, spill, skip=crush_r))
        if crushed and crush_r > 0:
            self.flakes.append(self.blob(centre, crush_r, 9))
        if flake_r > 0:
            self.chip(radial, flake_r)
        return radial

    def blob(self, c, r, n):
        rnd = self.rnd
        a0 = rnd.uniform(0, 2 * math.pi)
        return [(c[0] + math.cos(a0 + 2 * math.pi * i / n) * r * rnd.uniform(0.55, 1.1),
                 c[1] + math.sin(a0 + 2 * math.pi * i / n) * r * rnd.uniform(0.55, 1.1)) for i in range(n)]

    def chip(self, paths, reach):
        """Small shards of glaze broken out along the crack edges, larger close to the impact."""
        rnd = self.rnd
        for pts in paths:
            run, nxt = 0.0, rnd.uniform(0.004, 0.012)
            for i in range(len(pts) - 1):
                (a, w), (b, _) = pts[i], pts[i + 1]
                seg = math.dist(a, b)
                run += seg
                if run < nxt or seg < 1e-9:
                    continue
                f = 1 - run / reach
                if f <= 0:
                    break
                nxt = run + rnd.uniform(0.006, 0.02) / max(0.3, f)
                d = ((b[0] - a[0]) / seg, (b[1] - a[1]) / seg)
                side = rnd.choice((-1, 1))
                nrm = (-d[1] * side, d[0] * side)
                size = (0.0025 + 0.006 * f) * rnd.uniform(0.6, 1.2)
                along = size * rnd.uniform(1.0, 2.2)
                base0 = (b[0] - d[0] * along / 2 - nrm[0] * w * 0.3, b[1] - d[1] * along / 2 - nrm[1] * w * 0.3)
                base1 = (b[0] + d[0] * along / 2 - nrm[0] * w * 0.3, b[1] + d[1] * along / 2 - nrm[1] * w * 0.3)
                tip_t = rnd.uniform(0.25, 0.75)
                tip = (base0[0] + (base1[0] - base0[0]) * tip_t + nrm[0] * (w / 2 + size),
                       base0[1] + (base1[1] - base0[1]) * tip_t + nrm[1] * (w / 2 + size))
                poly = [base0, base1, tip]
                if rnd.random() < 0.5:   # four corners: a broken-off sliver
                    tip2 = (base0[0] + (base1[0] - base0[0]) * tip_t * 0.4 + nrm[0] * (w / 2 + size * 0.6),
                            base0[1] + (base1[1] - base0[1]) * tip_t * 0.4 + nrm[1] * (w / 2 + size * 0.6))
                    poly = [base0, base1, tip, tip2]
                self.flakes.append(poly)

    def build(self, bm, to3d, normal, lift):
        """Ribbons for the cracks, flat polygons for the flakes. to3d((a, b)) -> Vector on the surface."""
        paths3 = [[(to3d(a), normal, w) for a, w in pts] for pts in self.paths]
        ribbons(bm, paths3, None, lift)
        for poly in self.flakes:
            vs = [bm.verts.new(to3d(q) + normal * (lift * 0.9)) for q in poly]
            f = bm.faces.new(vs)
            if f.normal.dot(normal) < 0:
                f.normal_flip()
