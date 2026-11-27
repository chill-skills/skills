-- Yeti boss VFX (client). Layered like the Blender version: anticipation -> impact -> body -> secondaries -> dissipation.
-- Every effect is a timed job whose state is a function of its time, driven from one RenderStepped loop.
-- Timings are relative to the moment the clip starts (call FX.Roar / FX.Smash together with Animator:Play).
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
local Players = game:GetService("Players")
local Debris = game:GetService("Debris")

local FX = {}
local FPS = 30
local ROAR_HIT = 25 / FPS -- jaw fully open in the Roar clip
local SLAM_HIT = 31 / FPS -- fists hit the ground in the Smash clip
local G = -66 -- studs/s^2 for debris (Blender -22 m/s^2 * 3)

local WHITE = Color3.new(1, 1, 1)
local CYAN = Color3.fromRGB(95, 216, 255)
local DEEP = Color3.fromRGB(40, 150, 230)
local ICE = Color3.fromRGB(198, 246, 255)
local SPIKE = Color3.fromRGB(155, 230, 255)
local RED = Color3.fromRGB(255, 59, 47)
local CRACK = Color3.fromRGB(79, 208, 255)
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds"
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"

local SFX = {
	Roar = { 18929141493, 1.3, 0.55 },
	RoarWind = { 9120705982, 0.7, 0.8 },
	Whoosh = { 9120728815, 0.9, 0.7 },
	Slam = { 74149238738530, 1.6, 0.9 },
	IceBreak = { 113464341514942, 1.2, 0.9 },
	Boom = { 9125401975, 1.2, 0.8 },
	Step = { 9125401975, 0.45, 1.5 },
}

local STUD_FACES = { "TopSurface", "BottomSurface", "FrontSurface", "BackSurface", "LeftSurface", "RightSurface" }

-- ------------------------------------------------------------------ runtime
local jobs, shakes = {}, {}
local folder
local function getFolder()
	if not folder or not folder.Parent then
		folder = Instance.new("Folder")
		folder.Name = "YetiFX"
		folder.Parent = workspace
	end
	return folder
end

-- setup(mk) runs at start and returns update(t, u); every instance passed through mk is destroyed at the end
local function job(delay: number, dur: number, setup)
	table.insert(jobs, { t0 = os.clock() + delay, dur = dur, setup = setup, items = {} })
end

local function newPart(color: Color3, shape: Enum.PartType?, material: Enum.Material?)
	local p = Instance.new("Part")
	p.Anchored = true
	p.CanCollide = false
	p.CanQuery = false
	p.CanTouch = false
	p.CastShadow = false
	p.Shape = shape or Enum.PartType.Block
	p.Material = material or Enum.Material.Neon
	p.Color = color
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Size = Vector3.one * 0.1
	p.Parent = getFolder()
	return p
end

local function studify(p)
	for _, f in STUD_FACES do
		p[f] = Enum.SurfaceType.Studs
	end
	return p
end

local function sound(spec, parent: Instance)
	local s = Instance.new("Sound")
	s.SoundId = "rbxassetid://" .. spec[1]
	s.Volume = spec[2]
	s.PlaybackSpeed = spec[3]
	s.RollOffMaxDistance = 400
	s.Parent = parent
	s:Play()
	Debris:AddItem(s, 8)
end

local function shake(delay: number, amp: number, dur: number)
	table.insert(shakes, { t0 = os.clock() + delay, amp = amp, dur = dur })
end

local function lerp(a, b, t)
	return a + (b - a) * t
end

-- ring of neon blocks in the XZ plane of cf (tangent blocks: make size.X the long side)
local function ring(mk, n: number, color: Color3, size: Vector3, material: Enum.Material?)
	local parts = {}
	for i = 1, n do
		parts[i] = mk(newPart(color, nil, material))
	end
	return function(cf: CFrame, r: number, transp: number, scale: number?)
		for i, p in parts do
			p.CFrame = cf * CFrame.Angles(0, (i / n) * math.pi * 2, 0) * CFrame.new(0, 0, -r)
			p.Size = size * (scale or 1)
			p.Transparency = transp
		end
	end
end

-- flat disc on the ground (cylinder axis X turned up)
local function disc(mk, color: Color3, material: Enum.Material?)
	local p = mk(newPart(color, Enum.PartType.Cylinder, material))
	return function(pos: Vector3, d: number, transp: number)
		p.CFrame = CFrame.new(pos) * CFrame.Angles(0, 0, math.pi / 2)
		p.Size = Vector3.new(0.12, math.max(d, 0.05), math.max(d, 0.05))
		p.Transparency = transp
	end
