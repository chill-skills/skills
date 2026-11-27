# Shark (stud blocks), run inside Blender via MCP exec. Same recipe as the Yeti v2:
# every box = color + bone (weight 1), faces -Y, Z up, UVs at 4 tiles/m (= 1 stud at 3 studs/m... shader-side),
# BOXES records every box for the Roblox exporter. Floating swimmer: body axis at z = 1.6 m.
import bpy, bmesh, math, random
from mathutils import Matrix, Euler, Vector

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)

PALETTE = dict(
    B1='3eb4e6',  # main cyan blue
    B2='72d2f3',  # light cyan (mottling)
    B3='2b93d2',  # mid blue (mottling, fin edges)
    B4='1d5fae',  # dark blue (snout, chin, eye ring, gills, fin tips)
    W1='f2f7fa',  # belly white
    W2='d3e0ea',  # shaded white (underside, back of belly)
    MO='5e0f1c',  # mouth dark
    MR='a8253a',  # tongue / gums
    TE='ffffff',  # teeth
    EY='ffffff',  # eye
    HN='26324d',  # horns / spikes (dark navy)
    H2='41557d',  # horn ridge rings
    GL='ff5233',  # boss glow (eyes, spike tips) - Neon, saturated, small pieces only
)
GLOW = {'GL'}

BONES = [
    ('root', (0, 0, 0), (0, 0, 0.5), None),
    ('body', (0, -0.2, 1.6), (0, 0.6, 1.6), 'root'),
    ('belly', (0, -0.2, 1.6), (0, 0.6, 1.6), 'body'),   # holds the torso: scaled by the Inflate clip
    ('head', (0, -1.2, 1.6), (0, -2.4, 1.6), 'body'),
    ('jaw', (0, -1.45, 0.8), (0, -2.8, 0.55), 'head'),
    ('dorsal', (0, -0.3, 2.95), (0, 0.3, 3.8), 'belly'),
    ('tail1', (0, 0.8, 1.6), (0, 1.8, 1.6), 'body'),
    ('tail2', (0, 1.8, 1.65), (0, 2.8, 1.65), 'tail1'),
    ('tailfin', (0, 2.8, 1.65), (0, 3.6, 1.8), 'tail2'),
]
for s, sx in (('L', 1), ('R', -1)):
    BONES += [
        (f'fin.{s}', (1.0 * sx, -0.6, 0.75), (1.7 * sx, -0.15, 0.35), 'belly'),
        (f'pelvic.{s}', (0.6 * sx, 1.0, 1.0), (0.95 * sx, 1.35, 0.7), 'tail1'),
        (f'eye.{s}', (0.86 * sx, -2.15, 2.07), (1.2 * sx, -2.15, 2.07), 'head'),   # eyes swell in Inflate
    ]
BI = {b[0]: i for i, b in enumerate(BONES)}
LIFT = 0.6                                       # the heavier body hangs lower: lift everything
HEAD_O, HEAD_K = Vector((0, -1.2, 1.6)), 1.3     # big boss head: the head group is scaled around the neck
HEADISH = {'head', 'jaw', 'eye.L', 'eye.R'}

def xf(c, bone):
    c = Vector(c)
    if bone in HEADISH:
        c = HEAD_O + (c - HEAD_O) * HEAD_K
    return c + Vector((0, 0, LIFT))

# ---------------------------------------------------------------- scene objects (own collection)
sc = bpy.context.scene
col_name = 'Shark'
coll = bpy.data.collections.get(col_name) or bpy.data.collections.new(col_name)
if coll.name not in sc.collection.children:
    sc.collection.children.link(coll)
for o in list(coll.objects):
    bpy.data.objects.remove(o, do_unlink=True)

arm_data = bpy.data.armatures.new('SharkRig')
rig = bpy.data.objects.new('SharkRig', arm_data)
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

