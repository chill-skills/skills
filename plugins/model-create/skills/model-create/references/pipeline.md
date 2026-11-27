# Pipeline and formats

## Library (`scripts/studmodel.py`)
- **Model:** `Model(name, colors, glow)`.
  - Building: `bone()`, `box()`, `pipe()`, `stepped_ball()`, `stepped_disc()`, `plates()`, `attach_point()`, `mark_fx_bone()`.
  - Clips: `clip(name, length, loop, fn, ground, fxs, markers, scale_fn)`.
  - Output: `check()`, `export(folder)`.
- **Helpers:** `seq`, `add`, `mirror`, `tremble`, `hold_window`, `loop_noise`, `fx`.
- **Outputs:**
  - `render_views(model, png)`: 4 views to look at yourself.
  - `export_viewer([models], html)`: viewer that opens in any browser.
- **`export()` writes:**
  - `<Name>.json`
  - `<Name>Data.luau` and `<Name>Clips.luau`, each under 200 000 characters (Roblox Script.Source limit).
  - `blender_build_<Name>.py`

## Blender (optional, Blender MCP)
- Run `blender_build_<Name>.py` with `execute_blender_code`, replacing `%FOLDER%` with the folder that holds `<Name>.json` on the user's computer.
- It builds a collection with an armature, each box parented to its bone, and one action per clip, then saves `<Name>.glb` (with animations) and `<Name>.blend`.
- Axes: Blender (x, y, z) = Roblox (−x, z, y).

## Roblox runtime (`roblox/`)
- **`StudBuild.luau`:** `Build(Data, {place, name, grainId, anchored, outline})`.
  - Creates the Root and bone parts `B_<bone>`, with Motor6Ds in `Joints`.
  - Welds the boxes with the look (smooth, pixel grain, outline, neon for `Glow`) and adds the Attachments.
- **`ModelAnimator.luau`:**
  - `Animator.new(model, Data, Clips)` and `:Play(name, loop, fade)` (returns seconds).
  - `:Step(dt)` every RenderStepped, and `:Frame()`.
  - Supports per-bone scale.
- **`ClipFx.luau`:** `ClipFx.new(model, Clips)` and `:Step(anim.Name, anim:Frame())`.
- **`ModelDemo.client.luau`:** plays every clip of a model.
- **`grain_pixel.png`:** upload once and use its `rbxassetid` as `grainId`.
- **Install:**
  1. Put the ModuleScripts in ReplicatedStorage.
  2. In the command bar: `require(StudBuild)(require(NameData), {name="Name", grainId="rbxassetid://..."}).Parent = workspace`.
  3. Run ModelDemo with Play.

## JSON format
```
{name, fps, bones:[[name, parent, head]], boxes:[[bone, color, size, pos, xAxis, yAxis, zAxis]], colors, glow, order,
 clips:{Name:{length, loop, keys:[[frame, [qx,qy,qz,qw per bone..., rootX, rootY, rootZ], [sx,sy,sz per bone]?]], fx, markers}}, attach}
```
- Static props: `{name, parts:[{p, s, ry, c, n}]}`.
- The viewer also accepts flat boxes: `[bone, color, sx,sy,sz, px,py,pz, axes×9]`.
