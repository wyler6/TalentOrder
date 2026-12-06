-- Import.lua: pure logic for importing and exporting plans (no frames). Fills the shared table ns.
-- Formats: a share string (TO1:CLASS:name:talent=rank;...) and a plain text list (one talent per line).
-- New formats (for example talent calculator links) are added by appending to ns.ImportFormats.
local ADDON, ns = ...
ns = ns or {}

local EN_DASH = "\226\128\147"
local BULLET = "\226\128\162"
local MAX_POINTS = 51
local TREE_STEP = 600 -- node grid cell of the trait tree (same value as ToonExport)

---------------------------------------------------------------------------------------------------
-- WoW API helpers (shared with TalentOrder.lua)
---------------------------------------------------------------------------------------------------
local function sane(v)
  if v ~= nil and type(issecretvalue) == "function" then
    local ok, s = pcall(issecretvalue, v)
    if ok and s then return nil end
  end
  return v
end

local function pass(ok, ...)
  if ok then return ... end
  return nil
end

local function safe(fn, ...)
  return pass(pcall(fn, ...))
end

local function clean(t)
  if type(t) == "string" and t ~= "" then return t end
  return nil
end

local function spellNameOf(spellID)
  if not spellID then return nil end
  if C_Spell and C_Spell.GetSpellName then
    local n = clean(sane(safe(C_Spell.GetSpellName, spellID)))
    if n then return n end
  end
  if C_Spell and C_Spell.GetSpellInfo then
    local i = safe(C_Spell.GetSpellInfo, spellID)
    if type(i) == "table" and clean(sane(i.name)) then return i.name end
  end
  if GetSpellInfo then return clean(sane(safe(GetSpellInfo, spellID))) end
  return nil
end

local function traitNodeName(configID, ni)
  local entryID
  if type(ni.activeEntry) == "table" then entryID = ni.activeEntry.entryID else entryID = ni.activeEntry end
  if not entryID and type(ni.entryIDs) == "table" then entryID = ni.entryIDs[1] end
  if not entryID or not C_Traits.GetEntryInfo then return nil end
  local ei = safe(C_Traits.GetEntryInfo, configID, entryID)
  local di = type(ei) == "table" and ei.definitionID and C_Traits.GetDefinitionInfo
    and safe(C_Traits.GetDefinitionInfo, ei.definitionID)
  if type(di) ~= "table" then return nil end
  return clean(sane(di.overrideName)) or spellNameOf(sane(di.spellID or di.overriddenSpellID))
end

ns.Sane, ns.Safe, ns.Clean, ns.TraitNodeName = sane, safe, clean, traitNodeName

local function playerClass()
  local c = select(2, safe(UnitClass, "player"))
  return type(c) == "string" and c or nil
end
ns.PlayerClass = playerClass

-- localized class name for a class token, falling back to a capitalized token
function ns.ClassLabel(token)
  if token == nil then return "your class" end
  if token == playerClass() then
    local n = safe(UnitClass, "player")
    if clean(sane(n)) then return n end
  end
  return token:sub(1, 1):upper() .. token:sub(2):lower()
end

---------------------------------------------------------------------------------------------------
-- talent catalog: every visible talent of the player's class with its tree, row and column
---------------------------------------------------------------------------------------------------
-- Forever has one spec per class, so the three trees are named from the fixed Classic order, left to right.
local TREE_NAMES = {
  PALADIN = { "Holy", "Protection", "Retribution" }, WARRIOR = { "Arms", "Fury", "Protection" },
  HUNTER = { "Beast Mastery", "Marksmanship", "Survival" }, ROGUE = { "Assassination", "Combat", "Subtlety" },
  PRIEST = { "Discipline", "Holy", "Shadow" }, SHAMAN = { "Elemental", "Enhancement", "Restoration" },
  MAGE = { "Arcane", "Fire", "Frost" }, WARLOCK = { "Affliction", "Demonology", "Destruction" },
  DRUID = { "Balance", "Feral Combat", "Restoration" },
}

local function tabNameFor(index, classID)
  local names = TREE_NAMES[playerClass() or ""]
  if names and names[index] then return names[index] end
  if GetSpecializationInfoForClassID and classID then
    local _, name = safe(GetSpecializationInfoForClassID, classID, index)
    if clean(sane(name)) then return name end
  end
  return "Tree " .. index
end