end

local function emitter(parent: Instance, props)
	local e = Instance.new("ParticleEmitter")
	e.Texture = SPARKLE
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Enabled = false
	for k, v in props do
		e[k] = v
	end
	e.Parent = parent
	return e
end

local eyeBoost = 0
local shaking = false
local ctxs = {}

RunService.RenderStepped:Connect(function()
	local now = os.clock()
	for i = #jobs, 1, -1 do
		local j = jobs[i]
		local t = now - j.t0
		if t >= 0 then
			if not j.update then
				j.update = j.setup(function(inst)
					table.insert(j.items, inst)
					return inst
				end)
			end
			if t > j.dur then
				for _, inst in j.items do
					inst:Destroy()
				end
				table.remove(jobs, i)
			elseif j.update then
				j.update(t, t / j.dur)
			end
		end
	end

	-- camera shake through the local humanoid's CameraOffset
	local amp = 0
	for i = #shakes, 1, -1 do
		local s = shakes[i]
		local t = now - s.t0
		if t > s.dur then
			table.remove(shakes, i)
		elseif t >= 0 then
			amp += s.amp * (1 - t / s.dur)
		end
	end
	local char = Players.LocalPlayer and Players.LocalPlayer.Character
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if hum and (amp > 0 or shaking) then
		-- only touch CameraOffset while a shake runs, then reset it once
		hum.CameraOffset = Vector3.new(math.random() - 0.5, math.random() - 0.5, math.random() - 0.5) * amp
		shaking = amp > 0
	end

	-- idle eye pulse, boosted during attack wind-ups
	for _, c in ctxs do
		if c.eye.Parent then
			c.eye.Brightness = 1.5 + math.sin(now * 2.2) * 0.6 + eyeBoost * 6
			c.eye.Range = 10 + eyeBoost * 14
		end
	end
end)

-- ------------------------------------------------------------------ context
function FX.Context(model: Model, data)
	local heads = {}
	for _, b in data.Bones do
		heads[b[1]] = b[3]
	end
	local m = data.Attach.Mouth
	local ctx = {
		model = model,
		root = model:WaitForChild("Root"),
		head = model:WaitForChild("B_head"),
		eye = model:WaitForChild("B_head"):WaitForChild("EyeLight"),
		mouthOffset = m[2] - heads.head,
		mouthDir = m[3],
		hands = {
			{ model:WaitForChild("B_hand.L"), data.Attach.HandL[2] - heads["hand.L"] },
			{ model:WaitForChild("B_hand.R"), data.Attach.HandR[2] - heads["hand.R"] },
		},
		feet = { L = model:WaitForChild("B_foot.L"), R = model:WaitForChild("B_foot.R") },
		impact = data.Attach.Impact,
	}
	table.insert(ctxs, ctx)
	return ctx
end

-- mouth frame: position + look direction (−Z) of the breath, following the head bone
local function mouthCF(ctx)
	local h = ctx.head.CFrame
	local pos = h:PointToWorldSpace(ctx.mouthOffset)
	return CFrame.lookAt(pos, pos + h:VectorToWorldSpace(ctx.mouthDir))
end

local function groundY(ctx)
	return ctx.root.Position.Y + 0.06
end

local function boost(delay, rise, hold, fall)
	job(delay, rise + hold + fall, function()
		return function(t)
			eyeBoost = if t < rise then t / rise elseif t < rise + hold then 1 else 1 - (t - rise - hold) / fall
		end
	end)
end

