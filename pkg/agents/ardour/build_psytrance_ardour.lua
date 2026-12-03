-- build_psytrance_ardour.lua -- Phase 2 Ardour port (superdawmcp)
-- Creates the SuperDAW-Psytrance-Ardour session: 8 MIDI tracks, each with a
-- Surge XT VST3 instrument (the PluginInfo is passed to new_midi_track, which
-- instantiates it). MIDI regions are NOT created here -- Ardour 8's headless
-- Lua has no MIDI source/region creation binding (RegionFactory only offers
-- clone_region); regions + tempo are patched into the saved session XML by
-- apply_regions_ardour.py afterwards. Run with ardour8-lua.exe.
local SESSION_DIR  = "C:/Users/hyper/Desktop/SuperDAW-Psytrance-Ardour"
local SESSION_NAME = "SuperDAW-Psytrance-Ardour"
local LOGPATH      = "C:/Users/Public/superdaw-phase2/ardour_build.log"

local function log (...)
  local parts = {}
  for i = 1, select("#", ...) do parts[#parts + 1] = tostring(select(i, ...)) end
  local line = table.concat(parts, " ")
  print(line)
  local f = io.open(LOGPATH, "a")
  if f then f:write(line, "\n") f:close() end
end

local TRACKS = { "Kick", "HiHats", "Snare", "Psy Bass", "Lead", "Pad", "Arp", "Riser" }

log("BEGIN build_psytrance_ardour")
local be_ok, be = pcall(function () return AudioEngine:set_backend ("Dummy", "", "") end)
log("backend Dummy:", be_ok, be)

local cs_ok, cs_err = pcall(create_session, SESSION_DIR, SESSION_NAME, 48000)
log("create_session:", cs_ok, cs_err)
assert(cs_ok and Session, "create_session failed")

-- find Surge XT VST3 PluginInfo
local surge = nil
local nvst3 = 0
for p in ARDOUR.LuaAPI.list_plugins():iter() do
  if p.type == ARDOUR.PluginType.VST3 then
    nvst3 = nvst3 + 1
    log("VST3 plugin:", p.name, "|", p.unique_id)
    if string.find(p.name, "Surge XT", 1, true) then surge = p end
  end
end
log("VST3 plugins known:", nvst3)
assert(surge, "Surge XT VST3 not in Ardour's plugin list -- scan required")

local cc_midi_in  = ARDOUR.ChanCount(ARDOUR.DataType("midi"), 1)
local cc_midi_out = ARDOUR.ChanCount(ARDOUR.DataType("midi"), 1)

for i, name in ipairs(TRACKS) do
  log("BEGIN track", i, name)
  local tl = Session:new_midi_track (cc_midi_in, cc_midi_out, false, surge, nil, nil, 1,
    name, ARDOUR.PresentationInfo.max_order, ARDOUR.TrackMode.Normal, true, false)
  assert(tl and not tl:empty(), "new_midi_track returned empty for " .. name)
  local t = tl:front()
  log("track created:", t:name(), "audio outs:", t:n_outputs():n_audio(),
      "midi ins:", t:n_inputs():n_midi())
  log("END track", i, name)
end

log("BEGIN save_state")
local sv = Session:save_state ("")
log("save_state:", sv)
log("END build_psytrance_ardour")
