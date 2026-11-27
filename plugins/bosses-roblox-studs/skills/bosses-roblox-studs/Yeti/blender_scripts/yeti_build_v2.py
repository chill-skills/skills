# Yeti boss v2 (run inside Blender via MCP exec). Rebuilds YetiRig's bones and the Yeti mesh.
# Stud blocks only: every box = color + bone (weight 1). Fur is made of strands (thin boxes) so it reads as shaggy.
# Faces -Y, Z up, ~6.3 m tall standing. BOXES records each box for the Roblox exporter.
import bpy, bmesh, math, random
from mathutils import Matrix, Euler, Vector

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)

P = dict(F1='eef6fb', F2='cfe2ef', F3='a3c0d6', F4='7895b0', S1='5a6b82', S2='3d4a5e', S3='2a3344',
         HN='4a4440', H2='716659', CL='15171e', EY='6fe3ff', IC='7fe8ff', MO='3a0d18', GU='7a1f33',
         TE='efe8d4', TG='b24a62')
GLOW = {'EY', 'IC'}

# name, head, tail, parent  (L side = +X)
BONES = [
    ('root', (0, 0, 0), (0, 0, 0.8), None),
    ('hips', (0, 0, 2.5), (0, 0, 3.1), 'root'),
    ('spine', (0, 0, 3.1), (0, -0.1, 3.9), 'hips'),
    ('chest', (0, -0.1, 3.9), (0, -0.2, 4.9), 'spine'),
    ('neck', (0, -0.45, 4.7), (0, -0.8, 5.0), 'chest'),
    ('head', (0, -0.8, 5.0), (0, -0.8, 5.8), 'neck'),
    ('jaw', (0, -1.0, 4.85), (0, -1.6, 4.7), 'head'),
    ('mane', (0, -0.4, 5.6), (0, 0.4, 5.2), 'neck'),
]
for s, sx in (('L', 1), ('R', -1)):
    X = lambda v: (v[0] * sx, v[1], v[2])
    BONES += [
        (f'shoulderfur.{s}', X((1.6, 0, 5.05)), X((2.5, 0, 4.9)), 'chest'),
        (f'upperarm.{s}', X((2.15, 0, 4.55)), X((2.3, 0, 3.1)), 'chest'),
        (f'forearm.{s}', X((2.3, 0, 3.1)), X((2.4, -0.15, 1.65)), f'upperarm.{s}'),
        (f'hand.{s}', X((2.4, -0.15, 1.62)), X((2.45, -0.25, 0.95)), f'forearm.{s}'),
        (f'fingers.{s}', X((2.45, -0.3, 0.9)), X((2.45, -0.6, 0.5)), f'hand.{s}'),
        (f'thigh.{s}', X((0.85, 0, 2.5)), X((0.9, 0, 1.4)), 'hips'),
        (f'shin.{s}', X((0.9, 0, 1.4)), X((0.9, 0.05, 0.4)), f'thigh.{s}'),
        (f'foot.{s}', X((0.9, 0.05, 0.4)), X((0.9, -0.7, 0.15)), f'shin.{s}'),
    ]
BI = {b[0]: i for i, b in enumerate(BONES)}

# ---------------------------------------------------------------- rig
sc = bpy.data.scenes['Scene']
bpy.context.window.scene = sc
rig = bpy.data.objects['YetiRig']
for o in bpy.context.view_layer.objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
arm = rig.data
for eb in list(arm.edit_bones):
    arm.edit_bones.remove(eb)
for n, h, t, p in BONES:
    eb = arm.edit_bones.new(n)
    eb.head, eb.tail = h, t
    if p:
        eb.parent = arm.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')

# ---------------------------------------------------------------- mesh helpers
bm = bmesh.new()
dl = bm.verts.layers.deform.verify()
col = bm.loops.layers.color.new('Col')
uvl = bm.loops.layers.uv.new('UVMap')
DENS = 4.0
BOXES = []
bpy.app.driver_namespace['yeti_boxes'] = BOXES
rnd = random.Random(5)

def box(c, s, k, bone, rot=(0, 0, 0), R=None):
    R = R if R is not None else Euler([math.radians(a) for a in rot]).to_matrix()
    BOXES.append((tuple(c), tuple(s), k, bone, tuple(tuple(r) for r in R)))
    M = Matrix.Translation(c) @ R.to_4x4() @ Matrix.Diagonal((*s, 1))
    vs = set(bmesh.ops.create_cube(bm, size=1.0, matrix=M)['verts'])
    for v in vs:
        v[dl][BI[bone]] = 1.0
    colr = lin(P[k])
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = 1 if k in GLOW else 0
        f.normal_update()
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b = [i for i in range(3) if i != ax]
        for l in f.loops:
            l[col] = colr
            l[uvl].uv = (l.vert.co[a] * DENS, l.vert.co[b] * DENS)

