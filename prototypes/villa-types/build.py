"""A modern villa on the real footprint of one building of the plan (16.5 m on the street x 21.85 m deep), built and rendered with Blender (bpy).
usage: blender -b -P build.py -- OUTDIR MODE SHOT[,SHOT...]      (or, with the bpy Python module:  python build.py OUTDIR MODE SHOT[,...])
  MODE: preview | final | ultra | export       SHOT: hero | yard | pool | aerial | dusk | dusk2
The renderer uses a graphics card when Cycles finds one (OptiX, CUDA, HIP, oneAPI or Metal) and the processor otherwise.
Frame: X to the right when facing the villa from the street, Y from the street into the plot, Z up. Units are metres."""
import bpy, bmesh, math, random, sys
from mathutils import Vector

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]   # under Blender, the script's own arguments follow "--"
OUT, MODE, SHOTS = ARGS[0], ARGS[1], ([x for x in ARGS[2].split(',') if x] if len(ARGS) > 2 else [])
rnd = random.Random(7)

# ------------------------------------------------------------------ geometry batches (one mesh per material)
class Batch:
    def __init__(self): self.v, self.f = [], []
    def face(self, pts): k = len(self.v); self.v += [tuple(p) for p in pts]; self.f.append(tuple(range(k, k + len(pts))))
    def box(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        k = len(self.v)
        self.v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)): self.f.append(tuple(k + i for i in q))
    def cyl(self, base, top, r0, r1, seg=18, caps=True):
        b, t = Vector(base), Vector(top); ax = (t - b).normalized()
        u = ax.cross(Vector((0, 0, 1))); u = (u if u.length > 1e-4 else Vector((1, 0, 0))).normalized(); w = ax.cross(u)
        k = len(self.v)
        for i in range(seg):
            a = 2 * math.pi * i / seg; d = u * math.cos(a) + w * math.sin(a)
            self.v += [tuple(b + d * r0), tuple(t + d * r1)]
        for i in range(seg):
            j = (i + 1) % seg; self.f.append((k + 2 * i, k + 2 * j, k + 2 * j + 1, k + 2 * i + 1))
        if caps: self.f.append(tuple(k + 2 * i + 1 for i in range(seg))); self.f.append(tuple(k + 2 * i for i in reversed(range(seg))))
B = {}
def bt(name): return B.setdefault(name, Batch())

# ------------------------------------------------------------------ villa dimensions
X0, X1, Y0, Y1 = -8.25, 8.25, 0.0, 21.85          # the real footprint
ZG, ZF, ZR, ZP = 0.45, 4.45, 8.25, 9.25            # ground floor level, first floor level, roof, parapet top
T = 0.3                                            # wall thickness
PX0, PX1, PY0, PY1 = -15.0, 9.2, -10.5, 23.2       # the plot (a 4% simplification of the real outline)
EX0, EX1, EY = -2.6, 1.4, 1.6                      # entrance bay: recessed over both floors
CX0, CX1, CY0, CY1 = -8.65, -2.2, -1.6, 6.0        # cantilevered first-floor box
TY = 3.2                                           # terrace depth on the first floor

def window(axis, c, a, b, z0, z1, mull=1.35, kind='win'):
    """a framed glazing unit in the plane axis=c ('x': the wall runs along X at y=c), spanning a..b and z0..z1"""
    fr, gl, fd, dp = bt('frame'), bt('glass'), 0.06, 0.1
    def bx(batch, s0, s1, q0, q1, h0, h1):
        if axis == 'x': batch.box(s0, s1, c + q0, c + q1, h0, h1)
        else: batch.box(c + q0, c + q1, s0, s1, h0, h1)
    if kind == 'door':
        bx(bt('wood'), a + 0.04, b - 0.04, -0.035, 0.035, z0, z1 - 0.04)
        bx(fr, a + 0.25, a + 0.31, -0.09, -0.035, z0 + 0.9, z0 + 2.3)   # a long pull handle
        return
    bx(fr, a, b, -dp / 2, dp / 2, z0, z0 + fd); bx(fr, a, b, -dp / 2, dp / 2, z1 - fd, z1)
    bx(fr, a, a + fd, -dp / 2, dp / 2, z0, z1); bx(fr, b - fd, b, -dp / 2, dp / 2, z0, z1)
    n = max(1, round((b - a) / mull))
    for i in range(1, n): m = a + (b - a) * i / n; bx(fr, m - fd / 2, m + fd / 2, -dp / 2, dp / 2, z0, z1)
    bx(gl, a + fd, b - fd, -0.012, 0.012, z0 + fd, z1 - fd)

def wall(axis, c, a, b, z0, z1, inward, mat, ops=(), t=T):
    """an axis-aligned wall with openings. 'x': along X at y=c, from x=a to x=b; `inward` (+1/-1) is the side the thickness goes to"""
    W = bt(mat)
    def bx(s0, s1, h0, h1):
        if s1 - s0 < 1e-4 or h1 - h0 < 1e-4: return
        if axis == 'x': W.box(s0, s1, c, c + inward * t, h0, h1)
        else: W.box(c, c + inward * t, s0, s1, h0, h1)
    a += 0.001; b -= 0.001; cur = a
    for (o0, o1, s, h, *rest) in sorted(ops):
        kind = rest[0] if rest else 'win'; mull = rest[1] if len(rest) > 1 else 1.35
        bx(cur, o0, z0, z1); bx(o0, o1, z0, s); bx(o0, o1, h, z1)
        if kind != 'open': window(axis, c + inward * 0.14, o0, o1, s, h, mull, kind)
        cur = o1
    bx(cur, b, z0, z1)

