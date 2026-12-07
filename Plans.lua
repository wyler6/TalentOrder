-- Plan helpers. The addon ships with no plans: every plan is imported by the user (saved in
-- TalentOrderDB.custom and registered into ns.Plans / ns.PlanOrder by TalentOrder.lua).
-- Steps are { talent name, cumulative target rank, tree, row, col }.
-- Level ranges are computed (ns.ComputeLevels), not stored: the first point is level 10 and each
-- point is one level. A step's points = its target minus the highest earlier target of the same talent.
local _, ns = ...
ns = ns or {}

ns.FIRST_LEVEL = 10

ns.Plans = {}

-- order the plans are cycled in, per class
ns.PlanOrder = {}

-- sets step.lo / step.hi (first and last level) on every step of a plan
function ns.ComputeLevels(plan)
  local level = ns.FIRST_LEVEL
  local prev = {}
  for _, s in ipairs(plan.steps) do
    local pts = s[2] - (prev[s[1]] or 0)
    s.lo = level
    s.hi = level + pts - 1
    level = level + pts
    prev[s[1]] = s[2]
  end
end
