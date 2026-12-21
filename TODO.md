# SuperDAW-MCP TODO

- [x] Comprehensive end-to-end integration tests
- [x] Finalize multi-language client libraries (8 languages)
- [x] Implement high-level DAW client adapters (Ableton, REAPER, Bitwig, FL Studio, Ardour, Logic, Cubase)
- [x] FL Studio integration (Driver + Agent)
- [x] DAW Compatibility Test Suite (Passing for 8 DAWs)
- [x] Bidirectional Client Connector Module
- [x] High-level Multi-DAW Orchestrator
- [x] Logic Pro and Cubase Driver Implementation
- [x] Interactive SuperDAW Shell
- [x] Universal Audio Routing (Jack/ReRoute integration)
- [x] Generative AI Stem Import
- [x] VST3 Plugin Inspector UI (v3.1.0)
- [x] Mobile Remote UX (React Native scaffold & web remote)
- [x] TCP MCP Gateway (v2.7.0)
- [x] Remote Python SDK socket transport (v2.7.0)
- [x] Universal MIDI CC Support (v2.7.0)
- [x] Consolidated Master Studio Dashboard UI (v3.2.0)
- [x] Synchronous VST3 Parameter Inspection API & Deep Scan (v3.2.0)
- [x] Graceful Server Shutdown & Process Control (v3.2.0)
- [x] Sound Design Quick Macro Knobs & Parameter Classification (v3.3.0)
- [x] Multi-oscillator and synthesis parameter heuristics (v3.3.0)
- [x] Parameter Curve Mapping & Step Resolution (v3.4.0)
- [x] Plugin Inspector A/B Comparison, Randomize & Reset Tools (v3.4.0)
- [x] Touch Mobile Remote & React Native PluginScreen (v3.5.0)
- [x] Musical Display Value Readout Formatting & MIDI Learn Simulation (v3.6.0)
- [x] Tempo-synced division pickers (v3.6.0)
- [x] Consolidated Single-Page Master Console UI & Responsive Hierarchy (v3.7.0)
- [x] Bidirectional Parameter Curve Mapping Engine (Logarithmic, dB, S-Curve, Linear) (v3.8.0)
- [x] Master Console & Mobile Remote Preset Snapshot Banks & Continuous Morphing (v3.9.0)
- [x] Native Desktop System Tray Controller (`scripts/superdaw_tray.py`) (v3.10.0)
- [x] Universal Link Synchronization & Studio Clock HUD (v3.11.0)
- [x] VST3 Parameter Modulation & Automation Target Mapping Engine (v3.12.0)
- [x] Bidirectional Parameter Curve Conversion & Snapping (v3.13.0)
- [x] Mobile Touch Remote Fine-Nudge Stepping (v3.14.0)
- [x] Master Console Snapshot Bank Slots & Continuous Parameter Morphing (v3.15.0)
- [x] VST3 Parameter Polarity, Smoothing, & Inspector Reset Controls (v3.16.0)
- [x] Mobile Remote Snapshot Banks & Continuous Morphing (v3.17.0)
- [x] Parameter Transfer Curve Sparkline Canvases (v3.18.0)
- [x] VST3 Parameter Lock Safeguards & Atomic Batch Parameter Updates (v3.19.0)
- [x] VST3 Parameter Tagging, Favorites Engine & Inspector Filter (v3.20.0)
- [x] VST3 Macro Parameter Modulation Link & Mapping Matrix (v3.21.0)
- [x] VST3 Parameter MIDI CC Mapping Engine, Badges & Hardware Routing (v3.22.0)
- [x] VST3 Parameter History Stack & Undo/Redo Engine (v3.23.0)
- [x] VST3 Parameter Direct Randomizer & Mutation Engine (v3.24.0)
- [x] Multi-User Studio Jam Parameter Sync Hub & Realtime Collab Engine (v3.25.0)
- [x] Automated Dependency Grooming & Module Hygiene Sync (v3.26.0)
- [ ] Distributed multi-instance session clustering
- [ ] Native VST3 Host Bridge (`pkg/vst/libvst3`) bring-up — **now gated behind `//go:build vst3host` (v3.31.0)** so `go build ./...`/`go test ./...` skip it cleanly instead of failing (build with `-tags vst3host` to opt in). Still needs VST3 SDK + toolchain bring-up, then wire into a real VST3 host path.
- [x] Make `go test ./...` full-tree enumeration robust — **RESOLVED (v3.31.0)**. Root cause was NOT `third_party`/tests recursion but the bare `mobile/` React Native scaffold (no `go.mod`) making the `./...` wildcard walk `mobile/node_modules` (~20k files) and wedge FS traversal before any test compiled. Fixed with an inert `mobile/go.mod`. `go test ./...` now runs the full suite (~166s on this box); mobile is skipped. Two integration-test failures remain (see 2026-12-08 cycle).
- [ ] Dual-Agent Edge CDP `:9222` + Muse.ai site/tool/cloud audit with multi-model (Gemini/ChatGPT) consensus
- [x] Dec 18 One-UI fix (**VERIFIED v3.37.4, 2026-12-21** — `go build ./pkg/... ./cmd/...` clean + real-Edge CDP `:9222`: parity 6/6 PASS on `/` + `/remote`, console 0 defects, affordance 0 defects, dashboard crawl clean with only intended 400/404 probe responses): removed Parity/Super tier gate (`theme.go` no longer hides `[data-tier]`; `ui.go`/`remote.go` toggle removed, sections use `data-section` anchors, `setViewMode` kept as one-ui compat shim); `scripts/cdp_parity_toggle_check.mjs` asserts one-ui always-visible + theme re-skin.

