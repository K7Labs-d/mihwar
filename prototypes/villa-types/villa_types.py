"""Four villa types, one per plot type of a subdivision plan, built on the parts of build.py (walls, windows, materials, planting, light).
usage: blender -b -P villa_types.py -- OUTDIR MODE KIND:SHOT[,KIND:SHOT...]     (or, with the bpy Python module:  python villa_types.py OUTDIR MODE ...)
  MODE: preview | final | ultra      KIND: inner | corner | main | compact      SHOT: street | aerial | orbit (a turntable video)
Frame per plot: X along the front property line (to the right when facing the plot from the street), Y from the front line into the plot, Z up."""
import importlib.util, math, os, sys, time
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
OUT, MODE, JOBS = ARGS[0], ARGS[1], ([j for j in ARGS[2].split(',') if j] if len(ARGS) > 2 else [])
_here = os.path.dirname(os.path.abspath(__file__))
sys.argv = ['build.py', '--', OUT, 'lib']
spec = importlib.util.spec_from_file_location('build', os.path.join(_here, 'build.py')); b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
b.MODE = 'preview' if MODE == 'preview' else 'final'
import bpy
from mathutils import Vector
bt, wall, window, rnd = b.bt, b.wall, b.window, b.rnd
ZG, ZF, ZR, ZP, T = b.ZG, b.ZF, b.ZR, b.ZP, b.T

# ------------------------------------------------------------------ generic parts
def block(x0, x1, y0, y1, lo='stone', hi='plaster', ops=None, skip=(), floors=2):
    """a rectangular volume, one or two floors, with openings per side: ops['S0'] = ground floor of the street side (y = y0), 'N1' = first floor at y = y1 ..."""
    ops = ops or {}
    bt('stone').box(x0 + 0.004, x1 - 0.004, y0 + 0.004, y1 - 0.004, 0, ZG - 0.002)
    top = ZP if floors == 2 else ZF + 0.6
    levels = [(ZG, ZF - 0.3, lo, '0')] + ([(ZF - 0.3, top, hi, '1')] if floors == 2 else [(ZF - 0.3, top, hi, '1')])
    for z0, z1, mat, f in levels:
        if 'S' not in skip: wall('x', y0, x0, x1, z0, z1, +1, mat, ops.get('S' + f, ()))
        if 'N' not in skip: wall('x', y1, x0, x1, z0, z1, -1, mat, ops.get('N' + f, ()))
        if 'W' not in skip: wall('y', x0, y0 + T, y1 - T, z0, z1, +1, mat, ops.get('W' + f, ()))
        if 'E' not in skip: wall('y', x1, y0 + T, y1 - T, z0, z1, -1, mat, ops.get('E' + f, ()))
    bt('floor').box(x0 + T, x1 - T, y0 + T, y1 - T, ZG - 0.02, ZG + 0.02)
    if floors == 2:
        bt('plaster').box(x0 + 0.012, x1 - 0.012, y0 + 0.012, y1 - 0.012, ZF - 0.3, ZF); bt('floor').box(x0 + T, x1 - T, y0 + T, y1 - T, ZF, ZF + 0.02)
        bt('concrete').box(x0 + T, x1 - T, y0 + T, y1 - T, ZR - 0.25, ZR)
    else: bt('concrete').box(x0 + T, x1 - T, y0 + T, y1 - T, ZF - 0.3, ZF)

def bwall(axis, c, a, b_, inward, mat='plaster', H=3.0):
    wall(axis, c, a, b_, 0, H, inward, mat, t=0.25)
    if axis == 'x': bt('dark').box(a, b_, c - 0.03 * inward, c + 0.28 * inward, H, H + 0.06)
    else: bt('dark').box(c - 0.03 * inward, c + 0.28 * inward, a, b_, H, H + 0.06)

def ped_gate(axis, c, a, b_, out):   # a timber door in a dark portal; `out` = the street side (-1 / +1)
    if axis == 'x':
        bt('dark').box(a, a + 0.12, c + 0.35 * out, c - 0.1 * out, 0, 3.06); bt('dark').box(b_ - 0.12, b_, c + 0.35 * out, c - 0.1 * out, 0, 3.06)
        bt('dark').box(a, b_, c + 0.35 * out, c - 0.1 * out, 2.55, 2.7); bt('wood').box(a + 0.12, b_ - 0.12, c - 0.1 * out, c - 0.15 * out, 0.05, 2.55)
    else:
        bt('dark').box(c + 0.35 * out, c - 0.1 * out, a, a + 0.12, 0, 3.06); bt('dark').box(c + 0.35 * out, c - 0.1 * out, b_ - 0.12, b_, 0, 3.06)
        bt('dark').box(c + 0.35 * out, c - 0.1 * out, a, b_, 2.55, 2.7); bt('wood').box(c - 0.1 * out, c - 0.15 * out, a + 0.12, b_ - 0.12, 0.05, 2.55)

def car_gate(axis, c, a, b_, out):   # horizontal timber slats on a dark frame
    z = 0.12
    while z < 2.75:
        if axis == 'x': bt('wood').box(a + 0.1, b_ - 0.1, c - 0.08 * out, c - 0.12 * out, z, z + 0.11)
        else: bt('wood').box(c - 0.08 * out, c - 0.12 * out, a + 0.1, b_ - 0.1, z, z + 0.11)
        z += 0.14
    for s in (a, b_ - 0.1):
        if axis == 'x': bt('dark').box(s, s + 0.1, c, c - 0.25 * out, 0, 3.06)
        else: bt('dark').box(c, c - 0.25 * out, s, s + 0.1, 0, 3.06)

