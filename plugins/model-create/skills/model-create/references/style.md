# Style — how the models must look

## Shape
- **Boxes only** (voxel/stud style). No spheres or meshes. Round things are **stepped layers**: shoulders, bellies, chests, wheels, balls, pumpkins.
- **Simple and generic:** a few big boxes make the silhouette (the biggest 10% of boxes ≈ 70–90% of the volume); small boxes only where they add character (bow tie, buttons, knuckles, eyes).
- What the object *is* (shop name, prize) goes on a **floating text in the game**, never on the model.
- **"Exactly like the sheet":** if a reference sheet is given (front / 3/4 / side / back), copy silhouette, clothes and colors from it. Anything the sheet doesn't show: ask, or state it as an assumption.
- **Hair and feathers = plates** (wide, thin, like roof tiles, alternating lengths). Never loose sticks (they look like antennas).
- **Horns / curves** = chain of segments with a filler piece at each joint.
- **Pipes** (mechanical arms) = segments with slightly wider rings every ~1 stud, no overlaps.

## Scale and axes
- 1 unit = 1 stud. A Roblox player is **5 studs** tall (R6). Y up, **front = −Z**, character's right = +X, pivot at the ground center.
- Player-sized characters ≈ 5–6 studs. Vehicles and bosses: whatever the scene needs (a truck ≈ 11 × 11.5 × 17).
- **Real Roblox head:** don't model it. Leave a `head` bone at the neck (center top of the torso). Accessories (hats) are separate static models. For a look test, make a `_Preview` version with a placeholder voxel head.

## Palette
- **3 shades of the main color + 1–2 darks for details + at most 1 small neon.**
- **Light from above:** light top, mid sides, dark bottom. Never random tones.
- Neon only on **small thin** pieces with saturated color: games with Bloom burn big/white neon.
- Two-letter color keys (`S1`, `S2`, `S3`, `W1`, `RD`…) defined once per model.

## Look
- **No studs** on models: smooth Plastic.
- **Pixel grain:** tiny pixels of slightly different brightness, 8 per stud, ±13% max. In Roblox it's a `Texture` with `roblox/grain_pixel.png` on all 6 faces, covering 8×8 studs.
- **Light outline:** thin dark line on every box edge (Roblox: a `SelectionBox`, Transparency 0.78, thickness 0.015).
- Rejected in tests: round or square stud textures, colored grain.

## Build without errors
- **Boxes touch, never go inside each other** (z-fighting). Rest check: `overlaps = 0`.
- **Nothing floats:** everything connects to the ground through touching boxes. Check: `floating = 0`. Wheels connect to the body through an axle box.
- Surface details (buttons, eyes, glass) are 0.05 thick and **sit on** the face, never buried.
- Moving parts need **clearance** (≥0.5 studs where they swing). At 0.1, every sway clipped into the body.

## Ask before inventing
- What it is (NPC, mob, boss, prop, vehicle), Roblox head or not, size, actions, which side things go on.
- If nobody answers, pick the most reasonable option and say it as an **assumption**.
