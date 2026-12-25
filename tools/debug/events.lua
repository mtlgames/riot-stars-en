-- Play chosen events of one script slot through the game's own text box, shooting every screenful. Run by tools/tour.py.
-- Globals (--var): KIND 'battle' (state on the battle map) or 'town' (state inside a town scene); IMG = the slot's text
-- as it lies in RAM, at BASE; SEGS = {{event number, first address, end address}, ..}; NAME = hero name codes (hex).
-- Log: "SEG k", "SHOT file lo hi" (the text read since the shot before), "END k", "HANG k ptr" (then the run stops).
-- How: docs/re/engine.md §Forcing events.
local ffi = require("ffi")
local here = debug.getinfo(1, "S").source:match("^@?(.*)[/\\]") or "."
dofile(here .. "/../lua/skipmovie.lua")

local function u8(a) return ffi.cast("uint8_t*", PCSX.getMemPtr()) + (a % 0x200000) end
local function u16(a) return ffi.cast("uint16_t*", u8(a)) end
local function u32(a) return ffi.cast("uint32_t*", u8(a)) end
local battle = KIND == "battle"
local PTR = battle and 0x80115d34 or 0x8009a2f0
local HERO = battle and 0x8015913a or 0x800e979a

local cur, from, ptr, still, started, idle, shots, entered = 0, 0, 0, 0, 0, 0, 0, false
WAIT = WAIT or 30  -- frames without a new letter = the game waits (the hero's name is typed without moving PTR)
local function setup()
  local f = assert(io.open(IMG, "rb"))
  local data = f:read("*a")
  f:close()
  ffi.copy(u8(BASE), data, #data)
  for i = 1, #NAME / 2 do u8(HERO)[i - 1] = tonumber(NAME:sub(i * 2 - 1, i * 2), 16) end
  if battle then
    for i = 0, #TABLE - 1 do u32(0x801dc784)[i] = TABLE[i + 1] end
    u32(0x8006314c)[0], u32(0x8006314c)[1] = 0x03e00008, 0x34020001  -- "nobody is moving" -> jr ra ; li v0,1
    u32(0x8006575c)[0], u32(0x8006575c)[1] = 0x03e00008, 0x2402ffff  -- "whose turn next" -> jr ra ; li v0,-1
    u16(0x801f74c4)[0] = 0xffff
  else
    u32(0x8002e508)[0] = 0x34020001  -- the text loop never sees "finished": li v0,1
  end
end

local function next_event(n)
  cur = cur + 1
  local s = SEGS[cur]
  if not s then L.stop(); return end
  L.log(string.format("SEG %d frame %d", s[1], n))
  if battle then
    u8(0x80116130)[0] = 1
    u16(0x801f74c4)[0] = s[1]
  else
    -- 2 = "finished": the next call resets the box and reads on at PTR. s[4] ~= s[2]: a lead that opens a box, then
    -- `FFF8 k` = go on with event k (tour.py Slot)
    if s[4] ~= s[2] then u8(s[4])[10], u8(s[4])[11] = bit.rshift(s[1], 8), bit.band(s[1], 255) end
    u16(0x8009a284)[0] = 2
    u32(PTR)[0] = s[4]
  end
  from, ptr, still, started, idle, entered = s[2], s[2], 0, n, 0, false
end

local function has_text(lo, hi)
  if hi < lo or hi - lo > 0x1000 then return false end
  for a = lo, hi - 2, 2 do
    local w = u16(a)[0]
    if not battle then w = bit.bor(bit.lshift(bit.band(w, 255), 8), bit.rshift(w, 8)) end
    if w >= 0x2000 and w < 0xf000 and w ~= 0x8140 then return true end
  end
  return false
end

L.on_frame(function(n)
  if n == 3 then setup(); PCSX.invalidateCache() end  -- the state is in after frame 1; drop code already recompiled
  if n == 5 then next_event(n) end
  if n <= 5 then return end
  local s = SEGS[cur]
  if not s then return end
  local p, st = u32(PTR)[0], u8(0x80116130)[0]
  local inside = p >= s[2] and p <= s[3]
  entered = entered or inside
  local function shoot()
    if has_text(from, p) then
      shots = shots + 1
      local name = string.format("e%02d_%04d.png", s[1], shots)
      L.shot(name)
      L.log(string.format("SHOT %s %x %x", name, from, p))
      from = p
    end
  end
  if battle and st ~= 10 then idle = idle + 1 else idle = 0 end
  local over
  if battle then over = idle > 40 and n - started > 60 else over = entered and n - started > 6 and (u16(0x8009a284)[0] == 2 or not inside) end
  if over then
    L.log(string.format("END %d frame %d", s[1], n))
    next_event(n)
    return
  end
  if inside and p ~= ptr then ptr, still = p, 0 else still = still + 1 end
  if inside and still == WAIT then shoot() end
  -- never on the battle map (state 1): the button picks up a unit there, whose range is drawn over later texts
  if still >= WAIT and still % 12 == 6 and L.route_done() and (not battle or st == 10) then L.press("circle", 4) end
  if still > (PATIENCE or 700) then
    L.log(string.format("HANG %d %x frame %d", s[1], p, n))
    L.stop()
    cur = #SEGS + 1
  end
end)
