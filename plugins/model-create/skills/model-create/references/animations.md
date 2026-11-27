# Animations — rules and catalog

30 fps, keys every 2 frames, linear interpolation (the easing is baked into the keys).

## Rules
- **Every animation has a start and an end.**
  - One-shots **start and end at the base pose**, so they chain without jumps.
  - Loops close perfectly: noise and breathing use **integer frequencies** inside the loop length (`loop_noise`), and the last frame equals the first.
- **Anticipation → action → settle** on every strong move: a wind-up in the opposite direction, a fast hit that overshoots, then a bounce back.
- **Feet on the ground** for characters (`ground=True`): each key raises or lowers the root by the lowest point, so it never floats or sinks.
- **Holding a pose:** small strength tremble (±1–1.5°) plus breathing that fades in and out (`tremble` + `hold_window`).
- **Match the type:**
  - NPC: Idle, Walk, Sleep, gestures, poses. No attacks.
  - Mob or boss: attacks in phases.
  - Vehicle: engine and motion.
- **Phases for scripts:** when code must step in (IK, welding a player), split the attack into clips (A/B/C/D) and add **markers** at the exact frame (`Weld`, `Release`, `Hit`).
- The checks must pass: lowest point 0 in ground clips, and no clashes outside joints except intentional ones.

## Rotation convention
- Degrees (rx, ry, rz) in the parent frame; q = qY · qX · qZ.
- **rx +:** a hanging limb swings forward (−Z); the torso leans back.
- **rz +:** the limb moves toward +X (for the L side, that's toward the body).
- **ry +:** turns to the character's left.
- Mirror L↔R: (rx, −ry, −rz).

## Catalog
### Character / NPC
- **Idle** (60, loop): chest breathing, arms swaying, head glancing.
- **Walk** (32, loop):
  - Thighs ±18–20°; knees bend only on the back swing.
  - The foot compensates to stay flat; hips and chest twist in opposite directions.
  - Arms swing opposite to the legs.
- **Sleep** (150, once): yawn → slump and breathe 3 times → startled wake-up → base. Snot bubble and Z's (see effects.md).
- **Poses** (96 each): start → anticipation → overshoot into the pose → hold with tremble → back to base.
  - Done from photo refs: double biceps, side chest, "lightning bolt".
- **Attack gestures:** Charge (crouch, feint, arm back) and Shoot (throw, overshoot, return).

### Vehicle
- **Idle** (loop): irregular old-engine vibration on the body (pitch/roll ±0.5°, frequencies 13/17/29/37); exhaust and antennas tremble.
- **Drive** (30, loop): wheels turn 360° per loop (in game: `anim.Speed = v / wheel circumference`), ±1° bobbing, smoke going back.
- **DriveTurnL/R:** the body leans out of the curve; front wheels steer 15°.
- **Accelerate / Brake** (once): the nose lifts or dips, bounces and settles; the wheels speed up or slow down.
- **Hanging parts** (arms, claws): inertia sway with phase delay. They swing back when accelerating and forward when braking.

### Grabbing arm (phases for IK)
- **A, GrabReach:** wind-up → max stretch, claw wide open (±50°), pneumatic tremble. Ends stretched.
- **B, GrabSnatch:** slams shut in 3 frames (<0.2 s), then tugs from the weight. Marker `Weld`.
- **C, GrabRetract:** curls back to the entry (window or hopper) and pushes inside. Marker `Release`.
- **D, GrabReset:** back to base with a bounce.
- The main model plays **Swallow** in parallel: the window opens before the arm arrives, slams shut, then a "digestion" shake.

### Small animal (template)
- **Idle:** breathe, look around, tail flick.
- **Peck:** lean back → peck → bounce. Marker `Hit` and a puff.
- **Flap** (loop): wings ±55°.

## How to write them (`studmodel.py`)
- A clip is a function of the frame: `M.clip("Idle", 60, True, fn, ground=True, fxs=[...], markers=[...], scale_fn=...)`.
- Key poses are dicts joined with `seq([(frame, pose), ...], f)` (eased). Layer them with `add(base, extra)`; get the other side with `mirror(pose)`.
- **Hard poses** (reach a point without clipping): optimize the angles with scipy (Powell). Cost = distance to the target + direction + clash penalty.
