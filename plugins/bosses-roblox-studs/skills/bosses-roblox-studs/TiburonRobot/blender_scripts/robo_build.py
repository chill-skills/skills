# Robo-Shark boss (stud blocks), run inside Blender via MCP exec. Same recipe as the Yeti / Shark:
# every box = color + bone (weight 1), faces -Y, Z up. Crouched biped: shark-armor head, armored back shell over
# an exposed mechanical skeleton (spine, ribs, red reactor core), digitigrade legs, long clawed arms, segmented tail.
import bpy, bmesh, math, random
from mathutils import Matrix, Euler, Vector

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)

PALETTE = dict(
    M1='bcc3cb',  # armor silver
    M2='dde2e7',  # armor highlight
    M3='8e969f',  # armor mid
    M4='626a73',  # dark steel
    D1='34383f',  # frame / joints
    D2='1c1e22',  # cables, black
    TE='ece6d8',  # teeth
    MO='2a0f12',  # mouth
    EY='ff2a2a',  # eyes (Neon red)
    GL='ff3b1f',  # reactor + red lights (Neon)
)
GLOW = {'EY', 'GL'}

BONES = [
    ('root', (0, 0, 0), (0, 0, 0.5), None),
    ('hips', (0, 0.6, 2.35), (0, 0.1, 2.6), 'root'),
    ('spine', (0, 0.1, 2.6), (0, -0.6, 2.85), 'hips'),
    ('chest', (0, -0.6, 2.85), (0, -1.2, 2.85), 'spine'),
    ('neck', (0, -1.2, 2.8), (0, -1.5, 2.65), 'chest'),
    ('head', (0, -1.5, 2.65), (0, -2.9, 2.55), 'neck'),
    ('jaw', (0, -1.65, 1.85), (0, -3.0, 1.7), 'head'),
    ('dorsal', (0, -0.3, 3.4), (0, 0.3, 4.4), 'spine'),
    ('tail1', (0, 1.0, 2.4), (0, 1.9, 2.05), 'hips'),
    ('tail2', (0, 1.9, 2.05), (0, 2.75, 1.6), 'tail1'),
    ('tail3', (0, 2.75, 1.6), (0, 3.5, 1.2), 'tail2'),
    ('tailfin', (0, 3.5, 1.2), (0, 4.2, 1.15), 'tail3'),
]
for s, sx in (('L', 1), ('R', -1)):
    X = lambda v: (v[0] * sx, v[1], v[2])
    BONES += [
        (f'upperarm.{s}', X((0.95, -0.75, 2.75)), X((1.1, -1.05, 1.8)), 'chest'),
        (f'forearm.{s}', X((1.1, -1.05, 1.8)), X((1.1, -1.45, 0.95)), f'upperarm.{s}'),
        (f'hand.{s}', X((1.1, -1.45, 0.95)), X((1.1, -1.6, 0.6)), f'forearm.{s}'),
        (f'claws.{s}', X((1.1, -1.6, 0.6)), X((1.1, -1.9, 0.2)), f'hand.{s}'),
        (f'thigh.{s}', X((0.7, 0.55, 2.2)), X((0.8, -0.15, 1.35)), 'hips'),
        (f'shin.{s}', X((0.8, -0.15, 1.35)), X((0.8, 0.45, 0.5)), f'thigh.{s}'),
        (f'foot.{s}', X((0.8, 0.45, 0.5)), X((0.8, 0.05, 0.12)), f'shin.{s}'),
    ]
BI = {b[0]: i for i, b in enumerate(BONES)}
HEAD_O, HEAD_K = Vector((0, -1.45, 2.65)), 1.0    # head v2 is modelled at full size
HEADISH = set()

def xf(c, bone):
    c = Vector(c)
    return HEAD_O + (c - HEAD_O) * HEAD_K if bone in HEADISH else c

