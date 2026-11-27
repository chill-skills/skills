-- ModelDemo (LocalScript en StarterPlayerScripts): reproduce todos los clips de un modelo armado con StudBuild.
-- Cambiar NAME por el nombre del modelo (los modulos <NAME>Data y <NAME>Clips tienen que estar en ReplicatedStorage).
local NAME = "Pajaro"
local RS = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Animator = require(RS:WaitForChild("ModelAnimator"))
local ClipFx = require(RS:WaitForChild("ClipFx"))
local Data = require(RS:WaitForChild(NAME .. "Data"))
local Clips = require(RS:WaitForChild(NAME .. "Clips"))
local model = workspace:WaitForChild(NAME)
local anim = Animator.new(model, Data, Clips)
local fx = ClipFx.new(model, Clips)
RunService.RenderStepped:Connect(function(dt)
	anim:Step(dt)
	fx:Step(anim.Name, anim:Frame())
end)
local names = {}
for n in Clips.Clips do table.insert(names, n) end
table.sort(names)
while model.Parent do
	for _, n in names do
		local d = anim:Play(n, Clips.Loop[n])
		task.wait(Clips.Loop[n] and math.max(d * 2, 3) or d + 0.5)
	end
end