def strand(base, d, L, w, k, bone, along=None, thick=None):
    """fur plate hanging from base along d; its width runs along `along` (row direction) so rows overlap like shingles"""
    d = Vector(d).normalized()
    if along is None:
        R = Vector((0, 0, -1)).rotation_difference(d).to_matrix()
    else:
        z = -d
        x = (Vector(along) - z * Vector(along).dot(z)).normalized()
        y = z.cross(x)
        R = Matrix((x, y, z)).transposed()
    box(Vector(base) + d * (L / 2), (w, thick or w * 0.9, L), k, bone, R=R)

def row(p0, p1, n, d, lens, w, ks, bone, jit=0.15):
    """a row of fur strands from p0 to p1, hanging along d with jittered length/direction"""
    p0, p1 = Vector(p0), Vector(p1)
    along = p1 - p0
    plate = max(along.length / n * 1.3, w)  # overlapping plates, no gaps
    for i in range(n):
        t = (i + 0.5) / n
        L = lens[i % len(lens)] * rnd.uniform(0.88, 1.12)
        dd = Vector(d) + Vector((rnd.uniform(-jit, jit), rnd.uniform(-jit, jit), 0)) * 0.5
        strand(p0.lerp(p1, t), dd, L, plate * rnd.uniform(0.95, 1.1), ks[i % len(ks)], bone,
               along=along if along.length > 1e-6 else None, thick=w * 0.6)

def crystal(base, size, rot, bone):
    """glowing ice crystal with a smaller sibling"""
    box(base, size, 'IC', bone, rot)
    box(Vector(base) + Vector((size[0] * 0.9, 0, -size[2] * 0.2)), (size[0] * 0.6, size[1] * 0.6, size[2] * 0.55), 'IC', bone,
        (rot[0] + 8, rot[1] + 14, rot[2]))

LF = ('F1', 'F2', 'F1', 'F3')
# ================================================================ center body
# hips + fur skirt
box((0, 0.05, 2.8), (2.2, 1.5, 0.75), 'F3', 'hips')
row((-1.0, -0.8, 2.6), (1.0, -0.8, 2.6), 9, (0, -0.25, -1), (0.55, 0.4, 0.7, 0.45, 0.6), 0.22, LF, 'hips')
row((-1.0, 0.82, 2.65), (1.0, 0.82, 2.65), 9, (0, 0.35, -1), (0.7, 0.55, 0.85, 0.6), 0.24, ('F3', 'F4', 'F3', 'F2'), 'hips')
# belly
box((0, 0, 3.5), (2.5, 1.6, 0.9), 'F2', 'spine')
box((0, -0.82, 3.5), (1.3, 0.12, 0.85), 'S1', 'spine')
for z in (3.25, 3.5, 3.75):
    for x in (-0.25, 0.25):
        box((x, -0.89, z), (0.42, 0.05, 0.2), 'S2', 'spine')
