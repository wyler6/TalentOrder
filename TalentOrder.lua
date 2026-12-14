-- TalentOrder: a panel on the right of the talent window that lists your planned talent order and
-- crosses talents off as you pick them (including picks not yet applied).
local ADDON, ns = ...
ns = ns or {}

local PANEL_W, ROW_H = 260, 28
local GAP = 2           -- space between the talent window and the panel
local MIN_SCALE = 0.6   -- smallest the panel is shrunk to before it overlaps the window
local TITLE_CLEAR = 30  -- when overlapping, start below the window's title bar (keeps the close button free)
local PAD = 8
local HEADER_H = 46
local CHILD_W = PANEL_W - PAD * 2
local EN_DASH = "\226\128\147"

local GREEN = { 0.1, 1, 0.1 } -- the talent to pick next (WoW's standard green)
local WHITE = { 1, 1, 1 }
local GREY = { 0.5, 0.5, 0.5 }
local RED = { 1, 0.3, 0.3 }

local main = CreateFrame("Frame")
local panel, scroll, child
local rows = {}
local pending = false
local lastNextKey
local panelParent, lastPlaceKey
local forceScroll = false
local refresh -- forward declaration (defined with the panel code)
local nameCache = {} -- [configID][nodeID] = talent name

---------------------------------------------------------------------------------------------------
-- helpers (the talent name code lives in Import.lua, copied from ToonExport)
---------------------------------------------------------------------------------------------------
local sane, safe, clean, traitNodeName = ns.Sane, ns.Safe, ns.Clean, ns.TraitNodeName

local function say(msg)
  local f = DEFAULT_CHAT_FRAME
  if f and f.AddMessage then f:AddMessage("|cff66ccffTalentOrder:|r " .. tostring(msg)) end
end
ns.Say = say

ns.NO_PLANS = "No plans yet; use /torder import."

local function levelText(lo, hi)
  if lo == hi then return tostring(lo) end
  return lo .. EN_DASH .. hi
end
ns.LevelText = levelText

---------------------------------------------------------------------------------------------------
-- data: saved variables, the viewed talent config, plan choice, model
---------------------------------------------------------------------------------------------------
local function charDB()
  if type(TalentOrderCharDB) ~= "table" then TalentOrderCharDB = {} end
  if type(TalentOrderCharDB.override) ~= "table" then TalentOrderCharDB.override = {} end
  return TalentOrderCharDB
end

local function initDB()
  if type(TalentOrderDB) ~= "table" then TalentOrderDB = {} end
  if TalentOrderDB.enabled == nil then TalentOrderDB.enabled = true end
  if type(TalentOrderDB.custom) ~= "table" then TalentOrderDB.custom = {} end
  if type(TalentOrderDB.nextID) ~= "number" then TalentOrderDB.nextID = 1 end
  charDB()
end

local function enabled()
  return not (TalentOrderDB and TalentOrderDB.enabled == false)
end

local function classFile()
  local c = select(2, safe(UnitClass, "player"))
  return type(c) == "string" and c or nil
end

local function talentsFrame()
  local psf = _G.PlayerSpellsFrame
  return type(psf) == "table" and psf.TalentsFrame or nil
end

-- returns tf, configID, group, inspecting
local function viewInfo()
  local tf = talentsFrame()
  if not tf then return nil end
  local inspecting = sane(safe(tf.IsInspecting, tf)) and true or false
  local tab = safe(tf.GetTab, tf)
  local sec = tf.secondarySpecTabID
  local group = (sec ~= nil and tab == sec) and 2 or 1
  local configID = sane(safe(tf.GetConfigID, tf))
  return tf, configID, group, inspecting
end

-- name -> { rank, max } for every visible node of the viewed config
local function readNodes(configID)
  local out = {}
  if not configID or not (C_Traits and C_Traits.GetConfigInfo and C_Traits.GetTreeNodes and C_Traits.GetNodeInfo) then
    return out
  end
  local ci = safe(C_Traits.GetConfigInfo, configID)
  if type(ci) ~= "table" or type(ci.treeIDs) ~= "table" then return out end
  nameCache[configID] = nameCache[configID] or {}
  local names = nameCache[configID]
  for _, treeID in ipairs(ci.treeIDs) do
    local ids = safe(C_Traits.GetTreeNodes, treeID)
    if type(ids) == "table" then
      for _, nodeID in ipairs(ids) do
        local ni = safe(C_Traits.GetNodeInfo, configID, nodeID)
        if type(ni) == "table" and ni.isVisible ~= false then
          local name = names[nodeID]
          if not name then
            name = traitNodeName(configID, ni)
            if name then names[nodeID] = name end
          end
          if name and not out[name] then
            -- currentRank includes clicked-but-not-applied picks; activeRank is only the applied rank
            local rank = tonumber(sane(ni.currentRank)) or tonumber(sane(ni.activeRank))
              or tonumber(sane(ni.ranksPurchased)) or 0
            out[name] = { rank = rank, max = tonumber(sane(ni.maxRanks)) }
          end
        end
      end
    end
  end
  return out
end

local function planKeysFor(class)
  return ns.PlanOrder and ns.PlanOrder[class] or nil
end

local function validPlan(key, class)
  local p = key and ns.Plans[key]
  return p and p.class == class and p or nil
end

local function scorePlan(plan, nodes)
  local best = {}
  for _, s in ipairs(plan.steps) do
    if not best[s[1]] or s[2] > best[s[1]] then best[s[1]] = s[2] end
  end
  local score = 0
  for name, top in pairs(best) do
    local n = nodes[name]
    if n then score = score + math.min(n.rank, top) end
  end
  return score
end

local EMPTY_TEXT = "Paste a talent order from a leveling guide: click Import, or type /torder import."
  .. "\n\nOne talent per line, for example:\nImproved Frostbolt 5\nPrecision 2"
local FIT_MIN_SPENT = 5 -- below this many points spent, any plan fits (new or empty spec)

local function choosePlan(class, group, nodes)
  local keys = planKeysFor(class)
  if not keys or #keys == 0 then return nil end
  local ov = charDB().override[group]
  if validPlan(ov, class) then return ov, "override" end
  local spent = 0
  for _, n in pairs(nodes) do spent = spent + (tonumber(n.rank) or 0) end
  local bestKey, bestScore, bestRaw = nil, 0, 0
  for _, k in ipairs(keys) do
    local sc = scorePlan(ns.Plans[k], nodes)
    if sc > bestRaw then bestRaw = sc end
    -- strictly greater, so a tie keeps the first of the tied plans
    if (spent < FIT_MIN_SPENT or sc * 2 >= spent) and sc > bestScore then bestKey, bestScore = k, sc end
  end
  if bestKey then return bestKey, "score" end
  if spent < FIT_MIN_SPENT then return keys[1], "first" end
  return nil, "nofit", spent, bestRaw
end

-- Pure: the rows to draw. status = done | next | later | missing
local function buildModel(plan, nodes)
  local out, nextIdx = {}, nil
  for i, s in ipairs(plan.steps) do
    local n = nodes[s[1]]
    local m = { name = s[1], target = s[2], tree = s[3], row = s[4], col = s[5], lo = s.lo, hi = s.hi,
      levels = levelText(s.lo, s.hi), rank = n and n.rank or nil, max = n and n.max or nil }
    if not n then
      m.status = "missing"
    elseif n.rank >= s[2] then
      m.status = "done"
    else
      if not nextIdx then nextIdx = i; m.status = "next" else m.status = "later" end
      if n.rank > 0 then m.have = n.rank end
    end
    m.rankText = m.max and (s[2] .. "/" .. m.max) or tostring(s[2])
    m.nameText = s[1] .. (m.have and (" (have " .. m.have .. ")") or "")
    if s[3] and s[4] and s[5] then
      m.treeText = string.format("%s %d,%d", s[3], s[4], s[5])
    else
      m.treeText = s[3] or ""
    end
    out[i] = m
  end
  return out, nextIdx
end
ns.BuildModel = buildModel

---------------------------------------------------------------------------------------------------
-- panel
---------------------------------------------------------------------------------------------------
local function color(fs, c) fs:SetTextColor(c[1], c[2], c[3], 1) end

local function makeRow(i)
  local r = CreateFrame("Frame", nil, child)
  r:SetHeight(ROW_H)
  r:SetPoint("TOPLEFT", child, "TOPLEFT", 0, -(i - 1) * ROW_H)
  r:SetPoint("TOPRIGHT", child, "TOPRIGHT", 0, -(i - 1) * ROW_H)
  r.mark = r:CreateTexture(nil, "OVERLAY")
  r.mark:SetSize(12, 12)
  r.mark:SetPoint("TOPLEFT", r, "TOPLEFT", 0, -2)
  r.q = r:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  r.q:SetPoint("TOPLEFT", r, "TOPLEFT", 2, -2)
  r.q:SetText("?")
  color(r.q, RED)
  r.lvl = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  r.lvl:SetPoint("TOPLEFT", r, "TOPLEFT", 16, -2)
  r.lvl:SetWidth(40)
  r.lvl:SetJustifyH("LEFT")
  r.rank = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  r.rank:SetPoint("TOPRIGHT", r, "TOPRIGHT", 0, -2)
  r.rank:SetWidth(30)
  r.rank:SetJustifyH("RIGHT")
  r.name = r:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  r.name:SetPoint("TOPLEFT", r, "TOPLEFT", 58, -2)
  r.name:SetWidth(CHILD_W - 58 - 32)
  r.name:SetJustifyH("LEFT")
  r.name:SetWordWrap(false)
  r.tree = r:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  r.tree:SetPoint("TOPLEFT", r, "TOPLEFT", 58, -15)
  r.tree:SetJustifyH("LEFT")
  r.strike = r:CreateTexture(nil, "OVERLAY")
  r.strike:SetHeight(1)
  r.strike:SetColorTexture(0.6, 0.6, 0.6, 1)
  r.strike:SetPoint("LEFT", r.name, "LEFT", 0, 0)
  r.strike:Hide()
  return r
end

local function paintRow(r, m)
  r.lvl:SetText(m.levels)
  r.name:SetText(m.nameText)
  r.rank:SetText(m.rankText)
  r.tree:SetText(m.treeText)
  r.strike:Hide()
  r.q:Hide()
  r.mark:Hide()
  local c = WHITE
  if m.status == "done" then
    c = GREY
    r.mark:SetTexture("Interface\\Buttons\\UI-CheckBox-Check")
    r.mark:SetVertexColor(0.6, 0.6, 0.6, 1)
    r.mark:Show()
    local w = tonumber(safe(r.name.GetStringWidth, r.name)) or 0
    r.strike:SetWidth(math.max(1, math.min(w, CHILD_W - 58 - 32)))
    r.strike:Show()
  elseif m.status == "next" then
    c = GREEN
    r.mark:SetTexture("Interface\\ChatFrame\\ChatFrameExpandArrow")
    r.mark:SetVertexColor(0.1, 1, 0.1, 1)
    r.mark:Show()
  elseif m.status == "missing" then
    r.q:Show()
  end
  color(r.lvl, c); color(r.name, c); color(r.rank, c)
end

local function scrollToRow(idx)
  if not scroll or not idx then return end
  local top, bottom = (idx - 1) * ROW_H, idx * ROW_H
  local cur = tonumber(safe(scroll.GetVerticalScroll, scroll)) or 0
  local h = tonumber(safe(scroll.GetHeight, scroll)) or 0
  if h <= 0 then return end
  local want = cur
  if top < cur then want = top elseif bottom > cur + h then want = bottom - h end
  local range = tonumber(safe(scroll.GetVerticalScrollRange, scroll)) or 0
  want = math.max(0, math.min(want, range))
  if want ~= cur then scroll:SetVerticalScroll(want) end
end

local function cyclePlan()
  local tf, _, group = viewInfo()
  local class = classFile()
  local keys = class and planKeysFor(class)
  if not keys or #keys == 0 then return nil end
  if #keys < 2 and ns.planKey then return false end
  local cur = ns.planKey
  local idx = 0
  for i, k in ipairs(keys) do if k == cur then idx = i end end
  local nxt = keys[(idx % #keys) + 1]
  charDB().override[group] = nxt
  forceScroll = true
  if ns.refresh then ns.refresh() end
  return nxt
end

---------------------------------------------------------------------------------------------------
-- custom (imported) plans: saved account-wide in TalentOrderDB.custom, registered as ns.Plans["c<id>"]
---------------------------------------------------------------------------------------------------
local function copySteps(steps)
  local out = {}
  for i, s in ipairs(steps) do out[i] = { s[1], s[2], s[3], s[4], s[5] } end
  return out
end

local function registerCustom(id, rec)
  if type(rec) ~= "table" or type(rec.class) ~= "string" or type(rec.display) ~= "string"
      or type(rec.steps) ~= "table" then return nil end
  for _, s in ipairs(rec.steps) do
    if type(s) ~= "table" or type(s[1]) ~= "string" or type(s[2]) ~= "number" then return nil end
  end
  local key = "c" .. id
  local plan = { class = rec.class, display = rec.display, steps = copySteps(rec.steps), custom = true, key = key }
  ns.ComputeLevels(plan)
  ns.Plans[key] = plan
  ns.PlanOrder = ns.PlanOrder or {}
  local list = ns.PlanOrder[rec.class]
  if not list then list = {}; ns.PlanOrder[rec.class] = list end
  local have = false
  for _, k in ipairs(list) do if k == key then have = true end end
  if not have then list[#list + 1] = key end
  return key
end

local function registerAllCustom()
  local ids = {}
  for id in pairs(TalentOrderDB.custom) do
    if type(id) == "number" then ids[#ids + 1] = id end
  end
  table.sort(ids)
  for _, id in ipairs(ids) do registerCustom(id, TalentOrderDB.custom[id]) end
end

function ns.SavePlan(class, display, steps)
  initDB()
  display = ns.SanitizePlanName(display)
  if display == "" then display = "Imported plan" end
  local id
  for cid, rec in pairs(TalentOrderDB.custom) do
    if type(rec) == "table" and rec.class == class and type(rec.display) == "string"
        and rec.display:lower() == display:lower() then
      id = cid
    end
  end
  local replaced = id ~= nil
  if not id then
    id = TalentOrderDB.nextID
    TalentOrderDB.nextID = id + 1
  end
  TalentOrderDB.custom[id] = { class = class, display = display, steps = copySteps(steps) }
  local key = registerCustom(id, TalentOrderDB.custom[id])
  if class == classFile() then
    local _, _, group = viewInfo()
    charDB().override[group or 1] = key
  end
  forceScroll = true
  refresh()
  say((replaced and "Replaced " or "Imported ") .. display .. " (" .. #steps .. " steps)")
  return key, replaced
end

function ns.DeletePlan(key)
  initDB()
  local plan = ns.Plans[key]
  if plan and not plan.custom then return false, "That plan can't be deleted." end
  local id = tonumber(tostring(key):match("^c(%d+)$"))
  if not plan or not id or not TalentOrderDB.custom[id] then return false, "No such plan." end
  TalentOrderDB.custom[id] = nil
  ns.Plans[key] = nil
  local list = ns.PlanOrder and ns.PlanOrder[plan.class]
  if list then
    for i = #list, 1, -1 do if list[i] == key then table.remove(list, i) end end
    if #list == 0 then ns.PlanOrder[plan.class] = nil end
  end
  for g, k in pairs(charDB().override) do
    if k == key then charDB().override[g] = nil end
  end
  forceScroll = true
  refresh()
  return true
end

local function createPanel(tf)
  local psf = _G.PlayerSpellsFrame
  panel = CreateFrame("Frame", "TalentOrderPanel", tf, "BackdropTemplate")
  panel:SetWidth(PANEL_W)
  panel:SetPoint("TOPLEFT", psf, "TOPRIGHT", 2, 0)
  panel:SetPoint("BOTTOMLEFT", psf, "BOTTOMRIGHT", 2, 0)
  panel:SetClampedToScreen(true)
  panel:SetFrameStrata("HIGH") -- above the talent window chrome, minimap buttons and other MEDIUM frames
  panelParent = tf
  lastPlaceKey = "right:1:false"
  panel:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", tile = true, tileSize = 16, edgeSize = 14,
    insets = { left = 3, right = 3, top = 3, bottom = 3 } })
  panel:SetBackdropColor(0.05, 0.05, 0.07, 0.92)
  panel:SetBackdropBorderColor(0.6, 0.6, 0.6, 1)

  panel.title = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  panel.title:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -8)
  panel.title:SetText("Talent Order")
  panel.planName = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  panel.planName:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -25)
  panel.planName:SetJustifyH("LEFT")
  panel.planName:SetWidth(PANEL_W - PAD * 2 - 108)
  panel.planName:SetWordWrap(false)

  panel.btn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  panel.btn:SetSize(52, 18)
  panel.btn:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -PAD, -7)
  panel.btn:SetText("Plan >")
  panel.btn:SetScript("OnClick", function() cyclePlan() end)
  panel.btn:Hide()

  panel.exportBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  panel.exportBtn:SetSize(50, 16)
  panel.exportBtn:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -PAD, -27)
  panel.exportBtn:SetText("Export")
  panel.exportBtn:SetScript("OnClick", function() if ns.ShowExport then ns.ShowExport() end end)
  panel.importBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  panel.importBtn:SetSize(50, 16)
  panel.importBtn:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -PAD - 54, -27)
  panel.importBtn:SetText("Import")
  panel.importBtn:SetScript("OnClick", function() if ns.ShowImport then ns.ShowImport() end end)

  scroll = CreateFrame("ScrollFrame", nil, panel)
  scroll:SetPoint("TOPLEFT", panel, "TOPLEFT", PAD, -HEADER_H)
  scroll:SetPoint("BOTTOMRIGHT", panel, "BOTTOMRIGHT", -PAD, PAD)
  scroll:EnableMouseWheel(true)
  child = CreateFrame("Frame", nil, scroll)
  child:SetWidth(CHILD_W)
  child:SetHeight(ROW_H)
  scroll:SetScrollChild(child)
  panel.empty = child:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  panel.empty:SetPoint("TOPLEFT", child, "TOPLEFT", 0, 0)
  panel.empty:SetWidth(CHILD_W)
  panel.empty:SetJustifyH("LEFT")
  panel.empty:SetText(EMPTY_TEXT)
  panel.empty:Hide()
  scroll:SetScript("OnMouseWheel", function(self, delta)
    local cur = tonumber(safe(self.GetVerticalScroll, self)) or 0
    local range = tonumber(safe(self.GetVerticalScrollRange, self)) or 0
    self:SetVerticalScroll(math.max(0, math.min(range, cur - delta * ROW_H * 2)))
  end)

  local acc = 0
  panel:SetScript("OnUpdate", function(_, elapsed)
    acc = acc + (elapsed or 0)
    if acc >= 0.5 then acc = 0; if ns.refresh then ns.refresh() end end
  end)
