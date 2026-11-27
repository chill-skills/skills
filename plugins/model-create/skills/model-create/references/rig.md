# Rig — splitting a model so it animates well

## Main rule
- **Bones per joint; every box belongs to ONE bone.** One bone per box splits the body badly. The rule is one bone per place where it bends.
- The **pivot** (bone head) is where it bends: shoulder, elbow, wrist, hip, knee, ankle, tail base, door hinge, wheel axle.
- Bones are **world-aligned at rest**. In Roblox: Motor6D with C0 = offset to the parent and C1 = identity, animated by writing `Motor6D.Transform`.
- `root` sits on the ground and carries the clip translation (used for "feet on the ground").

## Skeletons that worked
- **Humanoid / gorilla (17 bones):**
  - Trunk: `root, hips, spine, chest, head` (neck).
  - Per side: `upperarm, forearm, hand`, `thigh, shin, foot`.
  - Side suffix `.L` / `.R`.
- **Vehicle:**
  - `root`, and `body` (suspension).
  - **Wheels are children of root**, not of body, so the body moves over them.
  - Moving parts (`window.R`, `megaphone`, `exhaust`) and `hopper` (the base for the arms).
- **Mechanical arm:** `mount → shoulder → elbow1 → elbow2 → wrist → claw → finger.a / finger.b / finger.c`.
- **Small animal:** `root, body, head, tail, wing.L/R, leg.L/R`.

## Separate parts
- Parts that will be **scripted on their own** (grabbing arms, turrets, weapons) are **separate models with their own rig**, mounted with an `Attachment` socket on the main model.
- Each separate model has its origin at its socket. Build the right side and **mirror** it for the left: positions x→−x, rotations (rx, −ry, −rz).
- One `ModelAnimator` per model.

## Points for scripting (Attachments)
- Declare them with `M.attach_point(name, bone, pos)`; `StudBuild` creates them on the bone part.
- Examples: `GrabPoint` (claw), `ArmSocket.R/L`, `Entry.R/L` (windows), `ExhaustTip`, `HopperTop`, `Beak`.
- **IK:** `IKControl` with ChainRoot = `B_shoulder`, EndEffector = `GrabPoint`, Target = HumanoidRootPart. ModelAnimator writes `Transform` every frame, so run the IK after `:Step()`.

## Avoiding clashes
- Clearance between swinging parts and the body: ≥0.5 studs.
- Claw fingers are closed at rest (the tips touch). "Holding someone" = a `grip` pose about 16° open.
- Windows or doors that something must pass through open **inward** (hidden inside the body), so they don't block the way.
- Stepped wheels: the contact radius is R; while spinning, the corners dip about 7% of R. The vehicle's own chassis provides the collision.
- VFX bones (a snot bubble) animate with **scale** (3rd array of each key; 0.02 = hidden) and are excluded from the checks.
