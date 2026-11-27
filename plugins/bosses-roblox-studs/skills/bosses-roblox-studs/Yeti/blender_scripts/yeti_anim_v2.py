# Yeti boss v2 animations (run inside Blender after yeti_build_v2.py).
# Each clip is a function of the frame (pose dicts in world-axis degrees), keyed every 2 frames with LINEAR
# interpolation, then a ground pass moves the root so the lowest foot vertex sits exactly on z = 0.
# Impact frames kept for the Roblox VFX: Roar jaw fully open f25, Smash hit f31. Walk foot contacts f12 (L), f36 (R).
import bpy, math
from mathutils import Euler, Vector

sc = bpy.data.scenes['Scene']
bpy.context.window.scene = sc
rig = bpy.data.objects['YetiRig']
ob = bpy.data.objects['Yeti']
sc.render.fps = 30
STEP = 2

# rx+ = bend forward / hanging limb swings back, ry- = left limb out, rz = twist. Char faces -Y.
BASE = {
    'spine': (14, 0, 0), 'chest': (12, 0, 0), 'neck': (-6, 0, 0), 'head': (-22, 0, 0), 'jaw': (6, 0, 0),
    'upperarm.L': (-14, -8, 0), 'forearm.L': (-26, 0, 0), 'hand.L': (-12, 0, 0), 'fingers.L': (25, 0, 0),
    'thigh.L': (-26, -6, 0), 'shin.L': (46, 0, 0), 'foot.L': (-20, 0, 0),
}

def mirror(d):
    out = dict(d)
    for k, v in d.items():
        if k.endswith('.L') and k[:-2] + '.R' not in d:
            out[k[:-2] + '.R'] = (v[0], -v[1], -v[2])
    return out

def P(over=None):
    p = mirror(BASE)
    p.update(mirror(over or {}))
    return p

def add(p, bone, d):
    v = p.get(bone, (0, 0, 0))
    p[bone] = (v[0] + d[0], v[1] + d[1], v[2] + d[2])

EASE = {
    'io': lambda u: u * u * (3 - 2 * u),
    'in': lambda u: u * u * u,
    'out': lambda u: 1 - (1 - u) ** 3,
    'lin': lambda u: u,
}

def keyed(keys):
    """keys = [(frame, pose, ease_into_this_key)] -> f(frame) blending poses"""
    def f(fr):
        for (f0, p0, _), (f1, p1, e) in zip(keys, keys[1:]):
            if fr <= f1:
                u = EASE[e](min(max((fr - f0) / (f1 - f0), 0), 1))
                out = {}
                for b in set(p0) | set(p1):
                    a, c = p0.get(b, (0, 0, 0)), p1.get(b, (0, 0, 0))
                    out[b] = tuple(a[i] + (c[i] - a[i]) * u for i in range(3))
                return out
        return dict(keys[-1][1])
    return f

def apply(p):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        e = p.get(pb.name, (0, 0, 0))
        R = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
        B = pb.bone.matrix_local.to_3x3()
        pb.rotation_quaternion = (B.inverted() @ R @ B).to_quaternion()
        pb.location = (0, 0, 0)
    root = rig.pose.bones['root']
    root.location = root.bone.matrix_local.to_3x3().inverted() @ Vector(p.get('root_loc', (0, 0, 0)))

feet = None
def ground_offset():
    """lowest foot vertex z (world) at the current frame"""
    global feet
    if feet is None:
        gi = {ob.vertex_groups[n].index for n in ('foot.L', 'foot.R', 'shin.L', 'shin.R')}
        feet = [v.index for v in ob.data.vertices if any(g.group in gi for g in v.groups)]
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    m = e.to_mesh()
    z = min((ob.matrix_world @ m.vertices[i].co).z for i in feet)
    e.to_mesh_clear()
    return z

