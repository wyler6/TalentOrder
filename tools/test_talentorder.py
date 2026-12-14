"""Logic tests for TalentOrder on real Lua 5.1 (lupa) with a mocked WoW API.

Run from the repo root:
    "C:\\Users\\<you>\\AppData\\Local\\Programs\\Python\\Python310\\python.exe" -I tools\\test_talentorder.py
"""
import os
import sys
import traceback

from lupa import lua51

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PRELUDE = r"""
-- Mock frames: only the methods the addon uses exist, so a wrong call fails the test.
local NOOPS = { "SetClampedToScreen","SetBackdrop","SetBackdropColor","SetBackdropBorderColor","SetJustifyH",
  "SetJustifyV","SetWordWrap","SetColorTexture","SetVertexColor","EnableMouseWheel","SetScrollChild","UnregisterEvent",
  "SetFrameLevel","SetMovable","EnableMouse","RegisterForDrag","SetMultiLine",
  "SetAutoFocus","SetFontObject","SetMaxLetters" }
local function newFrame(ftype, name, parent, tmpl)
  local f = { _type = ftype, _name = name, _parent = parent, _tmpl = tmpl, _points = {}, _shown = true,
              _events = {}, _scripts = {}, _hooks = {}, text = "", vscroll = 0 }
  for _, m in ipairs(NOOPS) do f[m] = function() end end
  function f:SetPoint(p, rel, rp, x, y) self._points[#self._points + 1] = { p, rel, rp, x, y } end
  function f:ClearAllPoints() self._points = {} end
  function f:SetFrameStrata(s) self.strata = s end
  function f:SetScale(s) self.scale = s end
  function f:GetLeft() return self.left end
  function f:GetRight() if self.left and self.width then return self.left + self.width end return nil end
  function f:GetEffectiveScale() return self.escale or 1 end
  function f:Show() self._shown = true end
  function f:Hide() self._shown = false end
  function f:IsShown() return self._shown end
  function f:SetWidth(w) self.width = w end
  function f:SetHeight(h) self.height = h end
  function f:SetSize(w, h) self.width, self.height = w, h end
  function f:GetWidth() return self.width or 0 end
  function f:GetHeight() return self.height or 0 end
  function f:SetScript(n, fn) self._scripts[n] = fn end
  function f:HookScript(n, fn) self._hooks[n] = self._hooks[n] or {}; table.insert(self._hooks[n], fn) end
  function f:RegisterEvent(e) self._events[e] = true end
  function f:SetText(t)
    self.text = t
    if self._scripts.OnTextChanged then self._scripts.OnTextChanged(self, false) end -- programmatic: user = false
  end
  function f:HighlightText() self._highlighted = true end
  function f:SetFocus() self._focused = true end
  function f:ClearFocus() self._focused = false end
  function f:Enable() self._enabled = true end
  function f:Disable() self._enabled = false end
  function f:SetEnabled(e) self._enabled = e and true or false end
  function f:IsEnabled() return self._enabled ~= false end
  function f:StartMoving() self._moving = true end
  function f:StopMovingOrSizing() self._moving = false end
  function f:GetText() return self.text end
  function f:SetTextColor(r, g, b) self.color = { r, g, b } end
  function f:GetStringWidth() return #tostring(self.text) * 5 end
  function f:SetTexture(t) self.texture = t end
  function f:CreateFontString(n, layer, tmpl2) local t = newFrame("FontString", n, self, tmpl2); if T then T.frames[#T.frames + 1] = t end; return t end
  function f:CreateTexture(n, layer) local t = newFrame("Texture", n, self); if T then T.frames[#T.frames + 1] = t end; return t end
  function f:SetVerticalScroll(v) self.vscroll = v end
  function f:GetVerticalScroll() return self.vscroll end
  function f:GetVerticalScrollRange()
    local c = self.scrollChild
    return math.max(0, ((c and c.height) or 0) - (self.height or 0))
  end
  return f
end
function mkFrame(shown) local f = newFrame("Frame"); f._shown = shown ~= false; return f end

-- a mocked Blizzard talent frame
function mkTalents()
  local tf = mkFrame(true)
  tf.primarySpecTabID, tf.secondarySpecTabID = 1, 2
  tf.tab, tf.inspecting, tf.configID = 1, false, 100
  function tf:GetTab() return self.tab end
  function tf:GetConfigID() return self.configID end
  function tf:IsInspecting() return self.inspecting end
  function tf:SetTab(t) self.tab = t end
  return tf
end
function showTalents() for _, fn in ipairs(PlayerSpellsFrame.TalentsFrame._hooks.OnShow or {}) do fn() end end

-- Plan fixtures (the addon ships with no plans; these were the old built-in plans).
FIXTURES = {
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
FIXTURE_ORDER = { MAGE = { "frost" }, PALADIN = { "ret", "holy" } }

function fresh(plans, addon)
  T = { chat = {}, timers = {}, frames = {}, hooks = {} }
  CreateFrame = function(ftype, name, parent, tmpl)
    local f = newFrame(ftype, name, parent, tmpl)
    if ftype == "ScrollFrame" then
      local old = f.SetScrollChild
      f.SetScrollChild = function(self, c) self.scrollChild = c end
    end
    T.frames[#T.frames + 1] = f
    if not T.main then T.main = f end
    if name == "TalentOrderPanel" then T.panel = f end
    if ftype == "ScrollFrame" and not T.scroll then T.scroll = f end
    if ftype == "Button" and not T.btn then T.btn = f end
    return f
  end
  DEFAULT_CHAT_FRAME = { AddMessage = function(_, m) T.chat[#T.chat + 1] = m end }
  SlashCmdList = {}
  C_Timer = { After = function(_, fn) T.timers[#T.timers + 1] = fn end }
  hooksecurefunc = function(tbl, name, fn)
    if type(tbl[name]) ~= "function" then error("no such function") end
    local orig = tbl[name]
    tbl[name] = function(...) local r = orig(...); fn(...); return r end
    T.hooks[#T.hooks + 1] = name
  end
  T.class = "MAGE"
  UnitClass = function() return T.class:sub(1, 1) .. T.class:sub(2):lower(), T.class, 1 end
  UIParent = mkFrame(true)
  UISpecialFrames = {}
  ChatFontNormal = {}
  StaticPopupDialogs = {}
  T.now = 0
  GetTime = function() return T.now end
  StaticPopup_Show = function(which, a1, a2, data) T.popup = { which = which, a1 = a1, a2 = a2, data = data } end
  C_ClassTalents = { GetActiveConfigID = function() return T.activeConfig or 100 end }
  T.loaded = {}
  C_AddOns = { IsAddOnLoaded = function(n) return T.loaded[n] or false end }
  PlayerSpellsFrame = nil
  TalentOrderDB, TalentOrderCharDB = nil, nil
  -- trait mock: T.cfg[configID] = { trees = { {nodes...} } } ; node = {name, max, cur, act}
  T.cfg = {}
  C_Traits = {
    GetConfigInfo = function(cid) local c = T.cfg[cid]; if not c then return nil end
      local ids = {}; for i = 1, #c do ids[i] = 1000 * cid + i end; return { treeIDs = ids } end,
    GetTreeNodes = function(tid)
      local cid, ti = math.floor(tid / 1000), tid % 1000
      local ids = {}; for i = 1, #T.cfg[cid][ti] do ids[i] = tid * 100 + i end; return ids end,
    GetNodeInfo = function(cid, nid)
      local tid = math.floor(nid / 100); local ti = tid % 1000; local i = nid % 100
      local n = T.cfg[cid][ti][i]
      if not n then return nil end
      return { currentRank = n.cur, activeRank = n.act or 0, maxRanks = n.max, isVisible = n.hidden ~= true,
               posX = n.x, posY = n.y,
               activeEntry = { entryID = nid }, entryIDs = { nid } }
    end,
    GetEntryInfo = function(cid, eid) return { definitionID = eid } end,
    GetDefinitionInfo = function(did)
      local tid = math.floor(did / 100); local ti = tid % 1000; local i = did % 100
      local cid = math.floor(tid / 1000)
      -- find the config this belongs to
      return { overrideName = T.cfg[cid][ti][i].name }
    end,
  }
  T.fire = function(ev, a1) T.main._scripts.OnEvent(T.main, ev, a1) end
  T.flush = function() local t = T.timers; T.timers = {}; for _, fn in ipairs(t) do fn() end end
  T.slash = function(m) SlashCmdList["TALENTORDER"](m) end
  T.ns = {}
  T.loadAddon = function()
    -- T.trackGlobals: run each chunk in a proxy env that records every global it writes
    T.written = {}
    T.origSPL, T.origSPD = SlashCmdList, StaticPopupDialogs -- must still be these tables after the addon runs
    local function load(src)
      local f = loadstring(src)
      if T.trackGlobals then
        local env = setmetatable({}, {
          __index = _G,
          __newindex = function(_, k, v) T.written[k] = true; rawset(_G, k, v) end,
        })
        rawset(env, "_G", env)
        setfenv(f, env)
      end
      f("TalentOrder", T.ns)
    end
    load(PLANS)
    if not T.noSeed then
      for key, plan in pairs(FIXTURES) do
        local copy = { class = plan.class, display = plan.display, key = key, steps = {} }
        for i, s in ipairs(plan.steps) do copy.steps[i] = { s[1], s[2], s[3], s[4], s[5] } end
        T.ns.ComputeLevels(copy)
        T.ns.Plans[key] = copy
      end
      for class, keys in pairs(FIXTURE_ORDER) do
        T.ns.PlanOrder[class] = { unpack(keys) }
      end
    end
    load(IMPORT)
    load(SRC)
    load(IMPORTUI)
  end
  -- Blizzard frames appear (as if Blizzard_PlayerSpells loaded)
  T.makeBlizz = function()
    PlayerSpellsFrame = mkFrame(true)
    PlayerSpellsFrame.TalentsFrame = mkTalents()
    T.tf = PlayerSpellsFrame.TalentsFrame
    T.loaded["Blizzard_PlayerSpells"] = true
  end
  -- helper: set a config with name->rank for the given trees
  T.setConfig = function(cid, trees) T.cfg[cid] = trees end
  return T
end
function node(name, max, cur, act) return { name = name, max = max, cur = cur, act = act } end
function nodeAt(name, max, cur, x, y) local n = node(name, max, cur); n.x, n.y = x, y; return n end
-- compact views of results for the Python side
function summ(steps, layout)
  local out = {}
  for i, s in ipairs(steps) do
    out[i] = s[1] .. ":" .. s[2] .. (layout and ("@" .. tostring(s[3]) .. "," .. tostring(s[4]) .. "," .. tostring(s[5])) or "")
  end
  return table.concat(out, ";")
end
"""


