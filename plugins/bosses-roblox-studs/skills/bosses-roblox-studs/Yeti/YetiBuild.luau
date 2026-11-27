-- Builds the stud yeti from YetiData (Edit time, run once by install.luau).
-- One Part per Blender box, welded to an invisible bone part; bone parts are chained with Motor6D (Joints folder),
-- so YetiAnimator only has to write Motor6D.Transform.
local STUD_FACES = { "TopSurface", "BottomSurface", "FrontSurface", "BackSurface", "LeftSurface", "RightSurface" }

local function studify(p)
	for _, f in STUD_FACES do
		p[f] = Enum.SurfaceType.Studs
	end
end

return function(data, place: CFrame)
	local model = Instance.new("Model")
	model.Name = "YetiBoss"

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanQuery = false
	root.CFrame = place
	root.Parent = model
	model.PrimaryPart = root

	local joints = Instance.new("Folder")
	joints.Name = "Joints"
	joints.Parent = model

	local bones, heads = {}, {}
	for _, b in data.Bones do -- parents come before children in the export
		local name, parentName, pos = b[1], b[2], b[3]
		heads[name] = pos
		local p = Instance.new("Part")
		p.Name = "B_" .. name
		p.Size = Vector3.one * 0.4
		p.Transparency = 1
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Massless = true
		p.CFrame = place * CFrame.new(pos)
		p.Parent = model
		bones[name] = p

		local m = Instance.new("Motor6D")
		m.Name = name
		m.Part0 = parentName and bones[parentName] or root
		m.Part1 = p
		m.C0 = CFrame.new(pos - (parentName and heads[parentName] or Vector3.zero))
		m.Parent = joints
	end

	for _, bx in data.Boxes do
		local bone, k, size, pos, xv, yv, zv = table.unpack(bx)
		local glow = k == "EY" or k == "IC"
		local p = Instance.new("Part")
		p.Name = k
		p.Size = size
		p.CFrame = place * CFrame.fromMatrix(pos, xv, yv, zv)
		p.Color = Color3.fromHex(data.Colors[k])
		p.Material = glow and Enum.Material.Neon or Enum.Material.Plastic
		if not glow then
			studify(p)
		end
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Massless = true
		local w = Instance.new("WeldConstraint")
		w.Part0 = bones[bone]
		w.Part1 = p
		w.Parent = p
		p.Parent = model
	end

	-- eye glow (pulsed by YetiFX) and a solid hitbox so players can't walk through the boss
	local eye = Instance.new("PointLight")
	eye.Name = "EyeLight"
	eye.Color = Color3.fromRGB(110, 225, 255)
	eye.Range = 10
	eye.Brightness = 1.5
	eye.Parent = bones.head

	local hit = Instance.new("Part")
	hit.Name = "Hitbox"
	hit.Size = Vector3.new(16, 19, 9)
	hit.Transparency = 1
	hit.Massless = true
	hit.CFrame = place * CFrame.new(0, 9.5, 0)
	local hw = Instance.new("WeldConstraint")
	hw.Part0 = root
	hw.Part1 = hit
	hw.Parent = hit
	hit.Parent = model

	return model
end
