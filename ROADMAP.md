# SuperDAW-MCP ROADMAP

## Current Milestone (v3.28.0 - Active)
- [x] **Tempo Ramp Race Fix (v3.28.0)**: Rewrote `LinkBridge.RampTempo` for wall-clock interpolation + exact final target; made `TestLinkBridge_TempoBoundsAndRamping` deterministic (polling). `pkg/engine` + `pkg/vst` green.
- [x] **Go Telemetry Hang Root-Cause & Persistence (v3.28.0)**: Diagnosed go-command post-completion hang to Go 1.27 telemetry; `GOTELEMETRY=off` persisted via `setx`.
- [x] **Repo Sanitization & Nondestructive Cleanup (v3.28.0)**: Archived 9 `.bak-2026-12-03` snapshots to `archive/`, tracked utility scripts + VST cache fixture + mobile `package-lock.json` + `.hypernexus` marker + `dawpilot-mcp` stub. Branch reconciliation verified (4 feature branches all merged; no progress lost).
- [ ] **Native VST3 Host Bridge (`pkg/vst/libvst3`) Bring-Up**: currently orphaned + unbuildable under GCC 15.2.0; needs VST3 SDK + compatible toolchain, then wire into a real VST3 host path.
- [ ] **`go test ./...` enumeration**: make full-tree test enumeration robust (third_party submodule / tests recursion stall).
- [ ] **Dual-Agent Edge CDP `:9222` + Muse.ai Site/Tool/Cloud Audit**: full route + console + network + functional sweep with multi-model consensus (Gemini/ChatGPT) via the open Muse.ai chat thread.