# ---------------------------------------------------------------- scene objects (own collection)
sc = bpy.context.scene
coll = bpy.data.collections.get('RoboShark') or bpy.data.collections.new('RoboShark')
if coll.name not in sc.collection.children:
    sc.collection.children.link(coll)
for o in list(coll.objects):
    bpy.data.objects.remove(o, do_unlink=True)
arm_data = bpy.data.armatures.new('RoboRig')
rig = bpy.data.objects.new('RoboRig', arm_data)
coll.objects.link(rig)
for o in bpy.context.view_layer.objects:
    if o:
        o.select_set(False)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t, p in BONES:
    eb = arm_data.edit_bones.new(n)
    eb.head, eb.tail = xf(h, n), xf(t, n)
    if p:
        eb.parent = arm_data.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')
rig.show_in_front = True
rig.location.x = 6.0  # next to the shark in the Blender scene (the export ignores it)

# ---------------------------------------------------------------- helpers (same as the Yeti / Shark)
bm = bmesh.new()
dl = bm.verts.layers.deform.verify()
colL = bm.loops.layers.color.new('Col')
uvl = bm.loops.layers.uv.new('UVMap')
BOXES = []
bpy.app.driver_namespace['robo_boxes'] = BOXES
rnd = random.Random(23)

def box(c, s, k, bone, rot=(0, 0, 0), R=None):
    R = R if R is not None else Euler([math.radians(a) for a in rot]).to_matrix()
    if bone in HEADISH:
        s = tuple(a * HEAD_K for a in s)
    c = tuple(xf(c, bone))
    BOXES.append((tuple(c), tuple(s), k, bone, tuple(tuple(r) for r in R)))
    M = Matrix.Translation(c) @ R.to_4x4() @ Matrix.Diagonal((*s, 1))
    vs = set(bmesh.ops.create_cube(bm, size=1.0, matrix=M)['verts'])
    for v in vs:
        v[dl][BI[bone]] = 1.0
    colr = lin(PALETTE[k])
    for f in {f for v in vs for f in v.link_faces}:
        f.normal_update()
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b = [i for i in range(3) if i != ax]
        for l in f.loops:
            l[colL] = colr
            l[uvl].uv = (l.vert.co[a] * 4, l.vert.co[b] * 4)

def span(y0, y1, x0, x1, z0, z1, k, bone, rot=(0, 0, 0)):
    box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), k, bone, rot)

def sym(y0, y1, x0, x1, z0, z1, k, bone):
    """mirrored pair of spans (bone may contain % for L/R)"""
    for sx, s in ((1, 'L'), (-1, 'R')):
        span(y0, y1, x0 * sx, x1 * sx, z0, z1, k, bone.replace('%', s))

def frame(a, c):
    """rotation whose Z runs a->c and X stays as horizontal as possible"""
    z = (Vector(c) - Vector(a)).normalized()
    up = Vector((0, 0, 1)) if abs(z.z) < 0.95 else Vector((0, 1, 0))
    x = up.cross(z).normalized()
    y = z.cross(x)
    return Matrix((x, y, z)).transposed()

def limb(a, c, w, d, k, bone, extend=0.0, off=(0, 0, 0)):
    """box from a to c (w across X, d across Y of the limb frame), optional offset in the limb frame"""
    a, c = Vector(a), Vector(c)
    R = frame(a, c)
    box((a + c) / 2 + R @ Vector(off), (w, d, (c - a).length + extend), k, bone, R=R)

def chain(pts, wid, k, bone, filler=True, ring=None):
    for i in range(len(pts) - 1):
        limb(pts[i], pts[i + 1], wid[i], wid[i], k, bone, extend=0.08)
        if filler and i < len(pts) - 2:
            R = frame(pts[i], pts[i + 1])
            box(pts[i + 1], (wid[i] * 1.02,) * 3, k, bone, R=R)
        if ring:
            R = frame(pts[i], pts[i + 1])
            box(Vector(pts[i]).lerp(Vector(pts[i + 1]), 0.5), (wid[i] * 1.15, wid[i] * 1.15, 0.06), ring, bone, R=R)