function ns.TalentCatalog(configID)
  if not (C_Traits and C_Traits.GetConfigInfo and C_Traits.GetTreeNodes and C_Traits.GetNodeInfo) then
    return nil
  end
  if not configID and C_ClassTalents and C_ClassTalents.GetActiveConfigID then
    configID = sane(safe(C_ClassTalents.GetActiveConfigID))
  end
  if not configID then return nil end
  local ci = safe(C_Traits.GetConfigInfo, configID)
  if type(ci) ~= "table" or type(ci.treeIDs) ~= "table" then return nil end
  local nodes, treeIdx, allPos = {}, {}, true
  for ti, treeID in ipairs(ci.treeIDs) do
    treeIdx[treeID] = ti
    local ids = safe(C_Traits.GetTreeNodes, treeID)
    if type(ids) == "table" then
      for _, nodeID in ipairs(ids) do
        local ni = safe(C_Traits.GetNodeInfo, configID, nodeID)
        if type(ni) == "table" and ni.isVisible ~= false then
          local name = traitNodeName(configID, ni)
          if name then
            if type(ni.posX) ~= "number" or type(ni.posY) ~= "number" then allPos = false end
            nodes[#nodes + 1] = { ni = ni, treeID = treeID, name = name }
          end
        end
      end
    end
  end
  if #nodes == 0 then return nil end

  local tabOf
  if allPos then
    -- the two widest gaps between x positions separate the three trees (wider than one column)
    local xs, seenx = {}, {}
    for _, n in ipairs(nodes) do
      if not seenx[n.ni.posX] then seenx[n.ni.posX] = true; xs[#xs + 1] = n.ni.posX end
    end
    table.sort(xs)
    local gaps = {}
    for i = 2, #xs do gaps[#gaps + 1] = { gap = xs[i] - xs[i - 1], at = xs[i] } end
    table.sort(gaps, function(g1, g2) return g1.gap > g2.gap end)
    local bounds = { xs[1] }
    if #gaps >= 2 and gaps[2].gap > TREE_STEP then
      bounds[2], bounds[3] = gaps[1].at, gaps[2].at
      table.sort(bounds)
    end
    if #bounds == 3 then
      tabOf = function(n)
        local t = 1
        for i = 2, #bounds do if n.ni.posX >= bounds[i] then t = i end end
        return t
      end
    end
  end
  tabOf = tabOf or function(n) return treeIdx[n.treeID] or 1 end

  local classID = select(3, safe(UnitClass, "player"))
  local tabs = {}
  for _, n in ipairs(nodes) do
    local t = tabOf(n)
    tabs[t] = tabs[t] or {}
    table.insert(tabs[t], n)
  end
  local out = {}
  for ti, list in pairs(tabs) do
    local minX, minY
    if allPos then
      for _, n in ipairs(list) do
        if not minX or n.ni.posX < minX then minX = n.ni.posX end
        if not minY or n.ni.posY < minY then minY = n.ni.posY end
      end
      table.sort(list, function(a, b)
        if a.ni.posY ~= b.ni.posY then return a.ni.posY < b.ni.posY end
        return a.ni.posX < b.ni.posX
      end)
    end
    local treeName = tabNameFor(ti, classID)
    for _, n in ipairs(list) do
      local key = n.name:lower()
      if not out[key] then
        local row, col
        if allPos then
          row = math.floor((n.ni.posY - minY) / TREE_STEP + 0.5) + 1
          col = math.floor((n.ni.posX - minX) / TREE_STEP + 0.5) + 1
        end
        out[key] = { name = n.name, max = tonumber(sane(n.ni.maxRanks)), tree = treeName, row = row, col = col }
      end
    end
  end
  return out
end

---------------------------------------------------------------------------------------------------
-- small string tools
---------------------------------------------------------------------------------------------------
local function trim(s) return (s:match("^%s*(.-)%s*$")) end

local function normalize(s)
  s = s:gsub("\226\128\153", "'"):gsub("\226\128\152", "'"):gsub("\194\160", " ")
  return s
end

local function collapse(s) return (trim(s):gsub("%s+", " ")) end

local function levenshtein(a, b)
  local la, lb = #a, #b
  local prev, cur = {}, {}
  for j = 0, lb do prev[j] = j end
  for i = 1, la do
    cur[0] = i
    local ca = a:byte(i)
    for j = 1, lb do
      local cost = (ca == b:byte(j)) and 0 or 1
      cur[j] = math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
    end
    prev, cur = cur, prev
  end
  return prev[lb]
end

local function suggest(key, catalog)
  local best, bestDist
  for k, info in pairs(catalog) do
    if math.abs(#k - #key) <= 3 then
      local d = levenshtein(key, k)
      if d <= 3 and (not bestDist or d < bestDist or (d == bestDist and info.name < best)) then
        best, bestDist = info.name, d
      end
    end
  end
  return best
end

function ns.SanitizePlanName(s)
  s = tostring(s or "")
  s = s:gsub("[:;=|]", ""):gsub("[\r\n]+", " ")
  s = collapse(s)
  if #s > 40 then s = trim(s:sub(1, 40)) end
  return s
end

-- total points a plan spends: the highest target of every talent, summed
function ns.PlanPoints(steps)
  local best, total = {}, 0
  for _, s in ipairs(steps) do
    local k = s[1]:lower()
    if not best[k] or s[2] > best[k] then
      total = total + s[2] - (best[k] or 0)
      best[k] = s[2]
    end
  end
  return total
end

---------------------------------------------------------------------------------------------------
-- shared validation: entries { label, name, target|nil } -> steps, errors, warnings
---------------------------------------------------------------------------------------------------
function ns.BuildSteps(entries, catalog, opts)
  opts = opts or {}
  local steps, errors, warnings = {}, {}, {}
  local best = {}
  local className = ns.ClassLabel(playerClass())

  local function add(e)
    local label = e.label .. ": "
    local canon, tree, row, col, max = e.name, nil, nil, nil, nil
    if catalog then
      local info = catalog[e.name:lower()]
      if not info then
        local msg = label .. '"' .. e.name .. '" is not a ' .. className .. " talent."
        local sug = suggest(e.name:lower(), catalog)
        if sug then msg = msg .. ' Did you mean "' .. sug .. '"?' end
        errors[#errors + 1] = msg
        return
      end
      canon, tree, row, col, max = info.name, info.tree, info.row, info.col, info.max
    end
    local ckey = canon:lower()
    local prevBest = best[ckey]
    local target = e.target or ((prevBest or 0) + 1)
    if target < 1 then
      errors[#errors + 1] = label .. canon .. " needs a rank of at least 1."
      return
    end
    if max and target > max then
      errors[#errors + 1] = label .. canon .. " has only " .. max .. " ranks, not " .. target .. "."
      return
    end
    local last = steps[#steps]
    if last and last[1]:lower() == ckey then
      if target < last[2] then
        errors[#errors + 1] = label .. canon .. " is already planned to rank " .. last[2] .. "; use a higher number."
        return
      end
      last[2] = target -- consecutive lines for one talent merge into one step
    else
      if prevBest and target <= prevBest then
        errors[#errors + 1] = label .. canon .. " is already planned to rank " .. prevBest .. "; use a higher number."
        return
      end
      steps[#steps + 1] = { canon, target, tree, row, col }
    end
    best[ckey] = math.max(prevBest or 0, target)
  end

  for _, e in ipairs(entries) do add(e) end

  if not catalog and not opts.skipUncheckedWarning and #entries > 0 then
    warnings[#warnings + 1] = "Talent names were not checked; open the talent window first to check them."
  end
  local total = ns.PlanPoints(steps)
  if total > MAX_POINTS then
    warnings[#warnings + 1] = "This plan spends " .. total .. " points; a character has " .. MAX_POINTS .. "."
  end
  return steps, errors, warnings
end

---------------------------------------------------------------------------------------------------
-- text list
---------------------------------------------------------------------------------------------------
local function stripLeading(line)
  -- bullets
  local changed = true
  while changed do
    changed = false
    local rest = line:match("^[%-%*]%s*(.+)$") or line:match("^" .. BULLET .. "%s*(.+)$")
    if rest then line = rest; changed = true end
  end
  -- level or number marker, only when more text follows
  local rest = line:match("^[Ll][Ee][Vv][Ee][Ll]%s*(.*)$") or line:match("^[Ll][Vv][Ll]%s*(.*)$") or line
  local pos = rest:match("^%d+()")
  if not pos then return line end
  local p2 = rest:match("^%s*%-%s*%d+()", pos) or rest:match("^%s*" .. EN_DASH .. "%s*%d+()", pos)
  if p2 then pos = p2 end
  local p3 = rest:match("^[:.)]()", pos)
  if p3 then pos = p3 end
  local text = rest:match("^%s+(.+)$", pos)
  if text then return text end
  return line
end

local RANK_PATTERNS = {
  "^(.-)%s*[%(%[]%s*(%d+)%s*/%s*%d+%s*[%)%]]$",
  "^(.-)%s*[%(%[]%s*(%d+)%s*[%)%]]$",
  "^(.-)%s*(%d+)%s*/%s*%d+$",
  "^(.-)%s*[=:]%s*(%d+)$",
  "^(.-)%s+[xX]%s*(%d+)$",
  "^(.-)%s+(%d+)$",
}

local function splitRank(s)
  for _, pat in ipairs(RANK_PATTERNS) do
    local name, n = s:match(pat)
    if name and trim(name) ~= "" then return trim(name), tonumber(n) end
  end
  return s, nil
end

function ns.ParseTextPlan(text, catalog)
  local entries = {}
  local n = 0
  for raw in (tostring(text or "") .. "\n"):gmatch("(.-)\n") do
    n = n + 1
    local line = trim(normalize((raw:gsub("\r", ""))))
    if line ~= "" and line:sub(1, 1) ~= "#" and line:sub(1, 2) ~= "--" and line:sub(1, 2) ~= "//" then
      line = stripLeading(line)
      local name, target = splitRank(line)
      name = collapse(name)
      if name ~= "" then
        entries[#entries + 1] = { label = "Line " .. n, name = name, target = target }
      end
    end
  end
  if #entries == 0 then return {}, { "Nothing to import." }, {} end
  return ns.BuildSteps(entries, catalog)
end

---------------------------------------------------------------------------------------------------
-- share string
---------------------------------------------------------------------------------------------------
function ns.ExportShareString(plan)
  local parts = {}
  for _, s in ipairs(plan.steps) do parts[#parts + 1] = s[1] .. "=" .. s[2] end
  return "TO1:" .. plan.class .. ":" .. ns.SanitizePlanName(plan.display) .. ":" .. table.concat(parts, ";")
end

function ns.ExportText(plan)
  local lines = {}
  for _, s in ipairs(plan.steps) do lines[#lines + 1] = s[1] .. " " .. s[2] end
  return table.concat(lines, "\n")
end

local function parseShare(text, catalog, player)
  local res = { class = nil, name = nil, steps = {}, errors = {}, warnings = {} }
  local s = normalize((tostring(text or ""):gsub("[\r\n]+", " ")))
  s = trim(s):gsub("%s*([:;=])%s*", "%1")
  s = "TO1:" .. s:sub(5)
  local class, name, body = s:match("^TO1:([^:]*):([^:]*):(.*)$")
  class = class and class:upper()
  if not class or not class:match("^%u+$") then
    res.errors[1] = "This is not a valid TalentOrder share string."
    return res
  end
  res.class = class
  res.name = ns.SanitizePlanName(name)
  if res.name == "" then res.name = nil end
  local entries, k = {}, 0
  for seg in body:gmatch("[^;]+") do
    seg = trim(seg)
    if seg ~= "" then
      k = k + 1
      local nm, tg = seg:match("^(.-)=(%d+)$")
      nm = nm and collapse(nm)
      if nm and nm ~= "" then
        entries[#entries + 1] = { label = "Entry " .. k, name = nm, target = tonumber(tg) }
      else
        res.errors[#res.errors + 1] = "Entry " .. k .. ': expected "talent=rank", got "' .. seg .. '".'
      end
    end
  end
  if #entries == 0 and #res.errors == 0 then
    res.errors[1] = "Nothing to import."
    return res
  end
  local own = (class == player)
  local steps, errors, warnings = ns.BuildSteps(entries, own and catalog or nil,
    { skipUncheckedWarning = not own })
  res.steps = steps
  for _, e in ipairs(errors) do res.errors[#res.errors + 1] = e end
  res.warnings = warnings
  if not own then
    table.insert(res.warnings, 1, "This plan is for " .. ns.ClassLabel(class)
      .. " and will show on that class's characters.")
  end
  return res
end

---------------------------------------------------------------------------------------------------
-- dispatcher: ordered detectors, the text list is the fallback (last)
---------------------------------------------------------------------------------------------------
ns.ImportFormats = {
  { id = "share",
    detect = function(text) return tostring(text or ""):match("^%s*[Tt][Oo]1:") ~= nil end,
    parse = parseShare },
  { id = "text",
    detect = function() return true end,
    parse = function(text, catalog, player)
      local steps, errors, warnings = ns.ParseTextPlan(text, catalog)
      return { class = player, name = nil, steps = steps, errors = errors, warnings = warnings }
    end },
}

function ns.ParseImport(text, catalog, player)
  for _, f in ipairs(ns.ImportFormats) do
    if f.detect(text) then
      local r = f.parse(text, catalog, player)
      r.format = f.id
      r.steps, r.errors, r.warnings = r.steps or {}, r.errors or {}, r.warnings or {}
      return r
    end
  end
  return { format = "text", class = player, steps = {}, errors = { "Nothing to import." }, warnings = {} }
end
