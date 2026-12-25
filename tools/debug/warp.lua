-- Debug warp: cold boot -> new game -> any stage. The disc is never changed; code is patched in RAM.
--   python -X utf8 tools/sk.py emu.py "rom/Riot Stars (Japan).cue" --out work/qa/warp --script tools/debug/warp.lua
--     --var "SCENE='battle07'" --frames 6000 --sheet
-- Scenes: battleNN (KOUSEI.EXE, HEXMAP slot NN), townNN (MAIN1.EXE, stage NN), scriptNN (MAIN1.EXE, SCRIPT.BIN
-- slot NN), casino, keiba. NN = 00..43.
-- How it works (docs/re/engine.md §Stage number): SLPS launches the target EXE instead of the battle, and the target's
-- "read the shared block back from VRAM" routine is rewritten to also store the stage number in it.
-- scene_states.py runs without --debugger, hence RAM patches polled per frame and no breakpoints.
local ffi = require("ffi")
local here = debug.getinfo(1, "S").source:match("^@?(.*)[/\\]") or "."
dofile(here .. "/../lua/skipmovie.lua")

local function words(a) return ffi.cast("uint32_t*", PCSX.getMemPtr()) + (a % 0x200000) / 4 end
local function jal(t) return 0x0c000000 + (t % 0x10000000) / 4 end
local function patch(addr, expect, new)  -- true once: the original words are at addr (so the right EXE is loaded)
  local p = words(addr)
  for i, w in ipairs(expect) do if p[i - 1] ~= w then return false end end
  for i, w in ipairs(new) do p[i - 1] = w end
  return true
end

-- Menu scenes: a warp, then circle every 90 frames until frame `mash`, then the `keys` presses {buttons, frames}.
-- MASHTO / PRESSES (--var) override them when exploring. (KEYS is taken by the emu.py driver.)
-- `steps` = only the first N steps of the new-game route (title menu, name entry: nothing is patched).
local TO_STATUS = { { "cross", 6 }, { "-", 200 }, { "cross", 6 }, { "-", 200 }, { "triangle", 6 } }
local TO_INTERMISSION = { { "-", 200 }, { "triangle", 6 }, { "-", 200 }, { "cross", 6 }, { "-", 200 },
                          { "square", 6 }, { "-", 200 }, { "cross", 6 } }
local TO_SYSTEM = { { "-", 200 }, { "triangle", 6 }, { "-", 200 }, { "cross", 6 }, { "-", 200 }, { "square", 6 },
                    { "-", 200 }, { "cross", 6 }, { "-", 200 }, { "start", 6 }, { "-", 200 }, { "cross", 6 },
                    { "-", 200 }, { "down", 6 }, { "-", 100 }, { "down", 6 }, { "-", 100 }, { "circle", 6 } }
local MENUS = {
  script29 = { base = "script29", mash = 5000 },  -- opens on a black screen that waits for a button
  title = { base = "", steps = 3 },
  name = { base = "", steps = 9 },
  unitmove = { base = "battle00", mash = 9600, keys = { { "cross", 6 } } },
  status = { base = "battle00", mash = 9600, keys = TO_STATUS },
  map = { base = "town00", mash = 13400 },
  intermission = { base = "town00", mash = 13400, keys = TO_INTERMISSION },
  system = { base = "town00", mash = 13400, keys = TO_SYSTEM },
}
local m = MENUS[SCENE] or {}
local mashTo, keys = MASHTO or m.mash or 0, PRESSES or m.keys or {}
local kind, num = (m.base or SCENE or ""):match("^(%a+)(%d*)$")
local stage = tonumber(num)
-- SLPS 8002c238: lui a0,0x8001 ; addiu a0,a0,<MAIN1> ; bnez s0 ; lui a1 ; lui a0 ; addiu a0,a0,<KOUSEI>
local PATHS = { battle = 0x043c, town = 0x0450, script = 0x0450, casino = 0x0108, keiba = 0x011c }
local LIMIT = { battle = 44, town = 44, script = 44, casino = 1, keiba = 1 }
if SCENE and SCENE ~= "" and not m.steps and not (LIMIT[kind] and (stage or 0) < LIMIT[kind]) then
  error("warp.lua: no scene " .. SCENE)
end