row((-1.0, 0.85, 3.9), (1.0, 0.85, 3.9), 8, (0, 0.3, -1), (0.6, 0.8, 0.5, 0.7), 0.24, LF, 'spine')
# chest
box((0, -0.05, 4.3), (3.2, 1.8, 1.0), 'F2', 'chest')
box((0, -1.06, 4.3), (0.05, 0.05, 0.7), 'S3', 'chest')
box((0, 0.2, 4.95), (2.6, 1.5, 0.8), 'F1', 'chest')
box((0, 0.45, 5.3), (1.9, 1.1, 0.5), 'F2', 'chest')
row((-1.25, -0.98, 4.78), (1.25, -0.98, 4.78), 11, (0, -0.35, -1), (0.4, 0.55, 0.35, 0.5), 0.22, LF, 'chest')
row((-1.3, 1.0, 4.75), (1.3, 1.0, 4.75), 11, (0, 0.45, -1), (0.8, 1.1, 0.9, 1.2, 0.75), 0.26, ('F2', 'F3', 'F2', 'F4'), 'chest')
crystal((0, 0.85, 5.6), (0.34, 0.34, 1.5), (-30, 0, 0), 'chest')
crystal((0, 1.05, 4.95), (0.22, 0.22, 0.8), (-55, 0, 0), 'chest')
# neck + mane
box((0, -0.45, 4.85), (1.3, 1.0, 0.6), 'F1', 'neck')
row((-0.7, -0.55, 5.7), (0.7, -0.55, 5.7), 9, (0, 0.9, -0.45), (1.0, 1.25, 0.9, 1.3), 0.28, LF, 'mane')
row((-0.85, -0.2, 5.55), (0.85, -0.2, 5.55), 10, (0, 0.7, -0.85), (1.2, 1.5, 1.1, 1.4), 0.28, ('F2', 'F1', 'F3', 'F1'), 'mane')
row((-0.6, 0.1, 5.35), (0.6, 0.1, 5.35), 7, (0, 0.5, -1), (1.3, 1.6, 1.2), 0.3, ('F1', 'F2'), 'mane')
# head
box((0, -0.85, 5.2), (1.2, 1.05, 0.9), 'F2', 'head')
box((0, -0.75, 5.65), (1.0, 0.9, 0.25), 'F1', 'head')
box((0, -1.37, 5.05), (0.92, 0.12, 0.72), 'S1', 'head')
box((0, -1.52, 4.98), (0.62, 0.3, 0.34), 'S1', 'head')
box((0, -1.69, 5.1), (0.34, 0.1, 0.16), 'S3', 'head')
box((0, -1.56, 4.83), (0.58, 0.24, 0.08), 'GU', 'head')
box((0, -1.45, 4.86), (0.5, 0.25, 0.12), 'MO', 'head')
for x in (-0.11, 0, 0.11):
    box((x, -1.66, 4.76), (0.07, 0.06, 0.12), 'TE', 'head')
# jaw + beard
box((0, -1.3, 4.66), (0.72, 0.6, 0.2), 'S1', 'jaw')
box((0, -1.55, 4.75), (0.55, 0.2, 0.07), 'GU', 'jaw')
box((0, -1.4, 4.73), (0.5, 0.4, 0.04), 'MO', 'jaw')
box((0, -1.42, 4.76), (0.36, 0.4, 0.05), 'TG', 'jaw')
for x in (-0.1, 0.1):
    box((x, -1.64, 4.8), (0.07, 0.06, 0.1), 'TE', 'jaw')
row((-0.45, -1.48, 4.58), (0.45, -1.48, 4.58), 7, (0, -0.15, -1), (0.7, 0.95, 1.15, 1.25, 1.15, 0.95, 0.7), 0.2, ('F1', 'F2'), 'jaw', jit=0.05)
row((-0.5, -1.25, 4.6), (0.5, -1.25, 4.6), 6, (0, -0.05, -1), (0.6, 0.8, 0.9, 0.8), 0.2, ('F2', 'F3'), 'jaw', jit=0.05)

