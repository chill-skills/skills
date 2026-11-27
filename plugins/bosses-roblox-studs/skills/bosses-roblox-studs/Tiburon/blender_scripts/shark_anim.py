# Shark animations (run inside Blender after shark_build.py). Same method as yeti_anim_v2.py:
# each clip is a function of the frame (pose dicts in world-axis degrees), keyed every 2 frames, LINEAR.
# rx+ = bend down (nose/jaw down), rz = yaw (side to side), ry = roll (fins flap). Faces -Y.
import bpy, math
from mathutils import Euler, Vector

rig = bpy.data.objects['SharkRig']
SCN = bpy.context.scene
SCN.render.fps = 30
STEP = 2
TAU, S = math.tau, math.sin

def mirror(d):
    out = dict(d)
    for k, v in d.items():
        if k.endswith('.L') and k[:-2] + '.R' not in d:
            out[k[:-2] + '.R'] = (v[0], -v[1], -v[2])
    return out

def P(over=None):
    return mirror(over or {})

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

def add(p, bone, d):
    v = p.get(bone, (0, 0, 0))
    p[bone] = tuple(v[i] + d[i] for i in range(3))

def apply(p):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        e = p.get(pb.name, (0, 0, 0))
        R = Euler([math.radians(a) for a in e], 'XYZ').to_matrix()
        B = pb.bone.matrix_local.to_3x3()
        pb.rotation_quaternion = (B.inverted() @ R @ B).to_quaternion()
        pb.location = (0, 0, 0)
        pb.scale = p.get('S:' + pb.name, (1, 1, 1))   # belly: local axes = world axes; others uniform
    root = rig.pose.bones['root']
    root.location = root.bone.matrix_local.to_3x3().inverted() @ Vector(p.get('root_loc', (0, 0, 0)))

def make(name, length, fn):
    if name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[name])
    rig.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    frames = list(range(0, length + 1, STEP))
    if frames[-1] != length:
        frames.append(length)
    for f in frames:
        apply(fn(f))
        for pb in rig.pose.bones:
            pb.keyframe_insert('rotation_quaternion', frame=f)
            pb.keyframe_insert('scale', frame=f)
        rig.pose.bones['root'].keyframe_insert('location', frame=f)
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        for k in fc.keyframe_points:
            k.interpolation = 'LINEAR'
    rig.animation_data.action = None
    return act

def wave(ph, amp=1.0, jaw=0.0):
    """swimming S-wave: body yaws a little, head counter-yaws, tail lags more and more"""
    return P({
        'body': (0, 0, 4 * amp * S(ph)),
        'head': (0, 0, -5 * amp * S(ph)),
        'jaw': (jaw, 0, 0),
        'tail1': (0, 0, 11 * amp * S(ph - 0.7)),
        'tail2': (0, 0, 17 * amp * S(ph - 1.4)),
        'tailfin': (0, 0, 24 * amp * S(ph - 2.1)),
        'dorsal': (0, 0, -3 * amp * S(ph - 0.5)),
        'fin.L': (4 * S(ph + 1), 9 * amp * S(ph + 1), 0),
        'pelvic.L': (0, 8 * amp * S(ph + 0.5), 0),
        'root_loc': (0.05 * amp * S(ph), 0, 0.08 * S(2 * ph)),
    })

# FLOTAR / Idle (90f loop): slow, small wave, breathing jaw
def idle(f):
    ph = TAU * f / 90
    return wave(ph, 0.45, -3 + 3 * S(ph))

# NADAR / Swim (40f loop): full wave
def swim(f):
    ph = TAU * f / 40
    return wave(ph, 1.0, -5 + 3 * S(2 * ph))

# MORDIDA / Bite (60f): pull back + jaw wide, lunge + snap shut f20, head shake, recover
back = P({'body': (-6, 0, 0), 'head': (-14, 0, 0), 'jaw': (20, 0, 0), 'tail1': (4, 0, 8), 'tail2': (0, 0, 14),
          'tailfin': (0, 0, 18), 'fin.L': (-10, 20, 0), 'dorsal': (0, 0, 0), 'root_loc': (0, 0.4, 0.12)})