def teeth_row(p0, p1, n, size, down, bone):
    """jagged two-step teeth between p0 and p1"""
    p0, p1 = Vector(p0), Vector(p1)
    d = -1 if down else 1
    for i in range(n):
        p = p0.lerp(p1, (i + 0.5) / n)
        h = size * (1.25 if i % 2 == 0 else 0.9)
        box(p + Vector((0, 0, d * h * 0.3)), (size, size, h * 0.6), 'TE', bone)
        box(p + Vector((0, 0, d * h * 0.8)), (size * 0.5, size * 0.5, h * 0.45), 'TE', bone)

# ================================================================ HEAD v2: pointed shark armor, interlocking teeth
# Built in 1-stud slices along the length (like the shark body). Every piece touches its neighbours, nothing floats,
# nothing overlaps. Light comes from above: top steps M2, sides M1, undersides M3, frames D1.
LIP = 2.25      # underside of the upper head
JAW_TOP = 1.88  # top of the lower jaw (mouth opening between them)
#        y0,    y1,   half-w, top
HS = [(-1.45, -1.75, 0.80, 3.25), (-1.75, -2.05, 0.79, 3.21), (-2.05, -2.35, 0.74, 3.12), (-2.35, -2.65, 0.65, 2.99),
      (-2.65, -2.95, 0.53, 2.82), (-2.95, -3.2, 0.39, 2.64), (-3.2, -3.4, 0.24, 2.48)]
for i, (y0, y1, hw, top) in enumerate(HS):
    bot = LIP if i < 5 else LIP + 0.06                                     # the snout tip lifts a little
    span(y0, y1, -hw, hw, bot, top - 0.16, 'M1', 'head')                   # side armor
    span(y0, y1, -hw + 0.1, hw - 0.1, top - 0.16, top, 'M1', 'head')       # rounded step
    if hw > 0.45:
        span(y0, y1, -hw + 0.3, hw - 0.3, top, top + 0.08, 'M2', 'head')   # light crown
    span(y0, y1, -hw + 0.05, hw - 0.05, bot - 0.05, bot, 'M3', 'head')     # dark lip edge
span(-3.4, -3.48, -0.14, 0.14, LIP + 0.1, 2.42, 'M3', 'head')            # nose cap
for (y0, y1, hw, top) in HS[0:5]:                                         # armored ridge along the top
    span(y0, y1, -0.08, 0.08, top + 0.08, top + 0.13, 'M3', 'head')
# side panel line from the eye back to the gills (raised trim, not a floating line)
for sx in (1, -1):
    for (y0, y1, hw, top) in HS[:3]:
        span(y0, y1, hw * sx, (hw + 0.025) * sx, 2.5, 2.56, 'M3', 'head')
# eyes: dark socket plate + rounded (plus-shaped) red lens, angry brow made of steps that go down toward the snout
for sx in (1, -1):
    hw = 0.74
    x0 = hw * sx
    span(-2.05, -2.35, x0, (hw + 0.03) * sx, 2.56, 2.86, 'D1', 'head')               # socket (bigger)
    span(-2.11, -2.29, (hw + 0.03) * sx, (hw + 0.06) * sx, 2.6, 2.82, 'EY', 'head')   # lens: tall bar
    span(-2.08, -2.32, (hw + 0.03) * sx, (hw + 0.055) * sx, 2.64, 2.78, 'EY', 'head')  #       wide bar = round
    span(-2.15, -2.25, (hw + 0.06) * sx, (hw + 0.075) * sx, 2.67, 2.75, 'GL', 'head')  # hot core
    # cheek plate under the eye, rivets on the back plates, nostril slits on the snout
    for (y0, y1, chw, top) in HS[2:4]:
        span(y0, y1, chw * sx, (chw + 0.025) * sx, 2.3, 2.44, 'M3', 'head')
    for (y0, y1, chw, top) in HS[0:2]:
        for yy in (y0 - 0.08, y1 + 0.08):
            span(yy - 0.03, yy + 0.03, chw * sx, (chw + 0.02) * sx, 2.72, 2.78, 'M4', 'head')
    span(-3.0, -3.12, 0.39 * sx, 0.41 * sx, 2.4, 2.46, 'D1', 'head')
    span(-2.0, -2.18, hw * sx, (hw + 0.08) * sx, 2.9, 2.98, 'D1', 'head')              # angry brow: high at the back,
    span(-2.18, -2.36, hw * sx, (hw + 0.08) * sx, 2.86, 2.94, 'D1', 'head')            # low toward the snout
    # gill vents behind the jaw
    for gy in (-1.52, -1.6, -1.68):
        span(gy, gy - 0.04, 0.8 * sx, 0.825 * sx, 2.32, 2.62, 'D1', 'head')