-- ================================================================== ROAR: frost breath
function FX.Roar(ctx)
	local T = ROAR_HIT
	local BREATH = 34 / FPS
	boost(T - 14 / FPS, 14 / FPS, BREATH, 12 / FPS)
	sound(SFX.Roar, ctx.head)
	task.delay(T, sound, SFX.RoarWind, ctx.head)

	-- anticipation: frost shards spiral into the mouth
	for i = 1, 10 do
		local a = i * 2.4
		local start = Vector3.new(math.cos(a) * 5.4, math.sin(a * 1.3) * 3.6, 1.8 + 1.5 * math.sin(a))
		local d0 = (14 - (i % 4)) / FPS
		job(T - d0, d0, function(mk)
			local p = mk(newPart(ICE))
			p.Size = Vector3.one * 0.4
			return function(t, u)
				p.CFrame = mouthCF(ctx) * CFrame.new(start:Lerp(Vector3.zero, u * u)) * CFrame.Angles(a + u * 6, a + u * 4, u * 2)
				p.Size = Vector3.one * lerp(0.45, 0.12, u)
			end
		end)
	end

	-- impact: small shout ring + shimmer ball at the mouth (no big white neon: the place has Bloom)
	job(T, 8 / FPS, function(mk)
		local upd = ring(mk, 12, CYAN, Vector3.new(0.9, 0.16, 0.16))
		local ball = mk(newPart(CYAN, Enum.PartType.Ball, Enum.Material.ForceField))
		return function(t, u)
			local cf = mouthCF(ctx)
			upd(cf * CFrame.Angles(-math.pi / 2, 0, 0), lerp(0.5, 4, u), 0.2 + 0.8 * u, 1)
			ball.CFrame = cf
			ball.Size = Vector3.one * (4 * math.sin(math.pi * u) + 0.1)
			ball.Transparency = 0.2 + 0.8 * u
		end
	end)

	-- scream body 1: sonic waves, a ring of thin neon segments + a shimmering ForceField disc every 3 frames
	for k = 0, math.floor(BREATH * FPS / 3) - 1 do
		job(T + k * 3 / FPS, 14 / FPS, function(mk)
			local upd = ring(mk, 18, DEEP, Vector3.new(1.5, 0.18, 0.18))
			local wave = mk(newPart(CYAN, Enum.PartType.Cylinder, Enum.Material.ForceField))
			local base = mouthCF(ctx)
			return function(t, u)
				local e = 1 - (1 - u) ^ 2
				local cf = base * CFrame.new(0, 0, -lerp(0.4, 26, e))
				local r = lerp(0.8, 10, e)
				upd(cf * CFrame.Angles(-math.pi / 2, 0, 0), r, 0.15 + 0.85 * u, 1 + u)
				wave.CFrame = cf * CFrame.Angles(0, math.pi / 2, 0)
				wave.Size = Vector3.new(0.2, r * 2, r * 2)
				wave.Transparency = 0.35 + 0.65 * u
			end
		end)
	end

	-- scream body 2: shimmering cone that follows the head + frost particles
	job(T, BREATH, function(mk)
		local shell = {}
		for i = 1, 7 do
			shell[i] = mk(newPart(CYAN, Enum.PartType.Cylinder, Enum.Material.ForceField))
		end
		local holder = mk(newPart(WHITE))
		holder.Transparency = 1
		local frost = emitter(holder, {
			EmissionDirection = Enum.NormalId.Front,
			Rate = 70,
			Speed = NumberRange.new(34, 44),
			SpreadAngle = Vector2.new(14, 14),
			Lifetime = NumberRange.new(0.35, 0.5),
			Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.4), NumberSequenceKeypoint.new(1, 1.4) }),
			Transparency = NumberSequence.new(0.2, 1),
			Color = ColorSequence.new(ICE, CYAN),
			LightEmission = 0.5,
			Drag = 2,
		})
		local mist = emitter(holder, {
			Texture = SMOKE,
			EmissionDirection = Enum.NormalId.Front,
			Rate = 30,
			Speed = NumberRange.new(18, 24),
			SpreadAngle = Vector2.new(18, 18),
			Lifetime = NumberRange.new(0.5, 0.7),
			Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 2), NumberSequenceKeypoint.new(1, 7) }),
			Transparency = NumberSequence.new(0.65, 1),
			Color = ColorSequence.new(Color3.fromRGB(170, 215, 240)),
			LightEmission = 0,
		})
		frost.Enabled, mist.Enabled = true, true
		return function(t, u)
			local cf = mouthCF(ctx)
			holder.CFrame = cf
			local grow = math.min(t / (5 / FPS), 1)
			local fade = math.clamp((BREATH - t) / (6 / FPS), 0, 1)
			for i, p in shell do
				local d = ((i - 1) / #shell + t * 1.4) % 1
				p.CFrame = cf * CFrame.new(0, 0, -d * 16 * grow) * CFrame.Angles(0, math.pi / 2, 0)
				local dia = lerp(0.8, 10, d) * grow
				p.Size = Vector3.new(0.3, dia, dia)
				p.Transparency = 1 - (1 - (0.4 + 0.5 * d)) * fade
			end
			if fade < 1 then
				frost.Enabled, mist.Enabled = false, false
			end
		end
	end)

	-- scream body 3: speed lines shooting out of the mouth
	for i = 1, 28 do
		job(T + math.random() * (BREATH - 8 / FPS), 8 / FPS, function(mk)
			local p = mk(newPart(ICE))
			local base = mouthCF(ctx)
			local dir = base:VectorToWorldSpace(Vector3.new(math.random() - 0.5, math.random() - 0.5, -2.6).Unit)
			local w = 0.08 + math.random() * 0.08
			return function(t, u)
				local pos = base.Position + dir * lerp(2, 28, u)
				p.CFrame = CFrame.lookAt(pos, pos + dir)
				p.Size = Vector3.new(w, w, lerp(5, 1, u))
				p.Transparency = 0.2 + 0.8 * u
			end
		end)
	end

	-- FOV punch on the scream
	local cam, fov = workspace.CurrentCamera, nil
	job(T, BREATH, function()
		fov = cam.FieldOfView
		return function(t, u)
			cam.FieldOfView = fov + 7 * (if t < 3 / FPS then t / (3 / FPS) else 1 - u)
		end
	end)
	task.delay(T + BREATH + 0.1, function()
		if fov then
			cam.FieldOfView = fov
		end
	end)

	-- shards blasted out with the breath
	for i = 1, 18 do
		job(T + (2 + i * 1.6) / FPS, 14 / FPS, function(mk)
			local p = mk(studify(newPart(ICE, nil, Enum.Material.Ice)))
			local s = 0.3 + math.random() * 0.36
			local base = mouthCF(ctx)
			local dir = base:VectorToWorldSpace(Vector3.new(math.random() * 1.2 - 0.6, math.random() - 0.5, -1).Unit)
			local dist = 15 + math.random() * 6
			local spin = Vector3.new(math.random() * 5 + 4, math.random() * 5 + 4, 0)
			return function(t, u)
				p.CFrame = CFrame.new(base.Position + dir * dist * u) * CFrame.Angles(spin.X * u, spin.Y * u, 0)
				p.Size = Vector3.one * s * (1 - u * 0.9)
			end
		end)
	end

	-- frost spreading on the ground (Ice material, not neon, so it doesn't bloom white)
	job(T, 40 / FPS, function(mk)
		local upd = ring(mk, 28, Color3.fromRGB(150, 215, 245), Vector3.new(2.6, 0.12, 0.7), Enum.Material.Ice)
		local fill = disc(mk, Color3.fromRGB(175, 225, 250), Enum.Material.Ice)
		return function(t, u)
			local c = Vector3.new(ctx.root.Position.X, groundY(ctx), ctx.root.Position.Z)
			local r = lerp(1.5, 21, math.sqrt(u))
			upd(CFrame.new(c), r, 0.3 + 0.7 * u, 1)
			fill(c - Vector3.new(0, 0.03, 0), r * 2, 0.75 + 0.25 * u)
		end
	end)

	-- light
	job(T - 8 / FPS, BREATH + 14 / FPS, function(mk)
		local holder = mk(newPart(WHITE))
		holder.Transparency = 1
		local l = Instance.new("PointLight")
		l.Color = CYAN
		l.Range = 24
		l.Parent = holder
		return function(t, u)
			holder.CFrame = mouthCF(ctx)
			l.Brightness = if t < 8 / FPS then t / (8 / FPS) * 3 else 3 * (1 - u) + 0.5
		end
	end)

	shake(T, 0.45, BREATH)
end

-- ================================================================== SMASH: ground pound
function FX.Smash(ctx)
	local T = SLAM_HIT
	boost(T - 18 / FPS, 16 / FPS, 4 / FPS, 20 / FPS)
	task.delay(T - 10 / FPS, sound, SFX.Whoosh, ctx.root)
	task.delay(T, sound, SFX.Slam, ctx.root)
	task.delay(T, sound, SFX.Boom, ctx.root)
	task.delay(T + 3 / FPS, sound, SFX.IceBreak, ctx.root)
	local impact = ctx.root.CFrame:PointToWorldSpace(ctx.impact)
	local gy = groundY(ctx)
	local hit = Vector3.new(impact.X, gy, impact.Z)

	-- anticipation 1: ice gauntlets grow on both fists
	local GAUNT = { { Vector3.zero, 1.65 }, { Vector3.new(0.75, 0.6, 0), 0.9 }, { Vector3.new(-0.6, -0.45, 0), 0.96 }, { Vector3.new(0.15, 0.9, 0), 0.78 } }
	for side, hand in ctx.hands do
		for j, g in GAUNT do
			job(T - (18 - j * 2) / FPS, (40 - j * 2) / FPS, function(mk)
				local p = mk(studify(newPart(ICE)))
				p.Transparency = 0.15
				local off = hand[2] + g[1] * Vector3.new(side == 1 and -1 or 1, 1, 1)
				local rot = CFrame.Angles(0.4 * j, 0.7 * j, 0.3)
				return function(t)
					local f = t * FPS
					local s = if f < 12 then f / 12 elseif f < 32 - j * 2 then 1 else math.max(1 - (f - 32 + j * 2) / 8, 0)
					p.CFrame = hand[1].CFrame * CFrame.new(off) * rot
					p.Size = Vector3.one * math.max(g[2] * s, 0.05)
				end
			end)
		end
	end

	-- anticipation 2: red telegraph that fills up until the hit
	job(T - 30 / FPS, 30 / FPS, function(mk)
		local edge = ring(mk, 32, RED, Vector3.new(2.6, 0.15, 0.6))
		local fill = disc(mk, RED)
		return function(t, u)
			local open = math.min(t / (7 / FPS), 1)
			edge(CFrame.new(hit + Vector3.new(0, 0.04, 0)), 12.6 * open, 0.15 + 0.15 * math.sin(t * 30))
			fill(hit, 25.2 * u, 0.6)
		end
	end)

	-- impact: flash ball + 4-point star + light + impact frame
	job(T, 6 / FPS, function(mk)
		local p = mk(newPart(WHITE, Enum.PartType.Ball))
		return function(t, u)
			p.CFrame = CFrame.new(impact)
			p.Size = Vector3.one * (14.4 * math.sin(math.pi * math.min(u * 1.6, 1)) + 0.1)
			p.Transparency = u * 0.9
		end
	end)
	job(T, 7 / FPS, function(mk)
		local a = mk(newPart(WHITE))
		local b = mk(newPart(WHITE))
		return function(t, u)
			local cf = CFrame.lookAt(impact + Vector3.new(0, 3, 0), workspace.CurrentCamera.CFrame.Position)
			local sz = Vector3.new(lerp(18, 30, u), lerp(0.36, 0.06, u), 0.1)
			a.CFrame, b.CFrame = cf, cf * CFrame.Angles(0, 0, math.pi / 2)
			a.Size, b.Size = sz, sz
			a.Transparency, b.Transparency = u, u
		end
	end)
	job(T, 25 / FPS, function(mk)
		local holder = mk(newPart(WHITE))
		holder.Transparency = 1
		holder.CFrame = CFrame.new(impact + Vector3.new(0, 3.6, 0))
		local l = Instance.new("PointLight")
		l.Color = Color3.fromRGB(180, 235, 255)
		l.Range = 45
		l.Parent = holder
		return function(t, u)
			l.Brightness = 12 * (1 - u) ^ 2
		end
	end)
	job(T, 10 / FPS, function(mk)
		local cc = mk(Instance.new("ColorCorrectionEffect"))
		cc.Parent = Lighting
		return function(t)
			if t < 2 / FPS then
				cc.Contrast, cc.Saturation, cc.Brightness, cc.TintColor = 1, -1, 0.25, WHITE
			else
				local k = (t - 2 / FPS) / (8 / FPS)
				cc.Contrast, cc.Saturation, cc.Brightness = 0.3 * (1 - k), 0, 0.1 * (1 - k)
				cc.TintColor = Color3.fromRGB(190, 240, 255):Lerp(WHITE, k)
			end
		end
	end)
	shake(T, 1.3, 22 / FPS)

	-- body: two ground shockwaves + frost dome
	for k = 0, 1 do
		job(T + k * 6 / FPS, 20 / FPS, function(mk)
			local upd = ring(mk, 32, k == 0 and ICE or CYAN, Vector3.new(2.8, 0.35, 0.9))
			local fill = disc(mk, ICE)
			local R = 27 + 9 * k
			return function(t, u)
				local r = lerp(1.5, R, 1 - (1 - u) ^ 2)
				upd(CFrame.new(hit + Vector3.new(0, 0.1 + 0.05 * k, 0)), r, 0.1 + 0.9 * u, 1 - 0.4 * u)
				if k == 0 then
					fill(hit, r * 2, 0.75 + 0.25 * u)
				end
			end
		end)
	end
	job(T, 14 / FPS, function(mk)
		local p = mk(newPart(CYAN))
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = p
		p.CFrame = CFrame.new(hit)
		return function(t, u)
			local e = 1 - (1 - u) ^ 2
			p.Size = Vector3.new(lerp(3, 27, e), lerp(1.8, 13.2, e), lerp(3, 27, e))
			p.Transparency = 0.45 + 0.55 * u
		end
	end)

	-- secondary: stepped stud ice spikes erupt in two rings, then sink
	local TIERS = { { 0, 0.6, 0.7 }, { 0.7, 0.42, 0.6 }, { 1.3, 0.26, 0.5 }, { 1.8, 0.12, 0.35 } }
	for ringI, spec in { { 10, 7.8, 1 }, { 14, 12.9, 5 } } do
		local n, r, delay = spec[1], spec[2], spec[3]
		for i = 1, n do
			local a = 2 * math.pi * (i + 0.5 * (ringI - 1)) / n
			local out = Vector3.new(math.cos(a), 0, math.sin(a))
			local h = (0.8 + math.random() * 0.5) * (ringI == 1 and 1.2 or 1) * 3
			local f0 = delay + (i % 3)
			local base = CFrame.new(hit + out * r) * CFrame.fromAxisAngle(Vector3.yAxis:Cross(out), math.rad(25)) * CFrame.Angles(0, a, 0)
			job(T + f0 / FPS, (46 - f0) / FPS, function(mk)
				local blocks = {}
				for k, tier in TIERS do
					local p = mk(studify(newPart(SPIKE, nil, Enum.Material.Ice)))
					p.Size = Vector3.new(tier[2] * 3, tier[3] * h, tier[2] * 3)
					p.Transparency = 0.05
					blocks[k] = p
				end
				local H = 2.15 * h
				return function(t)
					local f = t * FPS
					local e = if f < 3 then f / 3 * 1.15 elseif f < 5 then lerp(1.15, 1, (f - 3) / 2) else 1
					local sinkStart = 34 - f0
					if f > sinkStart then
						e = math.max(1 - (f - sinkStart) / 12, 0)
					end
					local cf = base * CFrame.new(0, -H * (1 - e), 0)
					for k, tier in TIERS do
						blocks[k].CFrame = cf * CFrame.new(0, (tier[1] + tier[3] / 2) * h, 0)
					end
				end
			end)
		end
	end

	-- secondary: studded debris blocks on ballistic arcs
	local DEB = { Color3.fromRGB(230, 243, 250), Color3.fromRGB(185, 214, 232), Color3.fromRGB(242, 248, 255) }
	for i = 1, 18 do
		job(T + 1 / FPS, 33 / FPS, function(mk)
			local p = mk(studify(newPart(DEB[i % 3 + 1], nil, if i % 3 == 0 then Enum.Material.Ice else Enum.Material.Plastic)))
			local s = 0.54 + math.random() * 0.66
			local a = math.random() * math.pi * 2
			local sp = (4 + math.random() * 5) * 3
			local v = Vector3.new(math.cos(a) * sp, (6 + math.random() * 5) * 3, math.sin(a) * sp)
			p.Size = Vector3.one * s
			return function(t, u)
				local pos = impact + v * t + Vector3.new(0, 0.5 * G * t * t + 0.6, 0)
				if pos.Y < gy + s / 2 then
					pos = Vector3.new(pos.X, gy + s / 2, pos.Z)
				end
				p.CFrame = CFrame.new(pos) * CFrame.Angles(u * 9 + i, u * 7, u * 5)
				p.Size = Vector3.one * s * (if u > 0.75 then (1 - u) * 4 else 1)
			end
		end)
	end

	-- dissipation: snow puffs + glowing cracks + snow burst
	for i = 1, 12 do
		local a = 2 * math.pi * i / 12 + (math.random() - 0.5) * 0.4
		local dir = Vector3.new(math.cos(a), 0, math.sin(a))
		local endS = (1 + math.random() * 0.5) * 6
		local lift = (0.6 + math.random() * 0.8) * 3
		job(T + 1 / FPS, 30 / FPS, function(mk)
			local p = mk(newPart(WHITE, Enum.PartType.Ball, Enum.Material.SmoothPlastic))
			return function(t, u)
				p.CFrame = CFrame.new(hit + dir * lerp(2.4, 11.4, u) + Vector3.new(0, lerp(1.2, lift, u), 0))
				p.Size = Vector3.one * lerp(2.4, endS, u)
				p.Transparency = lerp(0.15, 1, u)
			end
		end)
	end
	for i = 1, 9 do
		local a = 2 * math.pi * i / 9 + (math.random() - 0.5) * 0.5
		local pts = { hit }
		for k = 1, 3 do
			a += (math.random() - 0.5) * 0.8
			pts[k + 1] = pts[k] + Vector3.new(math.cos(a), 0, math.sin(a)) * (3 + math.random() * 1.8)
		end
		for k = 1, 3 do
			local mid, d = (pts[k] + pts[k + 1]) / 2, pts[k + 1] - pts[k]
			job(T + (k - 1) / FPS, (49 - k) / FPS, function(mk)
				local p = mk(newPart(CRACK))
				p.CFrame = CFrame.lookAt(mid + Vector3.new(0, 0.02, 0), mid + d + Vector3.new(0, 0.02, 0))
				local w = 0.42 - 0.1 * (k - 1)
				return function(t)
					local f = t * FPS
					p.Size = Vector3.new(w, 0.09, d.Magnitude * math.min(f / 2, 1))
					p.Transparency = if f < 30 then 0 else (f - 30) / 18
				end
			end)
		end
	end
	task.delay(T, function()
		local holder = newPart(WHITE)
		holder.Transparency = 1
		holder.CFrame = CFrame.new(hit + Vector3.new(0, 1, 0))
		local burst = emitter(holder, {
			Texture = SMOKE,
			EmissionDirection = Enum.NormalId.Top,
			Speed = NumberRange.new(18, 34),
			SpreadAngle = Vector2.new(75, 75),
			Lifetime = NumberRange.new(0.8, 1.4),
			Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 3), NumberSequenceKeypoint.new(1, 9) }),
			Transparency = NumberSequence.new(0.3, 1),
			Color = ColorSequence.new(WHITE),
			LightEmission = 0.3,
			Drag = 3,
			Acceleration = Vector3.new(0, -10, 0),
		})
		local glitter = emitter(holder, {
			EmissionDirection = Enum.NormalId.Top,
			Speed = NumberRange.new(25, 45),
			SpreadAngle = Vector2.new(80, 80),
			Lifetime = NumberRange.new(0.6, 1),
			Size = NumberSequence.new(0.6, 0),
			Color = ColorSequence.new(ICE),
			Drag = 2,
			Acceleration = Vector3.new(0, -40, 0),
		})
		burst:Emit(45)
		glitter:Emit(80)
		Debris:AddItem(holder, 2)
	end)