def street_x(y_line, width, x0, x1, side=-1, median=0.0):
    """a street along X whose near edge is the property line y = y_line; side = -1: the street lies at y < y_line"""
    sw = 2.0 if width < 20 else 3.0; road = (width - 2 * sw - median) / (2 if median else 1)
    def Y(a, c): return (y_line + side * a, y_line + side * c)
    bt('paver').box(x0, x1, *Y(0, sw), 0.0, 0.15); bt('curb').box(x0, x1, *Y(sw, sw + 0.15), 0.0, 0.16)
    if median:
        bt('asphalt').box(x0, x1, *Y(sw + 0.15, sw + road), -0.05, 0.01)
        bt('curb').box(x0, x1, *Y(sw + road, sw + road + median), 0.0, 0.2); bt('soil').box(x0, x1, *Y(sw + road + 0.2, sw + road + median - 0.2), 0.2, 0.22)
        bt('asphalt').box(x0, x1, *Y(sw + road + median, sw + 2 * road + median - 0.15), -0.05, 0.01)
    else: bt('asphalt').box(x0, x1, *Y(sw + 0.15, width - sw - 0.15), -0.05, 0.01)
    bt('curb').box(x0, x1, *Y(width - sw - 0.15, width - sw), 0.0, 0.16); bt('paver').box(x0, x1, *Y(width - sw, width), 0.0, 0.15)
    return sw, road

def street_y(x_line, width, y0, y1):   # a street along Y at x > x_line
    sw = 2.0
    bt('paver').box(x_line, x_line + sw, y0, y1, 0.0, 0.15); bt('curb').box(x_line + sw, x_line + sw + 0.15, y0, y1, 0.0, 0.16)
    bt('asphalt').box(x_line + sw + 0.15, x_line + width - sw - 0.15, y0, y1, -0.049, 0.011)
    bt('curb').box(x_line + width - sw - 0.15, x_line + width - sw, y0, y1, 0.0, 0.16); bt('paver').box(x_line + width - sw, x_line + width, y0, y1, 0.0, 0.15)

def neighbour(a, b_, c, d, h=8.3, wall_h=3.0, pad=2.0):
    N = bt('neighbour')
    N.box(a + pad, b_ - pad, c + pad, d - pad, 0, h - 0.9)
    for (p, q, r, s) in ((a + pad, b_ - pad, c + pad, c + pad + 0.25), (a + pad, b_ - pad, d - pad - 0.25, d - pad), (a + pad, a + pad + 0.25, c + pad, d - pad), (b_ - pad - 0.25, b_ - pad, c + pad, d - pad)):
        N.box(p, q, r, s, h - 0.9, h)
    mx, my = (a + b_) / 2, (c + d) / 2; N.box(mx - 2, mx + 2, my - 1.5, my + 1.5, h - 0.9, h + 1.8)
    for (p, q, r, s) in ((a, b_, c, c + 0.25), (a, a + 0.25, c, d), (b_ - 0.25, b_, c, d)): N.box(p, q, r, s, 0, wall_h)

def pool(x0, x1, y0, y1, deck=1.2, dx0=None, dx1=None, dy0=None, dy1=None):
    dx0 = x0 - deck if dx0 is None else dx0; dx1 = x1 + deck if dx1 is None else dx1; dy0 = y0 - deck if dy0 is None else dy0; dy1 = y1 + deck if dy1 is None else dy1
    for (a, b_, c, d) in ((dx0, x0, dy0, dy1), (x1, dx1, dy0, dy1), (x0, x1, dy0, y0), (x0, x1, y1, dy1)): bt('deck').box(a, b_, c, d, 0.0, 0.1)
    bt('pool').box(x0, x1, y0, y1, -1.5, -1.45)
    for (a, b_, c, d) in ((x0 - 0.05, x0, y0, y1), (x1, x1 + 0.05, y0, y1), (x0, x1, y0 - 0.05, y0), (x0, x1, y1, y1 + 0.05)): bt('pool').box(a, b_, c, d, -1.5, 0.1)
    bt('water').box(x0, x1, y0, y1, -1.44, -0.02)

