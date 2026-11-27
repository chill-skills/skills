# Roblox Voxel Models — a Claude skill

**Folders here:**
- `model-create.zip` — the skill: install it in Claude, then type `/model-create ...`.
- `claude-design/` — a super prompt and files to attach, to design models in **Claude Design** and export JSON.
- `blender-mcp/` — a short tutorial (and a super prompt) to connect **Blender** to Claude. Optional.
- `examples/showcase_viewer.html` — open it in a browser to see example models.

---


Type `/model-create bird` (or `/model-create shopkeeper`, `/model-create food truck`…) and Claude builds a **boxy voxel 3D model for Roblox**, with:

- a **rig** (bones at every joint) and **animations** (Idle, Walk, poses, attacks…), plus **effects** (smoke, puffs, sleep Z's);
- a **viewer** (`.html`) you open in any browser: orbit, 4 views, play the animations;
- **Roblox files** that build and animate the model in your game;
- optionally a **Blender** file (`.blend` + `.glb`) with all the animations.

The style rules live inside the skill: only boxes, a short palette lit from above, no studs, pixel grain + light outline, nothing overlapping or floating.

---

## 1. Install the skill (pick one)

**A) Claude app (claude.ai / desktop)**
1. Download `model-create.zip`. Don't unzip it.
2. In Claude, open the **Skills** section of the settings and **upload** the zip.
3. Make sure **code execution** (running code / creating files) is turned on. The skill needs it to run Python.

**B) Claude Code**
1. Unzip `model-create.zip`.
2. Copy the `model-create` folder into `~/.claude/skills/` (Windows: `C:\Users\<you>\.claude\skills\`).
3. Restart Claude Code.

Python needs `numpy`, `matplotlib` and `scipy`. Claude installs them if they're missing.

## 2. (Optional) Connect Blender

You only need this to get `.blend` / `.glb` files. The viewer and the Roblox files work without it.

1. Install Blender (4.x or newer).
2. Install a **Blender MCP** add-on (for example the open-source `blender-mcp`) and connect it to Claude, following that add-on's instructions.
3. Keep Blender open while you use the skill.

## 3. Use it

Copy and paste one of these into Claude:

> /model-create a friendly shopkeeper NPC, uses a real Roblox head, Idle, Walk and a waving animation

> /model-create food truck with a hopper and two grabbing arms (separate rigs), Idle, Drive, Brake and a 4-phase grab

> /model-create bird

Even better: attach a **reference sheet** (front, 3/4, side and back views) and say "exactly like this".

Claude may ask 1–2 short questions: what it is (NPC, enemy, prop, vehicle), its size, its actions. Then you get a folder with the model.

## 4. Put it in Roblox

1. Upload `roblox/grain_pixel.png` to Roblox once and copy its `rbxassetid://...`.
2. In Roblox Studio, create **ModuleScripts** in **ReplicatedStorage** and paste in: `StudBuild`, `ModelAnimator`, `ClipFx`, `<Name>Data` and `<Name>Clips`.
3. In the **command bar**, run:
   ```lua
   local RS = game.ReplicatedStorage
   require(RS.StudBuild)(require(RS.<Name>Data), {name = "<Name>", grainId = "rbxassetid://YOUR_ID"}).Parent = workspace
   ```
4. Add `ModelDemo.client.luau` as a **LocalScript** in StarterPlayerScripts, set `NAME = "<Name>"`, and press **Play**: it plays every animation.

## What's inside the zip
| Folder | What it is |
|---|---|
| `SKILL.md` | The instructions Claude follows |
| `scripts/studmodel.py` | The library: boxes, rig, clips, checks, export, viewer, Blender script |
| `scripts/template_bird.py` | A complete example model (bird) |
| `references/` | Style, rig, animation, effects and pipeline guides |
| `roblox/` | Builder, animator, effects, demo script and the grain texture |
| `viewer/` | The browser viewer template |

## Claude Design → skill
Design the model in Claude Design with `claude-design/PROMPT.md`, press **Export JSON**, then give that JSON to Claude with the skill:
> /model-create import this JSON, run the checks and make the Roblox files and the Blender files