# ================================================================ mirrored parts
def side(sx, s):
    X = lambda v: (v[0] * sx, v[1], v[2])
    D = lambda v: (v[0] * sx, v[1], v[2])
    r = lambda e: (e[0], e[1] * sx, e[2] * sx)
    b = lambda c, sz, k, bone, rot=(0, 0, 0): box(X(c), sz, k, bone.replace('%', s), r(rot))
    rw = lambda p0, p1, n, d, lens, w, ks, bone, jit=0.15: row(X(p0), X(p1), n, D(d), lens, w, ks, bone.replace('%', s), jit)
    cr = lambda base, size, rot, bone: crystal(X(base), size, r(rot), bone.replace('%', s))

    # side fur of hips/belly/chest
    rw((1.12, -0.6, 2.6), (1.12, 0.7, 2.6), 6, (0.35, 0, -1), (0.6, 0.45, 0.7), 0.22, LF, 'hips')
    rw((1.27, -0.7, 3.85), (1.27, 0.7, 3.85), 6, (0.3, 0, -1), (0.55, 0.75, 0.6), 0.24, LF, 'spine')
    b((0.5, -0.98, 4.3), (0.9, 0.2, 0.75), 'S1', 'chest', (0, 0, -6))
    b((0.5, -0.95, 3.92), (0.85, 0.12, 0.06), 'S3', 'chest')
    cr((0.5, 0.8, 5.45), (0.28, 0.28, 1.15), (-25, 18, 0), 'chest')
    cr((0.95, 0.65, 5.3), (0.22, 0.22, 0.85), (-20, 32, 0), 'chest')
    # face
    b((0.27, -1.47, 5.38), (0.6, 0.28, 0.24), 'S2', 'head', (0, -15, 0))
    b((0.3, -1.42, 5.52), (0.62, 0.3, 0.14), 'F3', 'head', (0, -15, 0))
    b((0.24, -1.44, 5.22), (0.3, 0.05, 0.15), 'S3', 'head', (0, -10, 0))
    b((0.24, -1.465, 5.22), (0.22, 0.04, 0.075), 'EY', 'head', (0, -10, 0))
    b((0.38, -1.4, 5.0), (0.3, 0.16, 0.3), 'S2', 'head')
    b((0.08, -1.745, 5.07), (0.07, 0.02, 0.05), 'CL', 'head')
    b((0.22, -1.64, 4.7), (0.1, 0.1, 0.26), 'TE', 'head', (10, 0, 0))
    b((0.24, -1.62, 4.84), (0.09, 0.09, 0.22), 'TE', 'jaw')
    rw((0.5, -1.32, 5.35), (0.52, -1.2, 4.75), 5, (0.35, -0.1, -1), (0.5, 0.65, 0.45), 0.2, ('F1', 'F2'), 'head')
    rw((0.75, -0.6, 5.4), (0.75, 0.1, 5.4), 5, (0.3, 0.5, -1), (0.85, 1.05, 0.9), 0.26, ('F1', 'F2', 'F3'), 'mane')
    # ram horn: chain of ridged segments curling up, back, down and forward
    pts = [(0.45, -0.75, 5.55), (0.75, -0.55, 5.88), (1.1, -0.35, 5.9), (1.38, -0.38, 5.58), (1.38, -0.62, 5.2), (1.2, -0.82, 4.98)]
    wid = tuple(w * 1.25 for w in (0.34, 0.31, 0.28, 0.24, 0.2, 0.15))
    o = Vector(pts[0])
    pts = [tuple(o + (Vector(p) - o) * 1.3) for p in pts]
    for i in range(len(pts) - 1):
        a, c = Vector(X(pts[i])), Vector(X(pts[i + 1]))
        d = c - a
        R = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix()
        box((a + c) / 2, (wid[i], wid[i], d.length + 0.22), 'HN', 'head', R=R)
        box(c, (wid[i] * 1.02, wid[i] * 1.02, wid[i] * 1.02), 'HN', 'head', R=R)  # joint filler: no gaps
        box(a.lerp(c, 0.5), (wid[i] * 1.14, wid[i] * 1.14, 0.07), 'H2', 'head', R=R)  # ridge ring
    # shoulder fur pauldron + crystals
    b((2.05, 0.0, 4.9), (1.4, 1.65, 0.55), 'F2', 'shoulderfur.%')
    b((2.0, 0.0, 5.22), (1.1, 1.3, 0.35), 'F1', 'shoulderfur.%')
    b((1.95, 0.05, 5.43), (0.7, 0.85, 0.2), 'F1', 'shoulderfur.%')
    rw((1.5, -0.82, 4.75), (2.6, -0.82, 4.75), 6, (0.3, -0.3, -1), (0.55, 0.75, 0.6), 0.24, LF, 'shoulderfur.%')
    rw((2.75, -0.7, 4.75), (2.75, 0.7, 4.75), 7, (0.3, 0, -1), (0.7, 0.9, 0.65, 0.85), 0.26, LF, 'shoulderfur.%')
    rw((1.5, 0.82, 4.75), (2.6, 0.82, 4.75), 6, (0.3, 0.4, -1), (0.6, 0.8, 0.7), 0.24, LF, 'shoulderfur.%')
    cr((2.2, 0.2, 5.45), (0.26, 0.26, 0.8), (-10, 25, 0), 'shoulderfur.%')
    cr((1.8, 0.4, 5.4), (0.2, 0.2, 0.6), (-25, 10, 0), 'shoulderfur.%')
    # upper arm
    b((2.22, 0, 3.85), (1.2, 1.2, 1.5), 'F1', 'upperarm.%')
    b((2.2, -0.62, 3.9), (0.8, 0.12, 0.9), 'F2', 'upperarm.%')
    rw((2.83, -0.5, 4.2), (2.83, 0.5, 4.2), 5, (0.3, 0, -1), (0.55, 0.8, 0.6), 0.24, LF, 'upperarm.%')
    rw((1.8, 0.62, 4.0), (2.6, 0.62, 4.0), 4, (0.2, 0.6, -1), (0.5, 0.7), 0.22, LF, 'upperarm.%')
    # forearm
    b((2.36, -0.06, 2.4), (1.25, 1.25, 1.4), 'F2', 'forearm.%')
    rw((2.0, 0.62, 3.05), (2.7, 0.62, 3.05), 3, (0.2, 1, -0.5), (0.55, 0.7, 0.5), 0.24, ('F1',), 'forearm.%')
    rw((3.0, -0.5, 2.9), (3.0, 0.5, 2.9), 5, (0.3, 0, -1), (0.65, 0.95, 0.7, 1.0), 0.26, LF, 'forearm.%')
    b((2.4, -0.12, 1.75), (1.4, 1.4, 0.32), 'F1', 'forearm.%')
    rw((1.75, -0.84, 1.62), (3.05, -0.84, 1.62), 6, (0, -0.3, -1), (0.32, 0.45, 0.3), 0.2, LF, 'forearm.%')
    rw((3.12, -0.7, 1.62), (3.12, 0.6, 1.62), 5, (0.25, 0, -1), (0.4, 0.5, 0.35), 0.2, LF, 'forearm.%')
    # hand + fingers + claws
    b((2.42, -0.22, 1.25), (1.0, 0.78, 0.75), 'S1', 'hand.%')
    b((2.42, 0.22, 1.35), (1.0, 0.2, 0.55), 'F3', 'hand.%')
    b((1.8, -0.45, 1.15), (0.26, 0.3, 0.4), 'S1', 'hand.%')
    b((1.78, -0.6, 0.93), (0.14, 0.16, 0.3), 'CL', 'hand.%', (-30, 0, 0))
    for dx in (-0.33, -0.11, 0.11, 0.33):
        b((2.42 + dx, -0.32, 0.75), (0.22, 0.26, 0.32), 'S1', 'fingers.%')
        b((2.42 + dx, -0.4, 0.52), (0.19, 0.22, 0.26), 'S2', 'fingers.%', (-20, 0, 0))
        b((2.42 + dx, -0.52, 0.33), (0.13, 0.16, 0.3), 'CL', 'fingers.%', (-35, 0, 0))
        b((2.42 + dx, -0.66, 0.2), (0.08, 0.1, 0.18), 'CL', 'fingers.%', (-60, 0, 0))
    # legs
    b((0.88, 0, 1.95), (1.2, 1.25, 1.2), 'F1', 'thigh.%')
    b((0.88, -0.65, 2.0), (0.9, 0.1, 0.8), 'F2', 'thigh.%')
    rw((1.5, -0.5, 2.3), (1.5, 0.5, 2.3), 5, (0.25, 0, -1), (0.6, 0.85, 0.7), 0.24, LF, 'thigh.%')
    b((0.9, 0.03, 0.95), (1.05, 1.05, 0.95), 'F2', 'shin.%')
    b((0.9, 0, 0.55), (1.35, 1.35, 0.4), 'F1', 'shin.%')
    rw((0.3, -0.69, 0.45), (1.5, -0.69, 0.45), 5, (0, -0.5, -1), (0.28, 0.34, 0.25), 0.2, LF, 'shin.%', jit=0.05)
    rw((1.59, -0.6, 0.45), (1.59, 0.6, 0.45), 4, (0.3, 0, -1), (0.3, 0.34), 0.2, LF, 'shin.%', jit=0.05)
    rw((0.3, 0.69, 0.45), (1.5, 0.69, 0.45), 4, (0, 0.6, -1), (0.3, 0.34), 0.2, LF, 'shin.%', jit=0.05)
    b((0.9, -0.35, 0.17), (1.1, 1.5, 0.34), 'S2', 'foot.%')
    b((0.9, -0.6, 0.36), (1.0, 0.8, 0.12), 'F2', 'foot.%')
    for dx in (-0.36, -0.12, 0.12, 0.36):
        b((0.9 + dx, -1.15, 0.15), (0.22, 0.3, 0.28), 'S1', 'foot.%')
        b((0.9 + dx, -1.36, 0.09), (0.14, 0.2, 0.16), 'CL', 'foot.%', (-15, 0, 0))

side(1, 'L')
side(-1, 'R')

ob = bpy.data.objects['Yeti']
old = ob.data
me = bpy.data.meshes.new('Yeti')
bm.to_mesh(me)
bm.free()
for m in old.materials:
    me.materials.append(m)
ob.data = me
bpy.data.meshes.remove(old)
for n, *_ in BONES:  # vertex group names live on the mesh; deform-layer order = BONES order
    ob.vertex_groups.new(name=n)
print(len(BOXES), 'boxes', len(me.polygons), 'faces')
