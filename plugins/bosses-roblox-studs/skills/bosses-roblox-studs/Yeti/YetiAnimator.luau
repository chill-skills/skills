-- Plays the Blender clips from YetiData on the boss Motor6Ds (client). Call :Step(dt) every frame.
local Animator = {}
Animator.__index = Animator

-- clips = YetiClips module: { Bones = {names}, Clips = { Name = { Length, Keys = { {frame, {q per bone..., rootXYZ}} } } } }
function Animator.new(model, data, clips)
	local self = setmetatable({}, Animator)
	self.Fps = data.Fps
	self.Motors = {}
	for _, m in model:WaitForChild("Joints"):GetChildren() do
		self.Motors[m.Name] = m
	end
	local bones = clips.Bones
	local n = #bones
	self.Clips = {}
	for name, clip in clips.Clips do
		local keys = {}
		for i, k in clip.Keys do
			local v, pose = k[2], {}
			for b, bone in bones do
				local o = (b - 1) * 4
				pose[bone] = CFrame.new(0, 0, 0, v[o + 1], v[o + 2], v[o + 3], v[o + 4])
			end
			local r = n * 4
			pose[bones[1]] = CFrame.new(v[r + 1], v[r + 2], v[r + 3]) * pose[bones[1]] -- root carries the translation
			keys[i] = { k[1], pose }
		end
		self.Clips[name] = { Length = clip.Length, Keys = keys }
	end
	self.Time = 0
	self.Speed = 1
	return self
end

-- linear between keys: clips are baked every 2 frames with LINEAR interpolation in Blender (easing is in the bake)
local function sample(keys, frame)
	for i = 1, #keys - 1 do
		local a, b = keys[i], keys[i + 1]
		if frame <= b[1] then
			return a[2], b[2], math.clamp((frame - a[1]) / (b[1] - a[1]), 0, 1)
		end
	end
	local last = keys[#keys][2]
	return last, last, 0
end

-- returns the clip duration in seconds
function Animator:Play(name: string, loop: boolean, fade: number?)
	local snap = {}
	for bone, m in self.Motors do
		snap[bone] = m.Transform
	end
	self.From, self.Fade, self.FadeT = snap, fade or 0.2, 0
	self.Name, self.Clip, self.Loop, self.Time = name, self.Clips[name], loop, 0
	return self.Clip.Length / self.Fps
end

function Animator:Frame()
	return self.Time * self.Fps
end

function Animator:Step(dt: number)
	local clip = self.Clip
	if not clip then
		return
	end
	self.Time += dt * self.Speed
	local frame = self.Time * self.Fps
	if frame >= clip.Length then
		if self.Loop then
			frame %= clip.Length
			self.Time = frame / self.Fps
		else
			frame = clip.Length
		end
	end
	local a, b, u = sample(clip.Keys, frame)
	self.FadeT += dt
	local f = if self.Fade > 0 then math.min(self.FadeT / self.Fade, 1) else 1
	for bone, m in self.Motors do
		local cf = a[bone]:Lerp(b[bone], u)
		m.Transform = if f < 1 then self.From[bone]:Lerp(cf, f) else cf
	end
end

return Animator
