# Kraken animations: functions of the frame, keyed every 2 frames, LINEAR. Arms curl around their own side axis.
import bpy, math
from mathutils import Euler, Vector, Matrix

rig = bpy.data.objects['KrakenRig']
SCN = bpy.context.scene
SCN.render.fps = 30
TAU, S = math.tau, math.sin
SIDE = {}
for i in range(8):
    th = math.radians(22.5 + 45 * i)
    SIDE[i] = Vector((math.cos(th), math.sin(th), 0))   # (-u.y, u.x) with u = (sin th, -cos th)
EASE = lambda u: u * u * (3 - 2 * u)

def apply(p):
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        n = pb.name
        if n.startswith('arm'):
            i = int(n[3])
            curl, sway = p.get(n, (0, 0))
            R = Matrix.Rotation(math.radians(sway), 3, 'Z') @ Matrix.Rotation(math.radians(curl), 3, SIDE[i])
        else:
            R = Euler([math.radians(a) for a in p.get(n, (0, 0, 0))], 'XYZ').to_matrix()
        B = pb.bone.matrix_local.to_3x3()
        pb.rotation_quaternion = (B.inverted() @ R @ B).to_quaternion()
        pb.location = (0, 0, 0)
        pb.scale = (p.get('S:' + n, 1),) * 3
    root = rig.pose.bones['root']
    root.location = root.bone.matrix_local.to_3x3().inverted() @ Vector(p.get('root_loc', (0, 0, 0)))

def make(name, length, fn):
    if name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[name])
    rig.animation_data_create()
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    rig.animation_data.action = act
    for f in list(range(0, length + 1, 2)):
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

def arms(p, fn):
    for i in range(8):
        for k in range(7):
            p[f'arm{i}_{k}'] = fn(i, k)

# FLOTAR / Idle (120f): breathing mantle, crystals pulse, arms ripple like underwater
def idle(f):
    ph = TAU * f / 120
    p = {'mantle': (3 * S(ph), 0, 2 * S(ph * 0.5)), 'S:mantle': 1 + 0.03 * S(ph), 'S:crown': 1 + 0.08 * S(2 * ph),
         'root_loc': (0, 0, 0.15 * S(ph))}
    arms(p, lambda i, k: (7 * S(ph * 2 - k * 0.7 + i * 0.8), 3 * S(ph + i)))
    return p

# NADAR / Swim (60f): jet pulse - arms gather then spread, mantle squeezes, body rises
def swim(f):
    ph = TAU * f / 60
    g = S(ph)
    p = {'mantle': (-8 * g, 0, 0), 'S:mantle': 1 - 0.06 * g, 'root_loc': (0, 0, 0.35 * g)}
    arms(p, lambda i, k: ((-14 * g if k == 0 else 9 * g) + 4 * S(ph * 2 - k * 0.8), 0))
    return p

# GOLPE / Slam (70f): the two front arms rise high, slam down at f30, shake; the rest brace
def slam(f):
    if f < 22:
        u = EASE(f / 22); up, hit = u, 0
    elif f < 30:
        u = (f - 22) / 8; up, hit = 1 - u ** 3, u ** 3
    elif f < 50:
        up, hit = 0, 1
    else:
        up, hit = 0, 1 - EASE((f - 50) / 20)
    shake = (S(f * 2.5) * max(0, 1 - abs(f - 34) / 12)) if f > 28 else 0
    p = {'mantle': (-10 * up + 10 * hit, 0, 0), 'S:crown': 1 + 0.25 * hit, 'root_loc': (0, 0.3 * up - 0.4 * hit, 0.25 * up - 0.2 * hit)}
    def a(i, k):
        if i in (0, 7):
            return ((-30 if k == 0 else -12) * up + (18 if k < 3 else -10) * hit + 4 * shake, 0)
        return (-6 * up + 5 * hit, 4 * shake)
    arms(p, a)
    return p

# RUGIDO / Roar (90f): rears back, all arms spread wide, crystals and eyes swell and tremble, beak opens
def roar(f):
    if f < 20:
        g = EASE(f / 20)
    elif f < 64:
        g = 1
    else:
        g = 1 - EASE((f - 64) / 26)
    tr = S(f * 2.7) * (1 if 20 <= f <= 64 else 0)
    p = {'mantle': (-18 * g + 2 * tr, 0, 1.5 * tr), 'S:crown': 1 + 0.4 * g + 0.05 * tr,
         'S:eye.L': 1 + 0.35 * g, 'S:eye.R': 1 + 0.35 * g, 'S:beak': 1 + 0.3 * g,
         'root_loc': (0, 0.2 * g, 0.5 * g)}
    arms(p, lambda i, k: ((-22 if k == 0 else -6) * g + 3 * tr * (k / 6), 0))
    return p

ACTS = {'Kraken_Idle': make('Kraken_Idle', 120, idle), 'Kraken_Swim': make('Kraken_Swim', 60, swim),
        'Kraken_Slam': make('Kraken_Slam', 70, slam), 'Kraken_Roar': make('Kraken_Roar', 90, roar)}
for pb in rig.pose.bones:
    pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
print('kraken clips ok')