def run():
    with open(os.path.join(ROOT, "TalentOrder.lua"), encoding="utf-8") as fh:
        src = fh.read()
    with open(os.path.join(ROOT, "Plans.lua"), encoding="utf-8") as fh:
        plans = fh.read()
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    lua.globals().SRC = src
    for var, fname in (("IMPORT", "Import.lua"), ("IMPORTUI", "ImportUI.lua")):
        with open(os.path.join(ROOT, fname), encoding="utf-8") as fh:
            setattr(lua.globals(), var, fh.read())
    lua.globals().PLANS = plans
    return lua


CASES = []


def case(name):
    def deco(fn):
        CASES.append((name, fn))
        return fn
    return deco


def L(lua, code):
    return lua.eval(code)


def boot(lua, cls="MAGE", nodes=None, blizz_first=True, seed=True, track=False):
    """Fresh addon with the Blizzard talent frame present. nodes = lua table source for tree 1..3.
    seed=False: no plans at all (a fresh install); otherwise the frost/ret/holy fixtures are injected."""
    lua.execute("fresh()")
    if not seed:
        lua.execute("T.noSeed = true")
    if track:
        lua.execute("T.trackGlobals = true")
    lua.execute("T.class = %r" % cls)
    if nodes:
        lua.execute("T.setConfig(100, %s)" % nodes)
    if blizz_first:
        lua.execute("T.makeBlizz()")
    lua.execute("T.loadAddon(); T.fire('ADDON_LOADED', 'TalentOrder'); T.flush()")


MAGE_NODES = """{
  { node('Improved Frostbolt', 5, 5, 5), node('Frostbite', 3, 3, 3), node('Precision', 3, 1, 1),
    node('Ice Lance', 1, 0), node('Shatter', 5, 0), node('Ice Shards', 5, 0) },
  { node('Arcane Focus', 5, 0) }, { node('Fire Blast Thing', 5, 0) } }"""


def last(lua):
    """The last chat line without the colored addon prefix."""
    return L(lua, "T.chat[#T.chat]").split("|r ", 1)[-1]


def row(lua, i):
    return lua.eval("T.ns.model[%d]" % i)


def status_of(lua, name):
    return lua.eval("(function() for _, m in ipairs(T.ns.model) do if m.name == %r and m.target == nil then end end end)()" % name)


def find(lua, name, target):
    return lua.eval("(function() for _, m in ipairs(T.ns.model) do if m.name == %r and m.target == %d then return m end end end)()" % (name, target))


EXPECT = {
    "frost": "10-11 12-14 15-17 18-19 20-20 21-24 25-27 28-28 29-29 30-31 32-32 33-34 35-39 40-40 41-41 42-42 43-45 46-48 49-51 52-53 54-55 56-57 58-60",
    "ret": "10-14 15-16 17-19 20-20 21-22 23-25 26-28 29-29 30-32 33-33 34-34 35-39 40-40 41-45 46-50 51-52 53-57 58-60",
    "holy": "10-14 15-16 17-19 20-21 22-26 27-27 28-28 29-30 31-32 33-33 34-35 36-40 41-41 42-46",
}


@case("1. computed level ranges match the brief for every step of all three plans")
def t1(lua):
    lua.execute("fresh(); T.loadAddon()")
    for key, exp in EXPECT.items():
        want = exp.split()
        n = int(L(lua, "#T.ns.Plans.%s.steps" % key))
        assert n == len(want), (key, n, len(want))
        for i, w in enumerate(want, 1):
            lo, hi = L(lua, "T.ns.Plans.%s.steps[%d].lo" % (key, i)), L(lua, "T.ns.Plans.%s.steps[%d].hi" % (key, i))
            assert "%d-%d" % (lo, hi) == w, (key, i, lo, hi, w)
    # display text: single level vs range
    assert L(lua, "T.ns.LevelText(20, 20)") == "20"
    assert L(lua, "T.ns.LevelText(10, 11)") in ("10-11", "10\u201311")


@case("2. mage with Impr Frostbolt 5, Frostbite 3, Precision 1")
def t2(lua):
    boot(lua, "MAGE", MAGE_NODES)
    assert L(lua, "T.ns.planKey") == "frost"
    st = lambda n, t: find(lua, n, t).status
    assert st("Improved Frostbolt", 3) == "done" and st("Frostbite", 3) == "done" and st("Improved Frostbolt", 5) == "done"
    p2 = find(lua, "Precision", 2)
    assert p2.status == "next" and p2.have == 1 and "(have 1)" in p2.nameText, p2.nameText
    assert p2.rankText == "2/3"
    assert st("Ice Lance", 1) == "later"
    assert L(lua, "T.ns.nextIdx") == 1
    # rendering: done rows struck through with a check, next row green
    assert L(lua, "T.panel._shown") is True
    assert L(lua, "T.scroll.scrollChild.height") == 23 * 28


@case("3. staging: currentRank up (activeRank unchanged) + TRAIT_NODE_CHANGED crosses off and moves Next")
def t3(lua):
    boot(lua, "MAGE", MAGE_NODES)
    assert find(lua, "Precision", 2).status == "next"
    lua.execute("T.cfg[100][1][3].cur = 2; T.fire('TRAIT_NODE_CHANGED', 5); T.flush()")
    assert L(lua, "T.cfg[100][1][3].act") == 1
    assert find(lua, "Precision", 2).status == "done"
    nxt = find(lua, "Ice Lance", 1)
    assert nxt.status == "next" and L(lua, "T.ns.nextIdx") == 5
    # visuals of the redrawn rows: done row is struck and grey, next row green
    assert L(lua, "T.ns.model[1].status") == "done"