## Recently Completed (v3.27.0 and earlier)
- [x] **Automated Dependency Grooming & Module Hygiene**: Cleaned and reconciled `go.mod` and `go.sum` via `go mod tidy` ensuring zero extraneous dependencies or mismatched checksums.
- [x] **Master Studio Console Version Governance Sync**: Bumped and aligned runtime dashboard badge in `pkg/ux/dashboard/ui.go` and `VERSION.md` to `v3.26.0 Active`.
- [x] **Multi-User Studio Jam Parameter Sync Hub & Realtime Collab Engine (v3.25.0)**: Implemented `CollabHub` in `pkg/engine/collab.go` with peer registration, non-blocking fan-out event broadcasting, and Last-Write-Wins (LWW) timestamp conflict resolution.
- [x] **Master Studio Console Studio Jam Indicator (v3.25.0)**: Added prominent `👥 Studio Jam: 1 Peer` live collaboration badge to the Master Header in `pkg/ux/dashboard/ui.go` with contextual tooltips.
- [x] **Mobile Touch Remote Jam Sync Indicator (v3.25.0)**: Added `👥 Jam Sync` badge directly inside the header of `mobile/src/screens/PluginScreen.tsx`.
- [x] **VST3 Parameter Direct Randomizer & Mutation Engine (v3.24.0)**: Implemented `RandomizeParams` in `pkg/vst/scanner.go` with constrained mutation delta scaling (0.0 to 1.0), lock preservation (`onlyUnlocked`), read-only skipping, and undo history integration.
- [x] **Master Console Mutation & Randomization Controls (v3.24.0)**: Updated header badge to `v3.24.0 Active`, added interactive `🧬 Mutate` (±25% range) and `🎲 Randomize` buttons in the Sound Design Macro toolbar, wired with instant client-side undo history recording.
- [x] **Mobile Touch Remote Mutation Controls (v3.24.0)**: Added `🧬 Mutate` and `🎲 Rnd` touch buttons to the Sound Design Macros header in `mobile/src/screens/PluginScreen.tsx`.
- [x] **VST3 Parameter History Stack & Undo/Redo Engine (v3.23.0)**: Implemented `ParamChangeRecord`, `RecordParamChange`, `UndoParamChange`, `RedoParamChange`, and `GetParamHistory` in `pkg/vst/scanner.go` with thread safety and cache synchronization.
- [x] **Master Console Undo/Redo Controls (v3.23.0)**: Added tactile `↶ Undo` and `↷ Redo` buttons to the Sound Design Macro toolbar in `pkg/ux/dashboard/ui.go` with state tracking and parameter restoring.
- [x] **Mobile Touch Remote Undo/Redo Controls (v3.23.0)**: Added tactile `↶ Undo` and `↷ Redo` buttons in `mobile/src/screens/PluginScreen.tsx` for touch parameter rollback.
- [x] **VST3 Parameter MIDI Continuous Controller (CC) Mapping Engine (v3.22.0)**: Extended `ParamMetadata` with `MidiCC int` in `pkg/vst/scanner.go` (-1 if unassigned, 0-127 when mapped). Implemented `AssignParamMidiCC(pluginName, paramIndex, cc)` with strict bounds validation and automatic conflict resolution (unmapping conflicting parameters), alongside `GetParamByMidiCC(pluginName, cc)` for direct hardware controller lookups.
- [x] **Pre-Calibrated MIDI CC Synthesizer & FX Mappings (v3.22.0)**: Automatically mapped standard synth parameters to canonical MIDI CC numbers: Master Volume (CC 7), Filter Cutoff (CC 74), Filter Resonance (CC 71), Amp Attack (CC 73), Amp Decay (CC 75), Amp Release (CC 72), LFO 1 Depth (CC 1 Modulation), FX Chorus Depth (CC 93), and FX Reverb Mix (CC 91).
- [x] **Master Console MIDI CC Badges & MIDI Learn Interaction (v3.22.0)**: Parameter cards in `pkg/ux/dashboard/ui.go` now prominently display cyan-tinted `🎛️ CC <number>` badges next to macro modulations and polarity pills. The interactive `🎹 LEARN` button prompts users for custom CC assignment and triggers dynamic conflict resolution.
- [x] **Mobile Touch Remote MIDI CC Indicators (v3.22.0)**: Updated `mobile/src/screens/PluginScreen.tsx` with `midiCc?: number` in `PluginParam` model and rendered purple `CC <number>` pill badges directly beside parameter titles for immediate touch visibility.
- [x] **VST3 Macro Parameter Modulation Link & Mapping Matrix (v3.21.0)**: Extended `ParamMetadata` with `MacroAssignments map[string]float32` in `pkg/vst/scanner.go`, accompanied by `AssignParamMacro` (weight clamping `[-1.0, 1.0]`, dynamic unassignment on `0.0`) and `GetMacroParams` methods on `*Scanner`. Automatically seeds standard macro modulation links: Cutoff (`brighten`: 1.0), Resonance (`brighten`: 0.3), Drive (`warmth`: 0.85), Attack (`punch`: -0.8), Decay (`punch`: 0.6), Filter Env Amount (`punch`: 0.75), Reverb Mix (`space`: 1.0), and Delay Mix (`space`: 0.6).
- [x] **Master Console Macro Link Visual Badges & Dynamic Modulation (v3.21.0)**: In `pkg/ux/dashboard/ui.go`, parameter cards render distinct macro link badges (e.g. `✨ brighten (+100%)`, `✨ brighten (+30%)`, `🔥 warmth (+85%)`, `🥊 punch (-80%)`). Sound design macro triggers (`✨ BRIGHTEN`, `🔥 WARMTH`, `🌌 SPACE OUT`, `🥊 SNAPPY / PUNCH`) dynamically discover weighted parameter targets and apply calibrated proportional delta modulation.
- [x] **Mobile Touch Remote Macro Modulation Links (v3.21.0)**: Updated `mobile/src/screens/PluginScreen.tsx` with `macroAssignments` representation and weighted multi-parameter scaling for touch macro control.
- [x] **VST3 Parameter Tagging & Favorites Engine (v3.20.0)**: Added `IsFavorite` boolean flag and `Tags []string` to `ParamMetadata` in `pkg/vst/scanner.go`, alongside `SetParamFavorite`, `AddParamTag`, and `GetFavoriteParams` on `*Scanner`. Automatically seeds standard semantic tags (`Gain`, `Master`, `Filter`, `Tone`, `Pitch`, `Tuning`, `Mod`, `Time`, `Space`, `FX`) and default favorites for fast access.
- [x] **Master Console Favorites Filter & Tag Pill Badges (v3.20.0)**: Integrated a dedicated `⭐ Favorites` filter tab in the Plugin Inspector toolbar in `pkg/ux/dashboard/ui.go`. Parameters display interactive favorite star toggle buttons (`⭐`/`☆`) and semantic tag pills next to their names. Parameter search matches custom tag names.
- [x] **Mobile Touch Remote Favorites Filtering (v3.20.0)**: Added `isFavorite` and `tags` support to `mobile/src/screens/PluginScreen.tsx` with a tactile `⭐ Favorites` pill toggle button and interactive star toggles on touch parameter cards.
- [x] **Parameter Lock Safeguards & Batch Update Engine (v3.19.0)**: Added `IsLocked` flag to `ParamMetadata`, and implemented thread-safe `SetParamLock`, `GetParamLock`, and `BatchUpdateParams` on `*Scanner` in `pkg/vst/scanner.go`. `BatchUpdateParams` guarantees that locked parameters remain untouched while unlocked values are safely clamped within calibrated `[MinValue, MaxValue]` bounds.
- [x] **Master Console Lock Safeguard Controls (v3.19.0)**: Integrated interactive lock toggle buttons (`🔒`/`🔓`) across every parameter card in `pkg/ux/dashboard/ui.go`. Guarded single reset, macro presets, randomization, batch reset, and continuous A ⟷ B morphing to strictly respect parameter lock states.
- [x] **Mobile Touch Remote Parameter Locking (v3.19.0)**: Added lock toggle buttons, disabled slider interactions for locked parameters, and guard enforcement in `mobile/src/screens/PluginScreen.tsx`.
- [x] **Visual Parameter Transfer Curve Sparklines (v3.18.0)**: Added `GenerateCurvePoints` to `ParamMetadata` in `pkg/vst/scanner.go` with real-time `<canvas>` sparkline curve graphs across parameter cards in `pkg/ux/dashboard/ui.go`.
- [x] **Mobile Touch Remote Snapshot Banks & Continuous Morphing (v3.17.0)**: Fully integrated snapshot banks (Slot A, Slot B, Slot C, Slot D) and real-time A ⟷ B morph slider (0-100%) in `mobile/src/screens/PluginScreen.tsx`.
- [x] **Mobile Precision Parameter Reset (v3.17.0)**: Added tactile individual parameter reset buttons (`↺`) to `mobile/src/screens/PluginScreen.tsx` restoring calibrated defaults.
- [x] **VST3 Parameter Polarity, Slew Rate & Precision Default Reset (v3.16.0)**: Added `IsBipolar`, `SmoothingMs`, `CanAutomate`, and `IsReadOnly` metadata flags with `ClampValue` and `ResetToDefault` methods in `pkg/vst/scanner.go`.
- [x] **Master Console & Mobile Remote Granular Reset (v3.16.0)**: Direct double-click on fader and single-parameter reset buttons (`↺`) restoring exact calibrated defaults without resetting the whole plugin.
- [x] **Visual Polarity & Smoothing Badges (v3.16.0)**: Added `± Bipolar` and `~Smoothing` pills to parameter headers in Master Console UI.
- [x] **Unified Master Console Preset Snapshot Banks & Continuous Morphing (v3.15.0)**: Integrated snapshot slots (Slot A, Slot B, Slot C, Slot D) with active selection highlights and dynamic A ⟷ B continuous parameter morph slider in `pkg/ux/dashboard/ui.go`.
- [x] **Mobile Touch Remote Fine-Nudge Stepping (v3.14.0)**: Added tactile -0.05 and +0.05 parameter adjustment buttons in `mobile/src/screens/PluginScreen.tsx`.
- [x] **Bidirectional Parameter Curve Conversion & Snapping (v3.13.0)**: Precision normalized-to-physical and physical-to-normalized conversion across logarithmic, decibel, S-curve, and stepped snapping.
- [x] **Curve Visualization & Badging (v3.13.0)**: Dedicated mathematical curve icons in Master Console parameter cards.
- [x] **VST3 Parameter Modulation Routing & Automation Engine (v3.12.0)**: Bipolar depth scaling (-1.0 to +1.0) and modulation sources (LFO 1/2, Envelope 1/2, Velocity, Aftertouch).
- [x] **MCP Modulation Protocol Tools (v3.12.0)**: Added `superdaw_set_plugin_param_mod` and `superdaw_get_plugin_param_mod` tools.
- [x] **Master Console & Mobile Remote Mod Controls (v3.12.0)**: Real-time modulation source dropdown and bipolar depth slider beneath each parameter card.
- [x] **Universal Link Synchronization & Studio Clock (v3.11.0)**: Unified network clock arbiter (`LinkBridge`), tempo ramping, beat time calculation, and 4/4 phase quantization alignment.
- [x] **Link MCP Protocol Integration (v3.11.0)**: Added `superdaw_link_sync` and `superdaw_link_status` MCP tools with JSON schemas and gateway routing.
- [x] **Master Studio Console Link Clock HUD (v3.11.0)**: Real-time beat counter, phase bar readout, tempo pulse indicator, and peer network status.
- [x] **Desktop System Tray Controller (`scripts/superdaw_tray.py`) (v3.10.0)**: Platform status monitor, port inspection (HTTP 8081, OSC 12001, TCP 12002), and graceful termination integration via `/api/quit`.
- [x] **Mobile Touch Remote VST3 & Preset Morphing Integration (v3.9.0)**: Mobile remote and React Native `PluginScreen` with snapshot slots, tactile +/- step buttons, and continuous morph slider.
- [x] **Bidirectional Mathematical Curve Calibration (v3.8.0)**: High-precision `NormalizedToPhysical` and `PhysicalToNormalized` mapping for Logarithmic, Decibel ($10^{\text{dB}/20}$), S-Curve, and Linear responses.
- [x] **Consolidated Single-Page Dashboard (v3.7.0)**: Unified Master Studio Console categorizing features by high value (Transport, VST3 Inspector, Mixer, Audio Patching Matrix, Generative DSP, Arrangement Timeline, Virtual MIDI Performance).
- [x] **Advanced VST3 Parameter Discovery (v3.2.0)**: Deep scanning with moduleinfo.json & binary header validation, preset extraction, calibrated parameter ranges, and synchronous API endpoints (`/api/plugins`).
- [x] **Sound Design Quick Macro Knobs & State Tools (v3.3.0 - v3.4.0)**: One-click sound design macros (Brighten, Warmth, Space Out, Punch), musical parameter randomization, and factory reset.
- [x] **Human-Readable Readouts & MIDI Learn (v3.6.0)**: Live display readout formatting, interactive MIDI Learn simulation toggles, and tempo-synced musical division pickers.
- [x] **Desktop / Process Governance (v3.2.0)**: Full server shutdown & quit endpoint (`/api/quit`) with responsive controls for system tray & dashboard management.
- [x] **DAW Parity Hardening**: Unified interface implementation fixes across Logic Pro, Pro Tools, Ableton Live, Bitwig, FL Studio, REAPER, Ardour, and Cubase.