# ---------------------------------------------------------------- mesh helpers (same as the Yeti)
bm = bmesh.new()
dl = bm.verts.layers.deform.verify()
colL = bm.loops.layers.color.new('Col')
uvl = bm.loops.layers.uv.new('UVMap')
DENS = 4.0
BOXES = []
bpy.app.driver_namespace['shark_boxes'] = BOXES
rnd = random.Random(11)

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
        f.material_index = 1 if k in GLOW else 0
        f.normal_update()
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b = [i for i in range(3) if i != ax]
        for l in f.loops:
            l[colL] = colr
            l[uvl].uv = (l.vert.co[a] * DENS, l.vert.co[b] * DENS)

def span(y0, y1, x0, x1, z0, z1, k, bone, rot=(0, 0, 0)):
    """axis-aligned box from ranges (easier to keep pieces touching, never overlapping)"""
    box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), k, bone, rot)

def seg(a, c, w, t, k, bone, roll=0.0, extend=0.0, normal=None):
    """flat plate from a to c: length along a->c, thickness t along the plate normal (default: plane holds the body axis Y)"""
    a, c = Vector(a), Vector(c)
    d = c - a
    z = d.normalized()
    x = Vector(normal) if normal else z.cross(Vector((0, 1, 0)))
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x = (x - z * x.dot(z)).normalized()
    y = z.cross(x)
    R = Matrix((x, y, z)).transposed()
    if roll:
        R = R @ Matrix.Rotation(math.radians(roll), 3, 'Z')
    box((a + c) / 2, (t, w, d.length + extend), k, bone, R=R)

def bone_at(y):
    if y < -1.2:
        return 'head'
    if y < 0.8:
        return 'belly'
    if y < 1.8:
        return 'tail1'
    if y < 2.8:
        return 'tail2'
    return 'tailfin'

# ---------------------------------------------------------------- body: stepped slices along the length
# profile (y, half-width, top z, bottom z), interpolated per 1-stud slice
PROF = [(-1.2, 1.08, 2.62, 0.5), (-0.4, 1.18, 2.72, 0.42), (0.4, 1.05, 2.62, 0.55), (1.2, 0.78, 2.4, 0.85),
        (2.0, 0.5, 2.15, 1.15), (2.6, 0.3, 1.95, 1.35), (2.95, 0.22, 1.88, 1.42)]   # fat, heavy, hanging belly
TOP_STEPS = ((0.12, 0.12), (0.3, 0.11), (0.55, 0.09))   # 3 steps = rounded back
BOT_STEPS = ((0.12, 0.12), (0.32, 0.1))                  # 2 steps = rounded belly

def step_h(hw, steps):
    h = 0
    for dw, dh in steps:
        if hw - dw < 0.06:
            break
        h += dh
    return h

def prof(y):
    for (ya, *pa), (yb, *pb) in zip(PROF, PROF[1:]):
        if y <= yb:
            u = (y - ya) / (yb - ya)
            return [pa[i] + (pb[i] - pa[i]) * u for i in range(3)]
    return PROF[-1][1:]

SL = 1 / 3  # slice length = 1 stud
q = lambda v: round(v * 12) / 12  # snap to 1/4 stud so neighbours line up in clean steps

def slice_at(yy):
    """(y0, y1, half-width, top, bottom) of the body slice that contains yy, snapped exactly as built"""
    i = math.floor((yy + 1.2) / SL)
    y0 = -1.2 + i * SL
    y1 = min(y0 + SL, 2.95)
    hw, top, bot = prof((y0 + y1) / 2)
    return y0, y1, q(hw), q(top), q(bot)