@case("3b. row visuals: strike-through and check on done, green on next, red ? on missing")
def t3b(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("""
      local rowsFrames = {}
      for _, f in ipairs(T.frames) do if f._type == 'Frame' and f._parent and f._parent == T.scroll.scrollChild then rowsFrames[#rowsFrames + 1] = f end end
      T.rows = rowsFrames
    """)
    assert L(lua, "#T.rows") == 23
    # row 2 = Improved Frostbolt 3 (done): find its fontstrings via creation order is brittle; read by text instead
    done = lua.eval("""(function()
        for _, f in ipairs(T.frames) do
          if f._type == 'FontString' and f.text == 'Improved Frostbolt' and f._parent._shown then return f end
        end end)()""")
    assert done is not None
    assert done.color[1] == 0.5   # grey
    assert lua.eval("""(function()
        for _, f in ipairs(T.frames) do
          if f._type == 'FontString' and f.text == 'Precision (have 1)' then return f.color[1] == 0.1 and f.color[2] == 1 end
        end end)()""") is True
    # strike shown for the done row, hidden for the next row
    assert lua.eval("""(function()
        local r = nil
        for _, f in ipairs(T.rows) do
          if f.strike == nil then end
        end
        local n = 0
        for _, f in ipairs(T.frames) do if f._type == 'Texture' and f.height == 1 and f._shown then n = n + 1 end end
        return n end)()""") == 3, "three done steps => three visible strike lines"


@case("4a. paladin: group 1 with Ret points picks ret")
def t4a(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 0) }, { node('Benediction', 5, 4), node('Improved Judgement', 2, 1) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.group") == 1
    assert L(lua, "T.btn._shown") is True  # more than one plan: cycle button


@case("4b. paladin: group 2 with Holy 32 + Divine Intellect 1 picks holy, Next is Divine Intellect 5 (have 1)")
def t4b(lua):
    holy = ("node('Spiritual Focus', 5, 5), node('Reverence', 2, 2), node('Healing Light', 3, 3), node('Purifying Power', 2, 2), "
            "node('Illumination', 5, 5), node('Divine Favor', 1, 1), node('Oath of Light', 1, 1), node('Infusion of Light', 2, 2), "
            "node('Divine Precision', 2, 2), node('Holy Shock', 1, 1), node('Boundless Light', 2, 2), node('Holy Power', 5, 5), "
            "node('Light\\'s Vigil', 1, 1)")
    nodes = "{ { %s }, { node('Divine Intellect', 5, 1), node('Precision', 3, 0) }, { node('Benediction', 5, 0) } }" % holy
    boot(lua, "PALADIN", nodes)
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "holy" and L(lua, "T.ns.group") == 2
    m = L(lua, "T.ns.model[T.ns.nextIdx]")
    assert m.name == "Divine Intellect" and m.target == 5 and m.have == 1 and "(have 1)" in m.nameText


@case("4c. paladin: no points -> the first plan in both groups, override wins")
def t4c(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 0) }, { node('Benediction', 5, 0) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret"
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"  # was holy under the old per-group DefaultPlan; now the first plan
    lua.execute("TalentOrderCharDB.override[2] = 'holy'; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "holy"
    # group 1 unaffected by the group 2 override
    lua.execute("T.tf.tab = 1; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"
    # the header button cycles and saves the override per group
    lua.execute("T.btn._scripts.OnClick(T.btn)")
    assert L(lua, "T.ns.planKey") == "holy" and L(lua, "TalentOrderCharDB.override[1]") == "holy"
    lua.execute("T.slash('next')")
    assert L(lua, "T.ns.planKey") == "ret"


@case("4d. a tied score (both plans score equally) falls back to the first plan")
def t4d(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 5) }, { node('Benediction', 5, 0) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret"  # Divine Intellect scores 5 in both plans -> tie -> first plan
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"  # was holy under the old DefaultPlan; now the first plan


@case("4e. a stale override (an old built-in key, or a plan of another class) is ignored")
def t4e(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 0) }, { node('Benediction', 5, 4) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret"
    lua.execute("TalentOrderCharDB.override[1] = 'frost'; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")  # a Mage plan
    assert L(lua, "T.ns.planKey") == "ret"
    lua.execute("TalentOrderCharDB.override[1] = 'gone'; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"
    # no plans at all and a stale override: empty state, no error
    boot(lua, "MAGE", MAGE_NODES, seed=False)
    lua.execute("TalentOrderCharDB.override[1] = 'frost'; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") is None and L(lua, "T.panel.planName.text") == "No plan yet"


@case("5. a talent missing from the tree is flagged not-found and never done")
def t5(lua):
    nodes = "{ { node('Improved Frostbolt', 5, 5), node('Precision', 3, 1) }, {}, {} }"
    boot(lua, "MAGE", nodes)
    fb = find(lua, "Frostbite", 3)
    assert fb.status == "missing" and fb.rank is None
    assert find(lua, "Precision", 2).status == "next"
    # Next skips the missing step
    assert L(lua, "T.ns.model[T.ns.nextIdx].name") != "Frostbite"
    assert lua.eval("""(function() local n = 0
        for _, f in ipairs(T.frames) do if f._type == 'FontString' and f.text == '?' and f._shown then n = n + 1 end end
        return n end)()""") == 19  # 23 steps, 4 found (Improved Frostbolt x2, Precision x2)
    # (the 23 rows each own a hidden-or-shown '?' string; shown ones = missing rows)


@case("6. a class with no plans still shows the panel (empty state); inspecting and disabled hide it")
def t6(lua):
    boot(lua, "HUNTER", "{ { node('X', 5, 0) }, {}, {} }")
    assert L(lua, "T.panel._shown") is True and L(lua, "T.panel.empty._shown") is True
    lua.execute("T.slash('')")
    assert L(lua, "T.panel._shown") is False
    lua.execute("T.slash('')")
    lua.execute("T.tf.inspecting = true; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.panel._shown") is False
    boot(lua, "MAGE", MAGE_NODES)
    assert L(lua, "T.panel._shown") is True
    lua.execute("T.tf.inspecting = true; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.panel._shown") is False
    lua.execute("T.tf.inspecting = false; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.panel._shown") is True
    lua.execute("T.slash('')")
    assert L(lua, "TalentOrderDB.enabled") is False and L(lua, "T.panel._shown") is False
    assert "disabled" in L(lua, "T.chat[#T.chat]")
    lua.execute("T.slash('toggle')")
    assert L(lua, "TalentOrderDB.enabled") is True and L(lua, "T.panel._shown") is True
    assert "enabled" in L(lua, "T.chat[#T.chat]")


@case("7a. Blizzard_PlayerSpells loaded AFTER us (ADDON_LOADED path)")
def t7a(lua):
    boot(lua, "MAGE", MAGE_NODES, blizz_first=False)
    assert L(lua, "T.panel") is None
    lua.execute("T.makeBlizz(); T.fire('ADDON_LOADED', 'Blizzard_PlayerSpells'); T.flush()")
    assert L(lua, "T.panel._parent == T.tf") is True and L(lua, "T.panel._shown") is True
    assert L(lua, "T.ns.planKey") == "frost"
    pts = L(lua, "T.panel._points")
    assert L(lua, "T.panel._points[1][1]") == "TOPLEFT" and L(lua, "T.panel._points[1][2] == PlayerSpellsFrame") is True
    assert L(lua, "T.panel._points[1][3]") == "TOPRIGHT" and L(lua, "T.panel._points[2][3]") == "BOTTOMRIGHT"
    assert L(lua, "T.panel.width") == 260


@case("7b. Blizzard_PlayerSpells already loaded BEFORE us")
def t7b(lua):
    boot(lua, "MAGE", MAGE_NODES, blizz_first=True)
    assert L(lua, "T.panel._parent == T.tf") is True and L(lua, "T.panel._shown") is True
    assert L(lua, "T.ns.planKey") == "frost"


@case("8. hooks: OnShow refresh, SetTab refresh, safety-net OnUpdate, events registered")
def t8(lua):
    boot(lua, "MAGE", MAGE_NODES)
    for ev in ("TRAIT_NODE_CHANGED", "TRAIT_NODE_CHANGED_PARTIAL", "TRAIT_NODE_ENTRY_UPDATED", "TRAIT_TREE_CURRENCY_INFO_UPDATED",
               "TRAIT_CONFIG_UPDATED", "TRAIT_TREE_CHANGED", "PLAYER_TALENT_UPDATE", "ACTIVE_TALENT_GROUP_CHANGED",
               "ACTIVE_PLAYER_SPECIALIZATION_CHANGED", "PLAYER_LEVEL_UP", "ADDON_LOADED"):
        assert L(lua, "T.main._events[%r]" % ev) is True, ev
    assert L(lua, "#T.tf._hooks.OnShow") == 1 and L(lua, "T.hooks[1]") == "SetTab"
    # OnShow refreshes right away
    lua.execute("T.cfg[100][1][3].cur = 3; showTalents()")
    assert find(lua, "Precision", 2).status == "done"
    # SetTab triggers a (debounced) refresh
    lua.execute("T.cfg[100][1][4].cur = 1; T.tf:SetTab(2); T.flush()")
    assert find(lua, "Ice Lance", 1).status == "done"
    # safety-net: OnUpdate refreshes only after 0.5 s
    lua.execute("T.cfg[100][1][5].cur = 3")
    lua.execute("T.panel._scripts.OnUpdate(T.panel, 0.3)")
    assert find(lua, "Shatter", 3).status != "done"
    lua.execute("T.panel._scripts.OnUpdate(T.panel, 0.3)")
    assert find(lua, "Shatter", 3).status == "done"


@case("9. scrolls so the Next row is visible, and the mouse wheel scrolls within range")
def t9(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.scroll.height = 280")
    # finish up to Ice Barrier so Next is a far-down row
    lua.execute("""
      local seen, tree = {}, {}
      for i, st in ipairs(T.ns.Plans.frost.steps) do
        if not seen[st[1]] then seen[st[1]] = true; tree[#tree + 1] = node(st[1], 5, 0) end
      end
      T.cfg[100] = { tree, {}, {} }
      for i = 1, 14 do local st = T.ns.Plans.frost.steps[i]
        for _, n in ipairs(tree) do if n.name == st[1] then n.cur = st[2] end end end
      showTalents()""")
    nxt = L(lua, "T.ns.nextIdx")
    assert nxt is not None
    v = L(lua, "T.scroll.vscroll")
    assert v <= (nxt - 1) * 28 and (nxt) * 28 <= v + 280, (nxt, v)
    L(lua, "T.scroll._scripts.OnMouseWheel(T.scroll, -1)")
    assert L(lua, "T.scroll.vscroll") >= v
    for _ in range(40):
        lua.execute("T.scroll._scripts.OnMouseWheel(T.scroll, 1)")
    assert L(lua, "T.scroll.vscroll") == 0


@case("10. debug and DB defaults; missing APIs do not error")
def t10(lua):
    boot(lua, "MAGE", MAGE_NODES)
    assert L(lua, "TalentOrderDB.enabled") is True and L(lua, "type(TalentOrderCharDB.override)") == "table"
    lua.execute("T.chat = {}; T.slash('debug')")
    text = "\n".join(L(lua, "T.chat[%d]" % i) for i in range(1, L(lua, "#T.chat") + 1))
    assert "class MAGE" in text and "plan frost" in text and "Precision: next, rank 1 -> 2/3" in text, text
    lua.execute("T.slash('next')")
    assert "only one plan" in L(lua, "T.chat[#T.chat]")
    lua.execute("T.tf.GetConfigID = function() error('x') end; T.fire('TRAIT_NODE_CHANGED'); T.flush()")
    lua.execute("C_Traits = nil; T.fire('TRAIT_NODE_CHANGED'); T.flush()")


# ---------------------------------------------------------------------------------------------------
# import / export
# ---------------------------------------------------------------------------------------------------
CAT_TREES = """{
  { nodeAt('Arcane Focus', 5, 0, 0, 0), nodeAt('Wand Specialization', 2, 0, 600, 0), nodeAt('Arcane Thing', 3, 0, 1200, 600) },
  { nodeAt('Fire Blast Thing', 5, 0, 4200, 0), nodeAt('Ignite', 5, 0, 4800, 600) },
  { nodeAt('Frost Warding', 2, 0, 8400, 0), nodeAt('Improved Frostbolt', 5, 0, 9000, 0), nodeAt('Precision', 3, 0, 9600, 0),
    nodeAt('Frostbite', 3, 0, 9000, 600), nodeAt([[Winter's Chill]], 5, 0, 8400, 600), nodeAt('Ice Lance', 1, 0, 9600, 1200),
    nodeAt('Shatter', 5, 0, 9000, 1200), nodeAt('Ice Shards', 5, 0, 8400, 1800), nodeAt('Hidden One', 1, 0, 9600, 1800) } }"""


def cat_boot(lua, cls="MAGE"):
    boot(lua, cls, CAT_TREES)
    lua.execute("T.cfg[100][3][9].hidden = true; CAT = T.ns.TalentCatalog(100)")


def ptext(lua, text, cat=True):
    lua.globals().TXT = text
    return lua.eval("(function() local s, e, w = T.ns.ParseTextPlan(TXT, %s); "
                    "return summ(s), table.concat(e, '\\n'), table.concat(w, '\\n'), summ(s, true) end)()" % ("CAT" if cat else "nil"))


@case("11. catalog: names, max ranks, tree names and row/col from posX/posY; hidden skipped")
def t11(lua):
    cat_boot(lua)
    g = lambda k, f: L(lua, "CAT[%r].%s" % (k, f))
    assert g("improved frostbolt", "name") == "Improved Frostbolt" and g("improved frostbolt", "max") == 5
    assert (g("improved frostbolt", "tree"), g("improved frostbolt", "row"), g("improved frostbolt", "col")) == ("Frost", 1, 2)
    assert (g("ice lance", "row"), g("ice lance", "col")) == (3, 3)
    assert (g("winter's chill", "name"), g("winter's chill", "col")) == ("Winter's Chill", 1)
    assert g("ignite", "tree") == "Fire" and (g("ignite", "row"), g("ignite", "col")) == (2, 2)
    assert g("arcane thing", "tree") == "Arcane" and g("arcane thing", "col") == 3
    assert L(lua, "CAT['hidden one']") is None
    # no config -> nil; default config id comes from C_ClassTalents.GetActiveConfigID
    assert L(lua, "T.ns.TalentCatalog(999)") is None
    assert L(lua, "T.ns.TalentCatalog()['ice lance'] ~= nil") is True


@case("12. text list: every accepted line style")
def t12(lua):
    cat_boot(lua)
    cases = [
        ("10-14: Improved Frostbolt 5/5", "Improved Frostbolt:5"),
        ("Level 11 Precision (2)", "Precision:2"),
        ("- Ice Lance", "Ice Lance:1"),
        ("1. Frostbite x3", "Frostbite:3"),
        ("Winter’s Chill 5", "Winter's Chill:5"),
        ("10–14: Shatter 3", "Shatter:3"),
        ("lvl 3) Shatter 4", "Shatter:4"),
        ("• Ice Shards [2/5]", "Ice Shards:2"),
        ("* Frostbite = 2", "Frostbite:2"),
        ("Frostbite: 2", "Frostbite:2"),
        ("frostbite (2/3)", "Frostbite:2"),
        ("  ICE   LANCE  ", "Ice Lance:1"),
        ("Level 10: Precision", "Precision:1"),
    ]
    for text, want in cases:
        s, e, w, _ = ptext(lua, text)
        assert (s, e) == (want, ""), (text, s, e)


@case("13. text list: comments, blanks, CRLF, merged per-point lines, cumulative targets, layout")
def t13(lua):
    cat_boot(lua)
    s, e, w, _ = ptext(lua, "# plan\r\n\r\n-- note\n// note\nIce Lance\r\n  \nShatter 2 \r\n")
    assert (s, e) == ("Ice Lance:1;Shatter:2", "")
    s, e, w, _ = ptext(lua, "Frostbite\nfrostbite\nFrostbite\n")
    assert (s, e) == ("Frostbite:3", ""), (s, e)
    s, e, w, lay = ptext(lua, "Improved Frostbolt 3\nFrostbite 2\nimproved frostbolt 5\nPrecision")
    assert s == "Improved Frostbolt:3;Frostbite:2;Improved Frostbolt:5;Precision:1", s
    assert lay.split(";")[0] == "Improved Frostbolt:3@Frost,1,2" and lay.split(";")[1] == "Frostbite:2@Frost,2,2", lay
    # no rank on a later, non-consecutive repeat = previous target + 1
    s, e, w, _ = ptext(lua, "Frostbite 1\nPrecision 1\nFrostbite")
    assert s == "Frostbite:1;Precision:1;Frostbite:2", s
    assert w == ""
    # no catalog: names as typed, no layout, warning
    s, e, w, lay = ptext(lua, "Some Talent 2", cat=False)
    assert (s, e) == ("Some Talent:2", "") and lay == "Some Talent:2@nil,nil,nil" and "not checked" in w, (s, e, w, lay)


@case("14. text list errors: empty, unknown with did-you-mean, over max, non-increasing, target 0, line numbers")
def t14(lua):
    cat_boot(lua)
    for blank in ("", "   \n\n", "# just a comment"):
        assert ptext(lua, blank)[:2] == ("", "Nothing to import."), blank
    s, e, w, _ = ptext(lua, "Ice Lance\n\nFrostbit 2\nTotally Unrelated Words 1")
    errs = e.split("\n")
    assert errs[0] == 'Line 3: "Frostbit" is not a Mage talent. Did you mean "Frostbite"?', errs
    assert errs[1] == 'Line 4: "Totally Unrelated Words" is not a Mage talent.', errs
    assert s == "Ice Lance:1"
    s, e, w, _ = ptext(lua, "Precision 4")
    assert e.startswith("Line 1: ") and "Precision" in e and "3" in e, e
    s, e, w, _ = ptext(lua, "Frostbite 3\nPrecision 2\nFrostbite 2")
    assert e == "Line 3: Frostbite is already planned to rank 3; use a higher number.", e
    s, e, w, _ = ptext(lua, "Frostbite 3\nPrecision 2\nFrostbite 3")
    assert "Line 3:" in e
    s, e, w, _ = ptext(lua, "Precision 0")
    assert e.startswith("Line 1: ") and "at least 1" in e
    # per-point lines past the max rank
    s, e, w, _ = ptext(lua, "Ice Lance\nIce Lance")
    assert e.startswith("Line 2: "), e


@case("15. text list warning: more than 51 points")
def t15(lua):
    cat_boot(lua)
    text = "\n".join("Talent%d 5" % i for i in range(11))
    s, e, w, _ = ptext(lua, text, cat=False)
    assert e == "" and "55 points" in w, (e, w)
    s, e, w, _ = ptext(lua, "Ice Lance")
    assert w == ""


@case("16. share string: round trip equals the plan steps for every fixture plan; ExportText too")
def t16(lua):
    boot(lua, "MAGE", CAT_TREES)
    for key in ("frost", "ret", "holy"):
        lua.globals().KEY = key
        res = lua.eval("""(function()
            local plan = T.ns.Plans[KEY]
            local cat = {}
            for _, s in ipairs(plan.steps) do cat[s[1]:lower()] = { name = s[1], max = 10, tree = s[3], row = s[4], col = s[5] } end
            local r = T.ns.ParseImport(T.ns.ExportShareString(plan), cat, plan.class)
            local t = T.ns.ParseImport(T.ns.ExportText(plan), cat, plan.class)
            return r.format, r.class, r.name, summ(r.steps, true), summ(plan.steps, true), #r.errors,
                   t.format, summ(t.steps, true), #t.errors
        end)()""")
        fmt, cls, name, got, want, nerr, tfmt, tgot, terr = res
        assert fmt == "share" and nerr == 0 and got == want, (key, got[:80], want[:80])
        assert tfmt == "text" and terr == 0 and tgot == want, key
        assert name == L(lua, "T.ns.SanitizePlanName(T.ns.Plans.%s.display)" % key)
        assert cls == L(lua, "T.ns.Plans.%s.class" % key)
    assert L(lua, "T.ns.ExportShareString(T.ns.Plans.frost):sub(1, 30)") == "TO1:MAGE:Frost (leveling):Prec"


@case("17. plan name sanitizing")
def t17(lua):
    lua.execute("fresh(); T.loadAddon()")
    f = lambda v: lua.eval("T.ns.SanitizePlanName(%s)" % v)
    assert f("'  a:b;c=d|e\\nf   g '") == "abcde f g"
    assert f("'x'") == "x" and f("'  '") == ""
    assert len(f("string.rep('ab ', 30)")) <= 40
    assert not f("string.rep('ab ', 30)").endswith(" ")


@case("18. share string parsing: whitespace and newlines tolerated, other class unchecked with a warning, bad input")
def t18(lua):
    cat_boot(lua)
    def share(text, cat=True, cls="MAGE"):
        lua.globals().TXT = text
        lua.globals().PC = cls
        return lua.eval("(function() local r = T.ns.ParseImport(TXT, %s, PC); return r.format, r.class, r.name, "
                        "summ(r.steps, true), table.concat(r.errors, '|'), table.concat(r.warnings, '|') end)()" % ("CAT" if cat else "nil"))
    fmt, cls, name, steps, e, w = share("  \n TO1:MAGE:My Plan:Frostbite=3;\r\n Precision = 2 \n\n")
    assert (fmt, cls, name, e, w) == ("share", "MAGE", "My Plan", "", ""), (fmt, cls, name, e, w)
    assert steps == "Frostbite:3@Frost,2,2;Precision:2@Frost,1,3", steps
    # a wrapped line break where a space was
    _, _, name, steps, e, _ = share("TO1:MAGE:Wrapped:Improved\nFrostbolt=5")
    assert e == "" and steps.startswith("Improved Frostbolt:5"), (steps, e)
    # same class is validated
    _, _, _, _, e, _ = share("TO1:MAGE:X:Frostbit=3")
    assert 'Did you mean "Frostbite"' in e, e
    _, _, _, _, e, _ = share("TO1:MAGE:X:Precision=9")
    assert e != ""
    # another class: accepted unchecked, warning, no "not checked" warning
    fmt, cls, name, steps, e, w = share("TO1:WARLOCK:Destro:Shadow Bolt=5;Bane=3")
    assert (fmt, cls, e) == ("share", "WARLOCK", "") and steps == "Shadow Bolt:5@nil,nil,nil;Bane:3@nil,nil,nil", steps
    assert "Warlock" in w and "show on that class" in w and "not checked" not in w, w
    # same class, no catalog: unchecked warning
    _, _, _, steps, e, w = share("TO1:MAGE:X:Frostbite=3", cat=False)
    assert e == "" and "not checked" in w and steps.startswith("Frostbite:3")
    # malformed
    _, _, _, _, e, _ = share("TO1:garbage")
    assert e != ""
    _, _, _, _, e, _ = share("TO1:MAGE:X:Frostbite")
    assert e.startswith("Entry 1:"), e
    _, _, _, _, e, _ = share("TO1:MAGE:X:")
    assert e == "Nothing to import."


@case("19. dispatcher: detectors are ordered; a new detector slots in before the text fallback")
def t19(lua):
    cat_boot(lua)
    assert L(lua, "T.ns.ImportFormats[1].id") == "share" and L(lua, "T.ns.ImportFormats[#T.ns.ImportFormats].id") == "text"
    assert L(lua, "T.ns.ParseImport('Ice Lance', CAT, 'MAGE').format") == "text"
    assert L(lua, "T.ns.ParseImport('Ice Lance', CAT, 'MAGE').class") == "MAGE"
    lua.execute("""table.insert(T.ns.ImportFormats, #T.ns.ImportFormats, { id = 'link',
        detect = function(t) return t:find('^https?://') ~= nil end,
        parse = function(t, c, p) return { class = p, steps = { { 'Ice Lance', 1 } }, errors = {}, warnings = {} } end })""")
    assert L(lua, "T.ns.ParseImport('https://x.test/y', CAT, 'MAGE').format") == "link"
    assert L(lua, "T.ns.ParseImport('Ice Lance', CAT, 'MAGE').format") == "text"
    assert L(lua, "T.ns.ParseImport('TO1:MAGE:A:Ice Lance=1', CAT, 'MAGE').format") == "share"


@case("20. SavePlan stores, registers, sets the override for the viewed group, panel shows it")
def t20(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.chat = {}")
    key, rep = L(lua, "(function() local k, r = T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1}, {'Shatter', 3} }); return k, r end)()")
    assert key == "c1" and rep is False
    assert L(lua, "TalentOrderDB.custom[1].display") == "My Frost" and L(lua, "TalentOrderDB.nextID") == 2
    assert L(lua, "T.ns.Plans.c1.custom") is True and L(lua, "T.ns.Plans.c1.key") == "c1"
    assert [L(lua, "T.ns.Plans.c1.steps[%d].%s" % x) for x in ((1, "lo"), (2, "lo"), (2, "hi"))] == [10, 11, 13]
    assert L(lua, "TalentOrderDB.custom[1].steps[1].lo") is None, "levels must not be saved"
    assert L(lua, "table.concat(T.ns.PlanOrder.MAGE, ',')") == "frost,c1"
    assert L(lua, "TalentOrderCharDB.override[1]") == "c1"
    assert L(lua, "T.ns.planKey") == "c1" and L(lua, "T.panel._shown") is True
    assert L(lua, "T.ns.model[1].treeText") == "" and L(lua, "T.panel.planName.text") == "My Frost"
    assert "Imported My Frost (2 steps)" in L(lua, "T.chat[#T.chat]")
    assert L(lua, "T.btn._shown") is True  # two plans now: cycle button
    # the cycle button reaches the custom plan too
    lua.execute("T.slash('next')")
    assert L(lua, "T.ns.planKey") == "frost"
    # the second spec group gets its own override
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    lua.execute("T.ns.SavePlan('MAGE', 'Other', { {'Precision', 2} })")
    assert L(lua, "TalentOrderCharDB.override[2]") == "c2" and L(lua, "TalentOrderCharDB.override[1]") == "frost"
    # another class: registered, but no override for this character
    lua.execute("T.ns.SavePlan('WARLOCK', 'Lock', { {'Shadow Bolt', 5} })")
    assert L(lua, "TalentOrderCharDB.override[2]") == "c2" and L(lua, "T.ns.PlanOrder.WARLOCK[1]") == "c3"


@case("21. SavePlan with the same name (any case) replaces in place; no duplicates")
def t21(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1} })")
    lua.execute("T.chat = {}")
    key, rep = L(lua, "(function() local k, r = T.ns.SavePlan('MAGE', 'my FROST', { {'Ice Lance', 1}, {'Shatter', 2}, {'Precision', 3} }); return k, r end)()")
    assert key == "c1" and rep is True
    assert L(lua, "TalentOrderDB.nextID") == 2 and L(lua, "table.concat(T.ns.PlanOrder.MAGE, ',')") == "frost,c1"
    assert L(lua, "#T.ns.Plans.c1.steps") == 3 and L(lua, "#T.ns.model") == 3
    assert "Replaced " in L(lua, "T.chat[#T.chat]") and "(3 steps)" in L(lua, "T.chat[#T.chat]")
    # same name on another class is a different plan
    key2 = L(lua, "(T.ns.SavePlan('WARLOCK', 'My Frost', { {'Shadow Bolt', 1} }))")
    assert key2 == "c2"


@case("22. DeletePlan removes the plan and clears overrides; a non-custom (injected) plan is refused")
def t22(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1} })")
    assert L(lua, "T.ns.planKey") == "c1"
    assert L(lua, "T.ns.Plans.frost.custom") is None  # the injected fixture is not custom
    ok, err = L(lua, "(function() local o, e = T.ns.DeletePlan('frost'); return o, e end)()")
    assert ok is False and err == "That plan can't be deleted."
    ok, err = L(lua, "(function() local o, e = T.ns.DeletePlan('nope'); return o, e end)()")
    assert ok is False and err
    assert L(lua, "(T.ns.DeletePlan('c1'))") is True
    assert L(lua, "TalentOrderDB.custom[1]") is None and L(lua, "T.ns.Plans.c1") is None
    assert L(lua, "table.concat(T.ns.PlanOrder.MAGE, ',')") == "frost"
    assert L(lua, "TalentOrderCharDB.override[1]") is None
    assert L(lua, "T.ns.planKey") == "frost"
    assert L(lua, "T.ns.Plans.frost ~= nil") is True


@case("23. saved custom plans are registered on a fresh load (and bad records are ignored)")
def t23(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1}, {'Shatter', 3} })")
    lua.execute("""
      local d, c = TalentOrderDB, TalentOrderCharDB
      d.custom[7] = { class = 'MAGE' }            -- malformed: ignored
      d.custom[8] = { class = 'MAGE', display = 'Bad', steps = { { 5, 'x' } } }
      fresh(); T.class = 'MAGE'; T.setConfig(100, %s); T.makeBlizz()
      TalentOrderDB, TalentOrderCharDB = d, c
      T.loadAddon(); T.fire('ADDON_LOADED', 'TalentOrder'); T.flush()""" % MAGE_NODES)
    assert L(lua, "table.concat(T.ns.PlanOrder.MAGE, ',')") == "frost,c1"
    assert L(lua, "T.ns.Plans.c1.custom") is True and L(lua, "T.ns.Plans.c1.steps[2].hi") == 13
    assert L(lua, "T.ns.Plans.c7") is None and L(lua, "T.ns.Plans.c8") is None
    assert L(lua, "T.ns.planKey") == "c1"
    # re-registering does not duplicate
    lua.execute("T.fire('ADDON_LOADED', 'TalentOrder')")
    assert L(lua, "#T.ns.PlanOrder.MAGE") == 2
    # a brand-new account gets the new keys
    boot(lua, "MAGE", MAGE_NODES)
    assert L(lua, "type(TalentOrderDB.custom)") == "table" and L(lua, "TalentOrderDB.nextID") == 1


