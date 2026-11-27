# Effects (VFX)

Effects are **events inside clips** (`fx`); in Roblox, `roblox/ClipFx.luau` draws them.

## Event format
`fx(type, bone, start, life, from, to, size, color, opacity, text)`
- `type`: `text` | `smoke` | `puff` | `vortex`.
- `from` / `to`: offset in studs from the bone, in **world axes** (not rotated with the bone): Z's rise straight up even if the head is tilted.
- `size` [start, end]; `start` and `life` in frames. Fades in over the first 20% of the life and out over the last 33%.
- In Roblox: a BillboardGui on `B_<bone>`.
  - `text` = TextLabel in **FredokaOne** with a black UIStroke.
  - The other types = ImageLabel with `rbxasset://textures/particles/smoke_main.dds` / `sparkles_main.dds`.

## Done and tested
| Effect | Clip | How |
|---|---|---|
| **Sleep Z's** | NPC Sleep | 3 white `text` "Z" with a black outline, rising from above the head every 22 frames, growing 0.6→1.3, swaying ±14°. |
| **Snot bubble** | NPC Sleep | `bubble` bone at the nostril with stepped light-cyan boxes, animated by **scale**. Grows on inhale, shrinks on exhale; the 3rd one inflates to 1.45 and pops (0.02). |
| **Exhaust smoke** | Vehicle Idle/Drive | Dark grey `smoke` from `ExhaustTip`: every 10 frames in Idle (rises), every 7 in Drive (goes back). |
| **Start-up / digestion smoke** | Accelerate / Swallow | Darker, denser smoke (every 3–4 frames), plus hopper smoke. |
| **Suction vortex** | Swallow | Light `vortex` spinning at the window while the arm enters. |
| **Pneumatic puff** | GrabSnatch | White `puff` at the claw when it closes. |
| **Digestion shake** | Swallow | Animation, not VFX: strong pitch and roll that fades over 20 frames. |

## Ideas (not done yet)
- **Ground slam:** ring of little cubes flying in arcs with gravity, thin neon cracks fading out, spikes rising from the floor.
- **Roar:** sonic rings (thin neon, one every 3 frames) from the mouth, FOV +7, light camera shake.
- **Footsteps:** dust `puff` at each foot contact. In water: a splash of cubes.
- **Metal sparks** when a claw closes or metal hits metal.
- **Prize sparkle** around coins and eggs.
- **Hearts or "!"** above NPCs (`text`, like the Z's).
- **Lights:** PointLight (brightness ≤3) on neon pieces (headlights), flickering in Idle.
- **Trails** on curved projectiles.

## Rules
- **Bloom:** neon only on small, saturated pieces. No big white flashes.
- VFX bodies in **ForceField**, impact floors in **Ice**, PointLight ≤ 3.
- Screen effects: fast, light and fixed. Nothing that keeps growing on its own.
- VFX points come from the rig's bones and attachments (mouth, claw, exhaust), so they follow the pose automatically.
