-- ImportUI.lua: the import / export dialog. Logic lives in Import.lua; saving lives in TalentOrder.lua.
local ADDON, ns = ...
ns = ns or {}

local say = ns.Say

local dlg, nameLabel, nameBox, edit, status, importBtn, closeBtn, shareBtn, textBtn
local mode = "import" -- "import" | "export"
local autoName        -- the name this dialog filled in itself (so we can tell it from the user's own)
local result          -- last parse result (import mode)
local catalog         -- talent catalog, read when the dialog opens
local exportPlan, exportKind = nil, "share"

local HINT_IMPORT = "Paste a talent list (one talent per line) or a TalentOrder share string."
local HINT_EXPORT = "Press Ctrl+C to copy."

local function setStatus(text) if dlg then status:SetText(text or "") end end

local function suggestedName(res)
  if res.name and res.name ~= "" then return res.name end
  return ns.ClassLabel(res.class or ns.PlayerClass()) .. " plan"
end

local function readyToImport()
  return result and #result.steps > 0 and #result.errors == 0
end

-- parse the box and show the outcome
local function update()
  local text = edit:GetText() or ""
  if text:match("^%s*$") then
    result = nil
    setStatus("")
    importBtn:Disable()
    return
  end
  catalog = catalog or ns.TalentCatalog()
  result = ns.ParseImport(text, catalog, ns.PlayerClass())

  local cur = nameBox:GetText() or ""
  if cur == "" or cur == autoName then
    autoName = suggestedName(result)
    nameBox:SetText(autoName)
  end

  local lines = {}
  for i, e in ipairs(result.errors) do
    if i > 3 then
      lines[#lines + 1] = "|cffff4d4d+" .. (#result.errors - 3) .. " more|r"
      break
    end
    lines[#lines + 1] = "|cffff4d4d" .. e .. "|r"
  end
  for _, w in ipairs(result.warnings) do lines[#lines + 1] = "|cffffd100" .. w .. "|r" end
  if readyToImport() then
    lines[#lines + 1] = "|cff4dff4dReady: " .. #result.steps .. " steps, " .. ns.PlanPoints(result.steps) .. " points|r"
    importBtn:Enable()
  else
    importBtn:Disable()
  end
  setStatus(table.concat(lines, "\n"))
end

local function doImport()
  update()
  if not readyToImport() then return end
  local class = result.class or ns.PlayerClass()
  if not class then say("could not read your class"); return end
  local name = ns.SanitizePlanName(nameBox:GetText())
  if name == "" then name = ns.SanitizePlanName(suggestedName(result)) end
  ns.SavePlan(class, name, result.steps)
  dlg:Hide()
end

local function fillExport()
  if not exportPlan then return end
  local text
  if exportKind == "share" then text = ns.ExportShareString(exportPlan) else text = ns.ExportText(exportPlan) end
  edit:SetText(text)
  edit:HighlightText()
  edit:SetFocus()
end

local function applyMode()
  if mode == "import" then
    dlg.title:SetText("Import a talent plan")
    dlg.hint:SetText(HINT_IMPORT)
    nameLabel:Show(); nameBox:Show(); importBtn:Show()
    shareBtn:Hide(); textBtn:Hide()
  else
    dlg.title:SetText("Export: " .. (exportPlan and exportPlan.display or ""))
    dlg.hint:SetText(HINT_EXPORT)
    nameLabel:Hide(); nameBox:Hide(); importBtn:Hide()
    shareBtn:Show(); textBtn:Show()
    setStatus("")
  end
end

local function build()
  if dlg then return end
  dlg = CreateFrame("Frame", "TalentOrderImportDialog", UIParent, "BackdropTemplate")
  dlg:SetSize(440, 380)
  dlg:SetPoint("CENTER", UIParent, "CENTER", 0, 0)
  dlg:SetFrameStrata("DIALOG")
  dlg:SetClampedToScreen(true)
  dlg:SetMovable(true)
  dlg:EnableMouse(true)
  dlg:RegisterForDrag("LeftButton")
  dlg:SetScript("OnDragStart", function(self) self:StartMoving() end)
  dlg:SetScript("OnDragStop", function(self) self:StopMovingOrSizing() end)
  dlg:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", tile = true, tileSize = 16, edgeSize = 14,
    insets = { left = 3, right = 3, top = 3, bottom = 3 } })
  dlg:SetBackdropColor(0.05, 0.05, 0.07, 0.95)
  dlg:SetBackdropBorderColor(0.6, 0.6, 0.6, 1)
  if type(_G.UISpecialFrames) == "table" then table.insert(_G.UISpecialFrames, "TalentOrderImportDialog") end

  dlg.title = dlg:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  dlg.title:SetPoint("TOPLEFT", dlg, "TOPLEFT", 16, -14)
  dlg.hint = dlg:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  dlg.hint:SetPoint("TOPLEFT", dlg, "TOPLEFT", 16, -34)
  dlg.hint:SetWidth(408)
  dlg.hint:SetJustifyH("LEFT")

  nameLabel = dlg:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  nameLabel:SetPoint("TOPLEFT", dlg, "TOPLEFT", 16, -68)
  nameLabel:SetText("Name")
  nameBox = CreateFrame("EditBox", nil, dlg, "InputBoxTemplate")
  nameBox:SetSize(340, 20)
  nameBox:SetPoint("TOPLEFT", dlg, "TOPLEFT", 66, -63)
  nameBox:SetAutoFocus(false)
  nameBox:SetMaxLetters(40)
  nameBox:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
  nameBox:SetScript("OnEnterPressed", function(self) self:ClearFocus() end)
  nameBox:SetScript("OnTextChanged", function(self, user)
    if user and self:GetText() ~= autoName then autoName = nil end
  end)

  shareBtn = CreateFrame("Button", nil, dlg, "UIPanelButtonTemplate")
  shareBtn:SetSize(110, 22)
  shareBtn:SetPoint("TOPLEFT", dlg, "TOPLEFT", 16, -62)
  shareBtn:SetText("Share string")
  shareBtn:SetScript("OnClick", function() exportKind = "share"; fillExport() end)
  textBtn = CreateFrame("Button", nil, dlg, "UIPanelButtonTemplate")
  textBtn:SetSize(110, 22)
  textBtn:SetPoint("TOPLEFT", dlg, "TOPLEFT", 130, -62)
  textBtn:SetText("Text list")
  textBtn:SetScript("OnClick", function() exportKind = "text"; fillExport() end)

  local scroll = CreateFrame("ScrollFrame", "TalentOrderImportScroll", dlg, "UIPanelScrollFrameTemplate")
  scroll:SetPoint("TOPLEFT", dlg, "TOPLEFT", 16, -94)
  scroll:SetPoint("BOTTOMRIGHT", dlg, "BOTTOMRIGHT", -34, 112)
  edit = CreateFrame("EditBox", nil, scroll)
  edit:SetMultiLine(true)
  edit:SetAutoFocus(false)
  edit:SetFontObject(_G.ChatFontNormal)
  edit:SetMaxLetters(0)
  edit:SetWidth(388)
  edit:SetHeight(200)
  edit:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
  edit:SetScript("OnTextChanged", function(_, user)
    if mode == "import" and user then update() end
  end)
  -- Blizzard's shared scrolling-edit handlers keep the cursor in view while typing or pasting
  if type(_G.ScrollingEdit_OnCursorChanged) == "function" and type(_G.ScrollingEdit_OnUpdate) == "function" then
    edit:SetScript("OnCursorChanged", _G.ScrollingEdit_OnCursorChanged)
    edit:SetScript("OnUpdate", function(self, elapsed) _G.ScrollingEdit_OnUpdate(self, elapsed, scroll) end)
  end
  scroll:SetScrollChild(edit)
  scroll:EnableMouse(true)
  scroll:SetScript("OnMouseDown", function() edit:SetFocus() end)

  status = dlg:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  status:SetPoint("BOTTOMLEFT", dlg, "BOTTOMLEFT", 16, 46)
  status:SetWidth(408)
  status:SetHeight(62)
  status:SetJustifyH("LEFT")
  status:SetJustifyV("BOTTOM")

  importBtn = CreateFrame("Button", nil, dlg, "UIPanelButtonTemplate")
  importBtn:SetSize(100, 24)
  importBtn:SetPoint("BOTTOMRIGHT", dlg, "BOTTOM", -4, 14)
  importBtn:SetText("Import")
  importBtn:SetScript("OnClick", doImport)
  closeBtn = CreateFrame("Button", nil, dlg, "UIPanelButtonTemplate")
  closeBtn:SetSize(100, 24)
  closeBtn:SetPoint("BOTTOMLEFT", dlg, "BOTTOM", 4, 14)
  closeBtn:SetText("Close")
  closeBtn:SetScript("OnClick", function() dlg:Hide() end)

  ns.dialog = dlg
  ns.dialogParts = { nameBox = nameBox, edit = edit, status = status, importBtn = importBtn,
    closeBtn = closeBtn, shareBtn = shareBtn, textBtn = textBtn }
  dlg:Hide()
end

function ns.ShowImport()
  build()
  mode = "import"
  result, autoName, catalog = nil, nil, nil
  edit:SetText("")
  nameBox:SetText("")
  importBtn:Disable()
  applyMode()
  setStatus("")
  dlg:Show()
  edit:SetFocus()
end

function ns.ShowExport()
  local key = ns.CurrentPlanKey and ns.CurrentPlanKey()
  local plan = key and ns.Plans[key]
  if not plan then say("no plan to export"); return end
  build()
  mode = "export"
  exportPlan = plan
  applyMode()
  dlg:Show()
  fillExport()
end
