-- build_psytrance_reaper.lua
-- SuperDAW Phase 2: build the 128-bar psytrance project in REAPER from the
-- DAW-agnostic source (psytrance_128.mid + psytrance_128.manifest.json,
-- produced by extract_psytrance_midi.py from build_psytrance_surge.py's
-- own pattern generators).
--
-- What it does (run inside REAPER, e.g. via the startup hook):
--   * sets project tempo from the manifest (148 BPM)
--   * creates one track per manifest entry (name / volume / pan)
--   * parses the .mid itself and writes every note into a single
--     128-bar MIDI item per track (in-process API calls - NOT the
--     file-bridge RPC, whose per-note InsertMIDINote path is impractical
--     for ~9,600 notes and whose Go driver passed beats where the Lua
--     bridge expects PPQ)
--   * loads Surge XT (VST3) on EVERY track: synth tracks get the
--     programmed role patches afterwards at the .rpp level
--     (apply_surge_patches_rpp.py); drum tracks (kick/hats/snare) also
--     use Surge XT, with dedicated one-shot drum patches applied the
--     same way - REAPER has no 808 Core Kit, and no samples are used.
--   * saves the project and verifies note counts per track against the
--     manifest, logging PASS/FAIL per track.
--
-- Config: paths below are for pink; override by editing CONFIG.

local CONFIG = {
  mid_path       = [[C:\Users\hyper\workspace\superdawmcp\psytrance_128.mid]],
  manifest_path  = [[C:\Users\hyper\workspace\superdawmcp\psytrance_128.manifest.json]],
  project_path   = [[C:\Users\hyper\Desktop\SuperDAW-Psytrance-REAPER\SuperDAW-Psytrance-REAPER.rpp]],
  log_path       = [[C:\Users\Public\superdaw-phase2\reaper_build.log]],
  done_flag      = [[C:\Users\Public\superdaw-phase2\REAPER_BUILD_DONE.flag]],
  surge_name     = "VST3: Surge XT",
}