end

local function hidePanel()
  if panel then panel:Hide() end
  ns.model, ns.planKey = nil, nil
end

---------------------------------------------------------------------------------------------------
-- placement: right of the talent window if it fits, else left, else shrink (all units of the panel's parent)
---------------------------------------------------------------------------------------------------
-- returns side, scale, overlap, roomLeft, roomRight
function ns.ComputePlacement(screenW, left, right)
  local need = PANEL_W + GAP
  local roomRight, roomLeft = screenW - right, left
  if roomRight >= need then return "right", 1, false, roomLeft, roomRight end
  if roomLeft >= need then return "left", 1, false, roomLeft, roomRight end
  local side, room = "right", roomRight
  if roomLeft > roomRight then side, room = "left", roomLeft end
  local scale = math.floor(room / need * 100) / 100
  local overlap = false
  if scale < MIN_SCALE then scale, overlap = MIN_SCALE, true end
  return side, scale, overlap, roomLeft, roomRight
end

local function positive(v)
  v = tonumber(sane(v))
  if v and v > 0 then return v end
  return nil
end

local function applyPlacement()
  local psf = _G.PlayerSpellsFrame
  local parent = panelParent
  if not (panel and psf and parent and UIParent) then return end
  local left = tonumber(sane(safe(psf.GetLeft, psf)))
  local right = tonumber(sane(safe(psf.GetRight, psf)))
  local psfScale = positive(safe(psf.GetEffectiveScale, psf))
  local uiW = positive(safe(UIParent.GetWidth, UIParent))
  local uiScale = positive(safe(UIParent.GetEffectiveScale, UIParent))
  local parentScale = positive(safe(parent.GetEffectiveScale, parent))
  if not (left and right and psfScale and uiW and uiScale and parentScale) then return end
  local side, scale, overlap, roomLeft, roomRight = ns.ComputePlacement(
    uiW * uiScale / parentScale, left * psfScale / parentScale, right * psfScale / parentScale)
  ns.placement = { side = side, scale = scale, overlap = overlap, roomLeft = roomLeft, roomRight = roomRight }
  local key = side .. ":" .. scale .. ":" .. tostring(overlap)
  if key == lastPlaceKey then return end
  lastPlaceKey = key
  local top = overlap and -TITLE_CLEAR or 0
  panel:ClearAllPoints()
  panel:SetScale(scale)
  if side == "right" then
    panel:SetPoint("TOPLEFT", psf, "TOPRIGHT", GAP, top)
    panel:SetPoint("BOTTOMLEFT", psf, "BOTTOMRIGHT", GAP, 0)
  else
    panel:SetPoint("TOPRIGHT", psf, "TOPLEFT", -GAP, top)
    panel:SetPoint("BOTTOMRIGHT", psf, "BOTTOMLEFT", -GAP, 0)
  end
end

function refresh()
  pending = false
  if not panel then return end
  local tf, configID, group, inspecting = viewInfo()
  local class = classFile()
  if not (tf and enabled() and not inspecting and class) then
    hidePanel()
    return
  end
  applyPlacement()
  local nodes = readNodes(configID)
  local key, why = choosePlan(class, group, nodes)
  local plan = key and ns.Plans[key]
  if not plan then
    -- empty states: no plan for this class yet (Import prompt), or no plan fits this spec
    ns.model, ns.planKey, ns.group, ns.nextIdx = nil, nil, group, nil
    local keys = planKeysFor(class)
    if keys and #keys > 0 and why == "nofit" then
      ns.noFit = true
      panel.planName:SetText("No plan for this spec")
      panel.empty:SetText("None of your plans match the talents on this tab.\n\n"
        .. "Click Import while this tab is open to add a plan for this spec, or click Plan > to use one of your plans here.")
      panel.btn:Show()
    else
      ns.noFit = false
      panel.planName:SetText("No plan yet")
      panel.empty:SetText(EMPTY_TEXT)
      panel.btn:Hide()
    end
    panel.exportBtn:Hide()
    panel.empty:Show()
    for i = 1, #rows do rows[i]:Hide() end
    child:SetHeight(ROW_H)
    if scroll then scroll:SetVerticalScroll(0) end
    lastNextKey = nil
    panel:Show()
    return
  end
  ns.noFit = false
  panel.empty:Hide()
  panel.exportBtn:Show()

  local model, nextIdx = buildModel(plan, nodes)
  ns.model, ns.planKey, ns.group, ns.nextIdx = model, key, group, nextIdx

  panel.planName:SetText(plan.display)
  if #planKeysFor(class) > 1 then panel.btn:Show() else panel.btn:Hide() end

  for i, m in ipairs(model) do
    if not rows[i] then rows[i] = makeRow(i) end
    rows[i]:Show()
    paintRow(rows[i], m)
  end
  for i = #model + 1, #rows do rows[i]:Hide() end
  child:SetHeight(math.max(ROW_H, #model * ROW_H))
  panel:Show()

  local nk = key .. ":" .. group .. ":" .. tostring(nextIdx)
  if forceScroll or nk ~= lastNextKey then
    scrollToRow(nextIdx)
    forceScroll = false
  end
  lastNextKey = nk
end
ns.refresh = refresh

local function schedule(scrollToo)
  if scrollToo then forceScroll = true end
  if not panel or pending then return end
  local tf = talentsFrame()
  if not (tf and sane(safe(tf.IsShown, tf))) then return end
  pending = true
  if C_Timer and C_Timer.After then
    C_Timer.After(0.05, refresh)
  else
    refresh()
  end
end

---------------------------------------------------------------------------------------------------
-- attaching to the Blizzard talent frame
---------------------------------------------------------------------------------------------------
local function attach()
  if panel then return true end
  local tf = talentsFrame()
  if not tf then return false end
  createPanel(tf)
  if tf.HookScript then
    pcall(tf.HookScript, tf, "OnShow", function() forceScroll = true; refresh() end)
  end
  pcall(hooksecurefunc, tf, "SetTab", function() schedule(true) end)
  ns.panel = panel
  refresh()
  return true
end

local EVENTS = { "TRAIT_NODE_CHANGED", "TRAIT_NODE_CHANGED_PARTIAL", "TRAIT_NODE_ENTRY_UPDATED",
  "TRAIT_TREE_CURRENCY_INFO_UPDATED", "TRAIT_CONFIG_UPDATED", "TRAIT_TREE_CHANGED", "PLAYER_TALENT_UPDATE",
  "ACTIVE_TALENT_GROUP_CHANGED", "ACTIVE_PLAYER_SPECIALIZATION_CHANGED", "PLAYER_LEVEL_UP" }

local function blizzLoaded()
  if C_AddOns and C_AddOns.IsAddOnLoaded then
    return sane(safe(C_AddOns.IsAddOnLoaded, "Blizzard_PlayerSpells")) and true or false
  end
  return false
end

main:SetScript("OnEvent", function(_, event, arg1)
  if event == "ADDON_LOADED" then
    if arg1 == ADDON then
      initDB()
      registerAllCustom()
      if blizzLoaded() then attach() end
    elseif arg1 == "Blizzard_PlayerSpells" then
      attach()
    end
  elseif event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" then
    attach()
  else
    schedule(false)
  end
end)
pcall(main.RegisterEvent, main, "ADDON_LOADED")
pcall(main.RegisterEvent, main, "PLAYER_LOGIN")
pcall(main.RegisterEvent, main, "PLAYER_ENTERING_WORLD")
for _, ev in ipairs(EVENTS) do pcall(main.RegisterEvent, main, ev) end

---------------------------------------------------------------------------------------------------
-- slash commands
---------------------------------------------------------------------------------------------------
local function debugDump()
  local tf, configID, group, inspecting = viewInfo()
  local class = classFile()
  say("class " .. tostring(class) .. ", talents frame " .. (tf and "found" or "missing")
    .. ", group " .. tostring(group) .. ", configID " .. tostring(configID)
    .. ", inspecting " .. tostring(inspecting) .. ", enabled " .. tostring(enabled()))
  local p = ns.placement
  if p then
    say(string.format("placement %s, scale %s, overlap %s, room left %d right %d", p.side, tostring(p.scale),
      tostring(p.overlap), math.floor(p.roomLeft + 0.5), math.floor(p.roomRight + 0.5)))
  else
    say("placement unknown")
  end
  if not (tf and class) then return end
  local nodes = readNodes(configID)
  local key, why, spent, bestRaw = choosePlan(class, group, nodes)
  local plan = key and ns.Plans[key]
  if not plan and why == "nofit" then
    say("plan none (no plan fits: " .. tostring(spent) .. " points spent, best match " .. tostring(bestRaw) .. ")")
    return
  end
  if not plan then say(ns.NO_PLANS); return end
  say("plan " .. tostring(key) .. " (" .. tostring(why) .. ")")
  local model = buildModel(plan, nodes)
  for i, m in ipairs(model) do
    say(string.format("%d. %s: %s, rank %s -> %s", i, m.name, m.status, tostring(m.rank), m.rankText))
  end
end

-- the plan shown right now: the displayed one, else the first plan of the class
function ns.CurrentPlanKey()
  if ns.planKey and ns.Plans[ns.planKey] then return ns.planKey end
  local class = classFile()
  local keys = class and planKeysFor(class)
  return keys and keys[1] or nil
end

-- Delete asks you to type the command twice. No StaticPopup: writing Blizzard's
-- globals from addon code taints them and blocks protected actions (guild invites).
local DELETE_CONFIRM_SECONDS = 10
local pendingDelete = nil -- nil or { key = planKey, at = GetTime() }

local function nowSeconds()
  local t = _G.GetTime and sane(safe(_G.GetTime))
  return type(t) == "number" and t or 0
end

local function askDelete()
  local key = ns.CurrentPlanKey()
  local plan = key and ns.Plans[key]
  if not plan then pendingDelete = nil; say(ns.NO_PLANS); return end
  if not plan.custom then pendingDelete = nil; say("That plan can't be deleted."); return end
  local now = nowSeconds()
  if pendingDelete and pendingDelete.key == key and now - pendingDelete.at <= DELETE_CONFIRM_SECONDS then
    pendingDelete = nil
    local ok, err = ns.DeletePlan(key)
    say(ok and "plan deleted" or err)
    return
  end
  pendingDelete = { key = key, at = now }
  say('Type /torder delete again within ' .. DELETE_CONFIRM_SECONDS .. ' seconds to delete "' .. plan.display .. '".')
end

local function listPlans()
  local class = classFile()
  local keys = class and planKeysFor(class)
  if not keys or #keys == 0 then say(ns.NO_PLANS); return end
  local cur = (not ns.noFit) and ns.CurrentPlanKey() or nil
  for i, k in ipairs(keys) do
    local p = ns.Plans[k]
    say(i .. ". " .. p.display .. (k == cur and " (current)" or ""))
  end
end

SLASH_TALENTORDER1 = "/talentorder"
SLASH_TALENTORDER2 = "/torder"
SlashCmdList["TALENTORDER"] = function(msg)
  msg = (msg or ""):lower():match("^%s*(.-)%s*$")
  if msg == "" or msg == "toggle" then
    initDB()
    TalentOrderDB.enabled = not TalentOrderDB.enabled
    say("panel " .. (TalentOrderDB.enabled and "enabled" or "disabled"))
    refresh()
  elseif msg == "next" then
    local r = cyclePlan()
    if r == nil then say(ns.NO_PLANS)
    elseif r == false then say("only one plan for your class")
    else say("plan: " .. ns.Plans[r].display) end
  elseif msg == "debug" then
    debugDump()
  elseif msg == "import" then
    if ns.ShowImport then ns.ShowImport() end
  elseif msg == "export" then
    if ns.ShowExport then ns.ShowExport() end
  elseif msg == "delete" then
    askDelete()
  elseif msg == "list" then
    listPlans()
  else
    say("/talentorder (toggle), import, export, next, list, delete, debug")
  end
end