-- read the block (StoreImage + DrawSync), then store the stage at block+0x4C. Replaces the unaligned RECT copy.
local function loader(store, sync, hi, lo, tail)
  local t = { 0x8cc20000, 0x8cc30004, 0xafa20010, 0xafa30014, jal(store), 0x27a40010, jal(sync), 0x00002021,
              0x34020000 + stage, 0x3c030000 + hi, 0xa4620000 + lo }
  for _, w in ipairs(tail) do t[#t + 1] = w end
  return t
end
local RECT_COPY = { 0x88c20003, 0x98c20000, 0x88c30007, 0x98c30004 }  -- lwl/lwr v0,v1 from a2

local done = {}
L.on_frame(function(n)
  if not PATHS[kind] then return end
  if patch(0x8002c238, { 0x3c048001, 0x24840450 },
           { 0x3c048001, 0x24840000 + PATHS[kind], 0, 0x3c05801f, 0x3c048001, 0x24840000 + PATHS[kind] })
     and not done.launch then
    done.launch = true
    L.log("WARP launch " .. SCENE .. " frame " .. n)
  end
  local hit
  if kind == "battle" then  -- KOUSEI 80053360, block at 801dc874
    hit = patch(0x80053374, RECT_COPY, loader(0x800be344, 0x800be0b8, 0x801e, 0xc8c0,
                { 0x8fbf0018, 0x03e00008, 0x27bd0020, 0, 0 }))
  elseif kind == "town" then  -- MAIN1 8003fb28, block at 800e9790
    hit = patch(0x8003fb3c, RECT_COPY, loader(0x8004823c, 0x80047fb0, 0x800f, 0x97dc, { 0 }))
  elseif kind == "script" then
    -- MAIN1 80037b00(n) loads SCRIPT.BIN slot n unless it equals the cached one at $gp+0x2a0 (8009a380), then caches
    -- n there: andi a1,a0 ; beq v0,a1 ; nop -> ori a0,zero,N ; ori a1,zero,N ; nop
    hit = patch(0x80037b0c, { 0x3085ffff, 0x10450020, 0 }, { 0x34040000 + stage, 0x34050000 + stage, 0 })
  end
  if hit then L.log(string.format("WARP %s frame %d", SCENE, n)) end
end)

-- String viewer: VIEW="FILE:START:END[:le]" (file under work/tree, hex offsets) shows that text in the game's own
-- dialogue box, in place of the first line of the town scene (--var "SCENE='town00'"). Only characters, line breaks
-- (FFFE) and page breaks (FCC0) are kept; circle turns the page.
if VIEW then
  local file, a, b, le = VIEW:match("^([^:]+):(%x+):(%x+):?(%a*)$")
  if not file then error("warp.lua: VIEW is FILE:START:END[:le]") end
  local f = assert(io.open(here .. "/../../work/tree/" .. file, "rb"))
  f:seek("set", tonumber(a, 16))
  local data = f:read(tonumber(b, 16) - tonumber(a, 16))
  f:close()
  local out = {}
  for i = 1, #data - 1, 2 do
    local hi, lo = data:byte(i, i + 1)
    if le == "le" then hi, lo = lo, hi end
    if (hi >= 0x81 and hi < 0xf0) or (hi == 0xff and lo == 0xfe) or (hi == 0xfc and lo == 0xc0) then
      out[#out + 1], out[#out + 2] = hi, lo
    end
  end
  for _, c in ipairs({ 0xfc, 0x30, 0xff, 0xff }) do out[#out + 1] = c end
  local shown
  L.on_frame(function(n)  -- SCRIPT slot 41 loads at 800d8068; its first line (失礼) is at +0x476
    local p = PCSX.getMemPtr() + 0xd84de
    if not shown and p[0] == 0x8e and p[1] == 0xb8 and p[2] == 0x97 and p[3] == 0xe7 then
      for i, c in ipairs(out) do p[i - 1] = c end
      shown = true
      L.log(string.format("VIEW %d bytes frame %d", #out, n))
    end
  end)
end

if SCENE and SCENE ~= "" then
  -- new game: title, menu > 3rd item, name entry (one kana), confirm
  for i, s in ipairs({ { 2300, "-" }, { 6, "start" }, { 250, "-" }, { 6, "down" }, { 30, "-" }, { 6, "down" },
                       { 30, "-" }, { 6, "circle" }, { 300, "-" }, { 6, "circle" }, { 60, "-" }, { 6, "start" },
                       { 100, "-" }, { 6, "circle" }, { 150, "-" }, { 6, "circle" } }) do
    if i <= (m.steps or 99) then L.press(s[2], s[1]) end
  end
end

local last
L.on_frame(function(n)
  if n < mashTo and n % 90 == 0 and L.route_done() then L.press("circle", 6) end
  if n == mashTo and n > 0 then
    for _, k in ipairs(keys) do L.press(k[1], k[2]) end
  end
  if SCENE_FLAG then
    local ok = PCSX.getMemPtr()[SCENE_FLAG % 0x200000] == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
  if DUMP and n == DUMP then L.dump_ram("ram.bin") end
end)