# ------------------------------------------------------------------ the villa
def build_villa():
    st, pl, dk, wd, cn = 'stone', 'plaster', 'dark', 'wood', 'concrete'
    # plinth and floor slabs
    bt(st).box(X0 + 0.004, X1 - 0.004, Y0 + 0.004, Y1 - 0.004, 0, ZG - 0.002)
    bt('floor').box(X0 + T, X1 - T, Y0 + T, Y1 - T, ZG - 0.02, ZG + 0.02)
    bt(pl).box(X0 + 0.01, X1 - 0.01, EY + 0.01, Y1 - 0.01, ZF - 0.3, ZF); bt('floor').box(X0 + T, X1 - T, TY + T, Y1 - T, ZF, ZF + 0.02)
    # ---- ground floor
    wall('x', Y0, X0, EX0, ZG, ZF - 0.3, +1, st, [(-7.75, -3.1, ZG, 3.75, 'win', 1.55)])                # majlis: floor-to-ceiling glazing
    wall('y', EX0, Y0, EY, ZG, ZP, -1, st)                                                              # entrance bay returns, full height
    wall('y', EX1, Y0, EY, ZG, ZF - 0.3, +1, dk)
    wall('x', EY, EX0, EX1, ZG, ZP, +1, pl, [(-1.45, 0.05, ZG, 3.65, 'door'), (0.05, 0.75, ZG, 3.65, 'win', 2), (-1.45, 0.75, 4.05, 8.6, 'win', 1.1)])
    wall('x', Y0, EX1, X1, ZG, ZF - 0.3, +1, dk, [(2.4, 7.3, 2.75, 3.4, 'win', 1.65)])                  # service side: a dark wall with a slit window
    wall('y', X0, Y0, Y1, ZG, ZF - 0.3, +1, st, [(7.4, 15.4, ZG, 3.55, 'win', 2.0), (17.4, 20.4, 1.3, 3.3, 'win', 1.5)])   # living room opens to the pool
    wall('y', X1, Y0, Y1, ZG, ZF - 0.3, -1, st, [(5.0, 6.4, 1.5, 3.2), (11.0, 12.4, 1.5, 3.2), (16.5, 17.9, 1.5, 3.2)])
    wall('x', Y1, X0, X1, ZG, ZF - 0.3, -1, st, [(-6.0, -3.0, 1.2, 3.3, 'win', 1.5), (2.5, 5.5, 1.2, 3.3, 'win', 1.5)])
    # ---- first floor: white volumes
    wall('y', X0, CY1, Y1, ZF - 0.3, ZP, +1, pl, [(8.0, 9.3, 5.0, 7.7), (11.2, 12.5, 5.0, 7.7), (14.4, 15.7, 5.0, 7.7), (18.0, 19.3, 5.0, 7.7)])
    wall('y', X1, Y0, Y1, ZF - 0.3, ZP, -1, pl, [(8.0, 9.4, 5.4, 7.4), (15.0, 16.4, 5.4, 7.4)])        # the right wall runs to the front as a privacy fin
    wall('x', Y1, X0, X1, ZF - 0.3, ZP, -1, pl, [(-6.2, -3.2, 5.2, 7.5, 'win', 1.5), (2.7, 5.7, 5.2, 7.5, 'win', 1.5)])
    wall('y', EX1, EY, TY, ZF - 0.3, ZP, +1, pl)
    wall('x', TY, EX1, X1 - T, ZF, 7.75, +1, pl, [(1.9, 7.6, ZF + 0.02, 7.45, 'win', 1.9)])             # terrace: sliding glass wall
    bt(pl).box(EX1 + 0.01, X1 - 0.01, TY + 0.002, TY + T - 0.002, 7.75, ZP - 0.002)
    # the cantilevered box
    wall('x', CY0, CX0, CX1, ZF - 0.2, ZP, +1, pl, [(-7.5, -3.35, 5.15, 7.65, 'win', 2.1)])
    wall('y', CX0, CY0, CY1, ZF - 0.2, ZP, +1, pl, [(1.2, 4.2, 5.6, 7.3, 'win', 1.5)])
    wall('y', CX1, CY0, EY, ZF - 0.2, ZP, -1, pl)
    wall('x', CY1, CX0, X0, ZF - 0.2, ZP, -1, pl)
    bt(pl).box(CX0 + 0.01, CX1 - 0.01, CY0 + 0.01, CY1 - 0.01, ZF - 0.2, ZF); bt(wd).box(CX0 + 0.05, CX1 - 0.05, CY0 + 0.05, Y0, ZF - 0.23, ZF - 0.2)   # timber soffit
    bt('floor').box(CX0 + T, CX1 - T, CY0 + T, CY1, ZF, ZF + 0.02)
    # the deep dark frame around the picture window
    for (a, b, z0, z1) in ((-7.62, -3.23, 5.03, 5.15), (-7.62, -3.23, 7.65, 7.77)): bt(dk).box(a, b, CY0 - 0.35, CY0 + 0.05, z0, z1)
    for a in (-7.62, -3.35): bt(dk).box(a, a + 0.12, CY0 - 0.35, CY0 + 0.05, 5.03, 7.77)
    # ---- roof: slab, the canopy over the terrace, the stair room
    bt(cn).box(X0 + T, X1 - T, EY + T, Y1 - T, ZR - 0.25, ZR); bt(cn).box(CX0 + T, CX1 - T, CY0 + T, CY1, ZR - 0.25, ZR)
    bt(pl).box(EX1 + 0.005, X1 - 0.005, Y0 - 0.5, TY + T - 0.005, ZR + 0.35, ZP - 0.004)                                               # floating roof over the terrace, with the fin: a white frame
    bt(wd).box(EX1 + 0.05, X1 - T, Y0 - 0.45, TY, ZR + 0.32, ZR + 0.35)
    bt(pl).box(X1 - T + 0.003, X1 - 0.003, Y0 - 0.5, Y0 + 0.01, ZF - 0.3, ZP - 0.006)
    bt(dk).box(-1.0, 3.6, 12.0, 16.2, ZR, ZR + 2.7); bt(cn).box(-1.25, 3.85, 11.75, 16.45, ZR + 2.7, ZR + 2.82)
    for i in range(10): bt(dk).box(4.6 + i * 0.32, 4.68 + i * 0.32, 12.2, 16.0, ZR + 2.3, ZR + 2.42)   # pergola over the roof terrace
    for (x, y) in ((4.5, 12.1), (7.6, 12.1), (4.5, 16.0), (7.6, 16.0)): bt(dk).box(x, x + 0.1, y, y + 0.1, ZR, ZR + 2.42)
    bt(dk).box(4.5, 7.7, 12.1, 12.2, ZR + 2.2, ZR + 2.32); bt(dk).box(4.5, 7.7, 16.0, 16.1, ZR + 2.2, ZR + 2.32)
    for (x, y) in ((-6.5, 18.5), (-5.2, 18.5)): bt('unit').box(x, x + 1.0, y, y + 0.8, ZR, ZR + 0.7)   # air-conditioning units, hidden behind the parapet
    # terrace floor and glass balustrade
    bt(cn).box(EX1, X1 - T, Y0, TY, ZF - 0.3, ZF); bt('paver').box(EX1 + 0.02, X1 - T, Y0 + 0.02, TY, ZF, ZF + 0.03)
    bt('glass').box(EX1 + 0.05, X1 - T - 0.05, Y0 + 0.06, Y0 + 0.08, ZF + 0.03, ZF + 1.1); bt('frame').box(EX1 + 0.05, X1 - T - 0.05, Y0 + 0.04, Y0 + 0.1, ZF + 1.1, ZF + 1.14)
    # ---- entrance: canopy, vertical timber fins over the stair glazing, steps
    bt(dk).box(EX0 + 0.02, EX1 - 0.02, Y0 - 0.9, EY, 3.8, 3.94)
    x = -1.6
    while x < 0.95: bt(wd).box(x, x + 0.06, EY - 0.34, EY - 0.1, 3.94, 8.9); x += 0.24
    for i in range(3): bt(st).box(EX0 + 0.25, EX1 - 0.25, Y0 - 1.5 + i * 0.4, EY, 0, 0.15 * (i + 1))
    # ---- interior: partitions, a few pieces of furniture, sheer curtains
    for z0, z1 in ((ZG, ZF - 0.3), (ZF, ZR - 0.25)):
        bt('inner').box(EX0 - 0.12, EX0, EY, Y1 - T, z0, z1); bt('inner').box(X0 + T, EX0, 6.6, 6.72, z0, z1); bt('inner').box(X0 + T, EX0, 16.6, 16.72, z0, z1)
        bt('inner').box(EX1, EX1 + 0.12, EY + 3.5, Y1 - T, z0, z1)
    bt('sofa').box(-7.4, -3.4, 4.6, 5.6, ZG, ZG + 0.42); bt('sofa').box(-7.4, -3.4, 5.5, 5.75, ZG, ZG + 0.85); bt('sofa').box(-7.5, -6.6, 2.2, 4.6, ZG, ZG + 0.42)
    bt(wd).box(-5.9, -4.5, 2.6, 3.5, ZG + 0.25, ZG + 0.32)
    bt('sofa').box(-4.2, -3.2, 8.5, 13.5, ZG, ZG + 0.42); bt('sofa').box(-3.45, -3.2, 8.5, 13.5, ZG, ZG + 0.85); bt(wd).box(-6.3, -5.3, 10.0, 12.2, ZG + 0.25, ZG + 0.32)
    for (a, b) in ((-7.75, -6.7), (-4.0, -3.1)): bt('curtain').box(a, b, Y0 + 0.32, Y0 + 0.33, ZG + 0.05, 3.72)
    bt('curtain').box(X0 + 0.32, X0 + 0.33, 7.4, 8.9, ZG + 0.05, 3.5); bt('curtain').box(X0 + 0.32, X0 + 0.33, 13.9, 15.4, ZG + 0.05, 3.5)
    bt('curtain').box(-7.5, -6.4, CY0 + 0.32, CY0 + 0.33, 5.2, 7.6)