local log_lines = {}
local function log(msg)
  local line = os.date("%H:%M:%S ") .. msg
  log_lines[#log_lines + 1] = line
  reaper.ShowConsoleMsg(line .. "\n")
  local f = io.open(CONFIG.log_path, "w")
  if f then f:write(table.concat(log_lines, "\n") .. "\n") f:close() end
end

-- ---------- tiny JSON decoder (objects/arrays/strings/numbers/bool/null) --
local function decode_json(str)
  local pos = 1
  local function skip()
    while pos <= #str and str:sub(pos, pos):match("%s") do pos = pos + 1 end
  end
  local parse
  local function parse_string()
    pos = pos + 1 -- opening quote
    local out = {}
    while pos <= #str do
      local c = str:sub(pos, pos)
      if c == '"' then pos = pos + 1 return table.concat(out)
      elseif c == "\\" then
        local n = str:sub(pos + 1, pos + 1)
        if n == "n" then out[#out + 1] = "\n"
        elseif n == "t" then out[#out + 1] = "\t"
        elseif n == "r" then out[#out + 1] = "\r"
        else out[#out + 1] = n end
        pos = pos + 2
      else
        out[#out + 1] = c pos = pos + 1
      end
    end
    error("unterminated string")
  end
  local function parse_number()
    local s = str:match("^%-?%d+%.?%d*[eE]?[+-]?%d*", pos)
    pos = pos + #s
    return tonumber(s)
  end
  function parse()
    skip()
    local c = str:sub(pos, pos)
    if c == "{" then
      pos = pos + 1
      local obj = {}
      skip()
      if str:sub(pos, pos) == "}" then pos = pos + 1 return obj end
      while true do
        skip()
        local k = parse_string()
        skip()
        pos = pos + 1 -- colon
        obj[k] = parse()
        skip()
        local d = str:sub(pos, pos)
        pos = pos + 1
        if d == "}" then break end
      end
      return obj
    elseif c == "[" then
      pos = pos + 1
      local arr = {}
      skip()
      if str:sub(pos, pos) == "]" then pos = pos + 1 return arr end
      while true do
        arr[#arr + 1] = parse()
        skip()
        local d = str:sub(pos, pos)
        pos = pos + 1
        if d == "]" then break end
      end
      return arr
    elseif c == '"' then
      return parse_string()
    elseif str:sub(pos, pos + 3) == "true" then pos = pos + 4 return true
    elseif str:sub(pos, pos + 4) == "false" then pos = pos + 5 return false
    elseif str:sub(pos, pos + 3) == "null" then pos = pos + 4 return nil
    else
      return parse_number()
    end
  end
  return parse()
end

-- ---------- SMF parser -----------------------------------------------------
local function read_vlq(bytes, i)
  local v = 0
  while true do
    local b = bytes:byte(i) i = i + 1
    v = (v << 7) | (b & 0x7F)
    if b < 0x80 then break end
  end
  return v, i
end

local function u32(s) local a, b, c, d = s:byte(1, 4) return ((a * 256 + b) * 256 + c) * 256 + d end
local function u16(s) local a, b = s:byte(1, 2) return a * 256 + b end

local function parse_midi(path)
  local f = assert(io.open(path, "rb"))
  local data = f:read("*a") f:close()
  assert(data:sub(1, 4) == "MThd", "not a MIDI file")
  local ntrk = u16(data:sub(11, 12))
  local ppq = u16(data:sub(13, 14))
  local pos = 15
  local tracks = {}
  for _ = 1, ntrk do
    assert(data:sub(pos, pos + 3) == "MTrk", "bad MTrk")
    local len = u32(data:sub(pos + 4, pos + 7))
    local body_start = pos + 8
    local body_end = body_start + len - 1
    local i = body_start
    local tick = 0
    local running = nil
    local name = nil
    local notes = {}
    local open = {} -- key chan*1000+pitch -> queue of {start, vel}
    local function note_off(chan, pitch, t)
      local q = open[chan * 1000 + pitch]
      if q and #q > 0 then
        local n = table.remove(q, 1)
        n.end_tick = t
        notes[#notes + 1] = n
      end
    end
    while i <= body_end do
      local delta
      delta, i = read_vlq(data, i)
      tick = tick + delta
      local status = data:byte(i)
      if status == 0xFF then
        local mtype = data:byte(i + 1) i = i + 2
        local mlen
        mlen, i = read_vlq(data, i)
        if mtype == 0x03 then name = data:sub(i, i + mlen - 1) end
        i = i + mlen
        running = nil
      elseif status == 0xF0 or status == 0xF7 then
        i = i + 1
        local mlen
        mlen, i = read_vlq(data, i)
        i = i + mlen
        running = nil
      else
        if status >= 0x80 then running = status i = i + 1 else status = running end
        local hi = status & 0xF0
        local chan = status & 0x0F
        if hi == 0x90 then
          local pitch, vel = data:byte(i), data:byte(i + 1) i = i + 2
          if vel > 0 then
            local key = chan * 1000 + pitch
            open[key] = open[key] or {}
            table.insert(open[key], { pitch = pitch, vel = vel, start_tick = tick, chan = chan })
          else
            note_off(chan, pitch, tick)
          end
        elseif hi == 0x80 then
          local pitch = data:byte(i) i = i + 2
          note_off(chan, pitch, tick)
        elseif hi == 0xC0 or hi == 0xD0 then
          i = i + 1
        else
          i = i + 2
        end
      end
    end
    -- close any hanging notes at track end
    for _, q in pairs(open) do
      for _, n in ipairs(q) do n.end_tick = tick notes[#notes + 1] = n end
    end
    table.sort(notes, function(a, b) return a.start_tick < b.start_tick end)
    tracks[#tracks + 1] = { name = name, notes = notes }
    pos = body_end + 1
  end
  return { ppq = ppq, tracks = tracks }
end

-- ---------- build ----------------------------------------------------------
local function main()
  log("=== SuperDAW REAPER build start ===")
  local mf = assert(io.open(CONFIG.manifest_path, "rb"))
  local manifest = decode_json(mf:read("*a")) mf:close()
  local midi = parse_midi(CONFIG.mid_path)
  log(string.format("manifest: %d tracks, bpm=%d bars=%d; midi: %d tracks ppq=%d",
    #manifest.tracks, manifest.bpm, manifest.bars, #midi.tracks, midi.ppq))

  -- music tracks = midi tracks with notes (skips the conductor track)
  local music = {}
  for _, t in ipairs(midi.tracks) do
    if #t.notes > 0 then music[#music + 1] = t end
  end
  assert(#music == #manifest.tracks, "track count mismatch midi vs manifest")

  local proj = 0
  reaper.SetCurrentBPM(proj, manifest.bpm, false)
  local sec_per_beat = 60.0 / manifest.bpm
  local total_sec = manifest.beats * sec_per_beat

  reaper.Undo_BeginBlock()
  local results = {}
  for idx, spec in ipairs(manifest.tracks) do
    local mt = music[idx]
    assert(mt.name == spec.name, string.format("name mismatch %s vs %s", tostring(mt.name), spec.name))
    reaper.InsertTrackAtIndex(idx - 1, true)
    local track = reaper.GetTrack(proj, idx - 1)
    reaper.GetSetMediaTrackInfo_String(track, "P_NAME", spec.name, true)
    reaper.SetMediaTrackInfo_Value(track, "D_VOL", spec.volume)
    reaper.SetMediaTrackInfo_Value(track, "D_PAN", spec.pan)

    local item = reaper.CreateNewMIDIItemInProj(track, 0, total_sec, false)
    local take = reaper.GetActiveTake(item)
    for _, n in ipairs(mt.notes) do
      local s = reaper.MIDI_GetPPQPosFromProjTime(take, n.start_tick / midi.ppq * sec_per_beat)
      local e = reaper.MIDI_GetPPQPosFromProjTime(take, n.end_tick / midi.ppq * sec_per_beat)
      reaper.MIDI_InsertNote(take, false, false, s, e, n.chan, n.pitch, n.vel, true)
    end
    reaper.MIDI_Sort(take)

    local fx = reaper.TrackFX_AddByName(track, CONFIG.surge_name, false, -1)
    local fxname = ""
    if fx >= 0 then
      local _, nm = reaper.TrackFX_GetFXName(track, fx, "")
      fxname = nm or ""
    end
    local _, cnt_notes = reaper.MIDI_CountEvts(take)
    local ok = (cnt_notes == spec.note_count) and fx >= 0
    results[#results + 1] = { name = spec.name, notes = cnt_notes, expect = spec.note_count, fx = fxname, ok = ok }
    log(string.format("track %d %-9s notes=%d (expect %d) fx[%d]=%s -> %s",
      idx - 1, spec.name, cnt_notes, spec.note_count, fx, fxname, ok and "PASS" or "FAIL"))
  end
  reaper.Undo_EndBlock("SuperDAW psytrance build", -1)
  reaper.UpdateArrange()

  -- save
  local dir = CONFIG.project_path:match("^(.*)\\[^\\]*$")
  reaper.RecursiveCreateDirectory(dir, 0)
  local saved = reaper.Main_SaveProjectEx(proj, CONFIG.project_path, 0)
  log("save result: " .. tostring(saved) .. " -> " .. CONFIG.project_path)

  local all_ok = true
  for _, r in ipairs(results) do if not r.ok then all_ok = false end end
  log(all_ok and "BUILD RESULT: PASS" or "BUILD RESULT: FAIL")
  local df = io.open(CONFIG.done_flag, "w")
  if df then df:write(all_ok and "PASS" or "FAIL") df:close() end
end

local ok, err = pcall(main)
if not ok then
  log("BUILD ERROR: " .. tostring(err))
  local df = io.open(CONFIG.done_flag, "w")
  if df then df:write("ERROR: " .. tostring(err)) df:close() end
end
