-- Talent plans. Steps are { talent name, cumulative target rank, tree, row, col }.
-- Level ranges are computed (ns.ComputeLevels), not stored: the first point is level 10 and each
-- point is one level. A step's points = its target minus the highest earlier target of the same talent.
local _, ns = ...
ns = ns or {}

ns.FIRST_LEVEL = 10

ns.Plans = {
  frost = {
    class = "MAGE", display = "Frost (leveling)",
    steps = {
      { "Precision", 2, "Frost", 1, 3 },
      { "Improved Frostbolt", 3, "Frost", 1, 2 },
      { "Frostbite", 3, "Frost", 2, 2 },
      { "Improved Frostbolt", 5, "Frost", 1, 2 },
      { "Ice Lance", 1, "Frost", 3, 3 },
      { "Ice Shards", 4, "Frost", 2, 1 },
      { "Shatter", 3, "Frost", 4, 4 },
      { "Ice Block", 1, "Frost", 4, 2 },
      { "Ice Shards", 5, "Frost", 2, 1 },
      { "Fingers of Frost", 2, "Frost", 5, 3 },
      { "Cold Snap", 1, "Frost", 5, 2 },
      { "Improved Cone of Cold", 2, "Frost", 5, 1 },
      { "Winter's Chill", 5, "Frost", 6, 3 },
      { "Ice Barrier", 1, "Frost", 7, 2 },
      { "Precision", 3, "Frost", 1, 3 },
      { "Improved Cone of Cold", 3, "Frost", 5, 1 },
      { "Frost Channeling", 3, "Frost", 3, 1 },
      { "Permafrost", 3, "Frost", 2, 4 },
      { "Improved Blizzard", 3, "Frost", 3, 2 },
      { "Improved Frost Nova", 2, "Frost", 2, 3 },
      { "Arctic Reach", 2, "Frost", 4, 1 },
      { "Frost Warding", 2, "Frost", 1, 1 },
      { "Improved Channeling", 3, "Arcane", 1, 2 },
    },
  },
  ret = {
    class = "PALADIN", display = "Retribution (leveling)",
    steps = {
      { "Benediction", 5, "Retribution", 1, 3 },
      { "Improved Judgement", 2, "Retribution", 2, 1 },
      { "Sanctified Judgement", 3, "Retribution", 2, 3 },
      { "Seal of Command", 1, "Retribution", 3, 3 },
      { "Pursuit of Justice", 2, "Retribution", 3, 4 },
      { "Conviction", 3, "Retribution", 2, 2 },
      { "Two-Handed Weapon Specialization", 3, "Retribution", 4, 4 },
      { "Sacred Arbiter", 1, "Retribution", 4, 2 },
      { "Vengeance", 3, "Retribution", 5, 3 },
      { "Repentance", 1, "Retribution", 5, 2 },
      { "Vindication", 1, "Retribution", 3, 1 },
      { "Champion of the Light", 5, "Retribution", 6, 3 },
      { "Unsealed Wrath", 1, "Retribution", 7, 2 },
      { "Divine Strength", 5, "Holy", 1, 3 },
      { "Improved Seals", 5, "Holy", 2, 3 },
      { "Holy Conduit", 2, "Holy", 3, 3 },
      { "Divine Intellect", 5, "Protection", 1, 2 },
      { "Precision", 3, "Protection", 2, 1 },
    },
  },
  holy = {
    class = "PALADIN", display = "Holy (healing)",
    steps = {
      { "Spiritual Focus", 5, "Holy", 1, 2 },
      { "Reverence", 2, "Holy", 2, 2 },
      { "Healing Light", 3, "Holy", 2, 1 },
      { "Purifying Power", 2, "Holy", 2, 4 },
      { "Illumination", 5, "Holy", 3, 2 },
      { "Divine Favor", 1, "Holy", 3, 1 },
      { "Oath of Light", 1, "Holy", 4, 3 },
      { "Infusion of Light", 2, "Holy", 4, 2 },
      { "Divine Precision", 2, "Holy", 4, 1 },
      { "Holy Shock", 1, "Holy", 5, 2 },
      { "Boundless Light", 2, "Holy", 5, 3 },
      { "Holy Power", 5, "Holy", 6, 3 },
      { "Light's Vigil", 1, "Holy", 7, 2 },
      { "Divine Intellect", 5, "Protection", 1, 2 },
    },
  },
}

-- order the plans are cycled in, per class
ns.PlanOrder = {
  MAGE = { "frost" },
  PALADIN = { "ret", "holy" },
}

-- default plan per class and spec group (1 = primary, 2 = secondary)
ns.DefaultPlan = {
  MAGE = { "frost", "frost" },
  PALADIN = { "ret", "holy" },
}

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

for key, plan in pairs(ns.Plans) do
  plan.key = key
  ns.ComputeLevels(plan)
end