# mouth inside: dark throat wall + dark side walls set back behind the teeth
span(-1.5, -1.62, -0.6, 0.6, JAW_TOP, LIP, 'MO', 'head')
for sx in (1, -1):                                       # per slice, just inside the tooth rows
    for (y0, y1, hw, top) in [(-1.62, -1.75, 0.8, 0)] + HS[1:5]:
        span(y0, y1, (hw - 0.32) * sx, (hw - 0.26) * sx, JAW_TOP, LIP - 0.05, 'MO', 'head')
# jaw hinge block closes the mouth corner; piston rod goes down to the jaw
for sx in (1, -1):
    span(-1.45, -1.62, 0.6 * sx, 0.82 * sx, JAW_TOP, LIP, 'D1', 'head')

def tooth(x, y, z, down, w=0.1, bone='head'):
    """two-step triangle: base w x w x 0.12, tip w/2 x w/2 x 0.08, touching (not overlapping)"""
    d = -1 if down else 1
    span(y - w / 2, y + w / 2, x - w / 2, x + w / 2, z, z + d * 0.12, 'TE', bone)
    span(y - w / 4, y + w / 4, x - w / 4, x + w / 4, z + d * 0.12, z + d * 0.2, 'TE', bone)

# upper teeth hang from the lip edge, following the outline (2 per slice), front row across the snout
for sx in (1, -1):
    for (y0, y1, hw, top) in HS[1:5]:
        for u in (0.25, 0.75):
            tooth((hw - 0.13) * sx, y0 + (y1 - y0) * u, LIP - 0.05, True)
for x in (-0.24, 0.0, 0.24):
    tooth(x, -3.02, LIP + 0.01, True)                  # the snout lip sits a bit higher

# ---------------------------------------------------------------- lower jaw (slices a bit narrower than the head)
JS = [(-1.62, -1.95, 0.72), (-1.95, -2.25, 0.69), (-2.25, -2.55, 0.62), (-2.55, -2.85, 0.51), (-2.85, -3.12, 0.38)]
for i, (y0, y1, hw) in enumerate(JS):
    span(y0, y1, -hw, hw, 1.62, JAW_TOP, 'M1', 'jaw')
    span(y0, y1, -hw + 0.1, hw - 0.1, 1.5, 1.62, 'M3', 'jaw')             # rounded underside
    span(y0, y1, -hw + 0.18, hw - 0.18, JAW_TOP, JAW_TOP + 0.03, 'MO', 'jaw')  # mouth floor
span(-3.12, -3.2, -0.26, 0.26, 1.56, 1.84, 'M3', 'jaw')                    # chin
for sx in (1, -1):                                                         # hinge piston on the jaw side
    span(-1.62, -1.78, 0.72 * sx, 0.8 * sx, 1.64, JAW_TOP, 'M4', 'jaw')
# lower teeth: staggered half a tooth from the upper ones so they interlock without touching
def jaw_hw(yy):
    for (y0, y1, hw) in JS:
        if y1 <= yy <= y0:
            return hw
    return JS[-1][2]