@case("24. a class with no plans shows the empty state, then the plan after an import, then the empty state again")
def t24(lua):
    boot(lua, "WARLOCK", "{ { node('Shadow Bolt', 5, 0) }, {}, {} }")
    assert L(lua, "T.panel._shown") is True and L(lua, "T.ns.PlanOrder.WARLOCK") is None
    lua.execute("T.ns.SavePlan('WARLOCK', 'Destro', { {'Shadow Bolt', 5} })")
    assert L(lua, "T.panel._shown") is True and L(lua, "T.ns.planKey") == "c1"
    assert L(lua, "T.ns.model[1].status") == "next" and L(lua, "T.btn._shown") is False
    lua.execute("T.ns.DeletePlan('c1')")
    assert L(lua, "T.panel._shown") is True and L(lua, "T.ns.PlanOrder.WARLOCK") is None
    assert L(lua, "T.panel.empty._shown") is True and L(lua, "T.ns.planKey") is None


@case("25. model: nil tree/row/col gives treeText '' (tree only: its name), no error")
def t25(lua):
    lua.execute("fresh(); T.loadAddon()")
    treeText = lambda step: lua.eval("(function() local p = { steps = { %s } }; "
                                     "local m = T.ns.BuildModel(p, {}); return m[1].treeText end)()" % step)
    assert treeText("{ 'X', 2, lo = 10, hi = 11 }") == ""
    assert treeText("{ 'X', 2, 'Frost', lo = 10, hi = 11 }") == "Frost"
    assert treeText("{ 'X', 2, 'Frost', 1, 2, lo = 10, hi = 11 }") == "Frost 1,2"


