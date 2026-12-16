"""
Fire flipbook for the bin fire (runtime: Scene/src/fire.ts).

A 2D fire simulation (stable fluids: semi-Lagrangian advection, Jacobi pressure projection, heat buoyancy,
vorticity confinement) run in Blender's Python, packed into one atlas. Fuel is fed in puffs through a
scrolling noise along the bed: separate tongues lick up, curl into hooks and tear off into loose pockets.
(A Mantaflow bake integrated along the view ray was tried first: at this scale it gave flat fires of fine
vertical streaks - every tongue in depth adds up to one block. In 2D the silhouettes stay readable.)
Standalone: no scene needed, does NOT touch toilet_room.blend.

Atlas: COLS x ROWS frames, frame 0 top left, row by row. Channels (linear data, not colour):
  R  heat (normalised, smooth) - the shader cuts crisp colour bands out of it (outer / mid / core)
  G  the same, blurred - soft glow round the shape
  A  1
Seamless loop: the last FADE frames are cross-faded into the first ones (on the heat field, before the
shader thresholds it: the shapes morph instead of popping).
A coloured preview (same banding as the shader) goes to blender/export/fire_flipbook/preview.png.

Smoke column (fire_smoke.png, same layout; R = smoke density, G = blurred): a second run of the same solver
with its own random generator (the fire's frames stay exactly as they are) - a narrow hot source whose smoke
is carried up, curls and thins out. Preview: blender/export/fire_flipbook/preview_smoke.png.

Run:  blender -b --factory-startup --python blender/scripts/fire_flipbook.py
"""

import os

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.path.join(ROOT, "blender", "export", "fire_flipbook")
OUT = os.path.join(ROOT, "src", "ToiletEscape.Web", "wwwroot", "img", "fx", "fire.png")
OUT_SMOKE = os.path.join(ROOT, "src", "ToiletEscape.Web", "wwwroot", "img", "fx", "fire_smoke.png")

W, H = 96, 192             # simulation grid (cells), y up
FRAME_W, FRAME_H = 128, 256
COLS, ROWS = 8, 8
LOOP = COLS * ROWS         # frames in the loop
FADE = 14                  # cross-faded frames at the loop seam
STEP = 2                   # sim steps per frame
WARMUP = 160               # steps until the fire has built up
SEED = 7

BUOYANCY = 0.065           # upward acceleration per unit heat (cells / step^2)
COOL = 0.0085              # heat lost per step (linear: tongues end at a height, then tear off)
COOL_MUL = 0.985           # and multiplicative
VORTICITY = 0.32           # confinement strength: curls, hooked tips
DRAG = 0.995
JACOBI = 30
BED = (0.3, 0.7)           # fuel bed, fraction of the width (inside the cropped frame: no flat base)
BED_ROWS = (10, 18)        # lumpy bed: each column feeds from a different height (crumpled paper)
FOOT = 6                   # empty rows kept below the lowest feed point: the flame foot stays ragged

# colour bands (also in fire.ts): preview only
BANDS = [(0.10, (0.75, 0.12, 0.03)), (0.30, (1.0, 0.42, 0.06)), (0.58, (1.0, 0.72, 0.2)), (0.82, (1.0, 0.92, 0.6))]

rng = np.random.default_rng(SEED)


def value_noise(shape, cells, rng):
    """Smooth 2D value noise of the given shape, `cells` lattice cells across each axis."""
    lat = rng.random((cells[0] + 2, cells[1] + 2))
    ys = np.linspace(0, cells[0], shape[0], endpoint=False)
    xs = np.linspace(0, cells[1], shape[1], endpoint=False)
    y0 = ys.astype(int); x0 = xs.astype(int)
    fy = ys - y0; fx = xs - x0
    fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
    a = lat[y0][:, x0]; b = lat[y0][:, x0 + 1]; c = lat[y0 + 1][:, x0]; d = lat[y0 + 1][:, x0 + 1]
    fx = fx[None, :]; fy = fy[:, None]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def sample(f, x, y):
    """Bilinear sample of field f[y, x] at float coordinates (clamped)."""
    x = np.clip(x, 0, W - 1.001); y = np.clip(y, 0, H - 1.001)
    x0 = x.astype(int); y0 = y.astype(int)
    fx = x - x0; fy = y - y0
    return ((f[y0, x0] * (1 - fx) + f[y0, x0 + 1] * fx) * (1 - fy)
            + (f[y0 + 1, x0] * (1 - fx) + f[y0 + 1, x0 + 1] * fx) * fy)