for sx in (1, -1):                                   # halfway between the upper teeth (they sit at -1.825, -1.975 ...)
    for yy in (-1.9, -2.05, -2.2, -2.35, -2.5, -2.65, -2.8):
        tooth((jaw_hw(yy) - 0.12) * sx, yy, JAW_TOP, False, 0.09, 'jaw')
for x in (-0.12, 0.12):
    tooth(x, -2.98, JAW_TOP, False, 0.09, 'jaw')

# ================================================================ NECK: vertebrae + cables
for i, y in enumerate((-1.25, -1.33, -1.41)):
    span(y + 0.04, y - 0.04, -0.32, 0.32, 2.3, 2.95, 'D1' if i % 2 == 0 else 'M4', 'neck')
for sx in (1, -1):
    limb((0.4 * sx, -1.05, 2.45), (0.45 * sx, -1.45, 2.4), 0.07, 0.07, 'D2', 'neck')

# ================================================================ BACK SHELL v2: smooth profile, consistent lighting
SP = [(-1.2, 0.72, 3.2, 2.55), (-0.6, 0.86, 3.42, 2.5), (0.0, 0.85, 3.46, 2.45), (0.6, 0.73, 3.27, 2.4), (1.1, 0.52, 2.95, 2.35)]

def sprof(y):
    for (ya, *pa), (yb, *pb) in zip(SP, SP[1:]):
        if y <= yb:
            u = (y - ya) / (yb - ya)
            return [pa[i] + (pb[i] - pa[i]) * u for i in range(3)]
    return SP[-1][1:]

qq = lambda v: round(v * 12) / 12
SHELL = []
y = -1.2
i = 0
while y < 1.1 - 1e-6:
    y1 = min(y + 1 / 3, 1.1)
    hw, top, bot = [qq(v) for v in sprof((y + y1) / 2)]
    bone = 'chest' if y < -0.6 else ('spine' if y < 0.4 else 'hips')
    span(y, y1, -hw, hw, bot, top, 'M1', bone)
    span(y, y1, -hw + 0.12, hw - 0.12, top, top + 0.12, 'M1', bone)
    span(y, y1, -hw + 0.32, hw - 0.32, top + 0.12, top + 0.2, 'M2', bone)        # light top
    span(y, y1, -hw + 0.06, hw - 0.06, bot - 0.08, bot, 'M3', bone)             # dark rim underneath
    if i % 2 == 1:                                                             # bolts every other slice
        for sx in (1, -1):
            span(y + 0.11, y + 0.22, hw * sx, (hw + 0.025) * sx, top - 0.3, top - 0.19, 'M3', bone)
    SHELL.append((y, y1, hw, top + 0.2))
    y = y1
    i += 1

# ================================================================ DORSAL v2: swept fin voxelized in thin rows
DZ = max(t for (a, b, hw, t) in SHELL if -0.6 <= a <= 0.5)
for (a, b, hw, t) in SHELL:                                                   # fill up to the fin base
    if -0.55 <= a <= 0.45 and t < DZ - 1e-4:
        span(a, b, -0.14, 0.14, t, DZ, 'M1', 'spine')
NR, RH = 13, 0.12
for r in range(NR):
    t = (r + 0.5) / NR
    lead = -0.6 + 1.15 * t ** 1.15             # leading edge sweeps back to a point
    trail = 0.62 + 0.08 * t - 0.2 * t * (1 - t)    # trailing edge almost vertical, a little concave
    trail = max(trail, lead + 0.1)
    th = 0.26 - 0.14 * t
    z0 = DZ + r * RH
    if r < 2:
        lead, trail = max(lead, -0.53), min(trail, 0.46)   # the base rows stay on the shell
    span(lead + 0.07, trail - 0.05, -th / 2, th / 2, z0, z0 + RH, 'M3' if r < 2 else 'M1', 'dorsal')
    span(lead, lead + 0.07, -th / 2 + 0.02, th / 2 - 0.02, z0, z0 + RH, 'M2', 'dorsal')    # light leading edge
    span(trail - 0.05, trail, -th / 2 + 0.02, th / 2 - 0.02, z0, z0 + RH, 'D1', 'dorsal')  # dark trailing edge
