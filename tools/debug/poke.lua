-- Open a screen from a savestate by writing game variables, then press buttons.
--   python -X utf8 tools/sk.py emu.py BUILD.cue --state-in S.sstate --script tools/debug/poke.lua --out DIR --frames 300
--     --var "POKE='80116130=03'" [--var "PRESSES={{'circle',6},{'-',60}}"] [--var AT=10] [--var "WATCH='80116130:4'"]
-- POKE: hex address = hex bytes in memory order, comma separated, written once at frame AT (default 10); "90_80116130=03" at frame 90.
-- WATCH: addr:count (bytes) logged at the last write and then every 60 frames.
-- The battle screens (KOUSEI): state byte 80116130, see docs/re/engine.md.
local here = debug.getinfo(1, "S").source:match("^@?(.*)[/\\]") or "."
dofile(here .. "/../lua/skipmovie.lua")

local at = AT or 10
local function mem(a) return PCSX.getMemPtr() + (a % 0x200000) end
L.on_frame(function(n)
  for when, a, v in (POKE or ""):gmatch("(%d*)_?8(%x%x%x%x%x%x%x)=(%x+)") do
    if n == (tonumber(when) or at) then
      local p, i = mem(tonumber(a, 16)), 0
      for b in v:gmatch("%x%x") do p[i] = tonumber(b, 16); i = i + 1 end
      L.log("POKE 8" .. a .. "=" .. v .. " frame " .. n)
    end
  end
  if n == at then
    for _, k in ipairs(PRESSES or {}) do L.press(k[1], k[2]) end
  end
  if WATCH and (n == at or n % 60 == 0) then
    local a, c = WATCH:match("(%x+):(%d+)")
    local p, t = mem(tonumber(a, 16)), {}
    for i = 0, tonumber(c) - 1 do t[#t + 1] = string.format("%02x", p[i]) end
    L.log("WATCH " .. a .. " frame " .. n .. " " .. table.concat(t, " "))
  end
end)