end

-- ================================================================== footsteps while walking
function FX.Footstep(ctx, side: string)
	local foot = ctx.feet[side]
	if not foot then
		return
	end
	local pos = Vector3.new(foot.Position.X, groundY(ctx), foot.Position.Z)
	sound(SFX.Step, foot)
	shake(0, 0.25, 0.18)
	job(0, 10 / FPS, function(mk)
		local upd = ring(mk, 10, WHITE, Vector3.new(1.2, 0.2, 0.4))
		return function(t, u)
			upd(CFrame.new(pos), lerp(1, 5, u), 0.3 + 0.7 * u, 1)
		end
	end)
	local holder = newPart(WHITE)
	holder.Transparency = 1
	holder.CFrame = CFrame.new(pos + Vector3.new(0, 0.5, 0))
	emitter(holder, {
		Texture = SMOKE,
		EmissionDirection = Enum.NormalId.Top,
		Speed = NumberRange.new(4, 9),
		SpreadAngle = Vector2.new(70, 70),
		Lifetime = NumberRange.new(0.5, 0.9),
		Size = NumberSequence.new(1.2, 3.5),
		Transparency = NumberSequence.new(0.4, 1),
		Color = ColorSequence.new(WHITE),
		LightEmission = 0.2,
	}):Emit(8)
	Debris:AddItem(holder, 1.5)
end

FX.ROAR_HIT, FX.SLAM_HIT = ROAR_HIT, SLAM_HIT
return FX
