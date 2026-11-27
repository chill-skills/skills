import bpy, bmesh, math, random
from mathutils import Matrix, Euler, Vector
# Abyssal crypto-coral KRAKEN boss (stud blocks). Same recipe as the Yeti: every box = color + bone (weight 1).

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)

PALETTE = dict(T1='1f8f96', T2='3cc2bb', T3='2a8099', N1='1f4f74', N2='0f2744', N3='0a1628', SC='8fe0d4',
               CO='d9692a', TE='eadfb0', MO='140a16', GO='ff8a1e', GP='b04cff', EY='ffd21a')
GLOW = {'GO', 'GP', 'EY'}
rnd = random.Random(31)
q = lambda v: round(v * 12) / 12

MY0, MY1, MSTEP = -0.75, 1.95, 0.225
YC, HL, RM = 0.55, 1.45, 1.5
def mantle_at(y):
    r = RM * math.sqrt(max(0.0, 1 - ((y - YC) / HL) ** 2))
    zc = 2.95 + 0.4 * (y - MY0) / (MY1 - MY0)
    return r, zc
SLICES = []
y = MY0
while y < MY1 - 1e-6:
    y1 = min(y + MSTEP, MY1)
    r, zc = mantle_at((y + y1) / 2)
    if r > 0.3:
        SLICES.append((y, y1, q(r * 0.95), q(r * 1.05), q(zc)))
    y = y1
def slice_for(yy):
    for s in SLICES:
        if s[0] <= yy <= s[1]:
            return s
    return min(SLICES, key=lambda s: abs((s[0] + s[1]) / 2 - yy))

TOP = max(zc + H for (_, _, W, H, zc) in SLICES if 0.3 <= _ <= 0.8)
CROWN = Vector((0, 0.55, TOP + 0.05))
EYE_Y, EYE_DZ = -0.3, -0.12
ey = slice_for(EYE_Y)
EYE_X = max(slice_for(EYE_Y - 0.22)[2], slice_for(EYE_Y + 0.22)[2], ey[2])
EYE = Vector((EYE_X + 0.05, EYE_Y, ey[4] + EYE_DZ))

NA, NK = 8, 7
PROF = [(0.82, 2.05), (1.45, 1.6), (2.15, 1.15), (2.85, 0.9), (3.5, 0.95), (4.0, 1.3), (4.25, 1.85), (4.1, 2.35)]
ARMS = []
for i in range(NA):
    th = math.radians(22.5 + 45 * i)
    u = Vector((math.sin(th), -math.cos(th), 0))
    s = Vector((-u.y, u.x, 0))
    reach = 0.94 + 0.1 * ((i * 5) % 3) / 2
    lift = 0.35 if i in (0, 7) else (0.15 if i in (1, 6) else 0.0)
    pts = [u * (r * (reach if k else 1)) + Vector((0, 0, z + lift * k / NK)) for k, (r, z) in enumerate(PROF)]
    ARMS.append((u, s, pts))
W0, WK = 0.62, 0.064

BONES = [
    ('root', (0, 0, 0), (0, 0, 0.5), None),
    ('body', (0, 0, 2.05), (0, 0, 2.6), 'root'),
    ('mantle', (0, -0.1, 2.6), (0, 0.8, 3.6), 'body'),
    ('crown', tuple(CROWN), tuple(CROWN + Vector((0, 0, 0.6))), 'mantle'),
    ('beak', (0, 0, 1.75), (0, 0, 1.4), 'body'),
]
for s_, sx in (('L', 1), ('R', -1)):
    e = Vector((EYE.x * sx, EYE.y, EYE.z))
    BONES.append((f'eye.{s_}', tuple(e), tuple(e + Vector((0.3 * sx, 0, 0))), 'mantle'))
for i, (u, s, pts) in enumerate(ARMS):
    for k in range(NK):
        BONES.append((f'arm{i}_{k}', tuple(pts[k]), tuple(pts[k + 1]), 'body' if k == 0 else f'arm{i}_{k - 1}'))
BI = {b[0]: n for n, b in enumerate(BONES)}

sc = bpy.context.scene
coll = bpy.data.collections.get('Kraken') or bpy.data.collections.new('Kraken')
if coll.name not in sc.collection.children:
    sc.collection.children.link(coll)
for o in list(coll.objects):
    bpy.data.objects.remove(o, do_unlink=True)