t2 = 2.5 / NR
x2 = (0.26 - 0.14 * t2) / 2
for sx in (1, -1):                                                             # red light strip on row 2's face
    span(-0.2, 0.25, x2 * sx, (x2 + 0.015) * sx, DZ + 2 * RH + 0.03, DZ + 2 * RH + 0.09, 'GL', 'dorsal')

# ================================================================ EXPOSED SKELETON under the shell
# spine column
for i in range(7):
    y = -1.05 + i * 0.3
    bone = 'chest' if y < -0.6 else ('spine' if y < 0.4 else 'hips')
    span(y - 0.1, y + 0.1, -0.22, 0.22, 2.35, 2.62, 'D1', bone)
    span(y + 0.1, y + 0.2, -0.15, 0.15, 2.4, 2.57, 'M4', bone)
# ribs: side bars hanging from the shell, curving in under the body
for i, y in enumerate((-0.95, -0.6, -0.25, 0.1)):
    bone = 'chest' if y < -0.6 else 'spine'
    for sx in (1, -1):
        span(y - 0.07, y + 0.07, 0.62 * sx, 0.72 * sx, 1.85, 2.66, 'M4', bone)
        span(y - 0.07, y + 0.07, 0.25 * sx, 0.72 * sx, 1.75, 1.85, 'M4', bone)
# reactor core (boss mark): dark housing + red glowing heart
span(-0.95, -0.35, -0.3, 0.3, 1.95, 2.35, 'D1', 'chest')
span(-0.88, -0.42, -0.2, 0.2, 2.02, 2.28, 'GL', 'chest')
span(-1.0, -0.3, -0.12, 0.12, 1.88, 1.95, 'M4', 'chest')
# pistons + cables from the chest to the hips
for sx in (1, -1):
    limb((0.35 * sx, -0.9, 2.0), (0.4 * sx, 0.7, 2.15), 0.09, 0.09, 'D2', 'spine', extend=0.1)
    limb((0.5 * sx, -0.6, 2.25), (0.5 * sx, 0.5, 2.3), 0.12, 0.12, 'M4', 'spine')
# pelvis block
span(0.35, 1.0, -0.55, 0.55, 1.95, 2.5, 'M3', 'hips')
span(0.45, 0.9, -0.62, 0.62, 2.05, 2.4, 'D1', 'hips')

# ================================================================ ARMS: pauldron, armored segments, 3 long claws
for sx, s in ((1, 'L'), (-1, 'R')):
    X = lambda v: Vector((v[0] * sx, v[1], v[2]))
    # shoulder pauldron (stepped)
    span(-0.45, -1.1, 0.72 * sx, 1.25 * sx, 2.6, 3.0, 'M1', f'upperarm.{s}')
    span(-0.52, -1.03, 0.8 * sx, 1.18 * sx, 3.0, 3.12, 'M2', f'upperarm.{s}')
    span(-0.45, -1.1, 1.25 * sx, 1.29 * sx, 2.65, 2.9, 'D1', f'upperarm.{s}')
    sh, el, wr, cl = X((0.95, -0.75, 2.75)), X((1.1, -1.05, 1.8)), X((1.1, -1.45, 0.95)), X((1.1, -1.6, 0.6))
    limb(sh, el, 0.34, 0.34, 'M4', f'upperarm.{s}', extend=0.1)
    limb(sh, el, 0.4, 0.3, 'M3', f'upperarm.{s}', extend=-0.35, off=(0, 0, 0.05))
    box(el, (0.36, 0.36, 0.36), 'D1', f'forearm.{s}')                          # elbow
    limb(el, wr, 0.3, 0.3, 'M4', f'forearm.{s}', extend=0.05)
    limb(el, wr, 0.42, 0.36, 'M1', f'forearm.{s}', extend=-0.3, off=(0, -0.02, 0.05))   # forearm armor
    limb(el, wr, 0.06, 0.08, 'GL', f'forearm.{s}', extend=-0.6, off=(0.22 * sx, 0, 0.05))  # red light line
    box(wr, (0.3, 0.3, 0.3), 'D1', f'hand.{s}')
    limb(wr, cl, 0.4, 0.3, 'M3', f'hand.{s}', extend=0.05)
    # three long claws curving forward and down
    for dx in (-0.13, 0.0, 0.13):
        b = cl + Vector((dx, 0, 0))
        pts = [b, b + Vector((0, -0.18, -0.25)), b + Vector((0, -0.25, -0.5)), b + Vector((0, -0.18, -0.68))]
        chain(pts, (0.1, 0.085, 0.06), 'D1', f'claws.{s}')
        limb(pts[-2], pts[-1], 0.04, 0.04, 'M2', f'claws.{s}', extend=0.02, off=(0, -0.01, 0))