TONES = ('B1', 'B1', 'B1', 'B2', 'B3')
y = -1.2
while y < 2.95 - 1e-6:
    y1 = min(y + SL, 2.95)
    _, _, hw, top, bot = slice_at((y + y1) / 2)
    ym = (y + y1) / 2
    bone = bone_at((y + y1) / 2)
    mid = q(bot + (top - bot) * 0.36)
    span(y, y1, -hw, hw, mid, top, rnd.choice(TONES), bone)          # blue back
    span(y, y1, -hw, hw, bot, mid, 'W1', bone)                        # white belly
    zz = top
    for dw, dh in TOP_STEPS:
        if hw - dw < 0.06:
            break
        span(y, y1, -(hw - dw), hw - dw, zz, zz + dh, rnd.choice(TONES), bone)
        zz += dh
    zz = bot
    for dw, dh in BOT_STEPS:
        if hw - dw < 0.06:
            break
        span(y, y1, -(hw - dw), hw - dw, zz - dh, zz, 'W2', bone)
        zz -= dh
    # mottling: raised pixel plates on the flanks and the back (stick out 0.03: never coplanar)
    for sx in (1, -1):
        if rnd.random() < 0.7 and not (-1.15 < ym < -0.65):
            h = rnd.choice((0.17, 0.25, 0.33))
            z0 = rnd.uniform(mid + 0.05, max(mid + 0.06, top - h - 0.02))
            span(y, y1, sx * hw if sx > 0 else -hw - 0.03, sx * (hw + 0.03) if sx > 0 else -hw, z0, z0 + h,
                 rnd.choice(('B2', 'B3', 'B2')), bone)
    tw = hw - 0.55
    if rnd.random() < 0.45 and tw > 0.2 and not (-0.95 < ym < 0.5):
        x0 = rnd.uniform(-tw + 0.02, tw - 0.3)
        th = top + step_h(hw, TOP_STEPS)
        span(y, y1, x0, x0 + 0.28, th, th + 0.03, rnd.choice(('B2', 'B3')), bone)
    y = y1

# gill slits (3 dark vertical bars, raised) just behind the head
for gy in (-1.08, -0.92, -0.76):
    for sx in (1, -1):
        _, _, hw, top, bot = slice_at(gy)
        x0 = hw * sx
        span(gy - 0.035, gy + 0.035, min(x0, x0 + 0.04 * sx), max(x0, x0 + 0.04 * sx), 1.15, 2.05, 'B4', 'belly')

# ---------------------------------------------------------------- head: skull, snout, open mouth
HW = 0.82
span(-2.55, -1.2, -HW, HW, 1.55, 2.38, 'B1', 'head')           # skull
span(-2.9, -2.55, -HW, HW, 1.95, 2.38, 'B4', 'head')            # dark snout top
span(-2.9, -2.55, -HW, HW, 1.55, 1.95, 'B1', 'head')            # snout side
span(-2.75, -1.2, -HW + 0.17, HW - 0.17, 2.38, 2.55, 'B1', 'head')  # skull step
span(-3.05, -2.9, -HW + 0.08, HW - 0.08, 1.55, 2.3, 'B4', 'head')   # snout front (dark)
span(-2.6, -1.2, -HW + 0.42, HW - 0.42, 2.55, 2.65, 'B1', 'head')  # 2nd step: rounder skull
span(-2.55, -2.2, -0.3, 0.3, 2.65, 2.68, 'B3', 'head')              # mottling on skull
span(-1.9, -1.55, -0.38, -0.1, 2.65, 2.68, 'B2', 'head')
span(-3.0, -1.2, -HW, HW, 1.32, 1.55, 'W1', 'head')             # upper lip (white)
span(-2.75, -1.45, -0.55, 0.55, 1.2, 1.32, 'MR', 'head')            # upper gums (between the tooth rows)
span(-1.75, -1.45, -0.55, 0.55, 0.8, 1.2, 'MO', 'head')             # throat (dark back wall)
for sx in (1, -1):                                                  # dark inner cheeks behind the side teeth
    span(-2.6, -1.75, min(0.45 * sx, 0.5 * sx), max(0.45 * sx, 0.5 * sx), 0.8, 1.2, 'MO', 'head')
# eyes: ring + white eye, raised from the skull side
for sx in (1, -1):
    xs = sx * HW
    EB = 'eye.L' if sx > 0 else 'eye.R'
    span(-2.42, -1.88, min(xs, xs + 0.04 * sx), max(xs, xs + 0.04 * sx), 1.8, 2.34, 'B4', EB)   # ring
    xe = xs + 0.04 * sx
    span(-2.34, -1.96, min(xe, xe + 0.08 * sx), max(xe, xe + 0.08 * sx), 1.93, 2.21, 'EY', EB)  # eye: plus shape
    span(-2.28, -2.02, min(xe, xe + 0.09 * sx), max(xe, xe + 0.09 * sx), 1.87, 2.27, 'EY', EB)
    xp = xe + 0.09 * sx
    span(-2.22, -2.06, min(xp, xp + 0.03 * sx), max(xp, xp + 0.03 * sx), 1.98, 2.16, 'GL', EB)   # glowing pupil
    box((sx * (HW - 0.02), -2.12, 2.42), (0.3, 0.75, 0.14), 'HN', 'head', (14, 0, 0))                # angry brow