## 2026-12-08 (autonomous execution cycle — v3.31.0)
- [x] **`go test ./...` hang RESOLVED** — the "zero-output on Windows/Git-Bash" wedge was the bare `mobile/` RN scaffold (no `go.mod`) making `./...` traverse `mobile/node_modules`. Added an inert `mobile/go.mod`; the Go wildcard now skips `mobile/`. Verified the full suite runs (~166s). This unblocks real `go test ./...` QA.
- [x] **`libvst3` cgo build failure GATED** behind `//go:build vst3host` (nothing imports it; its C++ bridge + `-ldl` doesn't compile on stock Windows GCC). `go build ./...`/`go test ./...` no longer fail on it.
- [x] **OSC state handlers hardened** (`pkg/daw/ableton.go`) — `/superdaw/state/{playing,tempo}` now coerce across numeric types (int/int32/int64/float32/float64) instead of a strict single-type assert that silently dropped updates on decoder variance.
- [x] **`TestIntegration_BidirectionalSync` FIXED (v3.32.0)** — `get_transport_state` returned `{"bpm":0,"playing":false}` instead of OSC-pushed 145/true. An isolating unit test (`pkg/daw/ableton_osc_test.go`) proved the driver's OSC→state path is correct; the real cause was a **test-startup bind race** (fire-and-forget UDP sent at t=200ms dropped before the server binary bound UDP 11001). Test now re-sends + polls the read-back to a deadline.
- [x] **`TestIntegration_Bitwig` FIXED (v3.32.0)** — nested `go build` died with exit 143 (SIGTERM) under cache/process contention. Added a shared `buildServerBinary` helper (`tests/integration/build_helper.go`) with a bounded 3-attempt retry; all three build sites use it.
- [x] **FULL `go test ./...` GREEN (v3.32.0)** — first completely-green run of the whole tree (integration + compatibility + pkg + cmd all pass).

## 2026-12-07 (autonomous execution cycle — v3.30.0)
- [x] **Real-browser dashboard QA (Edge CDP)** — added `scripts/cdp_dashboard_audit.mjs` (drives live Edge :9222 against localhost:8081; Runtime/Log/Network/Page telemetry over `/`, `/remote`, `/obs` + 25 interactive tools + `/api/*` edge-input probes). All routes render clean, zero JS exceptions / console errors / network failures / CORS-CSP blocks, WebSocket connects, `/api/quit` graceful shutdown OK.
- [x] **2 API bugs found + fixed** — (1) `POST /api/call {}` accepted empty tool name → now `400 missing tool name`; (2) unknown `/api/*` returned 200+HTML via the `/` catch-all → now `404 JSON` via a `/api/` ServeMux handler.

## 2026-12-07 (autonomous execution cycle — v3.29.0)
- [x] **Full MCP tool contract coverage** — built `cmd/superdaw/tools_exhaustive_test.go` (recording-stub `DAWDriver` driving all 34 tools through the real dispatch path). Found + fixed: (a) 6 advertised-but-unimplemented tools returned `"Unknown tool"` (`translate_preset`, `analyze_project`, `get_suggestions`, `session_join`, `session_sync`, `vst_deep_scan`) — wired to their existing backends (reasoning sidecar, studio session, preset translator, `Scanner.DeepScan`); (b) 6 silent nil/no-op returns (`patch/unpatch_audio`, `set_mixer`, `write_midi`, `transport_control`, `delete_clip`) — now return confirmations. **34/34 tools return real payloads.**
- [x] **Go build-cache corruption diagnosed** — stdlib "not in std" errors after SIGKILL'd builds; workaround `GOCACHE=/tmp/gocache-fresh` (documented in MEMORY.md).

## 2026-12-07 (autonomous execution cycle — v3.28.0)
- [x] **Tempo ramp race fix** — `TestLinkBridge_TempoBoundsAndRamping` was flaky (137.6 vs ~140.0): `RampTempo` used fixed `time.Sleep` steps that drift under Windows ~15ms timer granularity and raced a fixed test sleep. Rewrote ramp for wall-clock interpolation + exact target; test now polls with a deadline. `pkg/engine` + `pkg/vst` green.
- [x] **Go telemetry post-completion hang root-caused** — `go build`/`test`/`list` hung after finishing (exit=124 with fresh output) due to Go 1.27 telemetry holding the process open. `GOTELEMETRY=off` fixes it; persisted via `setx GOTELEMETRY off`. (Mirrors the Node IPv6 fix.)
- [x] **Repo sanitization** — archived 9 `.bak-2026-12-03` snapshots to `archive/`, tracked utility scripts + VST cache fixture + mobile `package-lock.json` + `.hypernexus` marker + `dawpilot-mcp` stub. Branch reconciliation: 4 feature branches all fully merged (0 unique commits at risk).

## 2026-12-06 (sanitization pass — commit 637a117)
- [x] **Mobile suite validation (jest + tsc)** — CLOSED 2026-12-06 (`4749640`). Root cause of the "registry stall" was Node IPv6 preference on broken IPv6 (`NODE_OPTIONS=--dns-result-order=ipv4first`, persisted user-level). Suite ran and caught 3 layers of bugs (my duplicate-import regression in App.tsx, missing master-volume feature in useMcp now wired to `superdaw_set_mixer`, stale-TS Slider type-read fixed via declaration merge). Verified: tsc 0 errors, jest 2/2 suites + 2/2 tests.
- [x] Integrate unique commit from `origin/dynamic-schemas-submodules-…` (f739378 → cherry-picked as `637a117`: App.tsx Mixer/Plugins routes; everything else already on main). Branch fully integrated.

## UI: merge duplicated theme/parity CSS into one shared const — DONE 2026-12-08 (v3.37.1)
**RESOLVED:** extracted to `pkg/ux/dashboard/theme.go` (`themeCSS` const + `themeInject`); `ui.go` + `remote.go` now inject it via `/*__THEME__*/`. Both surfaces verified pixel-identical (cdp check PASS on `/` + `/remote`). Original plan preserved below for reference.
**Context:** the design-token + theme/skin/white-label + parity-visibility CSS is currently duplicated
inline in `pkg/ux/dashboard/ui.go` (Master Console, `:root` → `.viewmode-toggle`, lines ~18–108) and
`pkg/ux/dashboard/remote.go` (mobile remote). It is identical today (verified cross-surface) but will
DRIFT if one surface is edited and the other isn't — the exact "NOT visually identical across surfaces"
defect the parity-first vision forbids.
**Fix (do it all-or-nothing — partial is worse than none):**
1. Create `pkg/ux/dashboard/theme.go` with `const themeCSS` = the shared `:root` tokens + brand tokens +
   `data-theme` overrides + `data-view`/`data-tier` parity + super-hint + viewmode-toggle CSS, and
   `func themeInject(html string) string` = `strings.Replace(html, "/*__THEME__*/", themeCSS, 1)`.
2. In BOTH `ui.go` and `remote.go`: replace the inline shared CSS block with `/*__THEME__*/`, and wrap the
   serve call `fmt.Fprint(w, ...)` as `fmt.Fprint(w, themeInject(...))` (add the closing `)` at the raw-string end).
3. Extract the shared `setViewMode`/`setTheme` JS into `themeJS` the same way (note: the console's
   `setViewMode` also toggles OFFLINE PILL / DISABLE-HINT, so keep those extras in a thin per-page wrapper).
4. Verify with `scripts/cdp_parity_toggle_check.mjs` on BOTH `/` and `/remote` (parity hides/reveals, theme
   re-skins, default restores) — rendering must be pixel-identical after extraction. Revert if it regresses.
**Why deferred:** partial consolidation (one page on the const, one inline) causes silent divergence, and
the full extraction edits a 1549-line tested raw string; deferred to a focused session rather than risk a
late regression on the verified console. Both surfaces are currently consistent, so no live defect.
