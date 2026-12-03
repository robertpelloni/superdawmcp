-- verify_psytrance_reaper.lua
-- SuperDAW Phase 2 verification: opens the saved REAPER psytrance project,
-- logs per-track name / FX / MIDI note counts and the project tempo, then
-- re-saves it (round-trip) so Surge XT itself parses and re-serializes the
-- transferred patch states - the .rpp-level proof that patch transfer
-- worked (same standard as the Ableton build's Live re-save proof).
-- Run by passing this script as REAPER's command-line argument.

local PROJECT = [[C:\Users\hyper\Desktop\SuperDAW-Psytrance-REAPER\SuperDAW-Psytrance-REAPER.rpp]]
local ROUNDTRIP = [[C:\Users\hyper\Desktop\SuperDAW-Psytrance-REAPER\SuperDAW-Psytrance-REAPER.roundtrip.rpp]]
local LOG = [[C:\Users\Public\superdaw-phase2\reaper_verify.log]]
local DONE = [[C:\Users\Public\superdaw-phase2\REAPER_VERIFY_DONE.flag]]

local lines = {}
local function log(m)
  lines[#lines + 1] = os.date("%H:%M:%S ") .. m
  local f = io.open(LOG, "w")
  if f then f:write(table.concat(lines, "\n") .. "\n") f:close() end
end

local function main()
  log("=== SuperDAW REAPER verify start ===")
  reaper.Main_openProject("noprompt:" .. PROJECT)
  local proj = 0
  log("tempo: " .. tostring(reaper.Master_GetTempo()))
  local n = reaper.CountTracks(proj)
  log("tracks: " .. n)
  for i = 0, n - 1 do
    local tr = reaper.GetTrack(proj, i)
    local _, name = reaper.GetSetMediaTrackInfo_String(tr, "P_NAME", "", false)
    local fxcount = reaper.TrackFX_GetCount(tr)
    local fxnames = {}
    for j = 0, fxcount - 1 do
      local _, fn = reaper.TrackFX_GetFXName(tr, j, "")
      fxnames[#fxnames + 1] = fn or "?"
    end
    local notes = 0
    local items = reaper.CountTrackMediaItems(tr)
    for k = 0, items - 1 do
      local it = reaper.GetTrackMediaItem(tr, k)
      local take = reaper.GetActiveTake(it)
      if take and reaper.TakeIsMIDI(take) then
        local _, c = reaper.MIDI_CountEvts(take)
        notes = notes + c
      end
    end
    log(string.format("track %d %-9s items=%d notes=%d fx=%s", i, name, items, notes, table.concat(fxnames, " | ")))
  end
  local saved = reaper.Main_SaveProjectEx(proj, ROUNDTRIP, 0)
  log("roundtrip save: " .. tostring(saved) .. " -> " .. ROUNDTRIP)
  log("VERIFY DONE")
  local f = io.open(DONE, "w") if f then f:write("DONE") f:close() end
end

local ok, err = pcall(main)
if not ok then
  log("VERIFY ERROR: " .. tostring(err))
  local f = io.open(DONE, "w") if f then f:write("ERROR: " .. tostring(err)) f:close() end
end