@case("26. dialog in import mode: live parse, enabled state, name fill, status, import button")
def t26(lua):
    cat_boot(lua)
    lua.execute("T.slash('import')")
    assert L(lua, "T.ns.dialog._shown") is True and L(lua, "T.ns.dialog._name") == "TalentOrderImportDialog"
    assert L(lua, "T.ns.dialog._parent == UIParent") is True and L(lua, "T.ns.dialog._tmpl") == "BackdropTemplate"
    assert L(lua, "T.ns.dialog.width") == 440 and L(lua, "T.ns.dialog.height") == 380
    assert L(lua, "UISpecialFrames[#UISpecialFrames]") == "TalentOrderImportDialog"
    P = "T.ns.dialogParts."
    assert "Paste a talent list" in L(lua, "T.ns.dialog.hint.text") and "share string" in L(lua, "T.ns.dialog.hint.text")
    assert L(lua, P + "importBtn:IsEnabled()") is False and L(lua, P + "edit._focused") is True
    assert L(lua, P + "shareBtn._shown") is False and L(lua, P + "nameBox._shown") is True
    # drag moves the dialog
    lua.execute("T.ns.dialog._scripts.OnDragStart(T.ns.dialog)")
    assert L(lua, "T.ns.dialog._moving") is True
    lua.execute("T.ns.dialog._scripts.OnDragStop(T.ns.dialog)")
    assert L(lua, "T.ns.dialog._moving") is False

    def typed(text):
        lua.globals().TXT = text
        lua.execute("local e = T.ns.dialogParts.edit; e.text = TXT; e._scripts.OnTextChanged(e, true)")
    typed("Ice Lance\nShatter 2")
    assert L(lua, P + "importBtn:IsEnabled()") is True
    st = L(lua, P + "status.text")
    assert "Ready: 2 steps, 3 points" in st and "|cff4dff4d" in st, st
    assert L(lua, P + "nameBox.text") == "Mage plan"
    typed("Ice Lance\nBogus Talent")
    assert L(lua, P + "importBtn:IsEnabled()") is False
    st = L(lua, P + "status.text")
    assert "|cffff4d4d" in st and 'Line 2: "Bogus Talent" is not a Mage talent.' in st and "Ready" not in st, st
    typed("\n".join("Bogus%d" % i for i in range(5)))
    st = L(lua, P + "status.text")
    assert "+2 more" in st and st.count("is not a Mage talent") == 3, st
    # the user's own name is kept; an empty or auto-filled name follows the text
    lua.execute("local b = T.ns.dialogParts.nameBox; b.text = 'Mine'; b._scripts.OnTextChanged(b, true)")
    typed("Shatter")
    assert L(lua, P + "nameBox.text") == "Mine"
    lua.execute("local b = T.ns.dialogParts.nameBox; b.text = ''; b._scripts.OnTextChanged(b, true)")
    typed("TO1:MAGE:Shared Plan:Ice Lance=1;Shatter=2")
    assert L(lua, P + "nameBox.text") == "Shared Plan" and L(lua, P + "importBtn:IsEnabled()") is True
    typed("TO1:MAGE:Other Plan:Ice Lance=1")
    assert L(lua, P + "nameBox.text") == "Other Plan", "an auto-filled name follows the text"
    # import
    lua.execute("T.ns.dialogParts.nameBox.text = 'Imp:orted'; T.ns.dialogParts.importBtn._scripts.OnClick()")
    assert L(lua, "T.ns.dialog._shown") is False
    assert L(lua, "T.ns.Plans.c1.display") == "Imported" and L(lua, "T.ns.planKey") == "c1"
    assert L(lua, "T.ns.Plans.c1.steps[1][3]") == "Frost"
    # reopening starts clean
    lua.execute("T.panel.importBtn._scripts.OnClick()")
    assert L(lua, "T.ns.dialog._shown") is True and L(lua, P + "edit.text") == "" and L(lua, P + "importBtn:IsEnabled()") is False