def ddx(f):
    g = np.zeros_like(f); g[:, 1:-1] = (f[:, 2:] - f[:, :-2]) * 0.5; return g


def ddy(f):
    g = np.zeros_like(f); g[1:-1] = (f[2:] - f[:-2]) * 0.5; return g


def project(u, v):
    div = ddx(u) + ddy(v)
    p = np.zeros_like(u)
    for _ in range(JACOBI):
        q = np.zeros_like(p)
        q[1:-1, 1:-1] = (p[1:-1, 2:] + p[1:-1, :-2] + p[2:, 1:-1] + p[:-2, 1:-1] - div[1:-1, 1:-1]) * 0.25
        q[-1] = 0                                   # open top
        q[0] = q[1]; q[:, 0] = q[:, 1]; q[:, -1] = q[:, -2]
        p = q
    u -= ddx(p); v -= ddy(p)
    u[:, 0] = u[:, -1] = 0; v[0] = np.maximum(v[0], 0)


def simulate():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = np.zeros((H, W), np.float32); v = np.zeros((H, W), np.float32); T = np.zeros((H, W), np.float32)
    total = WARMUP + (LOOP + FADE) * STEP
    # fuel along the bed over time: noise (time, x) - patches switch on and off, drift sideways a little
    feed = value_noise((total, W), (total // 9, 14), rng)
    feed = np.clip((feed - 0.4) * 2.8, 0, 1)
    # lumps: the top of the paper bed, per column
    r0, r1 = BED_ROWS
    lump = (r0 + (r1 - r0) * value_noise((1, W), (1, 9), rng)[0]).astype(int)
    # soft band under each lump top (no boxes): fades in over 3 cells below the top, out again 8 cells down
    d = lump[None, :] - np.arange(H)[:, None]
    ss = lambda e0, e1, x: np.clip((x - e0) / (e1 - e0), 0, 1) ** 2 * (3 - 2 * np.clip((x - e0) / (e1 - e0), 0, 1))
    feed_rows = (ss(-1, 3, d) * ss(9, 4, d)).astype(np.float32)
    bed = np.zeros(W, np.float32)
    lo, hi = int(BED[0] * W), int(BED[1] * W)
    edge = np.linspace(0, np.pi, hi - lo)
    bed[lo:hi] = np.sin(edge) ** 0.6
    # slow turbulence: a smooth random force field, replaced every few dozen steps
    turb = [value_noise((H, W), (6, 3), rng) - 0.5 for _ in range(2)]
    frames = []
    for step in range(total):
        # feed heat + an upward push at the bed
        src = feed_rows * (feed[step] * bed)[None, :]
        T = np.maximum(T, src * 1.3)
        v = np.maximum(v, src * 1.2)
        # forces: buoyancy, vorticity confinement, turbulence
        v += BUOYANCY * T
        w = ddx(v) - ddy(u)
        aw = np.abs(w)
        nx, ny = ddx(aw), ddy(aw)
        nl = np.sqrt(nx * nx + ny * ny) + 1e-5
        u += VORTICITY * (ny / nl) * w
        v += VORTICITY * (-nx / nl) * w
        if step % 40 == 0:
            turb = [value_noise((H, W), (6, 3), rng) - 0.5 for _ in range(2)]
        u += 0.06 * turb[0] * (T > 0.02)
        v += 0.03 * turb[1] * (T > 0.02)
        u *= DRAG; v *= DRAG
        project(u, v)
        # advect (semi-Lagrangian)
        bx, by = xx - u, yy - v
        u, v, T = sample(u, bx, by), sample(v, bx, by), sample(T, bx, by)
        T = np.maximum(T * COOL_MUL - COOL, 0)
        T[-2:] = 0
        if step >= WARMUP and (step - WARMUP) % STEP == 0:
            frames.append(T[::-1].copy())        # top row first
    return frames


def simulate_smoke():
    """Smoke column: hot gas from a narrow source carries a passive smoke density up; returns density frames."""
    r = np.random.default_rng(SEED + 101)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = np.zeros((H, W), np.float32); v = np.zeros((H, W), np.float32)
    T = np.zeros((H, W), np.float32); S = np.zeros((H, W), np.float32)
    total = WARMUP * 2 + (LOOP + FADE) * STEP
    # puffs: the source switches parts on and off over time
    feed = np.clip((value_noise((total, W), (total // 7, 9), r) - 0.3) * 2.0, 0, 1)
    src_x = np.zeros(W, np.float32)
    lo, hi = int(0.36 * W), int(0.64 * W)
    src_x[lo:hi] = np.sin(np.linspace(0, np.pi, hi - lo)) ** 0.8
    rows = slice(2, 12)
    turb = [value_noise((H, W), (8, 4), r) - 0.5 for _ in range(2)]
    frames = []
    for step in range(total):
        f = feed[step] * src_x
        T[rows] = np.maximum(T[rows], f[None, :] * 1.2)
        S[rows] = np.maximum(S[rows], f[None, :])
        v[rows] = np.maximum(v[rows], f[None, :] * 2.0)      # the hot gas leaves the flames fast
        v += 0.06 * T
        w = ddx(v) - ddy(u)
        aw = np.abs(w)
        nx, ny = ddx(aw), ddy(aw)
        nl = np.sqrt(nx * nx + ny * ny) + 1e-5
        u += 0.22 * (ny / nl) * w
        v += 0.22 * (-nx / nl) * w
        if step % 30 == 0:
            turb = [value_noise((H, W), (8, 4), r) - 0.5 for _ in range(2)]
        u += 0.09 * turb[0] * (S > 0.01)
        v += 0.03 * turb[1] * (S > 0.01)
        u *= 0.99; v *= 0.99
        project(u, v)
        bx, by = xx - u, yy - v
        u, v, T, S = sample(u, bx, by), sample(v, bx, by), sample(T, bx, by), sample(S, bx, by)
        T = np.maximum(T * 0.997 - 0.001, 0)
        S = np.maximum(S * 0.988 - 0.001, 0)                  # thins out on its way up
        S[-3:] = 0; T[-3:] = 0
        if step >= WARMUP * 2 and (step - WARMUP * 2) % STEP == 0:
            frames.append(S[::-1].copy())
    return frames


def pack_smoke(frames):
    frames = [resample(f, FRAME_H, FRAME_W) for f in frames]
    loop = [frames[i] * ((i + 0.5) / FADE) + frames[i + LOOP] * (1 - (i + 0.5) / FADE) if i < FADE else frames[i]
            for i in range(LOOP)]
    stack = np.stack(loop)
    scale = np.percentile(stack[stack > 0.01], 99.0)
    print(f"[fire] smoke 99% = {scale:.3f}")
    atlas = np.zeros((ROWS * FRAME_H, COLS * FRAME_W, 4), np.float32); atlas[..., 3] = 1
    preview = np.zeros_like(atlas); preview[..., 3] = 1
    bg = np.array((0.55, 0.5, 0.45), np.float32)                      # tile-ish background
    for i, f in enumerate(loop):
        d = np.clip(f / scale, 0, 1)
        g = np.clip(blur(d, 5) * 1.2, 0, 1)
        y, x = (i // COLS) * FRAME_H, (i % COLS) * FRAME_W
        atlas[y:y + FRAME_H, x:x + FRAME_W, 0] = d
        atlas[y:y + FRAME_H, x:x + FRAME_W, 1] = g
        a = np.clip(d * 0.75, 0, 1)[..., None]
        preview[y:y + FRAME_H, x:x + FRAME_W, :3] = bg * (1 - a) + np.array((0.25, 0.24, 0.23), np.float32) * a
    save(OUT_SMOKE, atlas)
    save(os.path.join(WORK, "preview_smoke.png"), preview)
    print(f"[fire] smoke atlas -> {OUT_SMOKE}")


def resample(a, h, w):
    ys = np.linspace(0, a.shape[0] - 1, h); xs = np.linspace(0, a.shape[1] - 1, w)
    y0 = np.floor(ys).astype(int); x0 = np.floor(xs).astype(int)
    y1 = np.minimum(y0 + 1, a.shape[0] - 1); x1 = np.minimum(x0 + 1, a.shape[1] - 1)
    fy = (ys - y0)[:, None]; fx = (xs - x0)[None, :]
    return (a[y0][:, x0] * (1 - fx) + a[y0][:, x1] * fx) * (1 - fy) + (a[y1][:, x0] * (1 - fx) + a[y1][:, x1] * fx) * fy


def blur(a, r):
    """Separable box blur, three passes (~gaussian)."""
    for _ in range(3):
        for axis in (0, 1):
            pad = [(r + 1, r) if i == axis else (0, 0) for i in range(2)]
            c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
            n = c.shape[axis]
            a = (np.take(c, range(2 * r + 1, n), axis=axis) - np.take(c, range(0, n - 2 * r - 1), axis=axis)) / (2 * r + 1)
    return a


def crop(frames):
    """One box for all frames: the bed centred at the bottom, frame aspect."""
    # width: the bed plus a margin each side (flames lean out); height from the frame aspect
    w = int((BED[1] - BED[0]) * W * 1.5)
    h = w * FRAME_H // FRAME_W
    bottom = H - (BED_ROWS[0] - 4 - FOOT)
    top = bottom - h
    x0 = (W - w) // 2
    reach = (np.stack(frames)[:, :top] > 0.1).any(axis=(1, 2)).mean()
    print(f"[fire] frames reaching above the crop: {reach * 100:.0f}%")
    print(f"[fire] crop rows {top}..{bottom}, cols {x0}..{x0 + w}")
    out = []
    for f in frames:
        c = np.zeros((h, w), np.float32)
        xs0, xs1 = max(0, x0), min(W, x0 + w)
        c[:, xs0 - x0:xs1 - x0] = f[top:bottom, xs0:xs1]
        out.append(resample(c, FRAME_H, FRAME_W))
    return out


def save(path, rgba):
    """rgba: (h, w, 4) float 0..1, top row first."""
    h, w = rgba.shape[:2]
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels[:] = rgba[::-1].astype(np.float32).ravel()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def shade(v, g):
    """Preview: the banding the runtime shader does."""
    col = np.zeros(v.shape + (3,), np.float32)
    for t, c in BANDS:
        m = np.clip((v - t) / 0.03 + 0.5, 0, 1)[..., None]
        col = col * (1 - m) + np.array(c, np.float32) * m
    glow = (g * 0.35)[..., None] * np.array((0.9, 0.25, 0.05), np.float32)
    return np.clip(col + glow * (1 - np.clip((v - BANDS[0][0]) / 0.03 + 0.5, 0, 1))[..., None], 0, 1)


def pack(frames):
    frames = crop(frames)
    loop = []
    for i in range(LOOP):
        if i < FADE:
            w = (i + 0.5) / FADE
            loop.append(frames[i] * w + frames[i + LOOP] * (1 - w))
        else:
            loop.append(frames[i])
    stack = np.stack(loop)
    scale = np.percentile(stack[stack > 0.02], 99.0)
    print(f"[fire] heat 99% = {scale:.3f}")
    atlas = np.zeros((ROWS * FRAME_H, COLS * FRAME_W, 4), np.float32)
    atlas[..., 3] = 1
    preview = np.zeros((ROWS * FRAME_H, COLS * FRAME_W, 4), np.float32)
    preview[..., 3] = 1
    for i, f in enumerate(loop):
        v = np.clip(f / scale, 0, 1)
        g = np.clip(blur(v, 7) * 1.4, 0, 1)
        y, x = (i // COLS) * FRAME_H, (i % COLS) * FRAME_W
        atlas[y:y + FRAME_H, x:x + FRAME_W, 0] = v
        atlas[y:y + FRAME_H, x:x + FRAME_W, 1] = g
        preview[y:y + FRAME_H, x:x + FRAME_W, :3] = shade(v, g)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    save(OUT, atlas)
    save(os.path.join(WORK, "preview.png"), preview)
    print(f"[fire] atlas -> {OUT}")


pack(simulate())
pack_smoke(simulate_smoke())