def make(name, length, fn, smooth=0):
    if name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[name])
    rig.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    frames = list(range(0, length + 1, STEP))
    if frames[-1] != length:
        frames.append(length)
    root = rig.pose.bones['root']
    # prime the depsgraph once: the very first evaluation came out stale and made loops hiccup at frame 0
    apply(fn(frames[0]))
    bpy.context.view_layer.update()
    ground_offset()
    locs = []
    for f in frames:
        p = fn(f)
        apply(p)
        bpy.context.view_layer.update()
        dz = ground_offset()
        loc = Vector(p.get('root_loc', (0, 0, 0))) - Vector((0, 0, dz))
        root.location = root.bone.matrix_local.to_3x3().inverted() @ loc
        for pb in rig.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=f)
        root.keyframe_insert('location', frame=f)
        locs.append(loc.copy())
    if smooth:
        # loop clips: circular moving average of the root height, so the grounding doesn't pop when the lowest foot switches
        n = len(locs) - 1  # last key == first key
        zs = [l.z for l in locs[:n]]
        for i, f in enumerate(frames):
            l = locs[i].copy()
            l.z = sum(zs[(i + k) % n] for k in range(-smooth, smooth + 1)) / (2 * smooth + 1)
            root.location = root.bone.matrix_local.to_3x3().inverted() @ l
            root.keyframe_insert('location', frame=f)
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    rig.animation_data.action = None
    return act

TAU = math.tau
S = math.sin

# ---------------------------------------------------------------- IDLE (90f loop): heavy breathing, looks around
def idle(f):
    ph = TAU * f / 90
    p = P({
        'spine': (14 + 1.5 * S(ph), 0, 0), 'chest': (12 + 3 * S(ph), 0, 0),
        'head': (-22 + 3 * S(2 * ph), 0, 12 * S(ph)), 'jaw': (6 + 5 * max(0, S(ph)), 0, 0),
        'mane': (4 * S(ph - 0.8), 0, -7 * S(ph - 0.7)),
        'shoulderfur.L': (3 * S(ph - 0.5), 0, 0),
        'upperarm.L': (-14, -8 - 2 * S(ph), 0), 'forearm.L': (-26 + 3 * S(ph + 1), 0, 0),
        'fingers.L': (25 + 8 * S(2 * ph + 1), 0, 0), 'fingers.R': (25 + 8 * S(2 * ph + 2.5), 0, 0),
        'root_loc': (0.03 * S(ph), 0, 0),
    })
    return p

# ---------------------------------------------------------------- WALK (48f loop): heavy stomp, arms swing, mane lags
def walk(f):
    ph = TAU * f / 48
    c = math.cos(ph)
    p = P({
        'spine': (16 + 3 * S(2 * ph), 0, 8 * S(ph)), 'chest': (12, 4 * c, 6 * S(ph)),
        'head': (-24 + 4 * S(2 * ph), 0, -10 * S(ph)), 'jaw': (10 + 4 * S(2 * ph), 0, 0),
        'thigh.L': (-26 - 28 * S(ph), -6, 0), 'thigh.R': (-26 + 28 * S(ph), 6, 0),
        'shin.L': (46 + 35 * max(0, c), 0, 0), 'shin.R': (46 + 35 * max(0, -c), 0, 0),
        'foot.L': (-20 - 10 * S(ph), 0, 0), 'foot.R': (-20 + 10 * S(ph), 0, 0),
        'upperarm.L': (-14 + 26 * S(ph), -8, 0), 'upperarm.R': (-14 - 26 * S(ph), 8, 0),
        'forearm.L': (-30 - 12 * S(ph - 0.8), 0, 0), 'forearm.R': (-30 + 12 * S(ph - 0.8), 0, 0),
        'mane': (6 * S(2 * ph - 1.2), 0, -6 * S(ph - 0.8)),
        'shoulderfur.L': (5 * S(2 * ph - 1), 0, 0),
        'root_loc': (0.1 * S(ph), 0, 0),
    })
    return p

# ---------------------------------------------------------------- ROAR (90f): crouch, explode up, claws open, tremble
crouch = P({'root_loc': (0, 0.1, 0), 'spine': (30, 0, 0), 'chest': (28, 0, 0), 'neck': (0, 0, 0), 'head': (18, 0, 0),
            'jaw': (0, 0, 0), 'upperarm.L': (-35, 6, 0), 'forearm.L': (-95, 0, 15), 'hand.L': (-10, 0, 0),
            'fingers.L': (70, 0, 0), 'thigh.L': (-45, -8, 0), 'shin.L': (75, 0, 0), 'foot.L': (-30, 0, 0),
            'mane': (10, 0, 0), 'shoulderfur.L': (10, 0, 0)})