arm_data = bpy.data.armatures.new('KrakenRig')
rig = bpy.data.objects.new('KrakenRig', arm_data)
coll.objects.link(rig)
for o in bpy.context.view_layer.objects:
    if o:
        o.select_set(False)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t, p in BONES:
    eb = arm_data.edit_bones.new(n)
    eb.head, eb.tail = h, t
    if p:
        eb.parent = arm_data.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')
rig.show_in_front = True
rig.location.x = -12.0

bm = bmesh.new()
dl = bm.verts.layers.deform.verify()
colL = bm.loops.layers.color.new('Col')
uvl = bm.loops.layers.uv.new('UVMap')
BOXES = []
bpy.app.driver_namespace['kraken_boxes'] = BOXES

def box(c, s, k, bone, rot=(0, 0, 0), R=None):
    R = R if R is not None else Euler([math.radians(a) for a in rot]).to_matrix()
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

def span(y0, y1, x0, x1, z0, z1, k, bone):
    box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), k, bone)

def sym(y0, y1, x0, x1, z0, z1, k, bone):
    for sx in (1, -1):
        span(y0, y1, x0 * sx, x1 * sx, z0, z1, k, bone)

def octa(y0, y1, W, H, zc, up, low, side, bone):
    for (x0, x1, h, cu, cl) in ((0, 0.6 * W, H, up, low), (0.6 * W, 0.85 * W, 0.85 * H, side, low), (0.85 * W, W, 0.6 * H, side, low)):
        h = q(h)
        if x0 == 0:
            span(y0, y1, -x1, x1, zc, zc + h, cu, bone)
            span(y0, y1, -x1, x1, zc - h, zc, cl, bone)
        else:
            sym(y0, y1, x0, x1, zc, zc + h, cu, bone)
            sym(y0, y1, x0, x1, zc - h, zc, cl, bone)

# MANTLE
for n, (y0, y1, W, H, zc) in enumerate(SLICES):
    octa(y0, y1, W, H, zc, 'T1', 'N1', 'T3', 'mantle')
    span(y0, y1, -0.4 * W, 0.4 * W, zc + q(H), zc + q(H) + 0.05, 'T2', 'mantle')
    for sx in (1, -1):
        if rnd.random() < 0.55 and abs((y0 + y1) / 2 - EYE_Y) > 0.4:
            zb = zc + rnd.uniform(0.05, 0.45) * H
            span(y0 + 0.05, y1 - 0.05, W * sx, (W + 0.04) * sx, zb, zb + 0.1, 'T2', 'mantle')
for (y0, y1, W, H, zc), d in ((SLICES[0], -1), (SLICES[-1], 1)):
    ye = y0 if d < 0 else y1
    span(ye, ye + d * 0.12, -0.55 * W, 0.55 * W, zc - 0.55 * H, zc + 0.55 * H, 'T3', 'mantle')

# EYES
for sx in (1, -1):
    bone = 'eye.L' if sx > 0 else 'eye.R'
    xs = EYE_X
    xin = min(slice_for(EYE_Y - 0.22)[2], slice_for(EYE_Y + 0.22)[2], ey[2])
    ez = EYE.z
    span(EYE_Y - 0.24, EYE_Y + 0.24, xin * sx, (xs + 0.04) * sx, ez - 0.26, ez + 0.22, 'N2', bone)
    span(EYE_Y - 0.11, EYE_Y + 0.11, (xs + 0.04) * sx, (xs + 0.09) * sx, ez - 0.17, ez + 0.13, 'EY', bone)
    span(EYE_Y - 0.17, EYE_Y + 0.17, (xs + 0.04) * sx, (xs + 0.085) * sx, ez - 0.11, ez + 0.07, 'EY', bone)
    span(EYE_Y - 0.13, EYE_Y + 0.13, (xs + 0.09) * sx, (xs + 0.11) * sx, ez - 0.045, ez + 0.0, 'N3', bone)
    for j, (ya, yb) in enumerate(((-0.52, -0.38), (-0.38, -0.24), (-0.24, -0.1))):
        zz = ez + 0.22 + 0.03 * j
        span(ya, yb, (xs - 0.02) * sx, (xs + 0.08) * sx, zz, zz + 0.09, 'T2', bone)
    for (yy, dz, sz) in ((0.05, 0.3, 0.1), (0.3, 0.16, 0.08)):
        sw = slice_for(yy)[2]
        span(yy - sz / 2, yy + sz / 2, sw * sx, (sw + 0.03) * sx, ez + dz - sz / 2 - 0.02, ez + dz + sz / 2 + 0.02, 'N2', bone)
        span(yy - sz / 2 + 0.015, yy + sz / 2 - 0.015, (sw + 0.03) * sx, (sw + 0.07) * sx, ez + dz - sz / 2, ez + dz + sz / 2, 'EY', bone)

