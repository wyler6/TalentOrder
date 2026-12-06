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
  "ClearAllPoints","SetFrameLevel","SetFrameStrata" }
local function newFrame(ftype, name, parent, tmpl)
  local f = { _type = ftype, _name = name, _parent = parent, _tmpl = tmpl, _points = {}, _shown = true,
              _events = {}, _scripts = {}, _hooks = {}, text = "", vscroll = 0 }
  for _, m in ipairs(NOOPS) do f[m] = function() end end
  function f:SetPoint(p, rel, rp, x, y) self._points[#self._points + 1] = { p, rel, rp, x, y } end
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
  function f:SetText(t) self.text = t end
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
    if ftype == "ScrollFrame" then T.scroll = f end
    if ftype == "Button" then T.btn = f end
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
  UnitClass = function() return "Name", T.class, 1 end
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
    loadstring(PLANS)("TalentOrder", T.ns)
    loadstring(SRC)("TalentOrder", T.ns)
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
"""


def run():
    with open(os.path.join(ROOT, "TalentOrder.lua"), encoding="utf-8") as fh:
        src = fh.read()
    with open(os.path.join(ROOT, "Plans.lua"), encoding="utf-8") as fh:
        plans = fh.read()
    lua = lua51.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    lua.globals().SRC = src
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


def boot(lua, cls="MAGE", nodes=None, blizz_first=True):
    """Fresh addon with the Blizzard talent frame present. nodes = lua table source for tree 1..3."""
    lua.execute("fresh()")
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
    # rendering: done rows struck through with a check, next row gold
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
    # visuals of the redrawn rows: done row is struck and grey, next row gold
    assert L(lua, "T.ns.model[1].status") == "done"


@case("3b. row visuals: strike-through and check on done, gold on next, red ? on missing")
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
          if f._type == 'FontString' and f.text == 'Precision (have 1)' then return f.color[1] == 1 and f.color[2] == 0.82 end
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


@case("4c. paladin: empty group 2 -> holy, empty group 1 -> ret, override wins")
def t4c(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 0) }, { node('Benediction', 5, 0) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret"
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "holy"
    lua.execute("TalentOrderCharDB.override[2] = 'ret'; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"
    # group 1 unaffected by the group 2 override
    lua.execute("T.tf.tab = 1; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "ret"
    # the header button cycles and saves the override per group
    lua.execute("T.btn._scripts.OnClick(T.btn)")
    assert L(lua, "T.ns.planKey") == "holy" and L(lua, "TalentOrderCharDB.override[1]") == "holy"
    lua.execute("T.slash('next')")
    assert L(lua, "T.ns.planKey") == "ret"


@case("4d. a tied score (both plans score equally) falls back to the default")
def t4d(lua):
    nodes = "{ { node('Spiritual Focus', 5, 0) }, { node('Divine Intellect', 5, 5) }, { node('Benediction', 5, 0) } }"
    boot(lua, "PALADIN", nodes)
    assert L(lua, "T.ns.planKey") == "ret"  # Divine Intellect scores 5 in both plans -> tie -> group 1 default
    lua.execute("T.tf.tab = 2; T.fire('TRAIT_CONFIG_UPDATED'); T.flush()")
    assert L(lua, "T.ns.planKey") == "holy"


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


@case("6. no plan class, inspecting and disabled all hide the panel")
def t6(lua):
    boot(lua, "HUNTER", "{ { node('X', 5, 0) }, {}, {} }")
    assert L(lua, "T.panel._shown") is False or L(lua, "T.panel") is None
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