# upper teeth: front row + side rows, two-step triangles pointing down
def tooth(x, yy, ztop, down, bone, big=1.0):
    s = 0.15 * big
    d = -1 if down else 1
    span(yy - s / 2, yy + s / 2, x - s / 2, x + s / 2, min(ztop, ztop + d * 0.11 * big), max(ztop, ztop + d * 0.11 * big), 'TE', bone)
    s2 = s * 0.5
    z1 = ztop + d * 0.11 * big
    span(yy - s2 / 2, yy + s2 / 2, x - s2 / 2, x + s2 / 2, min(z1, z1 + d * 0.09 * big), max(z1, z1 + d * 0.09 * big), 'TE', bone)

for i in range(7):
    tooth(-0.6 + i * 0.2, -2.85, 1.32, True, 'head', 1.1)
for sx in (1, -1):
    for i in range(4):
        tooth(sx * 0.66, -2.6 + i * 0.25, 1.32, True, 'head')

# ---------------------------------------------------------------- lower jaw (open), tongue, lower teeth
span(-3.0, -1.45, -HW + 0.04, HW - 0.04, 0.42, 0.66, 'W1', 'jaw')
span(-3.0, -2.4, -HW + 0.1, HW - 0.1, 0.28, 0.42, 'B4', 'jaw')      # dark chin (under)
span(-3.12, -3.0, -HW + 0.1, HW - 0.1, 0.28, 0.66, 'B4', 'jaw')     # dark chin (front)
span(-2.4, -1.45, -HW + 0.2, HW - 0.2, 0.3, 0.42, 'W2', 'jaw')      # under-jaw step
span(-2.75, -1.75, -0.55, 0.55, 0.66, 0.72, 'MR', 'jaw')            # lower gums
span(-2.45, -1.75, -0.36, 0.36, 0.72, 0.8, 'MR', 'jaw')             # tongue
for i in range(6):
    tooth(-0.5 + i * 0.2, -2.83, 0.66, False, 'jaw')
for sx in (1, -1):
    for i in range(4):
        tooth(sx * 0.64, -2.6 + i * 0.24, 0.66, False, 'jaw', 0.95)
# jaw corner: cheeks close the back of the mouth, the jaw runs back to the throat (no gap to the body)
for sx in (1, -1):
    span(-1.75, -1.2, min(0.55 * sx, HW * sx), max(0.55 * sx, HW * sx), 0.66, 1.32, 'W1', 'head')
    span(-1.6, -1.2, min(HW * sx, (HW + 0.03) * sx), max(HW * sx, (HW + 0.03) * sx), 0.7, 1.28, 'B4', 'head')  # jaw seam
span(-1.45, -1.2, -HW + 0.04, HW - 0.04, 0.42, 0.66, 'W1', 'jaw')
span(-1.45, -1.2, -HW + 0.2, HW - 0.2, 0.3, 0.42, 'W2', 'jaw')
yy = -1.2
while yy < -0.2:   # throat under the belly, stepping up into it
    y0, y1, hw, top, bot = slice_at(yy + 0.01)
    zt = bot - step_h(hw, BOT_STEPS)
    zb = -0.09 + (y0 + 1.2) * 0.45      # starts at the (scaled) jaw bottom
    if zb < zt - 0.02:
        span(y0, y1, -0.85, 0.85, zb, zt, 'W2', 'belly')
    yy = y1