# ------------------------------------------------------------------ the plot: walls, gates, paving, pool, car port
def build_site():
    pl, st, dk, wd = 'plaster', 'stone', 'dark', 'wood'
    H = 3.0
    def bwall(axis, c, a, b, inward, mat=pl):
        wall(axis, c, a, b, 0, H, inward, mat, t=0.25)
        if axis == 'x': bt(dk).box(a, b, c - 0.03 * inward, c + 0.28 * inward, H, H + 0.06)
        else: bt(dk).box(c - 0.03 * inward, c + 0.28 * inward, a, b, H, H + 0.06)
    bwall('y', PX0, PY0, PY1, +1); bwall('y', PX1, PY0, PY1, -1); bwall('x', PY1, PX0, PX1, -1)
    bwall('x', PY0, PX0, -2.3, +1); bwall('x', PY0, -0.7, 1.5, +1, st); bwall('x', PY0, 8.5, PX1, +1)
    for (a, b) in ((PX0, -2.3), (8.5, PX1)):
        bt(st).box(a + 0.002, b - 0.002, PY0 - 0.03, PY0, 0.15, 0.75)
        for z in (1.5, 2.25): bt(dk).box(a + 0.002, b - 0.002, PY0 - 0.004, PY0, z, z + 0.025)
    # pedestrian gate in a dark portal, and the sliding car gate of horizontal timber slats
    bt(dk).box(-2.3, -2.18, PY0 - 0.1, PY0 + 0.35, 0, H + 0.06); bt(dk).box(-0.82, -0.7, PY0 - 0.1, PY0 + 0.35, 0, H + 0.06); bt(dk).box(-2.3, -0.7, PY0 - 0.1, PY0 + 0.35, 2.55, 2.7)
    bt(wd).box(-2.18, -0.82, PY0 + 0.1, PY0 + 0.15, 0.05, 2.55)
    bt(dk).box(1.5, 1.6, PY0, PY0 + 0.25, 0, H + 0.06); bt(dk).box(8.4, 8.5, PY0, PY0 + 0.25, 0, H + 0.06)
    z = 0.12
    while z < 2.75: bt(wd).box(1.6, 8.4, PY0 + 0.08, PY0 + 0.12, z, z + 0.11); z += 0.14
    for x in (1.62, 5.0, 8.3): bt(dk).box(x, x + 0.08, PY0 + 0.12, PY0 + 0.17, 0.08, 2.78)
    bt('lamp').box(-0.25, 0.35, PY0 - 0.012, PY0, 1.75, 1.95)                                          # a lit house-number plate
    # ground: yard paving, driveway, lawn bed edge, stepping slabs to the door
    for (a, b, c, d) in ((PX0 + 0.25, PX1 - 0.25, PY0 + 0.25, 3.4), (X0, PX1 - 0.25, 3.4, PY1 - 0.25), (PX0 + 0.25, X0, 19.6, PY1 - 0.25)):   # around the pool deck, not over it
        bt('paver').box(a, b, c, d, -0.05, 0.03)
    bt('drive').box(1.2, PX1 - 0.25, PY0 + 0.25, Y0, 0.03, 0.05)
    for i in range(7): bt('slab').box(-2.1, -0.9, PY0 + 0.7 + i * 1.2, PY0 + 1.55 + i * 1.2, 0.03, 0.07)
    bt('soil').box(PX0 + 0.25, -2.6, PY0 + 0.25, -0.6, 0.03, 0.06)
    bt(dk).box(PX0 + 0.25, -2.5, -0.6, -0.5, 0.0, 0.12); bt(dk).box(-2.6, -2.5, PY0 + 0.25, -0.5, 0.0, 0.12)
    # raised planter along the front wall
    bt(st).box(PX0 + 0.25, -2.9, PY0 + 0.25, PY0 + 1.25, 0, 0.5); bt('soil').box(PX0 + 0.35, -3.0, PY0 + 0.35, PY0 + 1.15, 0.5, 0.52)
    # pool with a travertine deck in the side yard
    px0, px1, py0, py1 = -13.7, -10.3, 6.2, 17.4
    for (a, b, c, d) in ((PX0 + 0.25, px0, 3.4, 19.6), (px1, X0, 3.4, 19.6), (px0, px1, 3.4, py0), (px0, px1, py1, 19.6)): bt('deck').box(a, b, c, d, 0.0, 0.1)
    bt('pool').box(px0, px1, py0, py1, -1.5, -1.45)
    for (a, b, c, d) in ((px0 - 0.05, px0, py0, py1), (px1, px1 + 0.05, py0, py1), (px0, px1, py0 - 0.05, py0), (px0, px1, py1, py1 + 0.05)): bt('pool').box(a, b, c, d, -1.5, 0.1)
    bt('water').box(px0, px1, py0, py1, -1.44, -0.02)
    for y in (8.0, 10.6): bt('sofa').box(-9.8, -9.1, y, y + 2.0, 0.1, 0.38); bt('sofa').box(-9.8, -9.1, y + 1.5, y + 2.0, 0.38, 0.62)   # two loungers
    # car port: a thin dark roof on slim posts, timber underneath
    bt(dk).box(2.0, PX1 - 0.25, -9.4, -3.2, 2.85, 2.97); bt(wd).box(2.05, PX1 - 0.3, -9.35, -3.25, 2.82, 2.85)
    for y in (-9.2, -3.5): bt(dk).box(2.1, 2.2, y, y + 0.1, 0.05, 2.85)
    # the street: sidewalk, curb, asphalt, and the far sidewalk
    bt('paver').box(PX0 - 14, PX1 + 14, PY0 - 2.0, PY0, 0.0, 0.15); bt('curb').box(PX0 - 14, PX1 + 14, PY0 - 2.15, PY0 - 2.0, 0.0, 0.16)
    bt('asphalt').box(PX0 - 14, PX1 + 14, PY0 - 8.0, PY0 - 2.15, -0.05, 0.01)
    bt('curb').box(PX0 - 14, PX1 + 14, PY0 - 8.15, PY0 - 8.0, 0.0, 0.16); bt('paver').box(PX0 - 14, PX1 + 14, PY0 - 10.0, PY0 - 8.15, 0.0, 0.15)
    bt('ground').box(-260, 260, -260, 260, -0.3, -0.06)
    # neighbours, as plain volumes: context only
    for (a, b, c, d, h) in ((-31, -15.6, 1, 22, 8.3), (-31, -15.6, -9, 0.2, 3.0), (9.9, 25, 0.5, 21, 8.6), (9.9, 25, -10.4, 0.2, 3.0), (-13, 8, 24.2, 44, 8.4), (-36, -16, 25, 44, 8.2), (11, 30, 25, 44, 7.9),
                            (-2, 16, -44, -30, 8.6), (20, 36, -44, -30, 8.1), (-52, -34, -44, -30, 8.3)):
        if h < 4: bt('neighbour').box(a, b, c, d, 0, h); continue
        N = bt('neighbour'); N.box(a, b, c, d, 0, h - 0.9); N.box(a, b, c, c + 0.25, h - 0.9, h); N.box(a, b, d - 0.25, d, h - 0.9, h); N.box(a, a + 0.25, c, d, h - 0.9, h); N.box(b - 0.25, b, c, d, h - 0.9, h)
        mx, my = (a + b) / 2, (c + d) / 2; N.box(mx - 2, mx + 2, my - 1.5, my + 1.5, h - 0.9, h + 1.8); bt('unit').box(mx + 3, mx + 4, my, my + 0.8, h - 0.9, h - 0.2)