snap = P({'body': (4, 0, 0), 'head': (8, 0, 0), 'jaw': (-18, 0, 0), 'tail1': (0, 0, -14), 'tail2': (0, 0, -22),
          'tailfin': (0, 0, -28), 'fin.L': (6, -14, 0), 'root_loc': (0, -0.9, -0.05)})
shakeA = dict(snap, head=(8, 0, 9), body=(4, 0, -4), tailfin=(0, 0, 20), root_loc=(0, -0.85, -0.05))
shakeB = dict(snap, head=(8, 0, -9), body=(4, 0, 4), tailfin=(0, 0, -20), root_loc=(0, -0.8, -0.05))
bite_keys = keyed([(0, P(), 'io'), (13, back, 'io'), (20, snap, 'in'), (27, shakeA, 'io'), (34, shakeB, 'io'),
                   (40, dict(snap, root_loc=(0, -0.7, 0)), 'io'), (60, P(), 'io')])

# INFLAR / Inflate (100f): inhale, swell + tremble, eyes bulge, about to burst... then a violent exhale
def inflate(f):
    sm = lambda u: u * u * (3 - 2 * u)
    if f < 12:
        g = -0.04 * S(math.pi * f / 12)
    elif f < 62:
        g = sm((f - 12) / 50) ** 1.3
    elif f < 72:
        g = 1.0 + 0.03 * S((f - 62) * 1.9)
    elif f < 80:
        g = 1.0 - sm((f - 72) / 8) * 1.08
    else:
        g = -0.08 * (1 - sm((f - 80) / 20))
    tr = (min(max((f - 30) / 32, 0), 1) if f < 72 else max(0, 1 - (f - 72) / 4)) * S(f * 2.9)
    burst = max(0, 1 - abs(f - 76) / 6) if f > 70 else 0
    p = wave(TAU * f / 100, 0.2, 0)
    p['S:belly'] = (1 + 0.3 * g + 0.025 * tr, 1 + 0.08 * g, 1 + 0.32 * g + 0.025 * tr)
    p['S:head'] = (1 + 0.1 * g,) * 3
    for e in ('eye.L', 'eye.R'):
        p['S:' + e] = (1 + 0.9 * max(g, 0) + 0.06 * tr,) * 3
    p['jaw'] = (-14 * max(g, 0) + 30 * burst, 0, 0)
    p['head'] = (-6 * max(g, 0) + 3 * tr - 8 * burst, 0, 2 * tr)
    p['tail1'] = (-5 * max(g, 0), 0, 3 * tr)
    p['tailfin'] = (0, 0, 6 * tr)
    p['fin.L'] = (0, -28 * max(g, 0) + 3 * tr, 0)
    p['fin.R'] = (0, 28 * max(g, 0) - 3 * tr, 0)
    p['root_loc'] = (0.04 * tr, 0, 0.3 * max(g, 0) - 0.15 * burst)
    return p

ACTS = {
    'Shark_Inflate': make('Shark_Inflate', 100, inflate),
    'Shark_Idle': make('Shark_Idle', 90, idle),
    'Shark_Swim': make('Shark_Swim', 40, swim),
    'Shark_Bite': make('Shark_Bite', 60, bite_keys),
}
STEPS = {}
ad = rig.animation_data
for t in list(ad.nla_tracks):
    ad.nla_tracks.remove(t)
tr = ad.nla_tracks.new()
tr.name = 'Shark'
start = 1
for name in ('Shark_Idle', 'Shark_Swim', 'Shark_Swim', 'Shark_Bite'):
    st = tr.strips.new(name, start, ACTS[name])
    st.blend_in = st.blend_out = 0
    start = int(st.frame_end)
SCN.frame_start, SCN.frame_end = 1, start
for pb in rig.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0)
    pb.location = (0, 0, 0)
SCN.frame_set(1)
print('clips ok, timeline 1 -', start)