# ---------------------------------------------------------------- dorsal fin: stepped rows slanting back
DZ = max(slice_at(v)[3] + step_h(slice_at(v)[2], TOP_STEPS) for v in (-0.85, -0.5, -0.2, 0.15, 0.45))  # dorsal base
rows = [(-0.867, 1.333), (-0.65, 1.1), (-0.42, 0.85), (-0.18, 0.62), (0.05, 0.42), (0.25, 0.24)]
for i, (y0, L) in enumerate(rows):
    z0 = DZ + i * 0.23
    span(y0, y0 + L, -0.12, 0.12, z0, z0 + 0.23, 'B1' if i % 2 == 0 else 'B3', 'dorsal')
    if i:
        span(y0 - 0.12, y0, -0.1, 0.1, z0, z0 + 0.23, 'B2', 'dorsal')           # light leading edge
        span(y0 + L, y0 + L + 0.08, -0.1, 0.1, z0, z0 + 0.23, 'B4', 'dorsal')   # dark trailing edge
# fill from the stepped back up to the fin base, slice by slice (no gaps, no overlap)
yy = -0.867
while yy < 0.466:
    y0, y1, hw, top, bot = slice_at(yy + 0.01)
    th = top + step_h(hw, TOP_STEPS)
    if th < DZ - 1e-4:
        span(y0, y1, -0.12, 0.12, th, DZ, 'B1', 'belly')
    yy = y1
# second dorsal (on the back step) + anal fin (under the belly step)
y0, y1, hw, top, bot = slice_at(2.2)
th, bh = top + step_h(hw, TOP_STEPS), bot - step_h(hw, BOT_STEPS)
span(y0, y1, -0.08, 0.08, th, th + 0.2, 'B1', 'tail2')
span(y0 + 0.1, y1 + 0.05, -0.07, 0.07, th + 0.2, th + 0.33, 'B3', 'tail2')
span(y0, y1, -0.07, 0.07, bh - 0.16, bh, 'B1', 'tail2')
span(y0 + 0.1, y1, -0.06, 0.06, bh - 0.26, bh - 0.16, 'B3', 'tail2')

# ---------------------------------------------------------------- tail fin (crescent): two lobes of segments
base = Vector((0, 2.95, 1.65))
span(2.95, 3.2, -0.15, 0.15, 1.35, 1.95, 'B1', 'tailfin')
up = [base + Vector(v) * 1.3 for v in ((0, 0.25, 0.25), (0, 0.55, 0.65), (0, 0.85, 1.05), (0, 1.1, 1.45))]
lo = [base + Vector(v) * 1.3 for v in ((0, 0.25, -0.2), (0, 0.5, -0.5), (0, 0.7, -0.8))]
for chain, ws in ((up, (0.7, 0.6, 0.48, 0.34)), (lo, (0.56, 0.45, 0.32))):
    pts = [Vector((0, 3.1, 1.65))] + chain
    for i in range(len(pts) - 1):
        seg(pts[i], pts[i + 1], ws[i], 0.2, 'B1' if i % 2 == 0 else 'B3', 'tailfin', extend=0.12)
    seg(pts[-2], pts[-1], ws[-1] * 0.45, 0.22, 'B4', 'tailfin', extend=0.18)  # dark tip
# ---------------------------------------------------------------- pectoral + pelvic fins
for sx, s in ((1, 'L'), (-1, 'R')):
    a = Vector((0.95 * sx, -0.6, 0.78))
    b = Vector((1.7 * sx, -0.15, 0.35))
    c = Vector((2.3 * sx, 0.35, 0.02))
    seg(a, b, 1.05, 0.24, 'B1', f'fin.{s}', extend=0.14)
    seg(b, c, 0.85, 0.22, 'B2', f'fin.{s}', extend=0.14)
    seg(c, c + (c - b).normalized() * 0.32, 0.5, 0.22, 'B4', f'fin.{s}', extend=0.04)
    p0 = Vector((0.6 * sx, 1.0, 1.0))
    p1 = Vector((0.95 * sx, 1.35, 0.7))
    seg(p0, p1, 0.32, 0.12, 'B1', f'pelvic.{s}', extend=0.08)