# MANTA WINGS
for sx in (1, -1):
    ys = [s for s in SLICES if 0.35 <= (s[0] + s[1]) / 2 <= 1.55]
    wmin = min(s[2] for s in ys)
    zw = max(s[4] for s in ys) + 0.25
    for j in range(6):
        xa = wmin - 0.04 + 0.17 * j
        L = 0.62 * (1 - j / 6.5) + 0.1
        yc = 0.95 + 0.09 * j
        zz = zw + 0.07 * j
        span(yc - L, yc + L, xa * sx, (xa + 0.17) * sx, zz, zz + 0.12, 'N1' if j < 5 else 'T3', 'mantle')
        span(yc - L - 0.07, yc - L, xa * sx, (xa + 0.17) * sx, zz + 0.02, zz + 0.1, 'T2', 'mantle')
    xa = wmin - 0.04 + 0.17 * 6
    span(1.4 - 0.12, 1.4 + 0.12, xa * sx, (xa + 0.05) * sx, zw + 0.37, zw + 0.45, 'GP', 'mantle')

# CROWN
c = CROWN
span(c.y - 0.34, c.y + 0.34, -0.34, 0.34, c.z - 0.05, c.z + 0.08, 'N2', 'crown')
span(c.y - 0.24, c.y + 0.24, -0.24, 0.24, c.z + 0.08, c.z + 0.16, 'N3', 'crown')
for a in range(5):
    ang = math.radians(a * 72 + 36)
    d = Vector((math.sin(ang), math.cos(ang), 0))
    p = c + d * 0.36 + Vector((0, 0, 0.2))
    R = Euler((0, 0, -ang)).to_matrix() @ Euler((math.radians(28), 0, 0)).to_matrix()
    box(p, (0.24, 0.07, 0.42), 'T3' if a % 2 else 'N1', 'crown', R=R)
CR = [((0, 0), 0.2, 0.66, 'GO', (0, 0)), ((0.14, 0.1), 0.15, 0.44, 'GP', (16, -12)), ((-0.15, 0.06), 0.14, 0.4, 'GP', (12, 14)),
      ((0.02, -0.16), 0.13, 0.36, 'GO', (-18, 4)), ((0.16, -0.12), 0.1, 0.26, 'GO', (-14, -22)),
      ((-0.14, -0.12), 0.1, 0.28, 'GP', (-12, 20)), ((-0.04, 0.2), 0.1, 0.24, 'GO', (22, 0))]
for (dx, dy), w, h, k, (rx, ry) in CR:
    R = Euler((math.radians(rx), math.radians(ry), math.radians(rnd.uniform(0, 45)))).to_matrix()
    base = c + Vector((dx, dy, 0.16))
    box(base + R @ Vector((0, 0, h / 2)), (w, w, h), k, 'crown', R=R)
    box(base + R @ Vector((0, 0, 0.04)), (w * 1.25, w * 1.25, 0.08), 'N2', 'crown', R=R)

# COLLAR + BEAK
octa_xy = ((0, 0.6, 1.0), (0.6, 0.85, 0.85), (0.85, 1.0, 0.6))
RC, Z0, Z1 = 1.02, 1.75, 2.38
for (a, b, hh) in octa_xy:
    if a == 0:
        span(-RC * hh, RC * hh, -RC * b, RC * b, Z0, Z1, 'N1', 'body')
        span(-RC * hh + 0.1, RC * hh - 0.1, -RC * b + 0.1, RC * b - 0.1, Z1, Z1 + 0.06, 'T3', 'body')
    else:
        sym(-RC * hh, RC * hh, RC * a, RC * b, Z0, Z1, 'N1', 'body')
