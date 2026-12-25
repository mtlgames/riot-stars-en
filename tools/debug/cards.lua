-- Show many strings one after another on one screen of a savestate. Run by tools/cards.py.
-- PUT = { {address, "file"}, .. } copied once at frame 3 (code patches too: the recompiler's cache is dropped);
-- CARDS = { { name, "8xxxxxxx=hex,..", {{button, frames}, ..}, wait }, .. }: write the pokes, press, wait, shoot <name>.png.
local ffi = require("ffi")
local here = debug.getinfo(1, "S").source:match("^@?(.*)[/\\]") or "."
dofile(here .. "/../lua/skipmovie.lua")
local function mem(a) return PCSX.getMemPtr() + (a % 0x200000) end

local cur, due = 0, nil
local function poke(pokes)
  for a, v in pokes:gmatch("(8%x%x%x%x%x%x%x)=(%x+)") do
    local p, i = mem(tonumber(a, 16)), 0
    for b in v:gmatch("%x%x") do p[i] = tonumber(b, 16); i = i + 1 end
  end
  if pokes:find("!") then PCSX.invalidateCache() end  -- "!" in the pokes: they change code
end
local function card(n)
  cur = cur + 1
  local c = CARDS[cur]
  if not c then L.stop(); return end
  poke(c[2])
  for _, k in ipairs(c[3]) do L.press(k[1], k[2]) end
  due = nil
end

L.on_frame(function(n)
  if n == 3 then
    for _, f in ipairs(PUT or {}) do
      local h = assert(io.open(f[2], "rb"))
      local d = h:read("*a")
      h:close()
      ffi.copy(mem(f[1]), d, #d)
    end
    PCSX.invalidateCache()
  end
  if n < 5 then return end
  if n == 5 then card(n); return end
  local c = CARDS[cur]
  if not c or not L.route_done() then return end
  due = due or n + c[4]
  if n >= due then
    if c[1] ~= "" then L.shot(c[1] .. ".png") end  -- no name: only close the window before the next card
    L.log("CARD " .. c[1] .. " frame " .. n)
    card(n)
  end
end)