# ================================================================ LEGS: big thigh armor, digitigrade shin, flat foot
for sx, s in ((1, 'L'), (-1, 'R')):
    X = lambda v: Vector((v[0] * sx, v[1], v[2]))
    hp, kn, an, ft = X((0.7, 0.55, 2.2)), X((0.8, -0.15, 1.35)), X((0.8, 0.45, 0.5)), X((0.8, 0.05, 0.12))
    limb(hp, kn, 0.5, 0.5, 'M4', f'thigh.{s}', extend=0.1)
    limb(hp, kn, 0.72, 0.8, 'M1', f'thigh.{s}', extend=-0.25, off=(0, 0.04, -0.05))   # thigh armor (fat)
    limb(hp, kn, 0.6, 0.92, 'M2', f'thigh.{s}', extend=-0.6, off=(0, 0.04, -0.05))
    box(kn, (0.42, 0.42, 0.42), 'D1', f'shin.{s}')                                 # knee
    span(kn.y - 0.24, kn.y - 0.1, kn.x - 0.16, kn.x + 0.16, kn.z - 0.12, kn.z + 0.2, 'M3', f'shin.{s}')  # knee cap
    limb(kn, an, 0.3, 0.3, 'M3', f'shin.{s}', extend=0.05)
    limb(kn, an, 0.36, 0.2, 'M1', f'shin.{s}', extend=-0.35, off=(0, -0.12, 0))    # shin guard
    limb(kn + Vector((0, 0.18, 0)), an + Vector((0, 0.12, 0.15)), 0.09, 0.09, 'D2', f'shin.{s}')  # piston
    box(an, (0.32, 0.32, 0.32), 'D1', f'foot.{s}')                                 # ankle
    limb(an, ft, 0.26, 0.26, 'M4', f'foot.{s}')
    span(ft.y - 0.45, ft.y + 0.3, ft.x - 0.32, ft.x + 0.32, 0.0, 0.16, 'M3', f'foot.{s}')   # foot plate
    span(ft.y - 0.3, ft.y + 0.2, ft.x - 0.26, ft.x + 0.26, 0.16, 0.26, 'M1', f'foot.{s}')
    for dx in (-0.2, 0.0, 0.2):                                                    # toes with claws
        span(ft.y - 0.45, ft.y - 0.68, ft.x + dx - 0.07, ft.x + dx + 0.07, 0.0, 0.14, 'D1', f'foot.{s}')
        box(Vector((ft.x + dx, ft.y - 0.76, 0.05)), (0.08, 0.14, 0.08), 'M2', f'foot.{s}', (20, 0, 0))
    span(ft.y + 0.3, ft.y + 0.48, ft.x - 0.08, ft.x + 0.08, 0.0, 0.12, 'D1', f'foot.{s}')  # heel spur

