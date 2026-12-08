-- startup_build_hook.lua
-- Install as __startup.lua in REAPER's Scripts folder. On REAPER launch,
-- if the flag file exists, it runs the SuperDAW Phase 2 build script from
-- the superdawmcp repo exactly once (the flag is consumed first, so a
-- crashed build cannot loop on every launch).
local flag = [[C:\Users\Public\superdaw-phase2\RUN_REAPER_BUILD.flag]]
local build = [[C:\Users\hyper\workspace\superdawmcp\pkg\agents\reaper\build_psytrance_reaper.lua]]
local f = io.open(flag, "r")
if f then
  f:close()
  os.remove(flag)
  local bf = io.open(build, "r")
  if bf then
    bf:close()
    dofile(build)
  end
end