@case("27. dialog warnings are yellow; no catalog still imports with a warning")
def t27(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.activeConfig = 999; T.slash('import')")     # no catalog for this config
    lua.execute("local e = T.ns.dialogParts.edit; e.text = 'Whatever 2'; e._scripts.OnTextChanged(e, true)")
    st = L(lua, "T.ns.dialogParts.status.text")
    assert "|cffffd100" in st and "not checked" in st and "Ready: 1 steps, 2 points" in st, st
    assert L(lua, "T.ns.dialogParts.importBtn:IsEnabled()") is True


@case("28. dialog in export mode: share string and text list, highlighted and focused, import hidden")
def t28(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("T.slash('export')")
    P = "T.ns.dialogParts."
    assert L(lua, "T.ns.dialog._shown") is True and "Ctrl+C" in L(lua, "T.ns.dialog.hint.text")
    txt = L(lua, P + "edit.text")
    assert txt.startswith("TO1:MAGE:Frost (leveling):Precision=2;Improved Frostbolt=3;"), txt[:80]
    assert L(lua, P + "edit._highlighted") is True and L(lua, P + "edit._focused") is True
    assert L(lua, P + "importBtn._shown") is False and L(lua, P + "nameBox._shown") is False
    assert L(lua, P + "shareBtn._shown") is True and L(lua, P + "textBtn._shown") is True
    lua.execute("T.ns.dialogParts.edit._highlighted = false; T.ns.dialogParts.textBtn._scripts.OnClick()")
    txt = L(lua, P + "edit.text")
    assert txt.startswith("Precision 2\nImproved Frostbolt 3\n") and "TO1" not in txt
    assert L(lua, P + "edit._highlighted") is True
    lua.execute("T.ns.dialogParts.shareBtn._scripts.OnClick()")
    assert L(lua, P + "edit.text").startswith("TO1:MAGE:")
    # switching back to import mode restores the controls
    lua.execute("T.slash('import')")
    assert L(lua, P + "importBtn._shown") is True and L(lua, P + "shareBtn._shown") is False
    # no plan: say so, do not open
    boot(lua, "HUNTER", "{ { node('X', 5, 0) }, {}, {} }")
    lua.execute("T.chat = {}; T.slash('export')")
    assert L(lua, "T.ns.dialog") is None and "No plans yet" in L(lua, "T.chat[#T.chat]")


@case("29. slash commands: import, export, delete, list, help; panel header buttons")
def t29(lua):
    boot(lua, "MAGE", MAGE_NODES)
    # header buttons
    p = "T.panel."
    assert [L(lua, p + "importBtn.width"), L(lua, p + "importBtn.height"), L(lua, p + "importBtn._points[1][5]")] == [50, 16, -27]
    assert L(lua, p + "exportBtn._points[1][5]") == -27 and L(lua, p + "importBtn.text") == "Import" and L(lua, p + "exportBtn.text") == "Export"
    assert L(lua, p + "planName.width") <= 260 - 8 * 2 - 100
    lua.execute("T.panel.exportBtn._scripts.OnClick()")
    assert L(lua, "T.ns.dialog._shown") is True and L(lua, "T.ns.dialogParts.edit.text").startswith("TO1:")
    lua.execute("T.ns.dialog:Hide()")
    # list
    lua.execute("T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1} })")
    lua.execute("T.chat = {}; T.slash('list')")
    out = "\n".join(L(lua, "T.chat[%d]" % i) for i in range(1, L(lua, "#T.chat") + 1))
    lines = out.split("\n")
    assert len(lines) == 2 and "1. Frost (leveling)" in lines[0] and "(custom)" not in lines[0] and "(current)" not in lines[0]
    assert "2. My Frost (current)" in lines[1] and "(custom)" not in lines[1], lines
    # delete: type it twice. The first call only prompts; no Blizzard popup is involved
    want = 'Type /torder delete again within 10 seconds to delete "My Frost".'
    lua.execute("T.popup = nil; T.chat = {}; T.slash('delete')")
    assert last(lua) == want and L(lua, "#T.chat") == 1
    assert L(lua, "T.ns.Plans.c1") is not None
    lua.execute("T.now = 10; T.chat = {}; T.slash('delete')")  # exactly 10 s later still confirms
    assert L(lua, "T.ns.Plans.c1") is None and L(lua, "T.ns.planKey") == "frost"
    assert last(lua) == "plan deleted"
    assert L(lua, "T.popup") is None and L(lua, "StaticPopupDialogs.TALENTORDER_DELETE") is None
    # too late: the second call prompts again instead of deleting
    lua.execute("T.ns.SavePlan('MAGE', 'My Frost', { {'Ice Lance', 1} }); T.now = 100; T.chat = {}; T.slash('delete')")
    assert last(lua) == want
    lua.execute("T.now = 111; T.chat = {}; T.slash('delete')")
    assert last(lua) == want and L(lua, "T.ns.Plans.c2") is not None
    lua.execute("T.now = 115; T.chat = {}; T.slash('delete')")
    assert last(lua) == "plan deleted" and L(lua, "T.ns.Plans.c2") is None
    # a non-custom plan can't be deleted, and it clears a pending delete
    lua.execute("T.chat = {}; T.slash('delete')")
    assert "can't be deleted" in L(lua, "T.chat[#T.chat]")
    lua.execute("T.ns.SavePlan('MAGE', 'Again', { {'Ice Lance', 1} }); T.slash('delete')")
    lua.execute("T.ns.planKey = 'frost'; T.chat = {}; T.slash('delete'); T.chat = {}; T.slash('delete')")
    assert "can't be deleted" in L(lua, "T.chat[#T.chat]") and L(lua, "T.popup") is None
    # without GetTime, the second call still confirms
    lua.execute("T.ns.planKey = 'c3'; GetTime = nil; T.chat = {}; T.slash('delete')")
    assert last(lua) == 'Type /torder delete again within 10 seconds to delete "Again".'
    lua.execute("T.chat = {}; T.slash('delete')")
    assert last(lua) == "plan deleted"
    # help mentions the new commands
    lua.execute("T.chat = {}; T.slash('bogus')")
    h = L(lua, "T.chat[#T.chat]")
    assert all(w in h for w in ("import", "export", "delete", "list")), h
    # list for a class without plans
    boot(lua, "HUNTER", "{ { node('X', 5, 0) }, {}, {} }")
    lua.execute("T.chat = {}; T.slash('list'); T.slash('delete'); T.slash('import')")
    assert L(lua, "T.ns.dialog._shown") is True


@case("30. fresh install, no plans: empty-state panel with the Import button, no rows")
def t30(lua):
    boot(lua, "MAGE", MAGE_NODES, seed=False)
    assert L(lua, "next(T.ns.Plans)") is None
    P = "T.panel."
    assert L(lua, P + "_shown") is True and L(lua, P + "empty._shown") is True
    txt = L(lua, P + "empty.text")
    assert txt.startswith("Paste a talent order from a leveling guide: click Import, or type /torder import.\n\n")
    assert txt.endswith("One talent per line, for example:\nImproved Frostbolt 5\nPrecision 2")
    assert L(lua, P + "empty.width") == 260 - 8 * 2
    assert L(lua, P + "importBtn._shown") is True
    assert L(lua, P + "exportBtn._shown") is False and L(lua, P + "btn._shown") is False
    assert L(lua, P + "planName.text") == "No plan yet"
    assert L(lua, "T.ns.model") is None and L(lua, "T.ns.planKey") is None
    assert lua.eval("""(function() local n = 0
        for _, f in ipairs(T.frames) do
          if f._parent == T.scroll.scrollChild and f._type == 'Frame' and f._shown then n = n + 1 end
        end return n end)()""") == 0, "no visible rows"
    # Import works from the empty state: the plan shows and the prompt goes away
    lua.execute("T.panel.importBtn._scripts.OnClick()")
    assert L(lua, "T.ns.dialog._shown") is True
    lua.execute("""local e = T.ns.dialogParts.edit; e.text = 'Ice Lance\\nShatter 2'; e._scripts.OnTextChanged(e, true)
      T.ns.dialogParts.importBtn._scripts.OnClick()""")
    assert L(lua, "T.ns.planKey") == "c1" and L(lua, P + "empty._shown") is False
    assert L(lua, P + "exportBtn._shown") is True and L(lua, P + "planName.text") != "No plan yet"
    assert L(lua, "#T.ns.model") == 2
    # delete the last plan: back to the empty state
    lua.execute("T.ns.DeletePlan('c1')")
    assert L(lua, P + "_shown") is True and L(lua, P + "empty._shown") is True
    assert L(lua, P + "exportBtn._shown") is False and L(lua, "T.ns.planKey") is None
    assert lua.eval("""(function() for _, f in ipairs(T.frames) do
          if f._parent == T.scroll.scrollChild and f._type == 'Frame' and f._shown then return true end
        end return false end)()""") is False


@case("31. commands with no plans: export, delete, list, next print the hint; debug still prints")
def t31(lua):
    boot(lua, "MAGE", MAGE_NODES, seed=False)
    for cmd in ("export", "delete", "list", "next"):
        lua.execute("T.chat = {}; T.popup = nil; T.slash(%r)" % cmd)
        assert L(lua, "#T.chat") == 1 and "No plans yet; use /torder import." in L(lua, "T.chat[1]"), cmd
    assert L(lua, "T.ns.dialog") is None and L(lua, "T.popup") is None
    lua.execute("T.chat = {}; T.slash('debug')")
    assert "class MAGE" in L(lua, "T.chat[1]")
    assert "placement" in L(lua, "T.chat[2]")
    assert L(lua, "T.chat[3]") is None or "No plans yet" in L(lua, "T.chat[3]")
    lua.execute("T.chat = {}; T.slash('bogus')")
    assert "import" in L(lua, "T.chat[1]")


@case("31b. no Blizzard globals are written (taint): only our slash names and saved variables")
def t31b(lua):
    boot(lua, "MAGE", MAGE_NODES, track=True)
    lua.execute("T.fire('PLAYER_LOGIN'); T.fire('PLAYER_ENTERING_WORLD'); T.flush()")
    lua.execute("T.fire('TRAIT_CONFIG_UPDATED'); T.fire('TRAIT_NODE_CHANGED'); T.flush()")
    lua.execute("showTalents(); T.tf:SetTab(2); T.flush(); T.panel._scripts.OnUpdate(T.panel, 1)")
    lua.execute("T.panel.btn._scripts.OnClick()")
    for cmd in ("", "toggle", "next", "list", "debug", "import", "export", "bogus"):
        lua.execute("T.slash(%r)" % cmd)
    # import through the dialog, then export, then delete twice
    lua.execute("""T.slash('import')
      local e = T.ns.dialogParts.edit; e.text = 'Ice Lance\\nShatter 2'; e._scripts.OnTextChanged(e, true)
      T.ns.dialogParts.importBtn._scripts.OnClick()
      T.slash('export'); T.ns.dialog:Hide()
      T.slash('delete'); T.slash('delete'); T.flush()""")
    assert L(lua, "T.ns.Plans.c1") is None, "the delete should have gone through"
    allowed = {"SLASH_TALENTORDER1", "SLASH_TALENTORDER2", "TalentOrderDB", "TalentOrderCharDB"}
    written = set(lua.eval("(function() local t = {} for k in pairs(T.written) do t[#t + 1] = tostring(k) end return table.concat(t, ',') end)()").split(","))
    written.discard("")
    extra = sorted(written - allowed)
    assert not extra, "addon wrote Blizzard globals: " + ", ".join(extra)
    assert "SLASH_TALENTORDER1" in written and "TalentOrderDB" in written, "tracking did not run"
    assert L(lua, "SlashCmdList.TALENTORDER") is not None and L(lua, "T.popup") is None
    assert L(lua, "SlashCmdList == T.origSPL and StaticPopupDialogs == T.origSPD"), "Blizzard tables were replaced"


def place(lua, screen, left, width, uiscale=1, psfscale=1, tfscale=1):
    lua.execute("UIParent.width = %r; UIParent.escale = %r; PlayerSpellsFrame.left = %r; PlayerSpellsFrame.width = %r; "
                "PlayerSpellsFrame.escale = %r; T.tf.escale = %r; T.ns.refresh()"
                % (screen, uiscale, left, width, psfscale, tfscale))


@case("32. ComputePlacement: wide, left-only, laptop, tie, tiny")
def t32(lua):
    lua.execute("fresh(); T.loadAddon()")
    def cp(*a):
        r = lua.eval("{T.ns.ComputePlacement(%s)}" % ", ".join(str(x) for x in a))
        return r[1], r[2], r[3]
    assert cp(1600, 20, 1050) == ("right", 1, False)
    assert cp(1400, 300, 1300) == ("left", 1, False)
    assert cp(1229, 40, 1069) == ("right", 0.61, False)
    # tie when neither fits: rooms 100 and 100, scale floors to 0.6 with overlap
    s, sc, ov = cp(1100, 100, 1000)
    assert s == "right" and sc == 0.6 and ov is True
    # tie with rooms that allow a real scale
    s, sc, ov = cp(1200, 200, 1000)
    assert s == "right" and sc == 0.76 and ov is False
    # tiny rooms: the larger side, floor 0.6, overlap
    assert cp(1100, 10, 1050) == ("right", 0.6, True)
    assert cp(1100, 60, 1090) == ("left", 0.6, True)


@case("33. placement: wide, left-only, laptop, tiny rooms re-anchor the real panel")
def t33(lua):
    boot(lua, "MAGE", MAGE_NODES)
    assert L(lua, "T.panel.strata") == "HIGH"
    place(lua, 1600, 20, 1030)
    assert L(lua, "#T.panel._points") == 2
    assert lua.eval("T.panel._points[1][1] == 'TOPLEFT' and T.panel._points[1][2] == PlayerSpellsFrame "
                    "and T.panel._points[1][3] == 'TOPRIGHT' and T.panel._points[1][4] == 2 and T.panel._points[1][5] == 0")
    assert L(lua, "T.panel.scale") in (None, 1)
    assert L(lua, "T.ns.placement.side") == "right"
    place(lua, 1400, 300, 1000)
    assert L(lua, "#T.panel._points") == 2
    assert lua.eval("T.panel._points[1][1] == 'TOPRIGHT' and T.panel._points[1][3] == 'TOPLEFT' "
                    "and T.panel._points[1][4] == -2 and T.panel._points[1][5] == 0")
    assert lua.eval("T.panel._points[2][1] == 'BOTTOMRIGHT' and T.panel._points[2][3] == 'BOTTOMLEFT' and T.panel._points[2][4] == -2")
    assert L(lua, "T.panel.scale") == 1
    place(lua, 1229, 40, 1029)
    assert L(lua, "#T.panel._points") == 2
    assert L(lua, "T.panel._points[1][1]") == "TOPLEFT" and L(lua, "T.panel._points[1][5]") == 0
    assert L(lua, "T.panel.scale") == 0.61
    place(lua, 1100, 10, 1040)
    assert L(lua, "#T.panel._points") == 2
    assert L(lua, "T.panel._points[1][5]") == -30 and L(lua, "T.panel._points[2][5]") == 0
    assert L(lua, "T.panel.scale") == 0.6 and L(lua, "T.ns.placement.overlap") is True
    assert L(lua, "T.panel._shown") is True


@case("34. placement: effective scales convert to parent units")
def t34(lua):
    boot(lua, "MAGE", MAGE_NODES)
    # at scale 1 this fits on the right (room 400)
    place(lua, 1400, 100, 900)
    assert L(lua, "T.ns.placement.side") == "right" and L(lua, "T.ns.placement.roomRight") == 400
    # UIParent scale 0.5 halves the screen width to 700: right room -300, so it goes left and overlaps
    place(lua, 1400, 100, 900, uiscale=0.5)
    assert L(lua, "T.ns.placement.roomRight") == -300 and L(lua, "T.ns.placement.roomLeft") == 100
    assert L(lua, "T.ns.placement.side") == "left" and L(lua, "T.ns.placement.overlap") is True
    # window effective scale 2 against a parent at 1 doubles its coordinates: left 200, right 2000
    place(lua, 1600, 100, 900, psfscale=2)
    assert L(lua, "T.ns.placement.roomLeft") == 200 and L(lua, "T.ns.placement.roomRight") == -400
    assert L(lua, "T.ns.placement.side") == "left" and L(lua, "T.panel.scale") == 0.76


@case("35. placement: missing geometry leaves the default anchoring; debug still prints a placement line")
def t35(lua):
    boot(lua, "MAGE", MAGE_NODES)
    lua.execute("UIParent.width = 1229; PlayerSpellsFrame.left = nil; T.ns.refresh()")
    assert L(lua, "#T.panel._points") == 2 and L(lua, "T.panel._points[1][1]") == "TOPLEFT"
    assert L(lua, "T.panel._points[1][4]") == 2 and L(lua, "T.ns.placement") is None
    lua.execute("T.chat = {}; T.slash('debug')")
    assert L(lua, "T.chat[2]").endswith("placement unknown"), L(lua, "T.chat[2]")
    place(lua, 1229, 40, 1029)
    lua.execute("T.chat = {}; T.slash('debug')")
    assert "placement right, scale 0.61, overlap false, room left 40 right 160" in L(lua, "T.chat[2]"), L(lua, "T.chat[2]")


@case("36. placement: no re-anchor when nothing changed")
def t36(lua):
    boot(lua, "MAGE", MAGE_NODES)
    place(lua, 1229, 40, 1029)
    assert L(lua, "T.panel.scale") == 0.61
    lua.execute("T.panel._points = { 'sentinel' }; T.panel.scale = 'sentinel'; T.ns.refresh()")
    assert L(lua, "T.panel._points[1]") == "sentinel" and L(lua, "T.panel.scale") == "sentinel"
    # a change does re-anchor
    place(lua, 1600, 20, 1030)
    assert L(lua, "#T.panel._points") == 2


RET_ONLY = "T.ns.PlanOrder.PALADIN = { 'ret' }; T.ns.Plans.holy = nil"
# config 100 (Primary tab): points that follow the 'ret' plan; config 101 (Secondary tab): 10 off-plan Holy
# points plus one shared talent (score 1 of 11 spent)
PAL_PRIMARY = "{ { node('Benediction', 5, 5, 5), node('Improved Judgement', 2, 2, 2) }, {}, {} }"
PAL_SECONDARY = ("{ { node('Spiritual Focus', 5, 5, 5), node('Reverence', 2, 2, 2), node('Healing Light', 3, 3, 3), "
                 "node('Benediction', 5, 1, 1) }, {}, {} }")


def pal_boot(lua, primary=PAL_PRIMARY, secondary=PAL_SECONDARY):
    boot(lua, "PALADIN", primary)
    lua.execute("T.setConfig(101, %s); %s" % (secondary, RET_ONLY))
    lua.execute("T.ns.refresh()")


def view_secondary(lua):
    lua.execute("T.tf.tab = 2; T.tf.configID = 101; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")


def rows_shown(lua):
    return lua.eval("""(function() local n = 0
        for _, f in ipairs(T.frames) do
          if f._parent == T.scroll.scrollChild and f._type == 'Frame' and f._shown then n = n + 1 end
        end return n end)()""")


@case("37. no plan fits the Secondary tab: 'No plan for this spec', Plan > shown, no rows")
def t37(lua):
    pal_boot(lua)
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.noFit") is False  # Primary follows the plan
    view_secondary(lua)
    P = "T.panel."
    assert L(lua, P + "_shown") is True and L(lua, "T.ns.planKey") is None and L(lua, "T.ns.noFit") is True
    assert L(lua, "T.ns.group") == 2 and L(lua, "T.ns.model") is None
    assert L(lua, P + "planName.text") == "No plan for this spec"
    assert L(lua, P + "btn._shown") is True, "Plan > shown even with one plan"
    assert L(lua, P + "exportBtn._shown") is False and L(lua, P + "empty._shown") is True
    assert "None of your plans match" in L(lua, P + "empty.text")
    assert rows_shown(lua) == 0
    lua.execute("T.chat = {}; T.slash('debug')")
    assert L(lua, "T.chat[#T.chat]").split("|r ", 1)[-1] == "plan none (no plan fits: 11 points spent, best match 1)"
    # list marks no plan current in this state
    lua.execute("T.chat = {}; T.slash('list')")
    assert "(current)" not in L(lua, "T.chat[1]") and "Retribution" in L(lua, "T.chat[1]")


@case("38. Plan > in the no-fit state assigns the plan to that spec only")
def t38(lua):
    pal_boot(lua)
    view_secondary(lua)
    lua.execute("T.panel.btn._scripts.OnClick()")
    assert L(lua, "TalentOrderCharDB.override[2]") == "ret" and L(lua, "TalentOrderCharDB.override[1]") is None
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.noFit") is False
    assert L(lua, "T.panel.exportBtn._shown") is True and L(lua, "T.panel.empty._shown") is False
    assert rows_shown(lua) > 0
    # with one plan shown, Plan > is hidden again and the next command says so
    assert L(lua, "T.panel.btn._shown") is False
    lua.execute("T.chat = {}; T.slash('next')")
    assert "only one plan" in L(lua, "T.chat[1]")


@case("39. the same plan on the Primary tab, where the points follow it, is shown")
def t39(lua):
    pal_boot(lua)
    view_secondary(lua)
    assert L(lua, "T.ns.noFit") is True
    lua.execute("T.tf.tab = 1; T.tf.configID = 100; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.noFit") is False
    assert L(lua, "T.panel.planName.text") == "Retribution (leveling)" and rows_shown(lua) > 0
    assert L(lua, "T.panel.empty._shown") is False


@case("40. fewer than 5 points spent, all off-plan: the first plan is shown")
def t40(lua):
    pal_boot(lua, secondary="{ { node('Spiritual Focus', 5, 4, 4) }, {}, {} }")
    view_secondary(lua)
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.noFit") is False
    # no points at all: same
    lua.execute("T.setConfig(101, { { node('Spiritual Focus', 5, 0) }, {}, {} }); T.ns.refresh()")
    assert L(lua, "T.ns.planKey") == "ret"
    # exactly 5 off-plan points is no longer 'new'
    lua.execute("T.setConfig(101, { { node('Spiritual Focus', 5, 5, 5) }, {}, {} }); T.ns.refresh()")
    assert L(lua, "T.ns.planKey") is None and L(lua, "T.ns.noFit") is True


@case("41. partial fit: plan points >= half of the points spent shows the plan")
def t41(lua):
    pal_boot(lua, primary="{ { node('Benediction', 5, 5, 5), node('Spiritual Focus', 5, 5, 5) }, {}, {} }")
    assert L(lua, "T.ns.planKey") == "ret" and L(lua, "T.ns.noFit") is False  # 5 of 10
    lua.execute("T.setConfig(100, { { node('Benediction', 5, 4, 4), node('Spiritual Focus', 5, 5, 5) }, {}, {} }); T.ns.refresh()")
    assert L(lua, "T.ns.planKey") is None and L(lua, "T.ns.noFit") is True  # 4 of 9 is under half


@case("42. a tie in score picks the first of the tied plans")
def t42(lua):
    boot(lua, "MAGE", "{ { node('Improved Frostbolt', 5, 3, 3), node('Frostbite', 3, 3, 3), node('Arcane Focus', 5, 0) }, {}, {} }")
    lua.execute("""
      for k, name in pairs({ pa = 'Arcane Focus', pb = 'Frostbite', pc = 'Improved Frostbolt' }) do
        local p = { class = 'MAGE', display = k, key = k, steps = { { name, 3 } } }
        T.ns.ComputeLevels(p); T.ns.Plans[k] = p
      end
      T.ns.PlanOrder.MAGE = { 'pa', 'pb', 'pc' }; T.ns.refresh()""")
    assert L(lua, "T.ns.planKey") == "pb"
    lua.execute("T.ns.PlanOrder.MAGE = { 'pa', 'pc', 'pb' }; T.ns.refresh()")
    assert L(lua, "T.ns.planKey") == "pc"


@case("43. Import while viewing the Secondary tab assigns the plan to that spec only")
def t43(lua):
    pal_boot(lua)
    view_secondary(lua)
    assert L(lua, "T.ns.noFit") is True
    key = L(lua, "(T.ns.SavePlan('PALADIN', 'Holy mine', { {'Spiritual Focus', 5}, {'Reverence', 2} }))")
    assert key == "c1"
    assert L(lua, "TalentOrderCharDB.override[2]") == "c1" and L(lua, "TalentOrderCharDB.override[1]") is None
    assert L(lua, "T.ns.planKey") == "c1" and L(lua, "T.ns.noFit") is False
    assert L(lua, "T.panel.planName.text") == "Holy mine"


@case("44. from the no-fit state to the no-plans state: the Import prompt text returns")
def t44(lua):
    boot(lua, "PALADIN", PAL_PRIMARY, seed=False)
    lua.execute("T.setConfig(101, %s)" % PAL_SECONDARY)
    lua.execute("T.ns.SavePlan('PALADIN', 'Ret', { {'Benediction', 5}, {'Improved Judgement', 2} })")
    lua.execute("TalentOrderCharDB.override = {}")  # the plan is saved, but no override for the Secondary tab
    view_secondary(lua)
    assert L(lua, "T.ns.noFit") is True and "None of your plans match" in L(lua, "T.panel.empty.text")
    lua.execute("T.ns.DeletePlan('c1')")
    P = "T.panel."
    assert L(lua, "T.ns.noFit") is False and L(lua, P + "planName.text") == "No plan yet"
    assert L(lua, P + "empty.text").startswith("Paste a talent order from a leveling guide")
    assert L(lua, P + "btn._shown") is False and L(lua, P + "empty._shown") is True


@case("45. /torder next in the no-fit state assigns the plan")
def t45(lua):
    pal_boot(lua)
    view_secondary(lua)
    assert L(lua, "T.ns.noFit") is True
    lua.execute("T.chat = {}; T.slash('next')")
    assert last(lua) == "plan: Retribution (leveling)"
    assert L(lua, "TalentOrderCharDB.override[2]") == "ret" and L(lua, "T.ns.planKey") == "ret"


def main():
    failed = 0
    for name, fn in CASES:
        lua = run()
        try:
            fn(lua)
            print("PASS  " + name)
        except Exception:
            failed += 1
            print("FAIL  " + name)
            traceback.print_exc()
    print("\n%d passed, %d failed" % (len(CASES) - failed, failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