## Upcoming Milestones (v3.20.0 - Future)
- [ ] **Native CGO VST3 Deep-Scanning Bridge**: Direct `libvst3` dynamic loading (`dlopen`/`LoadLibrary`) for direct parameter queries without host DAW bridging.
- [ ] **Multi-User Realtime Collaborative Studios**: Operational WebRTC / WebSocket room synchronization for distributed jam sessions and shared parameter locking.
- [ ] **Expanded Mobile Remote**: Touch-screen clip launching grid and mixer fader banks in React Native.

## v3.27.0+ — Dynamic-schema (DSL) tool direction (2026-12-06)
The `superdaw_dsl_*` dispatch implemented in v3.27.0 is the foundation for the long-planned **dynamic tool schema** layer: tools whose surface is defined per-DAW (or per-Lua-bridge extension) instead of hardcoded in `handleToolCallWithRoom`. Next structural steps when the window opens:
- Enumerate each driver's bridge capabilities and expose them as MCP tool schemas at connect time (the integration tests already assert the dispatch strings — extend them to schema round-trips).
- Replace the flat `switch name` with a registry built from driver manifests; keep the honest-unknown-tool default as the safety net.
- Mobile: the master-volume path (`superdaw_set_mixer` / `track_id:"master"`) is the template for wiring every mixer channel the bridge exposes.
