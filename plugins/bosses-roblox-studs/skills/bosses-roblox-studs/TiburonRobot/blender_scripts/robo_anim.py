# Robo-Shark animations (run inside Blender after robo_build.py). Same method as yeti_anim_v2.py:
# clips are functions of the frame (pose dicts in world-axis degrees), keyed every 2 frames, LINEAR,
# then a ground pass moves the root so the lowest foot vertex sits exactly on z = 0 (never floats or sinks).
# rx+ = bend forward / hanging limb swings back, ry- = left limb out, rz = twist. Faces -Y.
import bpy, math
from mathutils import Euler, Vector

rig = bpy.data.objects['RoboRig']
ob = bpy.data.objects['RoboShark']
SCN = bpy.context.scene
SCN.render.fps = 30
STEP = 2
TAU, S = math.tau, math.sin

BASE = {'spine': (6, 0, 0), 'chest': (4, 0, 0), 'neck': (-4, 0, 0), 'head': (-6, 0, 0), 'jaw': (6, 0, 0),
        'upperarm.L': (-8, -6, 0), 'forearm.L': (-14, 0, 0), 'claws.L': (10, 0, 0),
        'tail1': (-4, 0, 0), 'tail2': (-4, 0, 0)}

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
    p[bone] = tuple(v[i] + d[i] for i in range(3))

EASE = {'io': lambda u: u * u * (3 - 2 * u), 'in': lambda u: u ** 3, 'out': lambda u: 1 - (1 - u) ** 3, 'lin': lambda u: u}

def keyed(keys):
    def f(fr):
        for (f0, p0, _), (f1, p1, e) in zip(keys, keys[1:]):
            if fr <= f1:
                u = EASE[e](min(max((fr - f0) / (f1 - f0), 0), 1))
                return {b: tuple(p0.get(b, (0, 0, 0))[i] + (p1.get(b, (0, 0, 0))[i] - p0.get(b, (0, 0, 0))[i]) * u for i in range(3))
                        for b in set(p0) | set(p1)}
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
        pb.scale = (1, 1, 1)

feet = None
def ground_offset():
    global feet
    if feet is None:
        gi = {ob.vertex_groups[n].index for n in ('foot.L', 'foot.R')}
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
    apply(fn(frames[0]))           # prime the depsgraph (the first evaluation comes out stale)
    bpy.context.view_layer.update()
    ground_offset()
    locs = []
    for f in frames:
        p = fn(f)
        apply(p)
        root.location = (0, 0, 0)
        bpy.context.view_layer.update()
        dz = ground_offset() - rig.matrix_world.translation.z
        loc = Vector(p.get('root_loc', (0, 0, 0))) - Vector((0, 0, dz))
        locs.append(loc)
        root.location = root.bone.matrix_local.to_3x3().inverted() @ loc
        for pb in rig.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=f)
            pb.keyframe_insert('scale', frame=f)
        root.keyframe_insert('location', frame=f)
    if smooth:  # loops: circular average of the root height so it doesn't pop when the lowest foot switches
        n = len(locs) - 1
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

# REPOSO / Idle (90f loop): heavy mechanical breathing, head scans, claws twitch, tail sways
def idle(f):
    ph = TAU * f / 90
    return P({
        'spine': (6 + 2 * S(ph), 0, 0), 'chest': (4 + 2 * S(ph), 0, 0),
        'head': (-6 + 3 * S(2 * ph), 0, 14 * S(ph)), 'jaw': (6 + 6 * max(0, S(ph)), 0, 0),
        'upperarm.L': (-8 + 3 * S(ph), -6, 0), 'claws.L': (10 + 12 * max(0, S(3 * ph)), 0, 0),
        'claws.R': (10 + 12 * max(0, S(3 * ph + 2)), 0, 0),
        'tail1': (-4, 0, 6 * S(ph - 0.6)), 'tail2': (-4, 0, 9 * S(ph - 1.2)), 'tail3': (0, 0, 12 * S(ph - 1.8)),
        'tailfin': (0, 0, 14 * S(ph - 2.4)),
    })

# CAMINAR / Walk (40f loop): heavy stomp, torso twist with head counter-turn, arms swing in arc with lag
def walk(f):
    ph = TAU * f / 40
    c = math.cos(ph)
    return P({
        'spine': (8 + 3 * S(2 * ph), 0, 7 * S(ph)), 'chest': (4, 3 * c, 5 * S(ph)),
        'head': (-8 + 3 * S(2 * ph - 0.6), 0, -11 * S(ph)), 'jaw': (8 + 4 * S(2 * ph), 0, 0),
        'thigh.L': (-26 * S(ph), 0, 0), 'thigh.R': (26 * S(ph), 0, 0),
        'shin.L': (30 * max(0, c), 0, 0), 'shin.R': (30 * max(0, -c), 0, 0),        # digitigrade: lift = fold back
        'foot.L': (26 * S(ph) - 30 * max(0, c), 0, 0), 'foot.R': (-26 * S(ph) - 30 * max(0, -c), 0, 0),  # keep sole flat
        'upperarm.L': (-8 + 22 * S(ph - 0.5), -8, 6 * S(ph)), 'upperarm.R': (-8 - 22 * S(ph - 0.5), 8, 6 * S(ph)),
        'forearm.L': (-18 - 10 * S(ph - 1.0), 0, 0), 'forearm.R': (-18 + 10 * S(ph - 1.0), 0, 0),
        'tail1': (-4, 0, -9 * S(ph - 0.6)), 'tail2': (-4, 0, -12 * S(ph - 1.2)), 'tail3': (0, 0, -15 * S(ph - 1.8)),
        'tailfin': (0, 0, -18 * S(ph - 2.4)),
    })

