"""Export the three villa types as plain boxes per material (no Blender file needed by the page): villa, car port, pool, lawn beds, paving; plus tree, palm and hedge positions.
usage: blender -b -P export_types.py -- OUT.json      (or, with the bpy Python module:  python export_types.py OUT.json)"""
import importlib.util, json, os, sys
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
out = ARGS[0]; here = os.path.dirname(os.path.abspath(__file__))
sys.argv = ['villa_types.py', '--', here, 'preview']
spec = importlib.util.spec_from_file_location('vt', os.path.join(here, 'villa_types.py')); vt = importlib.util.module_from_spec(spec); spec.loader.exec_module(vt)
b = vt.b
class Rec(b.Batch):
    def __init__(self): super().__init__(); self.boxes = []
    def box(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1)); self.boxes.append([x0, x1, y0, y1, z0, z1])
    def face(self, pts): pass
    def cyl(self, *a, **k): pass
b.Batch = Rec
plants = {}
def rec(kind): return lambda *a, **k: plants.setdefault(kind, []).append([round(float(v), 2) for v in a[:7]])
b.palm, b.tree, b.shrub, b.hedge = rec('palm'), rec('tree'), rec('shrub'), rec('hedge'); b.grass = lambda *a, **k: None
for name in ('bwall', 'ped_gate', 'car_gate', 'neighbour', 'street_y'): setattr(vt, name, lambda *a, **k: None)
vt.street_x = lambda *a, **k: (2.0, 5.0)
def capture(fn, dx, dy):
    before = {k: len(v.boxes) for k, v in b.B.items()}; fn()
    for k, bb in b.B.items():
        for q in bb.boxes[before.get(k, 0):]: q[2] += dy; q[3] += dy; q[0] += dx; q[1] += dx
vt.capture = capture
SKIP = {'neighbour', 'ground', 'asphalt', 'curb', 'lamp', 'sofa', 'curtain', 'inner', 'floor'}
res = {}
for kind, dims in (('inner', vt.INNER), ('corner', vt.CORNER), ('main', vt.MAIN), ('compact', vt.COMPACT)):
    b.B.clear(); plants.clear(); vt.BUILD[kind]()
    W, D = dims['W'], dims['D']; inside = lambda x, y: -W / 2 - 0.3 <= x <= W / 2 + 0.3 and 0.05 <= y <= D + 0.3
    boxes = {}
    for name, bb in b.B.items():
        if name in SKIP: continue
        keep = [[round(v, 3) for v in q] for q in bb.boxes if inside((q[0] + q[1]) / 2, (q[2] + q[3]) / 2)]
        if keep: boxes[name] = keep
    # the built footprint: walls of the house itself
    hs = [q for n in ('stone', 'plaster') for q in boxes.get(n, []) if q[5] > 3.5]
    fp = [min(q[0] for q in hs), max(q[1] for q in hs), min(q[2] for q in hs), max(q[3] for q in hs)]
    P = {k: [v for v in vs if (k == 'hedge' and inside((v[0] + v[1]) / 2, (v[2] + v[3]) / 2)) or (k != 'hedge' and inside(v[0], v[1]))] for k, vs in plants.items()}
    res[kind] = {'W': W, 'D': D, 'fp': [round(v, 2) for v in fp], 'boxes': boxes, 'plants': P}
    print(kind, 'boxes', sum(len(v) for v in boxes.values()), {k: len(v) for k, v in boxes.items()}, '| plants', {k: len(v) for k, v in P.items()}, '| footprint', res[kind]['fp'])
json.dump(res, open(out, 'w'), separators=(',', ':'))