# ---------------------------------------------------------------- BOSS: horns, spikes, glow
def chain(pts, wid, k, ridge, bone):
    """curved horn = chain of segments + a joint filler at each bend + a ridge ring (as the Yeti horns)"""
    for i in range(len(pts) - 1):
        a, c = Vector(pts[i]), Vector(pts[i + 1])
        d = c - a
        R = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix()
        box((a + c) / 2, (wid[i], wid[i], d.length + 0.1), k, bone, R=R)
        if i < len(pts) - 2:
            box(c, (wid[i] * 1.02,) * 3, k, bone, R=R)
        box(a.lerp(c, 0.5), (wid[i] * 1.15, wid[i] * 1.15, 0.06), ridge, bone, R=R)

def spike(base, d, L, w, bone, glow=True):
    """stepped spike: 3 stacked boxes getting thinner along d, glowing tip"""
    d = Vector(d).normalized()
    R = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
    base = Vector(base)
    parts = ((0.0, 0.45, 1.0), (0.45, 0.75, 0.66), (0.75, 1.0, 0.36))
    for i, (t0, t1, s) in enumerate(parts):
        k = 'GL' if (glow and i == 2) else 'HN'
        box(base + d * (L * (t0 + t1) / 2), (w * s, w * s, L * (t1 - t0) + 0.04), k, bone, R=R)

# big horns sweeping back from the skull
for sx in (1, -1):
    pts = [(0.42 * sx, -1.95, 2.5), (0.7 * sx, -1.85, 3.0), (0.98 * sx, -1.55, 3.4), (1.15 * sx, -1.05, 3.55),
           (1.22 * sx, -0.6, 3.38)]
    chain(pts, (0.36, 0.32, 0.26, 0.2), 'HN', 'H2', 'head')
    spike(pts[-1], (0.1 * sx, 1, -0.35), 0.45, 0.18, 'head')            # glowing horn tip
    spike((0.55 * sx, -2.7, 2.42), (0.35 * sx, -0.4, 1), 0.5, 0.2, 'head')  # small snout horn
    spike((0.7 * sx, -2.7, 0.5), (0.6 * sx, -0.3, -0.6), 0.45, 0.2, 'jaw', glow=False)  # jaw spikes
    spike((0.7 * sx, -2.2, 0.45), (0.6 * sx, 0, -0.7), 0.4, 0.18, 'jaw', glow=False)
    spike((0.78 * sx, -1.45, 1.1), (0.9 * sx, 0.5, -0.1), 0.5, 0.2, 'head', glow=False)  # cheek spike
    spike((1.15 * sx, -0.3, 1.0), (1, 0.4, 0.1), 0.5, 0.22, 'belly', glow=False)       # flank spike
# twin spike rows along the back, shrinking toward the tail, leaning back
yy = -1.0
n = 0
while yy < 2.45:
    y0, y1, hw, top, bot = slice_at(yy)
    if not (-0.95 < yy < 0.5):            # the dorsal fin owns the middle
        cw = max(hw - 0.17, 0.08)
        t = (yy + 1.0) / 3.5
        L = 0.75 - 0.45 * t
        for sx in (1, -1):
            spike((sx * (hw - 0.3) * 0.6, (y0 + y1) / 2, top + step_h(hw, TOP_STEPS) - 0.05), (0.25 * sx, 0.55, 1), L * 0.95, 0.42 - 0.16 * t, bone_at(yy))  # wide base
    yy += 2 * SL
# spikes on the dorsal fin's leading edge
for z, y in ((DZ + 0.23, -0.78), (DZ + 0.69, -0.32), (DZ + 1.15, 0.15)):
    spike((0, y, z), (0, -0.6, 1), 0.35, 0.16, 'dorsal')

# ---------------------------------------------------------------- build object
me = bpy.data.meshes.new('Shark')
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new('Shark', me)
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
    bsdf.inputs['Roughness'].default_value = 0.7
me.materials.append(mat)
for n, *_ in BONES:
    ob.vertex_groups.new(name=n)
ob.parent = rig
mod = ob.modifiers.new('Armature', 'ARMATURE')
mod.object = rig
print(len(BOXES), 'boxes', len(me.polygons), 'faces')
