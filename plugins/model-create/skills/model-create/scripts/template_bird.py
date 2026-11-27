# TEMPLATE model built with studmodel.py (example: boxy bird). Copy to <Name>/<name>_rig.py and change it.
# python template_bird.py <output_folder>  -> checks + JSON + Luau + Blender script + 4-view PNG + viewer HTML
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studmodel import Model, add, seq, mirror, tremble, loop_noise, fx, S, TAU, render_views, export_viewer

# 1) PALETTE: 3 shades of the main color (light on top -> dark at the bottom) + 1-2 darks + at most 1 small neon
M = Model("Bird", colors={
    "B1": "7ec8f2", "B2": "4aa3df", "B3": "2d7fbf",   # blue: top / sides / bottom
    "W1": "f4f4f4",                                   # chest
    "BE": "ffb627", "LG": "e08a1e",                   # beak / legs
    "EY": "1d1f25",                                   # eyes
})

# 2) BONES per joint (parent first). Pivot = where it bends.
M.bone("root", None, (0, 0, 0))
M.bone("body", "root", (0, 1.0, 0))
M.bone("head", "body", (0, 2.6, -0.3))
M.bone("tail", "body", (0, 1.9, 0.8))
for s, L in ((-1, "L"), (1, "R")):
    M.bone("wing." + L, "body", (0.8 * s, 2.3, 0))
    M.bone("leg." + L, "body", (0.3 * s, 1.0, 0))

# 3) BOXES: a few big ones for the silhouette, small ones only for character. They touch, never overlap.
M.stepped_ball("body", "B2", (0, 1.8, 0), 0.8, cols=("B1", "B2", "B3"))      # round body = stepped layers
M.box("body", "W1", (-0.5, 1.5, -0.86), (0.5, 2.1, -0.8))                    # chest
M.box("head", "B1", (-0.55, 2.6, -0.85), (0.55, 3.5, 0.25))
M.box("head", "BE", (-0.18, 2.85, -1.25), (0.18, 3.1, -0.85))
M.box("tail", "B3", (-0.35, 1.8, 0.8), (0.35, 2.0, 1.6))
M.box("tail", "B2", (-0.5, 1.8, 1.6), (0.5, 2.0, 1.9))
for s, L in ((-1, "L"), (1, "R")):
    x = lambda a, b: sorted((a * s, b * s))
    x0, x1 = x(0.18, 0.38); M.box("head", "EY", (x0, 3.05, -0.9), (x1, 3.25, -0.85))
    x0, x1 = x(0.8, 0.95); M.box("wing." + L, "B2", (x0, 1.4, -0.5), (x1, 2.3, 0.6))
    M.box("wing." + L, "B3", (x0, 1.1, -0.1), (x1, 1.4, 0.6))
    x0, x1 = x(0.24, 0.36); M.box("leg." + L, "LG", (x0, 0.12, -0.06), (x1, 1.0, 0.06))
    x0, x1 = x(0.18, 0.42); M.box("leg." + L, "LG", (x0, 0.0, -0.3), (x1, 0.12, 0.1))

# 4) POINTS for scripting (become Attachments in Roblox)
M.attach_point("Beak", "head", (0, 2.97, -1.25))

# 5) CLIPS. Loops close perfectly (integer frequencies); one-shots start and end at BASE.
BASE = {}
def idle(f, L=60):
    t = f / L
    return {"body": (loop_noise(t, [(1.5, 1, 0)]), 0, 0), "head": (loop_noise(t, [(-1.5, 1, 0)]), loop_noise(t, [(10, 1, 0.5), (4, 3, 1)]), 0),
            "tail": (loop_noise(t, [(6, 2, 0)]), 0, 0), "wing.L": (0, 0, -2 + loop_noise(t, [(1.5, 1, 0)])), "wing.R": (0, 0, 2 - loop_noise(t, [(1.5, 1, 0)]))}
ANT = {"head": (12, 0, 0), "body": (4, 0, 0)}                        # anticipation: leans back
PECK = {"head": (-45, 0, 0), "body": (-18, 0, 0), "tail": (14, 0, 0)} # action: pecks
def peck(f): return seq([(0, BASE), (6, ANT), (10, PECK), (13, add(PECK, {"head": (6, 0, 0)})), (16, PECK), (26, BASE)], f)
def flap(f, L=16):
    a = 55 * (0.5 - 0.5 * S(TAU * f / L - TAU / 4))
    return {"wing.R": (0, 0, a), "wing.L": (0, 0, -a), "body": (2 * S(TAU * f / L), 0, 0), "tail": (-4 * S(TAU * f / L), 0, 0)}

M.clip("Idle", 60, True, idle, ground=True)
M.clip("Peck", 26, False, peck, ground=True,
       fxs=[fx("puff", "head", 10, 10, [0, 0.0, -1.0], [0, 0.4, -1.3], [0.3, 0.9], "ffffff", 0.8)],
       markers=[{"name": "Hit", "frame": 10, "bone": "head"}])
M.clip("Flap", 16, True, flap)

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "out_" + M.name
    rep = M.check()                    # overlaps and floating must be 0
    print(M.export(out))
    render_views(M, os.path.join(out, M.name + "_views.png"))
    export_viewer([M], os.path.join(out, M.name + "_viewer.html"))
