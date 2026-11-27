-- StudBuild (ModuleScript): arma un modelo desde un <Nombre>Data (CamionData, BrazoRData, BrazoLData, ...).
-- Misma estructura que Bosses_Roblox_Studs/_comun/ModelBuild, asi anima con el mismo ModelAnimator:
--   Root (invisible) -> partes-hueso "B_<hueso>" unidas con Motor6D (carpeta Joints) -> piezas soldadas (Weld).
-- Look del visor: Plastic LISO (sin studs), grano Pixel (Texture en las 6 caras) y outline leve (SelectionBox).
-- Crea un Attachment por cada entrada de Data.Attach, en su parte-hueso (ej. "GrabPoint" en B_claw).
--
-- local model = require(StudBuild)(require(CamionData), {
--     place = CFrame.new(0, 0, 0), name = "Camion", grainId = "rbxassetid://...",
--     anchored = true,      -- false si va soldado a otra cosa (chasis, otro modelo)
--     outline = true,
-- })

local FACES = { Enum.NormalId.Top, Enum.NormalId.Bottom, Enum.NormalId.Front, Enum.NormalId.Back, Enum.NormalId.Left, Enum.NormalId.Right }
local SURFACES = { "TopSurface", "BottomSurface", "FrontSurface", "BackSurface", "LeftSurface", "RightSurface" }
local GRAIN_STUDS = 8
local OUTLINE_COLOR = Color3.fromHex("08090c")
local OUTLINE_TRANSPARENCY = 0.78
local OUTLINE_THICKNESS = 0.015

return function(data, opts)
	opts = opts or {}
	local place: CFrame = opts.place or CFrame.new()
	local glow = data.Glow or {}
	local model = Instance.new("Model")
	model.Name = opts.name or "StudModel"

	local root = Instance.new("Part")
	root.Name = "Root"
	root.Size = Vector3.one
	root.Transparency = 1
	root.Anchored = opts.anchored ~= false
	root.CanCollide, root.CanQuery, root.CanTouch = false, false, false
	root.CFrame = place
	root.Parent = model
	model.PrimaryPart = root

	local joints = Instance.new("Folder")
	joints.Name = "Joints"
	joints.Parent = model

	local bones, heads = {}, {}
	for _, b in data.Bones do
		local boneName, parentName, pos = b[1], b[2], b[3]
		heads[boneName] = pos
		local p = Instance.new("Part")
		p.Name = "B_" .. boneName
		p.Size = Vector3.one * 0.4
		p.Transparency = 1
		p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
		p.Massless = true
		p.CFrame = place * CFrame.new(pos)
		p.Parent = model
		bones[boneName] = p
		local m = Instance.new("Motor6D")
		m.Name = boneName
		m.Part0 = parentName and bones[parentName] or root
		m.Part1 = p
		m.C0 = CFrame.new(pos - (parentName and heads[parentName] or Vector3.zero))
		m:SetAttribute("Parent", parentName or "")
		m:SetAttribute("BaseC0", m.C0.Position)
		m.Parent = joints
	end

	for _, bx in data.Boxes do
		local bone, k, size, pos, xv, yv, zv = table.unpack(bx)
		local cf = CFrame.fromMatrix(pos, xv, yv, zv)
		local p = Instance.new("Part")
		p.Name = k
		p.Size = size
		p.Color = Color3.fromHex(data.Colors[k])
		p.CanCollide, p.CanQuery, p.CanTouch = false, false, false
		p.Massless = true
		p:SetAttribute("BaseSize", size)
		if glow[k] then
			p.Material = Enum.Material.Neon
		else
			p.Material = Enum.Material.Plastic
			for _, s in SURFACES do p[s] = Enum.SurfaceType.Smooth end
			if opts.grainId then
				for _, face in FACES do
					local t = Instance.new("Texture")
					t.Name = "Grain"
					t.Face = face
					t.Texture = opts.grainId
					t.StudsPerTileU, t.StudsPerTileV = GRAIN_STUDS, GRAIN_STUDS
					t.Parent = p
				end
			end
			if opts.outline ~= false then
				local sb = Instance.new("SelectionBox")
				sb.Name = "Outline"
				sb.Adornee = p
				sb.Color3 = OUTLINE_COLOR
				sb.Transparency = OUTLINE_TRANSPARENCY
				sb.LineThickness = OUTLINE_THICKNESS
				sb.SurfaceTransparency = 1
				sb.Parent = p
			end
		end
		p.CFrame = place * cf
		local w = Instance.new("Weld")
		w.Part0 = bones[bone]
		w.Part1 = p
		w.C0 = CFrame.new(heads[bone]):Inverse() * cf
		w:SetAttribute("BaseOffset", w.C0.Position)
		w.Parent = p
		p.Parent = model
	end

	for attName, a in data.Attach or {} do
		local bone, pos = a[1], a[2]
		local at = Instance.new("Attachment")
		at.Name = attName
		at.Position = pos - heads[bone]   -- las partes-hueso estan alineadas al mundo en reposo
		at.Parent = bones[bone]
	end
	return model
end