# ------------------------------------------------------------------ planting
def palm(x, y, h, lean=0.0):
    tr, lf = bt('bark'), bt('palm')
    n = 34; pts = [Vector((x + lean * (i / n) ** 2 * h * 0.12, y, h * i / n)) for i in range(n + 1)]
    for i in range(n):
        r0 = 0.26 - 0.08 * i / n; tr.cyl(pts[i], pts[i + 1] + Vector((0, 0, 0.01)), r0 + 0.012, r0 - 0.004, 16, False)
    top = pts[-1]; tr.cyl(top - Vector((0, 0, 0.5)), top + Vector((0, 0, 0.35)), 0.3, 0.2, 12)
    N = 30
    for k in range(N):
        phi = 2 * math.pi * (k * 0.618 + rnd.random() * 0.05); lvl = k / N
        e0 = math.radians(72 - 96 * lvl + rnd.uniform(-6, 6)); L = 3.0 + 0.9 * math.sin(math.pi * min(1, lvl + 0.25)) + rnd.uniform(-0.2, 0.2); droop = 0.55 + 0.6 * lvl
        dh = Vector((math.cos(phi), math.sin(phi), 0)); perp = Vector((-math.sin(phi), math.cos(phi), 0))
        def rib(t): return top + dh * (L * t * math.cos(e0)) + Vector((0, 0, L * (t * math.sin(e0) - droop * t * t * 0.5) + 0.2))
        M = 34
        for i in range(1, M):
            t = i / M; p = rib(t); along = (rib(min(1, t + 0.02)) - p).normalized()
            ll = 0.62 * math.sin(math.pi * (0.12 + 0.86 * t)) ** 0.7 + 0.05
            for s in (-1, 1):
                tip = p + perp * (s * ll * 0.82) + along * (ll * 0.42) + Vector((0, 0, -ll * (0.38 + 0.2 * rnd.random())))
                lf.face([p - along * 0.035, p + along * 0.035, tip])
        for i in range(M - 1):   # the rib itself
            a, b = rib(i / M), rib((i + 1) / M); lf.face([a - perp * 0.02, a + perp * 0.02, b + perp * 0.015, b - perp * 0.015])