def ground_paving(x0, x1, y0, y1, holes=()):
    """paving over the plot, cut around rectangles `holes` (lawn beds, pool decks) so no two surfaces share a plane"""
    xs = sorted({x0, x1, *[h[0] for h in holes], *[h[1] for h in holes]}); ys = sorted({y0, y1, *[h[2] for h in holes], *[h[3] for h in holes]})
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            cx, cy = (xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2
            if x0 <= cx <= x1 and y0 <= cy <= y1 and not any(h[0] <= cx <= h[1] and h[2] <= cy <= h[3] for h in holes):
                bt('paver').box(xs[i], xs[i + 1], ys[j], ys[j + 1], -0.05, 0.03)

def lawn(x0, x1, y0, y1):
    bt('soil').box(x0, x1, y0, y1, 0.0, 0.06); b.grass(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, 0.06, 2400 if MODE == 'preview' else 5200)

def roof_items(x0, x1, y0, y1):   # a dark stair room with a pergola beside it, and AC units behind the parapet
    bt('dark').box(x0, x0 + 4.6, y0, y0 + 4.2, ZR, ZR + 2.7); bt('concrete').box(x0 - 0.25, x0 + 4.85, y0 - 0.25, y0 + 4.45, ZR + 2.7, ZR + 2.82)
    for i in range(10): bt('dark').box(x0 + 5.6 + i * 0.32, x0 + 5.68 + i * 0.32, y0 + 0.2, y0 + 4.0, ZR + 2.3, ZR + 2.42)
    for (x, y) in ((x0 + 5.5, y0 + 0.1), (x0 + 8.6, y0 + 0.1), (x0 + 5.5, y0 + 4.0), (x0 + 8.6, y0 + 4.0)): bt('dark').box(x, x + 0.1, y, y + 0.1, ZR, ZR + 2.42)
    for (x, y) in ((x1 - 2.4, y1 - 1.6), (x1 - 3.7, y1 - 1.6)): bt('unit').box(x, x + 1.0, y, y + 0.8, ZR, ZR + 0.7)

def capture(fn, dx, dy):
    """run a builder written for another origin, and move what it added by (dx, dy)"""
    before = {k: len(v.v) for k, v in b.B.items()}
    fn()
    for k, bb in b.B.items():
        s = before.get(k, 0); bb.v[s:] = [(x + dx, y + dy, z) for (x, y, z) in bb.v[s:]]

# ------------------------------------------------------------------ type 1: interior plot, one frontage (20.5 x 32.4 m on a 15 m street)
INNER = dict(W=20.5, D=32.4, street=15)
def build_inner():
    W, D = INNER['W'], INNER['D']; L, R = -W / 2, W / 2; dy = 6.0
    capture(b.build_villa, 0, dy)                                  # the villa of the first study, 6 m behind the front line
    # plot
    bwall('y', L, 0, D, +1); bwall('y', R, 0, D, -1); bwall('x', D, L, R, -1)
    bwall('x', 0, L, -2.3, +1); bwall('x', 0, -0.7, 1.5, +1, 'stone'); bwall('x', 0, 8.5, R, +1)
    ped_gate('x', 0, -2.3, -0.7, -1); car_gate('x', 0, 1.5, 8.5, -1); bt('lamp').box(-0.25, 0.35, -0.012, 0, 1.75, 1.95)
    bt('dark').box(2.0, R - 0.25, 0.3, 5.6, 2.85, 2.97); bt('wood').box(2.05, R - 0.3, 0.35, 5.55, 2.82, 2.85)   # car port in the front setback
    for y in (0.5, 5.3): bt('dark').box(2.1, 2.2, y, y + 0.1, 0.05, 2.85)
    holes = [(L + 0.25, -2.6, 0.25, 4.6), (-7.6, 7.6, 27.3, 32.15)]
    ground_paving(L + 0.25, R - 0.25, 0.25, D - 0.25, holes)
    bt('drive').box(1.2, R - 0.25, 0.25, dy, 0.03, 0.05)
    for i in range(4): bt('slab').box(-2.1, -0.9, 0.5 + i * 1.2, 1.35 + i * 1.2, 0.03, 0.07)
    lawn(L + 0.25, -2.6, 0.25, 4.6)
    pool(-5.6, 5.6, 28.4, 31.2, dx0=-7.6, dx1=7.6, dy0=27.3, dy1=32.15)
    # planting
    b.palm(-8.6, 2.3, 6.8, 0.25); b.palm(-6.6, 3.7, 6.0, -0.3); b.palm(8.9, 31.0, 6.2, -0.2)
    b.hedge(L + 0.3, L + 0.8, 0.4, 26.0, 0.0, 1.8); b.hedge(R - 0.8, R - 0.3, 7.0, 26.0, 0.0, 1.8)
    b.tree(-4.2, 2.0, 3.6, 1.5); b.shrub(-3.4, 4.0, 0.45); b.shrub(-9.3, 0.9, 0.5)
    for x in (-6.0, 4.5): bt('soil').box(x - 0.6, x + 0.6, -1.7, -0.5, 0.15, 0.16); b.tree(x, -1.1, 3.3, 1.25)
    street_x(0, INNER['street'], -60, 60)
    for (a, b_, c, d) in ((L - 20.5, L, 0, D), (R, R + 20.5, 0, D), (L - 20.5, L, D, D + 30), (L, R, D, D + 30), (R, R + 20.5, D, D + 30), (-36, -13, -45, -15), (-12, 12, -45, -15), (13, 36, -45, -15)):
        neighbour(a, b_, c, d)
    bt('ground').box(-300, 300, -300, 300, -0.3, -0.06)

# ------------------------------------------------------------------ type 2: corner plot, two frontages (29 x 28.4 m; 15 m street in front, 8 m street on the right)
CORNER = dict(W=29.0, D=28.4, street=15, side=8)
def build_corner():
    W, D = CORNER['W'], CORNER['D']; L, R = -W / 2, W / 2
    # an L of two wings around a private garden at the back-left, away from both streets
    fx0, fx1, fy0, fy1 = -12.5, 11.0, 4.0, 14.0      # front wing, along the main frontage
    sx0, sx1, sy0, sy1 = 2.0, 11.0, 14.0, 26.4        # side wing, along the side street
    block(fx0, fx1, fy0, fy1, 'stone', 'plaster', {
        'S0': [(-11.6, -6.4, ZG, 3.75, 'win', 1.75), (-4.4, -1.2, 2.8, 3.45, 'win', 1.6)],
        'S1': [(-11.0, -9.6, 5.0, 7.9), (-7.6, -6.2, 5.0, 7.9), (-4.2, -2.8, 5.0, 7.9)],
        'N0': [(-11.5, -3.0, ZG, 3.75, 'win', 2.1)], 'N1': [(-11.0, -3.6, 5.4, 7.6, 'win', 1.85)],
        'W0': [(6.5, 11.5, ZG, 3.75, 'win', 1.65)], 'W1': [(7.0, 11.0, 5.2, 7.6, 'win', 2.0)],
        'E0': [(10.2, 11.8, ZG, 3.6, 'door'), (11.8, 12.6, ZG, 3.6, 'win', 2)],
    }, skip=('N',) if False else ())
    block(sx0, sx1, sy0, sy1, 'stone', 'plaster', {
        'W0': [(15.0, 24.8, ZG, 3.75, 'win', 1.95)], 'W1': [(15.4, 19.4, 5.0, 7.7, 'win', 2.0), (21.2, 24.6, 5.0, 7.7, 'win', 1.7)],
        'E0': [(16.5, 18.0, 1.6, 3.3), (21.0, 22.5, 1.6, 3.3)], 'E1': [(16.0, 17.2, 5.0, 7.8), (19.0, 20.2, 5.0, 7.8), (22.0, 23.2, 5.0, 7.8)],
        'N0': [(4.0, 9.0, 1.2, 3.3, 'win', 1.7)], 'N1': [(4.0, 9.0, 5.2, 7.5, 'win', 1.7)],
    }, skip=('S',))
    # the corner: a first-floor box that projects over both streets, glazed round the corner, with timber fins on the side street
    cx0, cx1, cy0, cy1 = 4.4, 12.6, 2.4, 9.6
    bt('plaster').box(cx0, cx1, cy0, cy1, ZF - 0.3, ZF); bt('wood').box(cx0 + 0.05, cx1 - 0.05, cy0 + 0.05, fy0, ZF - 0.33, ZF - 0.3); bt('wood').box(fx1, cx1 - 0.05, fy0, cy1 - 0.05, ZF - 0.33, ZF - 0.3)
    bt('plaster').box(cx0, cx1, cy0, cy1, ZR - 0.05, ZP)                                        # a deep white roof edge
    wall('y', cx0, cy0, fy0, ZF, ZR - 0.05, +1, 'plaster'); wall('x', cy1, fx1, cx1, ZF, ZR - 0.05, -1, 'plaster')
    for (a, b_) in ((cx0 + 0.3, cx1 - 0.35),): window('x', cy0 + 0.15, a, b_, ZF + 0.05, ZR - 0.15, 1.8)
    window('y', cx1 - 0.15, cy0 + 0.35, cy1 - 0.3, ZF + 0.05, ZR - 0.15, 1.8)
    bt('dark').box(cx1 - 0.18, cx1 + 0.05, cy0 - 0.05, cy0 + 0.18, ZF - 0.3, ZP)                  # a slim dark corner post
    x = cy0 + 0.6
    while x < cy1 - 0.4: bt('wood').box(cx1 + 0.08, cx1 + 0.3, x, x + 0.07, ZF, ZR - 0.05); x += 0.32
    bt('dark').box(fx1 + 0.02, fx1 + 1.6, 9.8, 13.4, 3.8, 3.94)                                  # entrance canopy on the side street
    for i in range(3): bt('stone').box(fx1 + 0.2 + i * 0.35, fx1 + 1.6, 10.3, 12.9, 0, 0.15 * (3 - i))
    roof_items(-9.0, 2.0, 6.5, 13.0); roof_items(4.0, 9.0, 18.0, 25.0)
    for (a, b_, z0, z1) in ((-11.6, -1.2, ZG - 0.05, ZG + 0.02),): pass
    # a stone fin closing the front wing on the left, and a timber screen in front of the stair glazing
    bt('stone').box(fx0 - 0.4, fx0, fy0 - 1.0, fy1 - 2.0, 0, ZP + 0.3)
    # interior hints
    for z0 in (ZG, ZF):
        bt('inner').box(-6.2, -6.08, fy0 + T, fy1 - T, z0, z0 + 3.4); bt('inner').box(2.0, 2.12, fy0 + T, fy1 - T, z0, z0 + 3.4)
    bt('sofa').box(-11.2, -7.2, 6.0, 7.0, ZG, ZG + 0.42); bt('sofa').box(-11.2, -7.2, 6.9, 7.15, ZG, ZG + 0.85); bt('wood').box(-10.0, -8.4, 4.9, 5.6, ZG + 0.25, ZG + 0.32)
    bt('curtain').box(-11.4, -10.0, fy0 + 0.33, fy0 + 0.34, ZG + 0.05, 3.7); bt('curtain').box(cx0 + 0.4, cx0 + 1.6, cy0 + 0.33, cy0 + 0.34, ZF + 0.1, ZR - 0.2)
    # plot: walls on both streets, entrance and car gate on the quieter side street
    bwall('y', L, 0, D, +1); bwall('x', D, L, R, -1)
    bwall('x', 0, L, R - 3.0, +1); bwall('x', 0, R - 3.0, R, +1, 'stone')                       # the corner itself in stone
    bwall('y', R, 0, 9.6, -1, 'stone'); bwall('y', R, 11.4, 18.6, -1); bwall('y', R, 25.6, D, -1)
    ped_gate('y', R, 9.6, 11.4, +1); car_gate('y', R, 18.6, 25.6, +1); bt('lamp').box(R + 0.0, R + 0.012, 12.0, 12.6, 1.75, 1.95)
    bt('dark').box(fx1 + 0.3, R - 0.25, 16.0, 26.2, 2.85, 2.97); bt('wood').box(fx1 + 0.35, R - 0.3, 16.05, 26.15, 2.82, 2.85)   # car port along the side street
    for y in (16.2, 26.0): bt('dark').box(fx1 + 0.4, fx1 + 0.5, y - 0.1, y, 0.05, 2.85)
    holes = [(L + 0.25, fx1, 0.25, 3.6), (-12.0, 1.6, 14.4, 27.9)]
    ground_paving(L + 0.25, R - 0.25, 0.25, D - 0.25, holes)
    bt('drive').box(fx1 + 0.3, R - 0.25, 14.4, D - 0.25, 0.03, 0.05)
    lawn(L + 0.25, fx1, 0.25, 3.6)
    lawn(-12.0, 1.6, 14.4, 17.0); pool(-9.6, -1.4, 18.6, 22.2, dx0=-12.0, dx1=1.6, dy0=17.0, dy1=27.9)
    # planting: palms on the corner, a garden of trees behind the L
    b.palm(R - 1.6, 1.4, 7.2, -0.2); b.palm(R - 3.2, 2.4, 6.2, 0.3); b.palm(-11.6, 2.2, 6.6, 0.2); b.palm(-11.2, 26.6, 6.8, -0.2)
    b.hedge(L + 0.3, fx1 - 0.4, 0.4, 1.1, 0.0, 1.3); b.hedge(L + 0.3, L + 0.8, 4.0, 27.9, 0.0, 2.0)
    b.tree(-6.0, 1.9, 3.4, 1.4); b.tree(0.4, 26.4, 3.8, 1.7); b.tree(-4.8, 26.6, 3.4, 1.4)
    b.shrub(-2.4, 2.4, 0.45); b.shrub(4.0, 2.6, 0.5); b.shrub(-0.4, 16.0, 0.5)
    for x in (-9.0, -1.5, 6.0): bt('soil').box(x - 0.6, x + 0.6, -1.7, -0.5, 0.15, 0.16); b.tree(x, -1.1, 3.3, 1.25)
    for y in (5.0, 14.0): bt('soil').box(R + 0.5, R + 1.7, y - 0.6, y + 0.6, 0.15, 0.16); b.tree(R + 1.1, y, 3.2, 1.2)
    street_x(0, CORNER['street'], -60, R, -1); street_y(R, CORNER['side'], -CORNER['street'], 60)
    bt('asphalt').box(R + 2.15, R + CORNER['side'] - 2.15, -CORNER['street'] + 2.15, -2.15, -0.05, 0.012)
    for (a, b_, c, d) in ((L - 20.5, L, 0, D), (L - 20.5, L, D, D + 30), (L, R, D, D + 30), (-40, -14, -45, -15), (-13, 14, -45, -15),
                          (R + 8, R + 36, 0, 30), (R + 8, R + 36, 31, 60), (R + 8, R + 36, -45, -15)):
        neighbour(a, b_, c, d)
    bt('ground').box(-300, 300, -300, 300, -0.3, -0.06)

# ------------------------------------------------------------------ type 3: main-street plot (20 x 32 m on a 30 m road with a median)
MAIN = dict(W=20.0, D=32.0, street=30)
def build_main():
    W, D = MAIN['W'], MAIN['D']; L, R = -W / 2, W / 2
    x0, x1, y0, y1 = -8.0, 8.0, 6.0, 26.0; qx0, qx1, qy0, qy1 = -2.5, 2.5, 13.0, 19.0   # the house wraps a courtyard open to the sky
    # four wings around the courtyard; the shared faces are left open so the roof reads as one
    block(x0, x1, y0, qy0, 'stone', 'stone', {
        'S0': [(-6.6, -6.0, 1.0, 3.75), (-4.6, -4.0, 1.0, 3.75), (3.0, 3.6, 1.0, 3.75), (5.0, 5.6, 1.0, 3.75), (-1.2, 1.2, ZG, 3.9, 'door')],
        'S1': [(-7.6, 7.6, 4.95, 8.0, 'win', 1.9)],
        'N0': [(qx0 + 0.2, qx1 - 0.2, ZG, 3.75, 'win', 1.6)], 'N1': [(qx0 + 0.2, qx1 - 0.2, 5.0, 7.7, 'win', 1.6)],
        'W0': [(8.0, 11.0, 1.4, 3.4)], 'E0': [(8.0, 11.0, 1.4, 3.4)],
    })
    block(x0, x1, qy1, y1, 'stone', 'plaster', {
        'N0': [(-7.4, -0.6, ZG, 3.75, 'win', 2.2), (0.6, 7.4, ZG, 3.75, 'win', 2.2)], 'N1': [(-6.6, -2.6, 5.0, 7.7, 'win', 2.0), (2.6, 6.6, 5.0, 7.7, 'win', 2.0)],
        'S0': [(qx0 + 0.2, qx1 - 0.2, ZG, 3.75, 'win', 1.6)], 'S1': [(qx0 + 0.2, qx1 - 0.2, 5.0, 7.7, 'win', 1.6)],
        'W1': [(21.0, 23.6, 5.2, 7.6)], 'E1': [(21.0, 23.6, 5.2, 7.6)],
    })
    block(x0, qx0, qy0, qy1, 'stone', 'plaster', {'E0': [(13.4, 18.6, ZG, 3.75, 'win', 1.7)], 'E1': [(13.4, 18.6, 5.0, 7.7, 'win', 1.7)], 'W1': [(14.6, 17.4, 5.4, 7.4)]}, skip=('S', 'N'))
    block(qx1, x1, qy0, qy1, 'stone', 'plaster', {'W0': [(13.4, 18.6, ZG, 3.75, 'win', 1.7)], 'W1': [(13.4, 18.6, 5.0, 7.7, 'win', 1.7)], 'E1': [(14.6, 17.4, 5.4, 7.4)]}, skip=('S', 'N'))
    lawn(qx0 + T, qx1 - T, qy0 + T, qy1 - T); b.tree(0.0, 16.0, 4.6, 1.5)                          # an olive-like tree in the courtyard
    # the road side: bronze fins before the first-floor glazing, a tall timber portal at the door
    x = x0 + 0.15
    while x < x1 - 0.1: bt('bronze').box(x, x + 0.06, y0 - 0.5, y0 - 0.2, ZF - 0.3, ZP - 0.15); x += 0.22
    bt('bronze').box(x0, x1, y0 - 0.5, y0, ZP - 0.15, ZP); bt('bronze').box(x0, x1, y0 - 0.5, y0, ZF - 0.42, ZF - 0.3)
    bt('wood').box(-1.6, 1.6, y0 - 0.9, y0 - 0.1, 3.9, 4.15); bt('dark').box(-1.75, -1.6, y0 - 0.9, y0, 0, 4.15); bt('dark').box(1.6, 1.75, y0 - 0.9, y0, 0, 4.15)
    for i in range(3): bt('stone').box(-1.6, 1.6, y0 - 2.0 + i * 0.4, y0, 0, 0.15 * (i + 1))
    roof_items(-7.0, 7.4, 21.0, 25.4)
    for z0 in (ZG, ZF): bt('inner').box(x0 + T, qx0, 9.4, 9.52, z0, z0 + 3.4); bt('inner').box(qx1, x1 - T, 9.4, 9.52, z0, z0 + 3.4)
    bt('curtain').box(-7.2, -5.8, y0 + 0.33, y0 + 0.34, ZF + 0.1, 7.9); bt('curtain').box(3.2, 4.6, y0 + 0.33, y0 + 0.34, ZF + 0.1, 7.9)
    bt('sofa').box(-7.0, -3.0, 21.0, 22.0, ZG, ZG + 0.42); bt('sofa').box(-7.0, -3.0, 20.0, 20.25, ZG, ZG + 0.85)
    # plot: a higher front wall in stone for privacy from the road, a green buffer inside it
    bwall('y', L, 0, D, +1); bwall('y', R, 0, D, -1); bwall('x', D, L, R, -1)
    bwall('x', 0, L, -2.0, +1, 'stone', 3.4); bwall('x', 0, -0.6, 2.6, +1, 'stone', 3.4); bwall('x', 0, 9.4, R, +1, 'stone', 3.4)
    ped_gate('x', 0, -2.0, -0.6, -1); car_gate('x', 0, 2.6, 9.4, -1); bt('lamp').box(0.2, 0.8, -0.012, 0, 1.75, 1.95)
    bt('dark').box(2.9, R - 0.25, 0.3, 5.7, 2.85, 2.97); bt('wood').box(2.95, R - 0.3, 0.35, 5.65, 2.82, 2.85)
    for y in (0.5, 5.4): bt('dark').box(3.0, 3.1, y, y + 0.1, 0.05, 2.85)
    holes = [(L + 0.25, -2.6, 0.25, 4.6), (-7.4, 7.4, 27.0, 31.75)]
    ground_paving(L + 0.25, R - 0.25, 0.25, D - 0.25, holes)
    bt('drive').box(2.6, R - 0.25, 0.25, y0, 0.03, 0.05)
    for i in range(3): bt('slab').box(-1.9, -0.7, 0.5 + i * 1.2, 1.35 + i * 1.2, 0.03, 0.07)
    lawn(L + 0.25, -2.6, 0.25, 4.6); pool(-5.6, 5.6, 28.0, 30.7, dx0=-7.4, dx1=7.4, dy0=27.0, dy1=31.75)
    for x in (-9.0, -6.6, -4.2): b.tree(x, 2.4, 3.8, 1.3)                                          # the green buffer against the road
    b.hedge(L + 0.3, -2.8, 0.4, 0.9, 0.0, 2.2); b.hedge(L + 0.3, L + 0.8, 6.0, 31.5, 0.0, 2.0); b.hedge(R - 0.8, R - 0.3, 7.0, 31.5, 0.0, 2.0)
    b.palm(-8.8, 30.6, 6.4, 0.2); b.palm(8.8, 30.8, 6.0, -0.3)
    sw, road = street_x(0, MAIN['street'], -80, 80, -1, median=3.0)
    for x in (-36, -24, -12, 0, 12, 24, 36): b.palm(x, -(sw + road + 1.5), 7.0 + 0.6 * math.sin(x), 0.0)   # palms on the median
    for x in (-7.0, 6.5): bt('soil').box(x - 0.7, x + 0.7, -2.4, -0.6, 0.15, 0.16); b.tree(x, -1.5, 3.6, 1.35)
    for (a, b_, c, d) in ((L - 20, L, 0, D), (R, R + 20, 0, D), (L - 20, L, D, D + 30), (L, R, D, D + 30), (R, R + 20, D, D + 30), (-44, -14, -64, -32), (-12, 14, -64, -32), (16, 44, -64, -32)):
        neighbour(a, b_, c, d, h=8.6)
    bt('ground').box(-300, 300, -300, 300, -0.3, -0.06)

# ------------------------------------------------------------------ type 4: small plot (19.5 x 16.7 m): a compact two-storey house
COMPACT = dict(W=19.5, D=16.7, street=15)
def build_compact():
    W, D = COMPACT['W'], COMPACT['D']; L, R = -W / 2, W / 2
    x0, x1, y0, y1 = -7.75, 7.75, 3.0, 13.7
    block(x0, x1, y0, y1, 'stone', 'plaster', {
        'S0': [(-7.0, -2.6, ZG, 3.75, 'win', 1.5), (-1.6, -0.2, ZG, 3.6, 'door'), (1.2, 6.6, 2.75, 3.4, 'win', 1.8)],
        'S1': [(-6.8, -2.5, 5.1, 7.7, 'win', 2.15), (1.7, 6.7, ZF + 0.02, 7.6, 'win', 1.7)],
        'N0': [(-6.5, -1.0, ZG, 3.75, 'win', 1.85), (1.5, 6.5, 1.2, 3.3, 'win', 1.7)], 'N1': [(-6.0, -3.0, 5.2, 7.6, 'win', 1.5), (3.0, 6.0, 5.2, 7.6, 'win', 1.5)],
        'W1': [(6.0, 10.5, 5.4, 7.4, 'win', 1.5)], 'E1': [(7.0, 9.5, 5.4, 7.4)], 'W0': [(6.5, 9.5, 1.4, 3.3, 'win', 1.5)],
    })
    # left: a deep dark frame round the picture window; middle: timber fins over the door; right: a white portal with a glass balcony
    for (a, b_, z0, z1) in ((-6.92, -2.38, 4.98, 5.1), (-6.92, -2.38, 7.7, 7.82)): bt('dark').box(a, b_, y0 - 0.35, y0 + 0.05, z0, z1)
    for a in (-6.92, -2.5): bt('dark').box(a, a + 0.12, y0 - 0.35, y0 + 0.05, 4.98, 7.82)
    x = -1.9
    while x < 0.2: bt('wood').box(x, x + 0.06, y0 - 0.3, y0 - 0.06, 3.94, 8.9); x += 0.24
    bt('dark').box(-2.2, 0.5, y0 - 1.0, y0, 3.8, 3.94)
    for i in range(3): bt('stone').box(-1.9, 0.2, y0 - 1.3 + i * 0.35, y0, 0, 0.15 * (i + 1))
    bt('plaster').box(0.9, x1, y0 - 0.9, y0 - 0.002, ZR - 0.1, ZP - 0.004); bt('plaster').box(x1 - 0.3, x1 - 0.004, y0 - 0.9, y0 - 0.002, ZF - 0.3, ZR - 0.1)
    bt('plaster').box(0.9, 1.2, y0 - 0.9, y0 - 0.002, ZF - 0.3, ZR - 0.1); bt('concrete').box(1.2, x1 - 0.3, y0 - 0.9, y0 - 0.002, ZF - 0.3, ZF); bt('wood').box(1.2, x1 - 0.3, y0 - 0.85, y0 - 0.01, ZR - 0.13, ZR - 0.1)
    bt('glass').box(1.25, x1 - 0.35, y0 - 0.84, y0 - 0.82, ZF + 0.03, ZF + 1.1); bt('frame').box(1.25, x1 - 0.35, y0 - 0.86, y0 - 0.8, ZF + 1.1, ZF + 1.14)
    roof_items(-6.5, 7.2, 5.6, 12.9)
    for z0 in (ZG, ZF): bt('inner').box(0.6, 0.72, y0 + T, y1 - T, z0, z0 + 3.4)
    bt('sofa').box(-6.8, -3.2, 6.0, 7.0, ZG, ZG + 0.42); bt('sofa').box(-6.8, -3.2, 6.9, 7.15, ZG, ZG + 0.85); bt('curtain').box(-6.9, -5.6, y0 + 0.33, y0 + 0.34, ZG + 0.05, 3.7)
    # plot: car port parallel to the street in the front setback, a lawn in front and a garden strip behind
    bwall('y', L, 0, D, +1); bwall('y', R, 0, D, -1); bwall('x', D, L, R, -1)
    bwall('x', 0, L, -2.3, +1); bwall('x', 0, -0.9, 1.2, +1, 'stone'); bwall('x', 0, 8.6, R, +1)
    ped_gate('x', 0, -2.3, -0.9, -1); car_gate('x', 0, 1.2, 8.6, -1); bt('lamp').box(-0.2, 0.4, -0.012, 0, 1.75, 1.95)
    bt('dark').box(1.4, R - 0.25, 0.3, 2.85, 2.85, 2.97); bt('wood').box(1.45, R - 0.3, 0.35, 2.8, 2.82, 2.85)
    for xx in (1.5, R - 0.45): bt('dark').box(xx, xx + 0.1, 0.35, 0.45, 0.05, 2.85)
    holes = [(L + 0.25, -2.4, 0.25, 2.6), (-7.5, 7.5, 14.3, 16.45)]
    ground_paving(L + 0.25, R - 0.25, 0.25, D - 0.25, holes)
    bt('drive').box(1.0, R - 0.25, 0.25, y0, 0.03, 0.05)
    for i in range(2): bt('slab').box(-2.0, -1.0, 0.5 + i * 1.1, 1.3 + i * 1.1, 0.03, 0.07)
    lawn(L + 0.25, -2.4, 0.25, 2.6); lawn(-7.5, 7.5, 14.3, 16.45)
    b.tree(-6.6, 1.4, 3.3, 1.2); b.palm(-8.4, 15.3, 5.8, 0.2); b.tree(6.0, 15.3, 3.2, 1.15); b.shrub(-3.4, 1.6, 0.4)
    b.hedge(L + 0.3, L + 0.75, 3.0, 14.0, 0.0, 1.8); b.hedge(-7.4, 7.4, D - 0.75, D - 0.3, 0.0, 1.6)
    for x in (-6.0, 4.5): bt('soil').box(x - 0.6, x + 0.6, -1.7, -0.5, 0.15, 0.16); b.tree(x, -1.1, 3.3, 1.25)
    street_x(0, COMPACT['street'], -60, 60)
    for (a, b_, c, d) in ((L - 19.5, L, 0, D), (R, R + 19.5, 0, D), (L - 19.5, L, D, D + 17), (L, R, D, D + 17), (R, R + 19.5, D, D + 17), (-34, -12, -45, -15), (-11, 11, -45, -15), (12, 34, -45, -15)):
        neighbour(a, b_, c, d, pad=1.8)
    bt('ground').box(-300, 300, -300, 300, -0.3, -0.06)

BUILD = {'inner': build_inner, 'corner': build_corner, 'main': build_main, 'compact': build_compact}
CAMS = {   # kind:shot -> (position, target, lens); street cameras stand on the far sidewalk, clear of the neighbours
    'inner:street': ((-7.5, -13.8, 5.4), (0.5, 13.0, 4.6), 22), 'inner:aerial': ((-31.0, -27.0, 30.0), (0.0, 15.0, 2.0), 36),
    'corner:street': ((20.6, -13.0, 6.0), (0.5, 12.0, 4.6), 20), 'corner:aerial': ((34.0, -30.0, 33.0), (0.0, 14.0, 2.0), 34),
    'compact:street': ((-7.5, -13.8, 5.2), (0.0, 7.5, 4.5), 21), 'compact:aerial': ((-25.0, -23.0, 25.0), (0.0, 8.0, 2.0), 36),
    'main:street': ((-6.0, -25.0, 5.6), (0.0, 14.0, 4.8), 28), 'main:aerial': ((-32.0, -30.0, 34.0), (0.0, 16.0, 2.0), 36),
}

def assemble(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    b.B.clear(); b.rnd.seed(7)
    BUILD[kind]()
    M = b.build_materials(False)
    m, nt, bs = b.nodes_of('bronze'); bs.inputs['Base Color'].default_value = (0.32, 0.2, 0.11, 1); bs.inputs['Metallic'].default_value = 0.9; bs.inputs['Roughness'].default_value = 0.38; M['bronze'] = m
    col = bpy.context.scene.collection
    for name, bb in b.B.items():
        me = bpy.data.meshes.new(name); me.from_pydata(bb.v, [], bb.f); me.update()
        ob = bpy.data.objects.new(name, me); col.objects.link(ob); ob.data.materials.append(M.get(name) or M['plaster'])

ORBIT = {   # kind: (centre x, y, z, radius, camera height): a full turn above the neighbours' roofs
    'inner': (0.0, 16.0, 3.5, 40.0, 17.0), 'corner': (0.0, 14.0, 3.5, 42.0, 18.0), 'main': (0.0, 16.0, 3.5, 40.0, 17.0), 'compact': (0.0, 8.5, 3.5, 30.0, 14.0),
}
ORBIT_PROFILE = {'preview': (640, 400, 16, 24), 'final': (1920, 1080, 96, 144), 'ultra': (2560, 1440, 192, 240)}   # width, height, samples, frames (24 per second)

def render(job):
    kind, shot = job.split(':')
    assemble(kind); b.lighting(False)
    sc = bpy.context.scene; cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.sensor_width = 36; cam.data.clip_end = 2000
    final = b.setup_render(sc, MODE, -0.35)
    if shot == 'orbit':   # a turntable: the camera circles the villa once
        cx, cy_, cz, R, H = ORBIT[kind]; w, h, spp, frames = ORBIT_PROFILE.get(MODE, ORBIT_PROFILE['preview'])
        pivot = bpy.data.objects.new('pivot', None); pivot.location = (cx, cy_, cz); sc.collection.objects.link(pivot)
        cam.parent = pivot; cam.location = (0, -R, H - cz); cam.rotation_euler = Vector((0, R, cz - H)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 30
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
        sc.frame_start, sc.frame_end = 1, frames; sc.render.fps = 24
        pivot.rotation_euler = (0, 0, 0); pivot.keyframe_insert('rotation_euler', frame=1)
        pivot.rotation_euler = (0, 0, 2 * math.pi); pivot.keyframe_insert('rotation_euler', frame=frames + 1)
        sc.render.resolution_x, sc.render.resolution_y = w, h; sc.cycles.samples = spp; sc.cycles.adaptive_threshold = 0.03
        if hasattr(sc.render.image_settings, 'media_type'): sc.render.image_settings.media_type = 'VIDEO'
        sc.render.image_settings.file_format = 'FFMPEG'; sc.render.ffmpeg.format = 'MPEG4'; sc.render.ffmpeg.codec = 'H264'; sc.render.ffmpeg.constant_rate_factor = 'HIGH'
        sc.render.filepath = f'{OUT}/{kind}-orbit{"" if final else "-pv"}.mp4'
        bpy.ops.render.render(animation=True); return
    pos, tgt, lens = CAMS[job]
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens
    sc.render.filepath = f'{OUT}/{kind}-{shot}{"" if final else "-pv"}'
    bpy.ops.render.render(write_still=True)

for j in JOBS:
    t = time.time(); render(j); print('RENDERED', j, round(time.time() - t), 's', flush=True)
