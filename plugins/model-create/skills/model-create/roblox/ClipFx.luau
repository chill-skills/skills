-- ClipFx (ModuleScript, CLIENTE): dibuja los eventos Fx de un <Nombre>Clips (humo, soplidos, vortice, texto).
--   local fx = require(ClipFx).new(model, require(CamionClips))
--   RunService.RenderStepped:Connect(function(dt) anim:Step(dt); fx:Step(anim.Name, anim:Frame()) end)
-- Cada evento sale de la parte-hueso "B_<bone>"; from/to son offsets en studs (sin rotar, ejes del mundo).
local IMAGES = {
	smoke = "rbxasset://textures/particles/smoke_main.dds",
	puff = "rbxasset://textures/particles/smoke_main.dds",
	vortex = "rbxasset://textures/particles/sparkles_main.dds",
}

local Fx = {}
Fx.__index = Fx

function Fx.new(model: Model, clips: any)
	local self = setmetatable({}, Fx)
	self.model, self.clips = model, clips
	self.guis = {} :: { [number]: BillboardGui }
	self.lastClip, self.lastFrame = nil :: string?, -1
	return self
end

local function make(e, adornee: BasePart): BillboardGui
	local gui = Instance.new("BillboardGui")
	gui.Name = "ClipFx"
	gui.Adornee = adornee
	gui.LightInfluence = 0
	gui.Size = UDim2.fromScale(1, 1)
	if e.type == "text" then
		local l = Instance.new("TextLabel")
		l.Name = "Item"
		l.BackgroundTransparency = 1
		l.Size = UDim2.fromScale(1, 1)
		l.Font = Enum.Font.FredokaOne
		l.Text = e.text
		l.TextScaled = true
		l.TextColor3 = Color3.fromHex(e.color)
		local s = Instance.new("UIStroke")
		s.Thickness = 3
		s.Parent = l
		l.Parent = gui
	else
		local i = Instance.new("ImageLabel")
		i.Name = "Item"
		i.BackgroundTransparency = 1
		i.Size = UDim2.fromScale(1, 1)
		i.Image = IMAGES[e.type] or IMAGES.smoke
		i.ImageColor3 = Color3.fromHex(e.color)
		i.Parent = gui
	end
	gui.Parent = adornee
	return gui
end

function Fx:Clear()
	for _, g in self.guis do g:Destroy() end
	table.clear(self.guis)
end

function Fx:Step(clipName: string?, frame: number)
	if clipName ~= self.lastClip or frame < self.lastFrame then self:Clear() end
	self.lastClip, self.lastFrame = clipName, frame
	if not clipName then return end
	for i, e in self.clips.Fx or {} do
		if e.clip ~= clipName then continue end
		local u = (frame - e.start) / e.life
		local gui = self.guis[i]
		if u < 0 or u > 1 then
			if gui then gui:Destroy(); self.guis[i] = nil end
			continue
		end
		if not gui then
			local part = self.model:FindFirstChild("B_" .. e.bone, true)
			if not part or not part:IsA("BasePart") then continue end
			gui = make(e, part)
			self.guis[i] = gui
		end
		local f, t = e.from, e.to
		gui.StudsOffsetWorldSpace = Vector3.new(f[1] + (t[1] - f[1]) * u, f[2] + (t[2] - f[2]) * u, f[3] + (t[3] - f[3]) * u)
		local s = e.size[1] + (e.size[2] - e.size[1]) * u
		gui.Size = UDim2.fromScale(s, s)
		local alpha = (e.opacity or 1) * math.min(1, u * 5) * math.min(1, (1 - u) * 3)
		local item = gui:FindFirstChild("Item") :: GuiObject
		if item:IsA("TextLabel") then
			item.TextTransparency = 1 - alpha
			item.Rotation = 14 * math.sin(u * 6)
			local st = item:FindFirstChildOfClass("UIStroke")
			if st then st.Transparency = 1 - alpha end
		elseif item:IsA("ImageLabel") then
			item.ImageTransparency = 1 - alpha
			item.Rotation = if e.type == "vortex" then u * 540 else 40 * u
		end
	end
end

return Fx
