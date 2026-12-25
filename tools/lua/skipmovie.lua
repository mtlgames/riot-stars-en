-- QA only: PCSX-Redux headless never delivers STR frames for this game (StGetNext spins forever, black screen), so
-- every movie is skipped. The per-frame wrapper is stubbed in RAM to set the game's own "movie ended" flag:
-- li v0,1 ; sw v0,FLAG($gp) ; jr ra ; nop. The disc image is never changed. See docs/re/engine.md.
local ffi = require("ffi")
local sites = { { 0x20908, 0x108 }, { 0x3dd4c, 0x12c } } -- SLPS_008.29, MAIN1.EXE: wrapper offset, $gp flag offset
L.on_frame(function(n)
  local ram = ffi.cast("uint32_t*", PCSX.getMemPtr())
  for _, s in ipairs(sites) do
    local p = ram + s[1] / 4
    if p[0] == 0x27bdffe0 and p[1] == 0xafbf001c and p[2] == 0xafb20018 and p[3] == 0xafb10014 then
      p[0], p[1], p[2], p[3] = 0x34020001, 0xaf820000 + s[2], 0x03e00008, 0
      L.log(string.format("skipmovie: stubbed %05x at frame %d", s[1], n))
    end
  end
end)