# ================================================================ TAIL v2: vertebrae that never overlap, joint blocks, swept fin
TP = [Vector((0, 1.0, 2.4)), Vector((0, 1.9, 2.05)), Vector((0, 2.75, 1.6)), Vector((0, 3.5, 1.2))]
TB = ('tail1', 'tail2', 'tail3')
TW = (0.42, 0.34, 0.27)
for i in range(3):
    a, c = TP[i], TP[i + 1]
    L = (c - a).length
    J = TW[i] * 0.95                       # joint block at the start of this segment
    m = J / 2 + 0.03                       # keep vertebrae clear of both joint blocks
    box(a, (J, J, J), 'D1', TB[i], R=frame(a, c))
    n = 3
    seg_len = (L - 2 * m) / n
    for j in range(n):
        u0 = (m + j * seg_len) / L
        u1 = (m + (j + 1) * seg_len) / L
        p0, p1 = a.lerp(c, u0), a.lerp(c, u1)
        pm = p0.lerp(p1, 0.72)
        limb(p0, pm, TW[i], TW[i] * 0.9, 'M4', TB[i])                       # vertebra body
        limb(pm, p1, TW[i] * 0.7, TW[i] * 0.62, 'D1', TB[i])                # disc
        limb(p0.lerp(pm, 0.15), p0.lerp(pm, 0.85), TW[i] * 0.55, TW[i] * 0.3, 'M1', TB[i],
             off=(0, TW[i] * 0.6, 0))                                       # armor plate on top (frame Y = up)
    for sx in (1, -1):                                                      # cables under the vertebrae
        limb(a.lerp(c, m / L) + Vector((0.1 * sx, 0, -TW[i] * 0.48)),
             a.lerp(c, 1 - m / L) + Vector((0.1 * sx, 0, -TW[i] * 0.48)), 0.06, 0.06, 'D2', TB[i])
# tail fin: vertical crescent voxelized in rows, on a collar
fb = TP[-1]
box(fb, (0.32, 0.32, 0.32), 'M3', 'tailfin')
FY = fb.y + 0.16
def fin_rows(z0, z1, n, lead_f, trail_f, up):
    for r in range(n):
        t = (r + 0.5) / n
        za = z0 + (z1 - z0) * r / n
        zb = z0 + (z1 - z0) * (r + 1) / n
        lo, hi = min(za, zb), max(za, zb)
        lead, trail = FY + lead_f(t), FY + trail_f(t)
        trail = max(trail, lead + 0.12)
        th = 0.16 - 0.06 * t
        span(lead + 0.06, trail - 0.05, -th / 2, th / 2, lo, hi, 'M1', 'tailfin')
        span(lead, lead + 0.06, -th / 2 + 0.015, th / 2 - 0.015, lo, hi, 'M2', 'tailfin')
        span(trail - 0.05, trail, -th / 2 + 0.015, th / 2 - 0.015, lo, hi, 'D1', 'tailfin')
fin_rows(fb.z - 0.16, fb.z + 1.34, 12, lambda t: 0.9 * t ** 1.3, lambda t: 0.34 + 0.72 * t, True)     # upper lobe
fin_rows(fb.z - 0.16, fb.z - 0.86, 6, lambda t: 0.5 * t ** 1.2, lambda t: 0.3 + 0.32 * t, False)       # lower lobe

# ---------------------------------------------------------------- build object
me = bpy.data.meshes.new('RoboShark')
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new('RoboShark', me)
coll.objects.link(ob)
mat = bpy.data.materials.get('SharkStud')
if not mat:
    mat = bpy.data.materials.new('SharkStud')
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    attr = nt.nodes.new('ShaderNodeVertexColor')
    attr.layer_name = 'Col'
    nt.links.new(attr.outputs['Color'], bsdf.inputs['Base Color'])
me.materials.append(mat)
for n, *_ in BONES:
    ob.vertex_groups.new(name=n)
ob.parent = rig
mod = ob.modifiers.new('Armature', 'ARMATURE')
mod.object = rig
print(len(BOXES), 'boxes', len(me.polygons), 'faces')
