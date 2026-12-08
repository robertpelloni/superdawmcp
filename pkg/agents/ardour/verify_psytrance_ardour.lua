-- verify_psytrance_ardour.lua -- Phase 2 Ardour port verification (superdawmcp)
-- Loads the patched session headless, reports the tempo at position 0 and
-- each track's processor list, then re-saves in place. Region and
-- Surge-patch proof is done by reading the re-saved file back (see
-- PHASE2-RUN.md): if Ardour had rejected the patched-in regions or chunks,
-- they would not survive its own re-save.
-- NOTE: Track:playlist() and Track:to_midi_track() segfault in this
-- ardour8-lua build (probed 2026-12-03), so playlists are not touched here.
local SESSION_DIR  = "C:/Users/hyper/Desktop/SuperDAW-Psytrance-Ardour"
local SESSION_NAME = "SuperDAW-Psytrance-Ardour"
local LOGPATH      = "C:/Users/Public/superdaw-phase2/ardour_verify.log"

local function log (...)
  local parts = {}
  for i = 1, select("#", ...) do parts[#parts + 1] = tostring(select(i, ...)) end
  local line = table.concat(parts, " ")
  print(line)
  local f = io.open(LOGPATH, "a")
  if f then f:write(line, "\n") f:close() end
end

log("BEGIN verify_psytrance_ardour")
local be_ok = pcall(function () return AudioEngine:set_backend ("Dummy", "", "") end)
log("backend Dummy:", be_ok)
local ls_ok, ls_err = pcall(load_session, SESSION_DIR, SESSION_NAME)
log("load_session:", ls_ok, ls_err)
assert(ls_ok and Session, "load_session failed")

local tm = Temporal.TempoMap.read ()
local tempo = tm:tempo_at (Temporal.timepos_t (0))
log("tempo at 0:", tempo:quarter_notes_per_minute())

for t in Session:get_tracks():iter() do
  local procs = {}
  for i = 0, 11 do
    local p = t:nth_processor (i)
    if not p or p:isnil() then break end
    procs[#procs + 1] = p:name()
  end
  log("track:", t:name(), "| processors:", table.concat(procs, ","))
end

log("BEGIN roundtrip save")
local sv = Session:save_state ("")
log("save_state(in-place):", sv)
log("END verify_psytrance_ardour")