for (y0, y1, x0, x1) in ((-0.36, -0.2, -0.36, 0.36), (0.2, 0.36, -0.36, 0.36), (-0.2, 0.2, -0.36, -0.2), (-0.2, 0.2, 0.2, 0.36)):
    span(y0, y1, x0, x1, Z0 - 0.14, Z0, 'N3', 'beak')
span(-0.2, 0.2, -0.2, 0.2, Z0 - 0.04, Z0, 'MO', 'beak')
for (x, y) in ((-0.12, -0.27), (0.12, -0.27), (-0.12, 0.27), (0.12, 0.27), (-0.27, -0.1), (-0.27, 0.1), (0.27, -0.1), (0.27, 0.1)):
    span(y - 0.05, y + 0.05, x - 0.05, x + 0.05, Z0 - 0.26, Z0 - 0.14, 'TE', 'beak')
    span(y - 0.025, y + 0.025, x - 0.025, x + 0.025, Z0 - 0.34, Z0 - 0.26, 'TE', 'beak')

# ARMS
def aframe(s, d):
    z = d.normalized()
    x = s.normalized()
    x = (x - z * x.dot(z)).normalized()
    return Matrix((x, z.cross(x), z)).transposed()

for i, (u, s, pts) in enumerate(ARMS):
    for k in range(NK):
        bone = f'arm{i}_{k}'
        a, b = pts[k], pts[k + 1]
        w = W0 - WK * k
        h = w * 0.86
        J = w * 0.9
        R = aframe(s, b - a)
        if k > 0:
            box(a, (J, J * 0.86, J), 'N2', bone, R=R)
        L = (b - a).length
        m0 = 0.0 if k == 0 else J / 2 + 0.02
        m1 = (W0 - WK * (k + 1)) * 0.45 + 0.02 if k < NK - 1 else 0.0
        t0, t1 = m0 / L, 1 - m1 / L
        if k == NK - 1:
            t1 = 1.0
        parts = ((t0, t0 + (t1 - t0) * 0.42, 'A'), (t0 + (t1 - t0) * 0.42, t0 + (t1 - t0) * 0.56, 'C'), (t0 + (t1 - t0) * 0.56, t1, 'B'))
        for (ua, ub, kind) in parts:
            pa, pb = a.lerp(b, ua), a.lerp(b, ub)
            ln = (pb - pa).length
            mid = (pa + pb) / 2
            Y = R.col[1]
            if kind == 'C':
                box(mid, (w * 0.78, h * 0.78, ln), 'N2', bone, R=R)
                continue
            tip = (k == NK - 1 and kind == 'B')
            ww = w * (0.8 if tip else 1.0)
            box(mid, (ww, h * (0.8 if tip else 1.0), ln), 'T1' if k < 4 else 'T2', bone, R=R)
            hh = h * (0.8 if tip else 1.0)
            if kind == 'A':
                box(mid + Y * (hh / 2 + 0.025), (ww * 0.5, 0.05, ln * 0.8), 'T2', bone, R=R)
            elif k % 2 == 1 and not tip:
                box(mid + Y * (hh / 2 + 0.08), (ww * 0.3, 0.16, ww * 0.3), 'CO', bone, R=R)
                box(mid + Y * (hh / 2 + 0.16 + 0.06), (ww * 0.15, 0.12, ww * 0.15), 'GO', bone, R=R)
            sz = min(ww * 0.6, ln * 0.8)
            box(mid - Y * (hh / 2 + 0.02), (sz, 0.04, sz), 'SC', bone, R=R)
            box(mid - Y * (hh / 2 + 0.05), (sz * 0.5, 0.03, sz * 0.5), 'N2', bone, R=R)
            if i % 2 == 0 and k == 3 and kind == 'B':
                X = R.col[0]
                box(mid + X * (ww / 2 + 0.06), (0.12, 0.14, 0.14), 'GP', bone, R=R)

me = bpy.data.meshes.new('Kraken')
bm.to_mesh(me)
bm.free()
ob = bpy.data.objects.new('Kraken', me)
coll.objects.link(ob)
mat = bpy.data.materials.get('SharkStud')
me.materials.append(mat)
for n, *_ in BONES:
    ob.vertex_groups.new(name=n)
ob.parent = rig
mod = ob.modifiers.new('Armature', 'ARMATURE')
mod.object = rig
print(len(BOXES), 'boxes', len(me.polygons), 'faces')