crouch2 = dict(crouch, spine=(33, 0, 0))
def roar_pose(head=-28, jaw=55, arm=-62, spine=-14, chest=-18):
    return P({'spine': (spine, 0, 0), 'chest': (chest, 0, 0), 'neck': (-8, 0, 0), 'head': (head, 0, 0), 'jaw': (jaw, 0, 0),
              'upperarm.L': (-30, arm, 0), 'forearm.L': (-60, -10, 0), 'hand.L': (-25, 0, 0), 'fingers.L': (-25, 0, 0),
              'thigh.L': (-18, -12, 0), 'shin.L': (30, 0, 0), 'foot.L': (-12, 0, 0),
              'mane': (-30, 0, 0), 'shoulderfur.L': (-15, 0, 0)})
roar_keys = keyed([(0, P(), 'io'), (16, crouch, 'io'), (20, crouch2, 'io'), (25, roar_pose(), 'out'),
                   (29, roar_pose(-24, 50, -58, -10, -14), 'io'), (58, roar_pose(-26, 50, -58, -10, -14), 'io'), (90, P(), 'io')])
def roar(f):
    p = roar_keys(f)
    if 25 <= f <= 58:
        k = 1 - (f - 25) / 40
        add(p, 'head', (0, 0, 3 * S(f * 2.1) * k))
        add(p, 'chest', (1.5 * S(f * 2.7) * k, 0, 0))
        add(p, 'jaw', (3 * S(f * 3.1) * k, 0, 0))
        add(p, 'fingers.L', (6 * S(f * 1.7) * k, 0, 0))
        add(p, 'fingers.R', (6 * S(f * 1.9) * k, 0, 0))
    return p

# ---------------------------------------------------------------- SMASH (90f): windup overhead, slam f31, bounce, heavy breath
def smash_pose(over):
    return P(over)
windup = smash_pose({'spine': (-12, 0, 0), 'chest': (-16, 0, 0), 'neck': (-6, 0, 0), 'head': (-20, 0, 0), 'jaw': (25, 0, 0),
                     'upperarm.L': (-165, 14, 0), 'forearm.L': (-50, 0, 0), 'hand.L': (-20, 0, 0), 'fingers.L': (85, 0, 0),
                     'thigh.L': (-12, -8, 0), 'shin.L': (18, 0, 0), 'foot.L': (-8, 0, 0), 'mane': (-15, 0, 0), 'shoulderfur.L': (-20, 0, 0)})
apex = dict(windup, **{'chest': (-20, 0, 0), 'upperarm.L': (-172, 14, 0), 'upperarm.R': (-172, -14, 0)})
slam = smash_pose({'spine': (52, 0, 0), 'chest': (24, 0, 0), 'neck': (-18, 0, 0), 'head': (-32, 0, 0), 'jaw': (40, 0, 0),
                   'upperarm.L': (-62, 8, 0), 'forearm.L': (-22, 0, 0), 'hand.L': (-35, 0, 0), 'fingers.L': (75, 0, 0),
                   'thigh.L': (-62, -12, 0), 'shin.L': (92, 0, 0), 'foot.L': (-32, 0, 0), 'mane': (25, 0, 0), 'shoulderfur.L': (20, 0, 0)})
bounce = dict(slam, **{'spine': (46, 0, 0), 'chest': (20, 0, 0), 'upperarm.L': (-66, 8, 0), 'upperarm.R': (-66, -8, 0),
                       'thigh.L': (-55, -12, 0), 'thigh.R': (-55, 12, 0), 'shin.L': (82, 0, 0), 'shin.R': (82, 0, 0), 'mane': (10, 0, 0)})
hold = dict(bounce, head=(-28, 0, 0))
smash_keys = keyed([(0, P(), 'io'), (18, windup, 'io'), (26, apex, 'io'), (31, slam, 'in'), (34, bounce, 'out'),
                    (56, hold, 'io'), (90, P(), 'io')])
def smash(f):
    p = smash_keys(f)
    if 34 <= f <= 56:
        add(p, 'chest', (3 * S(f * 0.5), 0, 0))
        add(p, 'jaw', (6 * max(0, S(f * 0.5)), 0, 0))
    if 26 <= f < 31:
        add(p, 'chest', (0, 0, 1.5 * S(f * 3)))
    return p