def leaves(name, sampler, n, size):
    """a cloud of small leaf cards: sampler() gives a point and an outward direction"""
    L = bt(name)
    for _ in range(n):
        p, nrm = sampler(); nrm = (nrm + Vector((rnd.uniform(-.7, .7), rnd.uniform(-.7, .7), rnd.uniform(-.5, .7)))).normalized()
        u = nrm.cross(Vector((rnd.random(), rnd.random(), rnd.random() + 0.1))).normalized(); w = nrm.cross(u); s = size * rnd.uniform(0.7, 1.3)
        L.face([p - u * s * 0.5, p + w * s * 0.28, p + u * s * 0.5, p - w * s * 0.28])
def hedge(x0, x1, y0, y1, z0, z1, name='hedge', dens=260):
    bt('twig').box(x0 + 0.06, x1 - 0.06, y0 + 0.06, y1 - 0.06, z0, z1 - 0.06)
    area = 2 * ((x1 - x0) + (y1 - y0)) * (z1 - z0) + (x1 - x0) * (y1 - y0)
    def smp():
        r = rnd.random() * area; top = (x1 - x0) * (y1 - y0)
        if r < top: return Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), z1 + rnd.uniform(-.03, .05))), Vector((0, 0, 1))
        s = rnd.random() * 2 * ((x1 - x0) + (y1 - y0)); z = rnd.uniform(z0, z1)
        if s < (x1 - x0): return Vector((x0 + s, y0, z)), Vector((0, -1, 0))
        s -= (x1 - x0)
        if s < (x1 - x0): return Vector((x0 + s, y1, z)), Vector((0, 1, 0))
        s -= (x1 - x0)
        if s < (y1 - y0): return Vector((x0, y0 + s, z)), Vector((-1, 0, 0))
        return Vector((x1, y0 + s - (y1 - y0), z)), Vector((1, 0, 0))
    leaves(name, smp, int(area * dens * 2.2), 0.07)
def tree(x, y, h, r):
    bt('bark').cyl((x, y, 0), (x + 0.1, y, h * 0.55), 0.17, 0.11, 10, False)
    for a in range(4):
        ang = a * 1.7 + 0.4; bt('bark').cyl((x + 0.1, y, h * 0.5), (x + math.cos(ang) * r * 0.55, y + math.sin(ang) * r * 0.55, h * 0.82), 0.08, 0.03, 8, False)
    c = Vector((x, y, h))
    def smp():
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.75))).normalized(); return c + Vector((d.x * r, d.y * r, d.z * r * 0.72)) * rnd.uniform(0.55, 1.0), d
    leaves('leaf', smp, int(11000 * r * r / 4), 0.11)
def shrub(x, y, r):
    c = Vector((x, y, r * 0.8))
    def smp():
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), abs(rnd.gauss(0, 1)))).normalized(); return c + d * r * rnd.uniform(0.6, 1.0), d
    leaves('hedge', smp, int(6000 * r * r), 0.06)

def grass(x0, x1, y0, y1, z, per_m2):
    G = bt('grass')
    for _ in range(int((x1 - x0) * (y1 - y0) * per_m2)):
        x, y, a = rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(0, math.pi); h = rnd.uniform(0.045, 0.085); w = 0.007
        dx, dy = math.cos(a) * w, math.sin(a) * w; lx, ly = rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03)
        G.face([(x - dx, y - dy, z), (x + dx, y + dy, z), (x + lx, y + ly, z + h)])

def build_planting():
    grass(PX0 + 0.3, -2.65, -9.15, -0.65, 0.06, 5200 if MODE != 'preview' else 2600)
    palm(-13.0, -7.4, 7.6, 0.3); palm(-11.6, -4.3, 6.3, -0.4); palm(-13.3, -1.5, 7.0, 0.2); palm(-12.2, 21.2, 6.6, -0.3)
    hedge(PX0 + 0.3, PX0 + 0.85, -9.2, 3.2, 0.0, 1.7)                              # along the left wall, front yard
    hedge(PX0 + 0.45, -3.1, PY0 + 0.4, PY0 + 1.1, 0.5, 1.15)                       # in the raised planter
    hedge(-8.2, -2.9, -0.45, 0.0, 0.0, 0.55)                                       # a low hedge under the majlis glazing
    hedge(PX0 + 0.3, PX0 + 0.8, 3.6, 19.4, 0.1, 2.3)                               # a green wall behind the pool
    tree(0.5, -6.6, 4.2, 2.0); tree(-12.6, 1.6, 3.4, 1.5)
    for x in (-12.6, -6.2):   # street trees
        bt('soil').box(x - 0.6, x + 0.6, PY0 - 1.7, PY0 - 0.5, 0.15, 0.16); tree(x, PY0 - 1.1, 3.3, 1.25)
    for (x, y, r) in ((-10.2, -1.6, 0.5), (-9.2, -1.5, 0.38), (-12.2, -6.0, 0.55), (-10.4, -8.3, 0.5), (-13.2, 19.0, 0.6), (-9.2, 18.6, 0.5), (0.3, -9.6, 0.45), (-3.3, -9.3, 0.5)): shrub(x, y, r)

# ------------------------------------------------------------------ materials
def nodes_of(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; return m, nt, b
def wall_coords(nt, flat=False):
    """texture coordinates in metres: along the wall (x + y works for both wall directions) and up; `flat` for floors"""
    g = nt.nodes.new('ShaderNodeNewGeometry'); s = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['Position'], s.inputs[0])
    c = nt.nodes.new('ShaderNodeCombineXYZ')
    if flat: nt.links.new(s.outputs['X'], c.inputs['X']); nt.links.new(s.outputs['Y'], c.inputs['Y'])
    else:
        a = nt.nodes.new('ShaderNodeMath'); a.operation = 'ADD'; nt.links.new(s.outputs['X'], a.inputs[0]); nt.links.new(s.outputs['Y'], a.inputs[1])
        nt.links.new(a.outputs[0], c.inputs['X']); nt.links.new(s.outputs['Z'], c.inputs['Y'])
    return c.outputs[0], g.outputs['Position']
def noise(nt, vec, scale, detail=6):
    n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail; nt.links.new(vec, n.inputs['Vector']); return n