# ZARPAZO / Swipe (54f): wind-up right claw high + back, slash across f22, follow-through, recover
wind = P({'spine': (-4, 0, -18), 'chest': (-6, 0, -10), 'head': (-12, 0, 12), 'jaw': (25, 0, 0),
          'upperarm.R': (-150, 30, 0), 'forearm.R': (-40, 0, 0), 'claws.R': (-20, 0, 0),
          'upperarm.L': (-20, -20, 0), 'thigh.L': (-15, 0, 0), 'thigh.R': (10, 0, 0), 'foot.L': (15, 0, 0), 'foot.R': (-10, 0, 0),
          'tail1': (-4, 0, 14), 'tail2': (0, 0, 16)})
slash = P({'spine': (16, 0, 22), 'chest': (10, 0, 14), 'head': (4, 0, -10), 'jaw': (35, 0, 0),
           'upperarm.R': (-30, -40, 0), 'forearm.R': (-25, 0, 0), 'claws.R': (40, 0, 0),
           'upperarm.L': (-5, -10, 0), 'thigh.L': (-28, 0, 0), 'thigh.R': (12, 0, 0), 'shin.L': (-10, 0, 0),
           'foot.L': (30, 0, 0), 'foot.R': (-12, 0, 0), 'tail1': (-4, 0, -18), 'tail2': (0, 0, -22), 'tailfin': (0, 0, -20)})
follow = dict(slash, spine=(18, 0, 28), **{'upperarm.R': (-10, -55, 0), 'claws.R': (50, 0, 0)})
swipe = keyed([(0, P(), 'io'), (16, wind, 'io'), (22, slash, 'in'), (27, follow, 'out'), (54, P(), 'io')])

# RUGIDO / Roar (80f): crouch, rear up, jaw wide, arms out, mechanical shudder
crouch = P({'spine': (22, 0, 0), 'chest': (16, 0, 0), 'head': (16, 0, 0), 'jaw': (0, 0, 0),
            'upperarm.L': (-20, 5, 0), 'forearm.L': (-50, 0, 0), 'thigh.L': (-20, 0, 0), 'foot.L': (20, 0, 0),
            'claws.L': (40, 0, 0), 'tail1': (8, 0, 0)})
def roar_pose(head=-30, jaw=40):
    return P({'spine': (-16, 0, 0), 'chest': (-14, 0, 0), 'neck': (-10, 0, 0), 'head': (head, 0, 0), 'jaw': (jaw, 0, 0),
              'upperarm.L': (-40, -55, 0), 'forearm.L': (-35, -10, 0), 'claws.L': (-20, 0, 0),
              'thigh.L': (12, -6, 0), 'shin.L': (8, 0, 0), 'foot.L': (-20, 0, 0),
              'tail1': (-14, 0, 0), 'tail2': (-12, 0, 0), 'tail3': (-10, 0, 0)})
roar_keys = keyed([(0, P(), 'io'), (16, crouch, 'io'), (24, roar_pose(), 'out'), (58, roar_pose(-26, 38), 'io'), (80, P(), 'io')])
def roar(f):
    p = roar_keys(f)
    if 24 <= f <= 58:
        k = 1 - (f - 24) / 40
        add(p, 'head', (2.5 * S(f * 2.3) * k, 0, 3 * S(f * 1.7) * k))
        add(p, 'chest', (1.5 * S(f * 2.9) * k, 0, 0))
        add(p, 'claws.L', (8 * S(f * 1.9) * k, 0, 0))
        add(p, 'claws.R', (8 * S(f * 2.1) * k, 0, 0))
    return p

ACTS = {
    'Robo_Idle': make('Robo_Idle', 90, idle, smooth=3),
    'Robo_Walk': make('Robo_Walk', 40, walk, smooth=3),
    'Robo_Swipe': make('Robo_Swipe', 54, swipe),
    'Robo_Roar': make('Robo_Roar', 80, roar),
}
ad = rig.animation_data
for t in list(ad.nla_tracks):
    ad.nla_tracks.remove(t)
tr = ad.nla_tracks.new()
tr.name = 'Robo'
start = 1
for name in ('Robo_Idle', 'Robo_Walk', 'Robo_Walk', 'Robo_Swipe', 'Robo_Roar'):
    st = tr.strips.new(name, start, ACTS[name])
    st.blend_in = st.blend_out = 0
    start = int(st.frame_end)
for pb in rig.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
SCN.frame_set(1)
print('robo clips ok')