# ---------------------------------------------------------------- v1 Walk + Roar (the user preferred them), on the v2 rig
V1_BASE = {'spine': (18, 0, 0), 'neck': (-8, 0, 0), 'head': (-14, 0, 0),
           'upperarm.L': (-12, -14, 0), 'forearm.L': (-28, 0, 0), 'hand.L': (-10, 0, 0),
           'thigh.L': (-22, -5, 0), 'shin.L': (38, 0, 0), 'foot.L': (-16, 0, 0)}
def P1(over=None):
    p = mirror(V1_BASE)
    p.update(mirror(over or {}))
    return p
def v1_step(s):
    return P1({'root_loc': (0.12 * s, 0, 0), 'spine': (20, 0, 8 * s), 'head': (-14, 0, -6 * s),
               'thigh.L': (-22 - 28 * s, -5, 0), 'thigh.R': (-22 + 28 * s, 5, 0),
               'shin.L': (38 + (10 if s > 0 else 30), 0, 0), 'shin.R': (38 + (30 if s > 0 else 10), 0, 0),
               'upperarm.L': (-12 + 24 * s, -14, 0), 'upperarm.R': (-12 - 24 * s, 14, 0)})
v1_pass_l = P1({'spine': (16, 0, 0), 'thigh.L': (-50, -5, 0), 'shin.L': (75, 0, 0), 'foot.L': (-30, 0, 0)})
v1_pass_r = P1({'spine': (16, 0, 0), 'thigh.R': (-50, 5, 0), 'shin.R': (75, 0, 0), 'foot.R': (-30, 0, 0)})
walk_v1 = keyed([(0, v1_step(1), 'io'), (10, v1_pass_r, 'io'), (20, v1_step(-1), 'io'), (30, v1_pass_l, 'io'), (40, v1_step(1), 'io')])
v1_crouch = P1({'spine': (35, 0, 0), 'head': (10, 0, 0), 'upperarm.L': (-25, -5, 0), 'forearm.L': (-60, 0, 20),
                'thigh.L': (-40, -8, 0), 'shin.L': (65, 0, 0), 'foot.L': (-25, 0, 0)})
def v1_roar(t):
    return P1({'spine': (-12, 0, 0), 'neck': (-10, 0, 0), 'head': (-38, 0, t), 'jaw': (40, 0, 0),
               'upperarm.L': (-15, -62, 0), 'forearm.L': (-55, -10, 0), 'hand.L': (-25, 0, 0),
               'thigh.L': (-15, -12, 0), 'shin.L': (25, 0, 0), 'foot.L': (-10, 0, 0)})
roar_v1 = keyed([(0, P1(), 'io'), (15, v1_crouch, 'io'), (20, v1_crouch, 'io'), (25, v1_roar(0), 'io'), (33, v1_roar(6), 'io'),
                 (41, v1_roar(-6), 'io'), (49, v1_roar(5), 'io'), (57, v1_roar(0), 'io'), (80, P1(), 'io')])
STEPS = {'L': 0, 'R': 20}  # v1 walk foot contacts

ACTS = {
    'Yeti_Idle': make('Yeti_Idle', 90, idle),
    'Yeti_Walk': make('Yeti_Walk', 40, walk_v1, smooth=3),
    'Yeti_Roar': make('Yeti_Roar', 80, roar_v1),
    'Yeti_Smash': make('Yeti_Smash', 90, smash),
}

# preview timeline: Idle, Walk x2, Roar, Smash
ad = rig.animation_data
for t in list(ad.nla_tracks):
    ad.nla_tracks.remove(t)
tr = ad.nla_tracks.new()
tr.name = 'Boss'
start = 1
for name in ('Yeti_Idle', 'Yeti_Walk', 'Yeti_Walk', 'Yeti_Roar', 'Yeti_Smash'):
    st = tr.strips.new(name, start, ACTS[name])
    st.blend_in = st.blend_out = 0
    start = int(st.frame_end)
sc.frame_start, sc.frame_end = 1, start
for pb in rig.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
sc.frame_set(1)
print('clips ok, timeline 1 -', start, [(s.name, s.frame_start, s.frame_end) for s in tr.strips])