def bump(nt, b, height, strength, dist=0.02):
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength; bp.inputs['Distance'].default_value = dist
    nt.links.new(height, bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
def mix(nt, fac, c1, c2):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'
    if hasattr(fac, 'default_value') or hasattr(fac, 'links'): nt.links.new(fac, m.inputs[0])
    else: m.inputs[0].default_value = fac
    for inp, c in ((m.inputs[6], c1), (m.inputs[7], c2)):
        if isinstance(c, tuple): inp.default_value = (*c, 1)
        else: nt.links.new(c, inp)
    return m.outputs[2]
def tiles(nt, vec, w, h, c1, c2, mortar, msize=0.006, offset=0.5):
    t = nt.nodes.new('ShaderNodeTexBrick'); t.offset = offset; t.inputs['Scale'].default_value = 1
    t.inputs['Brick Width'].default_value = w; t.inputs['Row Height'].default_value = h; t.inputs['Mortar Size'].default_value = msize; t.inputs['Mortar Smooth'].default_value = 0.2
    t.inputs['Color1'].default_value = (*c1, 1); t.inputs['Color2'].default_value = (*c2, 1); t.inputs['Mortar'].default_value = (*mortar, 1)
    nt.links.new(vec, t.inputs['Vector']); return t

def build_materials(dusk):
    M = {}
    def simple(name, col, rough=0.6, metal=0.0, **kw):
        m, nt, b = nodes_of(name); b.inputs['Base Color'].default_value = (*col, 1); b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
        for k, v in kw.items(): b.inputs[k].default_value = v
        M[name] = m; return m, nt, b
    # limestone cladding: large honed panels, 1.2 x 0.6 m
    m, nt, b = simple('stone', (0.62, 0.55, 0.44), 0.62); uv, pos = wall_coords(nt)
    t = tiles(nt, uv, 1.2, 0.6, (0.66, 0.58, 0.46), (0.58, 0.51, 0.41), (0.2, 0.18, 0.14), 0.012); n = noise(nt, pos, 3.5, 8); n2 = noise(nt, pos, 60, 3)
    nt.links.new(mix(nt, 0.22, t.outputs['Color'], n.outputs['Color'] if False else mix(nt, n.outputs['Fac'], (0.5, 0.44, 0.35), (0.72, 0.65, 0.53))), b.inputs['Base Color'])
    h = nt.nodes.new('ShaderNodeMath'); h.operation = 'SUBTRACT'; nt.links.new(n2.outputs['Fac'], h.inputs[0]); nt.links.new(t.outputs['Fac'], h.inputs[1]); h.use_clamp = False
    bump(nt, b, h.outputs[0], 0.35, 0.012)
    # white plaster with a fine float finish
    m, nt, b = simple('plaster', (0.83, 0.82, 0.79), 0.78); uv, pos = wall_coords(nt); n = noise(nt, pos, 55, 3); n2 = noise(nt, pos, 1.2, 4)
    nt.links.new(mix(nt, n2.outputs['Fac'], (0.80, 0.79, 0.76), (0.86, 0.85, 0.82)), b.inputs['Base Color']); bump(nt, b, n.outputs['Fac'], 0.05, 0.003)
    M['inner'] = simple('inner', (0.86, 0.85, 0.83), 0.8)[0]
    M['neighbour'] = simple('neighbour', (0.62, 0.6, 0.56), 0.9)[0]
    # dark cladding: basalt-grey panels with fine vertical joints
    m, nt, b = simple('dark', (0.07, 0.07, 0.074), 0.42); uv, pos = wall_coords(nt); t = tiles(nt, uv, 0.9, 30, (0.078, 0.078, 0.082), (0.064, 0.064, 0.068), (0.02, 0.02, 0.02), 0.004, 0)
    nt.links.new(t.outputs['Color'], b.inputs['Base Color']); n = noise(nt, pos, 40, 3); bump(nt, b, n.outputs['Fac'], 0.06, 0.004)
    simple('frame', (0.02, 0.02, 0.022), 0.35, 0.9); simple('unit', (0.6, 0.61, 0.62), 0.5, 0.6); simple('concrete', (0.52, 0.51, 0.49), 0.85)
    # timber: teak-toned boards with grain
    m, nt, b = simple('wood', (0.3, 0.16, 0.07), 0.45); g = nt.nodes.new('ShaderNodeNewGeometry'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (9, 9, 0.6)
    nt.links.new(g.outputs['Position'], mp.inputs['Vector']); n = noise(nt, mp.outputs[0], 5, 9); n.inputs['Distortion'].default_value = 1.6
    nt.links.new(mix(nt, n.outputs['Fac'], (0.2, 0.1, 0.04), (0.42, 0.24, 0.11)), b.inputs['Base Color']); bump(nt, b, n.outputs['Fac'], 0.15, 0.003); b.inputs['Coat Weight'].default_value = 0.15
    # glass: clear, and it lets light through to the rooms
    m, nt, b = nodes_of('glass'); M['glass'] = m; b.inputs['Base Color'].default_value = (0.86, 0.93, 0.95, 1); b.inputs['Roughness'].default_value = 0.0; b.inputs['Transmission Weight'].default_value = 1.0; b.inputs['IOR'].default_value = 1.5
    lp = nt.nodes.new('ShaderNodeLightPath'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.9, 0.95, 0.96, 1); mx = nt.nodes.new('ShaderNodeMixShader')
    out = nt.nodes['Material Output']; nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
    # floors and paving
    m, nt, b = simple('floor', (0.6, 0.55, 0.47), 0.25); uv, pos = wall_coords(nt, True); t = tiles(nt, uv, 1.2, 1.2, (0.66, 0.62, 0.55), (0.62, 0.58, 0.51), (0.4, 0.37, 0.32), 0.003, 0); nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    for name, w, h, c1, c2, mo, ro in (('paver', 0.9, 0.9, (0.47, 0.46, 0.44), (0.42, 0.41, 0.39), (0.2, 0.2, 0.19), 0.8), ('drive', 0.6, 0.3, (0.3, 0.3, 0.3), (0.25, 0.25, 0.25), (0.1, 0.1, 0.1), 0.75),
                                       ('deck', 1.0, 0.5, (0.74, 0.68, 0.57), (0.69, 0.63, 0.52), (0.42, 0.38, 0.31), 0.55), ('slab', 3, 3, (0.56, 0.55, 0.53), (0.56, 0.55, 0.53), (0.3, 0.3, 0.3), 0.8)):
        m, nt, b = simple(name, c1, ro); uv, pos = wall_coords(nt, True); t = tiles(nt, uv, w, h, c1, c2, mo, 0.008); n = noise(nt, pos, 25, 6)
        nt.links.new(mix(nt, 0.18, t.outputs['Color'], mix(nt, n.outputs['Fac'], tuple(c * 0.75 for c in c1), tuple(min(1, c * 1.2) for c in c1))), b.inputs['Base Color'])
        h2 = nt.nodes.new('ShaderNodeMath'); h2.operation = 'SUBTRACT'; nt.links.new(n.outputs['Fac'], h2.inputs[0]); nt.links.new(t.outputs['Fac'], h2.inputs[1]); bump(nt, b, h2.outputs[0], 0.3, 0.008)
    m, nt, b = simple('asphalt', (0.035, 0.035, 0.037), 0.82); g = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, g.outputs['Position'], 220, 3); n2 = noise(nt, g.outputs['Position'], 0.6, 5)
    nt.links.new(mix(nt, n2.outputs['Fac'], (0.028, 0.028, 0.03), (0.055, 0.054, 0.052)), b.inputs['Base Color']); bump(nt, b, n.outputs['Fac'], 0.5, 0.004)
    simple('curb', (0.55, 0.54, 0.52), 0.85)
    m, nt, b = simple('ground', (0.5, 0.42, 0.32), 0.95); g = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, g.outputs['Position'], 0.25, 8); n2 = noise(nt, g.outputs['Position'], 30, 5)
    nt.links.new(mix(nt, n.outputs['Fac'], (0.43, 0.36, 0.27), (0.56, 0.48, 0.37)), b.inputs['Base Color']); bump(nt, b, n2.outputs['Fac'], 0.4, 0.02)
    m, nt, b = simple('soil', (0.12, 0.085, 0.055), 0.95); g = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, g.outputs['Position'], 60, 5); bump(nt, b, n.outputs['Fac'], 0.8, 0.02)
    # pool: mosaic shell and water
    m, nt, b = simple('pool', (0.25, 0.65, 0.78), 0.25); g = nt.nodes.new('ShaderNodeNewGeometry'); t = tiles(nt, g.outputs['Position'], 0.05, 0.05, (0.22, 0.62, 0.76), (0.32, 0.72, 0.84), (0.75, 0.85, 0.88), 0.004, 0); nt.links.new(t.outputs['Color'], b.inputs['Base Color'])
    if dusk: b.inputs['Emission Color'].default_value = (0.1, 0.55, 0.7, 1); b.inputs['Emission Strength'].default_value = 1.6
    m, nt, b = simple('water', (0.7, 0.92, 0.95), 0.02); b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.33
    g = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, g.outputs['Position'], 2.2, 3); bump(nt, b, n.outputs['Fac'], 0.12, 0.05)
    lp = nt.nodes.new('ShaderNodeLightPath'); tr = nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.75, 0.93, 0.95, 1); mx = nt.nodes.new('ShaderNodeMixShader'); out = nt.nodes['Material Output']
    nt.links.new(lp.outputs['Is Shadow Ray'], mx.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(tr.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs['Surface'])
    # soft things
    simple('sofa', (0.2, 0.2, 0.21), 0.9); m, nt, b = simple('curtain', (0.9, 0.89, 0.86), 0.9); b.inputs['Alpha'].default_value = 0.55
    # plants: each leaf card takes its own shade
    for name, c1, c2 in (('palm', (0.03, 0.09, 0.02), (0.09, 0.2, 0.05)), ('leaf', (0.035, 0.1, 0.02), (0.12, 0.24, 0.05)), ('hedge', (0.03, 0.1, 0.02), (0.1, 0.22, 0.045))):
        m, nt, b = simple(name, c1, 0.55); oi = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, oi.outputs['Position'], 7 if name == 'palm' else 23, 2)
        nt.links.new(mix(nt, n.outputs['Fac'], c1, c2), b.inputs['Base Color']); b.inputs['Subsurface Weight'].default_value = 0.0; b.inputs['Sheen Weight'].default_value = 0.2
    simple('twig', (0.015, 0.03, 0.01), 0.9)
    m, nt, b = simple('bark', (0.2, 0.14, 0.09), 0.9); g = nt.nodes.new('ShaderNodeNewGeometry'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (2, 2, 14)
    nt.links.new(g.outputs['Position'], mp.inputs['Vector']); n = noise(nt, mp.outputs[0], 3, 5); nt.links.new(mix(nt, n.outputs['Fac'], (0.1, 0.07, 0.045), (0.3, 0.22, 0.15)), b.inputs['Base Color']); bump(nt, b, n.outputs['Fac'], 0.9, 0.03)
    m, nt, b = simple('grass', (0.05, 0.16, 0.025), 0.6); g = nt.nodes.new('ShaderNodeNewGeometry'); n = noise(nt, g.outputs['Position'], 1.5, 4); nt.links.new(mix(nt, n.outputs['Fac'], (0.035, 0.12, 0.02), (0.1, 0.24, 0.04)), b.inputs['Base Color'])
    m, nt, b = simple('lamp', (1, 0.85, 0.6), 0.5); b.inputs['Emission Color'].default_value = (1, 0.72, 0.42, 1); b.inputs['Emission Strength'].default_value = 14 if dusk else 0.0
    return M

# ------------------------------------------------------------------ scene assembly
def assemble(dusk):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B.clear(); rnd.seed(7)
    build_villa(); build_site(); build_planting()
    if dusk:   # warm light lines: under the cantilever, under the entrance canopy, along the car port, at the foot of the garden wall
        bt('lamp').box(CX0 + 0.3, CX1 - 0.3, CY0 + 0.25, CY0 + 0.29, ZF - 0.235, ZF - 0.23); bt('lamp').box(EX0 + 0.3, EX1 - 0.3, Y0 - 0.4, Y0 - 0.36, 3.795, 3.8)
        bt('lamp').box(2.3, 2.34, -9.0, -3.6, 2.815, 2.82); bt('lamp').box(PX0 + 0.9, PX0 + 0.94, 4.0, 19.0, 0.1, 0.13)
    M = build_materials(dusk)
    col = bpy.context.scene.collection
    for name, bb in B.items():
        me = bpy.data.meshes.new(name); me.from_pydata(bb.v, [], bb.f); me.update()
        ob = bpy.data.objects.new(name, me); col.objects.link(ob); ob.data.materials.append(M.get(name) or M['plaster'])
    # lawn with real blades of grass
    me = bpy.data.meshes.new('lawn'); me.from_pydata([(PX0 + 0.25, -9.2, 0.06), (-2.6, -9.2, 0.06), (-2.6, -0.6, 0.06), (PX0 + 0.25, -0.6, 0.06)], [], [(0, 1, 2, 3)])
    lawn = bpy.data.objects.new('lawn', me); col.objects.link(lawn); lawn.data.materials.append(M['soil'])
    return M

def lighting(dusk):
    sc = bpy.context.scene; w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; nt = w.node_tree
    bg = nt.nodes['Background']; sky = nt.nodes.new('ShaderNodeTexSky')
    kinds = [e.identifier for e in sky.bl_rna.properties['sky_type'].enum_items]
    sky.sky_type = next((k for k in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING') if k in kinds), kinds[-1])
    elev = math.radians(-1.5 if dusk else 24)
    for k, v in (('sun_elevation', max(elev, math.radians(0.5))), ('sun_rotation', math.radians(205)), ('sun_disc', False), ('air_density', 1.0), ('aerosol_density', 1.4 if dusk else 0.9), ('dust_density', 2.0 if dusk else 1.0)):
        if hasattr(sky, k): setattr(sky, k, v)
    nt.links.new(sky.outputs[0], bg.inputs['Color']); bg.inputs['Strength'].default_value = 0.11 if dusk else 0.16
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sc.collection.objects.link(sun)
    d = Vector((0.52, 0.72, -0.46)) if not dusk else Vector((0.75, 0.6, -0.07))    # light travels from the front-left, behind the viewer
    sun.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); sun.data.angle = math.radians(1.2 if not dusk else 4)
    sun.data.energy = 4.6 if not dusk else 0.35; sun.data.color = (1.0, 0.93, 0.82) if not dusk else (1.0, 0.55, 0.3)
    if dusk:
        def area(x, y, z, sx, sy, power, col=(1.0, 0.75, 0.5)):
            L = bpy.data.lights.new('room', 'AREA'); L.shape = 'RECTANGLE'; L.size = sx; L.size_y = sy; L.energy = power; L.color = col
            o = bpy.data.objects.new('room', L); o.location = (x, y, z); sc.collection.objects.link(o)
        area(-5.4, 3.4, ZF - 0.36, 4.5, 5, 260); area(-5.4, 11.5, ZF - 0.36, 4.5, 8, 380); area(-0.6, 4.5, ZR - 0.4, 2.5, 4, 220); area(-5.4, 2.5, ZR - 0.3, 5, 6, 240)
        area(4.8, 7.0, ZR - 0.3, 5.5, 6, 240); area(-5.4, 12, ZR - 0.3, 4.5, 9, 180); area(4.8, 5.0, ZF - 0.36, 5, 6, 90); area(-5.4, 19, ZF - 0.36, 4, 4, 150)
        for (x, y) in ((-13.0, -6.8), (-11.6, -3.7), (-13.3, -0.9), (-12.2, 20.6)):   # palm up-lights
            L = bpy.data.lights.new('up', 'SPOT'); L.energy = 500; L.spot_size = math.radians(55); L.color = (1, 0.8, 0.55); L.shadow_soft_size = 0.05
            o = bpy.data.objects.new('up', L); o.location = (x, y, 0.2); o.rotation_euler = (math.pi, 0, 0); sc.collection.objects.link(o)

CAMS = {   # name: (position, target, focal length mm, dusk)
    'hero':   ((-13.0, -32.5, 7.4), (-1.4, 3.0, 3.6), 35, False),
    'yard':   ((-9.6, -9.0, 1.6), (-2.6, 2.4, 4.3), 20, False),
    'pool':   ((-11.9, 21.0, 1.7), (-9.6, 8.0, 2.4), 18, False),
    'aerial': ((-33.0, -31.0, 31.0), (-3.0, 7.5, 2.0), 38, False),
    'dusk':   ((-9.6, -9.0, 1.6), (-2.6, 2.4, 4.3), 20, True),
    'dusk2':  ((-13.0, -32.5, 7.4), (-1.4, 3.0, 3.6), 35, True),
}
# ------------------------------------------------------------------ render settings, shared by every script here
PROFILES = {   # mode: (width, height, samples, noise threshold)
    'preview': (960, 600, 40, 0.06), 'final': (1920, 1200, 144, 0.02), 'ultra': (3840, 2400, 768, 0.006),
}
def use_gpu(sc):
    """switch Cycles to the first graphics backend that has a device; call it after the factory settings are loaded, which reset preferences"""
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
            try: prefs.compute_device_type = kind
            except Exception: continue
            try: prefs.refresh_devices()
            except Exception: prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in prefs.devices: d.use = d.type == kind
                sc.cycles.device = 'GPU'; return kind + ': ' + ', '.join(d.name for d in devs)
    except Exception as e: print('gpu:', e)
    sc.cycles.device = 'CPU'; return 'CPU'
def setup_render(sc, mode, exposure):
    w, h, spp, thr = PROFILES.get(mode, PROFILES['preview'])
    sc.render.engine = 'CYCLES'; cy = sc.cycles
    print('RENDER DEVICE', use_gpu(sc), flush=True)
    cy.samples = spp; cy.use_adaptive_sampling = True; cy.adaptive_threshold = thr; cy.use_denoising = True
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception as e: print('denoiser:', e)
    cy.max_bounces = 8; cy.diffuse_bounces = 3; cy.glossy_bounces = 4; cy.transmission_bounces = 8; cy.transparent_max_bounces = 12; cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 8
    sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: sc.view_settings.look = look; break
        except Exception: pass
    sc.view_settings.exposure = exposure
    final = mode != 'preview'
    sc.render.image_settings.file_format = 'PNG' if final else 'JPEG'; sc.render.image_settings.quality = 92
    return final

def render(shot):
    pos, tgt, lens, dusk = CAMS[shot]
    assemble(dusk); lighting(dusk)
    sc = bpy.context.scene; cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = pos; cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens; cam.data.sensor_width = 36; cam.data.clip_end = 2000
    cam.data.shift_y = 0.0
    final = setup_render(sc, MODE, 0.45 if dusk else -0.35)
    sc.render.filepath = f'{OUT}/{shot}{"" if final else "-pv"}'
    bpy.ops.render.render(write_still=True)

if MODE == 'export':
    assemble(False); lighting(False)
    bpy.ops.wm.save_as_mainfile(filepath=f'{OUT}/villa.blend')
    for o in list(bpy.data.objects):
        if o.name == 'ground' or o.type == 'LIGHT': bpy.data.objects.remove(o)
    bpy.ops.export_scene.gltf(filepath=f'{OUT}/villa.glb', export_format='GLB', export_apply=True)
    print('exported')
else:
    import time
    for s in SHOTS: t = time.time(); render(s); print('RENDERED', s, round(time.time() - t), 's', flush=True)
