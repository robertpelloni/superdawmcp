# CHANGELOG

## [v3.37.4] - 2026-12-21
### Verified — One-UI enforcement, Dec 18 FINAL ruling (verified this loop, real-Edge CDP)
Removes the blanket Parity/Super tier gate so the console ships ONE interface:
- **`pkg/ux/dashboard/theme.go`:** `[data-tier]` rules no longer hide anything; the parity-hiding CSS and parity-only hint are gone.
- **`pkg/ux/dashboard/ui.go` + `remote.go`:** header toggle removed; routing/generative/arrangement/macros/collab sections always visible under `data-view="one-ui"` with `data-section` anchors; `setViewMode()` kept as a one-ui compat shim. Console badge bumped to `v3.37.4 Active`.
- **`scripts/cdp_parity_toggle_check.mjs`:** asserts one-ui always-visible + theme re-skin.
- **Docs:** `VISION.md`, `ROADMAP.md`, `TODO.md`, `docs/USER_GUIDE.md` updated; v3.35.0 progressive-disclosure entry superseded.
- **Verified:** `go build ./pkg/... ./cmd/...` clean, `go test ./pkg/ux/... ./pkg/mcp/...` pass; real-Edge CDP `:9222` vs `localhost:8081` — parity 6/6 PASS on `/` + `/remote`, console 0 defects, affordance 0 defects, dashboard crawl clean (only intended 400/404 edge-probe responses). Graceful `/api/quit` shutdown confirmed clean.

## [v3.37.3] - 2026-12-08
### QA — CDP console/network + affordance defect audits (Master Directive §4.1 / §3A)
Added two reusable Edge-CDP audit harnesses and ran them against both UI routes:

- **`scripts/cdp_console_audit.mjs` (new):** attaches `Runtime` + `Log` + `Network` listeners per route and reports any console error/warning, uncaught exception, or `4xx`/`5xx` request — the directive's blocking-defect class. **PASS** on `/` and `/remote`: 0 console/network defects.
- **`scripts/cdp_affordance_audit.mjs` (new):** scans each route's DOM for dead links (`href="#"`/`""`/none), empty `onclick` handlers, and disabled controls with no tooltip/title explaining *why* — the directive's "zero-ambiguity affordances / no silent no-ops" class. **PASS** on `/` and `/remote`: 0 dead/ambiguous affordances.

Both open a dedicated tab (`PUT /json/new`, never touching user tabs), listen, reload, and close only their own tab.

## [v3.37.2] - 2026-12-08
### Testing — instrument-loading logic verified against a mocked Live API
The instrument-load path (`/superdaw/track/instrument` → `_cmd_track_instrument` queue → `update_display` → `_process_pending_instruments`) only executes inside Ableton's GUI (its C++ `Live` module), so it can't be exercised headlessly. Added a standalone test that drives the **actual shipped logic** against a mocked Live 10 browser (`instruments`/`drums` roots, `.children`, `.name`, `.is_loadable`, `browser.load_item`).

- **`scripts/test_instrument_loading.py` (new):** 7 checks all PASS — name match (`operator`→`Operator`), `device_map` translation (`drums`→`Drum Rack`), substring search, recursion into a folder's children (`sub device`→`Nested Sub Device`), not-found → no load, and queue-drained after processing. The test's import of `SuperDAW.py` also validates the shipped script parses/imports cleanly (mocking `Live` + `_Framework`).

This substantially de-risks the P1 "instrument loading" item: the traversal/matching/`load_item` logic is proven correct without a running DAW. Only the real-DWA end-to-end (`browser.load_item` actually instantiating the device on the selected track) still wants one live confirmation in Ableton.

## [v3.37.1] - 2026-12-08
### Changed — single source of truth for the theme/parity system (merge duplicate code paths)
The design-token + theme/skin/white-label + parity CSS was duplicated inline in `ui.go` (console) and `remote.go` (mobile) — identical today, but destined to drift when one surface is edited and the other isn't. Consolidated into ONE shared const so a token/theme change re-skins every surface identically (cross-surface integrity by construction).

- **`pkg/ux/dashboard/theme.go` (new):** `themeCSS` const holds the full shared appearance system (tokens, brand, 4 theme profiles, `data-view`/`data-tier` parity, super-hint, viewmode-toggle); `themeInject(html)` swaps each page's `/*__THEME__*/` marker for it (raw-string pages can't concat a const mid-literal). Layout-specific CSS stays per-page.
- **`ui.go` + `remote.go`:** inline shared CSS replaced by the `/*__THEME__*/` marker; `fmt.Fprint(w, …)` wrapped as `fmt.Fprint(w, themeInject(…))`. Console/remote rendering is unchanged (verified).

### Verified (real Edge CDP, cross-surface)
- After the extraction, `cdp_parity_toggle_check.mjs` still PASSES on **both** `/` and `/remote` — pixel-identical rendering (parity hides/reveals super blocks, themes re-skin, default restores). `go build ./pkg/ux/...` clean.

## [v3.37.0] - 2026-12-08
### Changed — cross-surface parity + theme integrity (mobile `/remote` now matches the console)
The mobile touch remote (`/remote`) had its own hard-coded palette and no parity/theme controls — the exact cross-surface drift the parity-first vision forbids. It now shares the **same design tokens + Parity/Super toggle + theme/white-label system** as the Master Console, so themes and progressive disclosure behave identically across surfaces.

- **`pkg/ux/dashboard/remote.go`**: converted hard-coded colors to the shared `--bg-* / --primary / --border / --text-*` tokens (so every theme re-skins it); added `:root` tokens + the 4 theme profiles + `data-view`/`data-tier` parity CSS; added the Parity/Super toggle + theme switcher to the header; tagged the Sound Design Macros as `data-tier="super"` (advanced — hidden by default); added `setViewMode`/`setTheme` + parse-time restore (no flash). Baseline parity on mobile: Transport, VST3 Touch Inspector, plugin params.

### Verified (real Microsoft Edge, CDP :9222)
- **Cross-surface consistency confirmed** — the same `cdp_parity_toggle_check.mjs` passes on BOTH `/` (console) and `/remote` (mobile): parity hides all super blocks → super reveals → parity re-hides → `studio-light` re-skins tokens (`bg #e7e4dd` vs `#0c0d0f`) → `superdaw` restores the exact default. `go build ./pkg/ux/...` clean.

## [v3.36.0] - 2026-12-08
### Added — Theme / Skin / White-Label profile system (customer-facing)
Extends the parity-first console with a **theme / skin / white-label profile system** — the mechanism that lets us look *visually identical to any competing product* (swap design tokens to mirror their palette/look) and ship **co-branded white-label consoles** for tenants, all without touching layout.

- **Theme profiles** (`pkg/ux/dashboard/ui.go`): `body[data-theme="..."]` selectors override the `:root` design tokens (colors, radius, fonts). Ships 4 skins: `superdaw` (default neon studio), `studio-light` (pro-DAW light — Logic-style), `flat-modern` (creator-SaaS indigo), `whitelabel-demo` (co-branded amber, custom mono). New competitor/tenant = one new token block.
- **Theme switcher UI**: header dropdown (`setTheme()`, persists in `localStorage`) to flip skins live.
- **Reusable QA extended** (`scripts/cdp_parity_toggle_check.mjs`): now also asserts theme switching re-skins the resolved CSS custom properties and reverting restores the exact default look.

### Verified (real Microsoft Edge, CDP :9222)
- `cdp_parity_toggle_check.mjs` **PASS** (6/6): default `parity` hides all 4 advanced blocks; `super` reveals 4/4; `parity` re-hides 4/4; `studio-light` re-skins tokens (bg `#e7e4dd` vs default `#0c0d0f`); `superdaw` restores the exact default. Syntax + lint clean.
- `go build ./pkg/ux/...` clean.

## [v3.35.0] - 2026-12-08
### Added — Parity-First Progressive Disclosure UI (customer-facing)
Introduces the core UI/UX principle: the customer-facing console defaults to **competitor feature parity**, while our superior/unique capabilities are preserved but **hidden behind a toggle** — so the default UI is honest ("we do everything they do") and one switch reveals "…and much more". Nothing is deleted or regressed.

- **Parity/Super view-mode system** (`pkg/ux/dashboard/ui.go`): `body[data-view]` + a header toggle + `data-tier="super"` feature tags. Default `parity` hides the advanced blocks via CSS; `setViewMode('super')` reveals them. Persists in `localStorage`.
- **Feature-tier tagging**: advanced/unique sections tagged `data-tier="super"` and hidden by default — Audio Patching/Routing Matrix (S4), Generative AI + Euclidean (S5), Arrangement Timeline (S6), and the multi-user Studio Jam badge. Baseline parity (visible by default): Transport/Link, VST3 Plugin Inspector, Mixer/Track creation, Performance Keyboard.
- **Whitelabel brand design tokens** (`:root`): `--brand-name/accent/logo/radius` — the theming seam for co-branded/white-labeled re-skins and competitor palette matching without touching layout.

### Added — real-browser QA for the toggle
- `scripts/cdp_parity_toggle_check.mjs`: drives live Edge CDP to **assert the toggle's behavior** (default=parity, super blocks hidden; `super` reveals; `parity` re-hides). Opens one fresh tab, read-only + calls the page's own `setViewMode`.

### Verified (real Microsoft Edge, CDP :9222)
- `scripts/cdp_dashboard_audit.mjs`: dashboard renders with **zero console errors / uncaught exceptions / real network failures** (only the intended 400/404 from deliberate bad-input probes). New toggle JS runs clean.
- `scripts/cdp_parity_toggle_check.mjs`: **PASS** — default `parity` hides all 4 advanced blocks; `super` reveals 4/4; `parity` re-hides 4/4.
- `go build` clean. (Muse.ai cross-agent audit N/A — no SuperDAW/Muse tab in the open Edge tabs, which belong to other projects; per guardrail, nothing dispatched into unrelated threads.)

### Next (parity-first UI roadmap)
Mobile (RN) parity + toggle, competitor-matched skins/profiles, multi-variant layouts (compact/guided/command-driven), white-label tenant theming, and frequency/criticality-ordered navigation — tracked in `ROADMAP.md`.

## [v3.34.0] - 2026-12-08
### Added — MCP tool-contract regression tests (`pkg/mcp`, was untested)
- `pkg/mcp/protocol_test.go`: validates the client-facing tool manifest — 34 tools, no duplicate names, `superdaw_` prefix, non-empty descriptions, `type:object` schemas, every `required` field declared in `properties`, every property typed. This guards the historical schema-drift bug class (duplicate tool / inconsistent required fields) that dispatch tests in `cmd/superdaw` can't catch. Also round-trips the JSON-RPC request/response envelopes (stable wire format + opaque `params` passthrough). Both tests PASS; manifest is currently healthy (no schema bugs found).

## [v3.33.0] - 2026-12-08
### Fixed — Logic-driver OSC state handler silently dropped updates + OSC coercion consolidated
- **`pkg/daw/logic.go` `/superdaw/state/{playing,tempo}` bug**: the handlers used strict single-type asserts (`v.(int32)` / `v.(float32)`) that **silently dropped the state update** whenever the OSC decoder surfaced a different numeric width (int vs int32, float64 vs float32), and the playing handler ignored a real `bool` entirely. Same bug class previously fixed in `ableton.go`. Now both drivers coerce across all numeric widths.
- **Consolidated duplicate OSC coercion** into shared helpers `oscBool` / `oscFloat32` / `oscInt` (`pkg/daw/osc_coerce.go`), used by both the Ableton and Logic drivers, replacing two copies of fragile inline switches.

### Added — regression tests for core `pkg/daw` (was almost untested)
- `pkg/daw/osc_coerce_test.go`: pins coercion semantics across every plausible OSC width (guards the silent-drop bug class).
- `pkg/daw/manager_test.go`: covers the `ConnectionManager` (registry, default-instance resolution/reassignment, `SetDefault`, `Unregister`, per-id transport-state cache, `GetAll`) — the core dispatch logic previously had no tests.

### Verified
- `go test ./...` **FULL exit=0** (no regressions): `pkg/daw` (10 tests PASS), `cmd/superdaw`, `pkg/engine`, `pkg/vst`, `tests/compatibility`, `tests/integration` (all OSC state-sync tests pass against the refactored handlers).

## [v3.32.0] - 2026-12-08
### Fixed — the full `go test ./...` suite is now GREEN (root-caused the long-standing hang + 2 integration failures)
This release makes `go test ./...` run and pass end-to-end for the first time on this box. Three independent root causes were found and fixed:

1. **`go test ./...` hung with zero output** (the "Windows/Git-Bash wedge") — **NOT** a compile loop, network fetch, Go telemetry, or the `third_party` submodule the TODO blamed. It was the bare `mobile/` React Native scaffold (no `go.mod`) making the `./...` wildcard traverse `mobile/node_modules` (~20k files) and stall FS enumeration before any test compiled. **Fix:** an inert `mobile/go.mod` so Go treats `mobile/` as its own module and skips it.
2. **`pkg/vst/libvst3` build failure** — the orphaned cgo VST3 host bridge (nothing imports it; its C++ `bridge.cpp` + `-ldl` doesn't compile under stock Windows GCC) failed `go build/test ./...`. **Fix:** gated behind `//go:build vst3host`; opt in with `-tags vst3host`.
3. **Two integration-test failures** (`tests/integration`) — see below.

### Fixed — integration tests (both now PASS)
- **`TestIntegration_BidirectionalSync`** returned `{"bpm":0,"playing":false}` instead of the OSC-pushed 145/true. An isolating unit test (`pkg/daw/ableton_osc_test.go`) proved the driver's OSC→state path is correct, so the bug was **test-startup timing**: the fire-and-forget UDP datagrams were sent at a fixed t=200ms and dropped before the freshly-built server binary bound its OSC listener (UDP 11001). **Fix:** the test now re-sends the OSC state updates and polls the MCP read-back until it lands (10s deadline, single reused JSON decoder to avoid stream-buffer loss).
- **`TestIntegration_Bitwig`** died with `exit status 143` (SIGTERM) on a nested `go build` run inside the test under build-cache/process contention (each integration test spawned its own `go build` of `cmd/superdaw`). **Fix:** a shared `buildServerBinary` helper (`tests/integration/build_helper.go`) with a bounded 3-attempt retry turns the transient toolchain blip into a pass without masking real compile errors; all three build sites use it.
- **OSC state handlers hardened** (`pkg/daw/ableton.go`): `/superdaw/state/{playing,tempo}` now coerce across numeric types (int/int32/int64/float32/float64) instead of a strict single-type assert that silently dropped updates on decoder variance.

### Verified
- `go test ./...` **FULL exit=0** — every package green (or intentionally no-test): `tests/integration` (all 7 tests PASS: BidirectionalSync, EndToEnd, Bitwig, RealWorldE2E, Routing, StressTest, StateSync), `tests/compatibility`, `pkg/daw`, `pkg/engine`, `pkg/vst`, `cmd/superdaw`. This is the first fully-green run of the complete tree.

## [v3.30.0] - 2026-12-07
### Added
- **Real-browser dashboard QA harness** (`scripts/cdp_dashboard_audit.mjs`): drives the live Microsoft Edge over the DevTools Protocol (port 9222) against the locally-served Master Studio Console (`:8081`). Attaches Runtime / Log / Network / Page telemetry, navigates every route (`/`, `/remote`, `/obs`), invokes the page's interactive JS tools as a user would (`refreshPlugins`, `syncTransport`, `callMcp`, `generateEuclidean`, `playNote`, `createTrack`, …), probes the `/api/*` endpoints with valid + edge inputs, and reports every console error, uncaught exception, failed request, 4xx/5xx, and CSP/CORS block. Opens one fresh audit tab (never disturbs existing tabs), skips destructive `quitSuperDAW`, labels mutating payloads `[QA-AUDIT-TEST]`.

### Fixed (found by the browser audit)
- **`/api/call` accepted an empty tool name** — `POST {}` queued `command:""` and returned `200`. Now rejects with `400 missing tool name` (`strings.TrimSpace(req.Name) == ""` guard).
- **Unknown `/api/*` routes returned `200` + HTML** — the catch-all `"/"` handler served the dashboard for any `/api/` typo, so API clients got a 200 HTML page instead of a machine-readable error. Added a `/api/` ServeMux handler returning `404 {"error":"unknown API route","path":...}`; the more-specific `/api/call|plugins|quit` handlers still win.

### Verified
- Browser audit: all 3 routes render (no blank screens / error text), 25+ interactive tools run with **zero JS exceptions / console errors / network failures / CORS-CSP blocks**, WebSocket `/ws` connects, `/api/quit` graceful shutdown works. After fixes: valid → `200`, empty/malformed → `400`, unknown route → `404 JSON`. The remaining 4xx in the audit output are the intended responses to deliberate invalid inputs.

### Note
- **Cross-agent Muse.ai audit N/A for this repo**: the open Edge tabs belong to other projects (LiquidGov, unitedbeats.net, generic muse.ai threads); no SuperDAW-relevant Muse thread exists. Per the directive's own guardrails ("avoid unrelated threads / do not pollute an unrelated conversation"), no automated prompts were dispatched into them. The local CDP audit is the authoritative QA for SuperDAW.


## [v3.29.0] - 2026-12-07
### Fixed — MCP tool contract (all 34 tools now return real payloads)
An exhaustive dispatch test (`cmd/superdaw/tools_exhaustive_test.go`, a recording-stub `DAWDriver` driving every registered tool through the real `handleToolCallWithRoom` path) surfaced two classes of client-facing bugs and fixed both:

- **6 advertised-but-unimplemented tools returned `"Unknown tool"`** — the manifest advertised `superdaw_translate_preset`, `superdaw_analyze_project`, `superdaw_get_suggestions`, `superdaw_session_join`, `superdaw_session_sync`, `superdaw_vst_deep_scan`, but the dispatch switch had **no case** for them, so every call fell through to `default` → `"Unknown tool"`. All six have real backends that were never wired; each now dispatches to one:
  - `translate_preset` → `vst.TranslatePreset` (+ JSON validation of `preset_json`)
  - `analyze_project` → `engine.GlobalReasoningSidecar.AnalyzeProjectState`
  - `get_suggestions` → `engine.GlobalReasoningSidecar.GetSuggestions`
  - `session_join` → `engine.GlobalStudioSession.Join`
  - `session_sync` → `engine.GlobalStudioSession.GetSessionDump`
  - `vst_deep_scan` → `vst.Scanner.DeepScan`
- **6 tools returned `nil` (silent no-ops)**: `patch_audio`, `unpatch_audio`, `set_mixer`, `write_midi`, `transport_control`, `delete_clip` dispatched to the driver/router but never set `result`. Each now returns a confirmation payload matching its siblings (e.g. `"Transport: Stop @ 120.00 BPM"`, `"Wrote 3 notes to clip 0 on track t1"`).

### Verified
- Exhaustive test: **34/34 tools return non-nil payloads** (`UNWIRED=0`), no panics, no duplicate registrations. `pkg/engine` + `pkg/vst` green. `go build ./cmd/superdaw` → `bin/superdaw-mcp.exe` clean.

### Tooling
- Encountered a **corrupted Go build cache** (stdlib reported "not in std" after earlier SIGKILL'd builds clobbered cache writes). Workaround: run go commands with a clean `GOCACHE` (e.g. `GOCACHE=/tmp/gocache-fresh`). Added to MEMORY.md alongside the telemetry note.


## [v3.28.0] - 2026-12-07
### Fixed
- **Tempo ramp race (real failing test)**: `TestLinkBridge_TempoBoundsAndRamping` (`pkg/engine/link_test.go`) intermittently failed (read 137.6 vs ~140.0) because `LinkBridge.RampTempo` drove its transition with 10 fixed `time.Sleep(stepDuration)` calls whose effective duration balloons under Windows ~15ms timer granularity, while the test raced it with a single fixed `time.Sleep(75ms)`. Rewrote `RampTempo` to interpolate against **real elapsed wall-clock time** (5ms ticker) and to **always set the exact target** on completion; rewrote the test to **poll with a 500ms deadline** instead of a fixed sleep. Ramp + full `pkg/engine`, `pkg/vst` suites now green and deterministic.

### Tooling / Ops
- **Go toolchain post-completion hang root-caused (Go telemetry)**: `go build`/`go test`/`go list` intermittently left the shell hanging after finishing work (fresh binaries, `ok` output, but `exit=124`) — the Go 1.27 telemetry goroutine held the process/pipe open in git-bash. `GOTELEMETRY=off` makes every command exit cleanly. Persisted at the Windows user level via `setx GOTELEMETRY off` (note: `go env -w GOTELEMETRY` is rejected — "cannot be modified" — so the env var / `setx` is the only lever). Mirror of the earlier `NODE_OPTIONS=--dns-result-order=ipv4first` network fix.

### Known Gaps (documented, non-blocking)
- **`pkg/vst/libvst3` does not build on the current toolchain**: the experimental native VST3 host binding (`wrapper.go` + `bridge.cpp`, cgo `#cgo LDFLAGS: -ldl`) fails under GCC 15.2.0 (`cgo: cannot parse gcc output ... as ELF, Mach-O, PE, XCOFF object`; `-ldl` is also Linux-only). It is an **orphaned package** — nothing (`cmd/superdaw`, `pkg/daw`, `pkg/vst/*.go`) imports it, so the shipped `bin/superdaw-mcp.exe` builds and runs unaffected. Tracked for a proper VST3-SDK + toolchain bring-up.
- **`go test ./...` package-enumeration hang**: matching `./...` recurses into `third_party/` submodules / `tests/` and stalls before compiling. Real source is verified via `go test ./pkg/...` (green) and the compiled test binaries.

### Verified
- `go test ./pkg/...` green (`pkg/engine` ok 0.49s, `pkg/vst` ok 2.75s) via both the go driver and compiled test binaries. `go build ./cmd/superdaw` -> `bin/superdaw-mcp.exe` (12.8 MB) clean.


## [v3.27.0] - 2026-12-06
> **Provenance note:** the commits of this release (09fcd1b, d39c34a, 637a117, 3e269e7, 4749640, e49807e) carry invented version labels "v1.2.15"/"v1.2.16" in their messages — they do **not** match this repo's version scheme. The authoritative version of that work is **v3.27.0**, recorded here. (Lesson: version strings must come from VERSION.md, never be composed in commit messages.)

### Fixed
- **Broken-merge integration suite** (tests/integration/sync_test.go was a half-merged accident from a 2025-06-19 conflict: unused `strings` + undefined `time`). Restored the coherent implementation from the abandoned dynamic-schemas branch — its real test work (100 rapid OSC tempo updates racing the state handler + MCP JSONRPC transport-state round-trip) is now under test.
- **Silent no-op on unimplemented tools**: `superdaw_dsl_track_create` existed only in tests while `handleToolCallWithRoom`'s fallback returned generic "Success". Every `superdaw_dsl_*` name now dispatches through the connected driver's `ExecuteCustomCommand` (bridge cmd = name minus prefix) and returns the driver's confirmation verbatim (REAPER: "Dispatched to REAPER Bridge: \<cmd\>", Ableton: "Sent to Ableton Live"). Unknown tools fail honest ("Unknown tool: \<name\>").
- **Windows exec portability** across 8 test files (tests/integration x7 + tests/compatibility): `.exe` binary names, absolute exec paths, and checked `cmd.Start()` (deferred `Process.Kill()` no longer nil-panics).
- **Mobile app did not compile** (regression from the jules-branch integration's conflict resolution: duplicated imports) — caught only once the suite could finally run. Deduped.
- **Mobile type gaps** (5 tsc errors): `useMcp` lacked the master-volume API jules's screens use — implemented and wired to the real `superdaw_set_mixer` tool (reserved `track_id: "master"`), optimistic update + state-push handling. MixerScreen slider param typed.
- **tsconfig TS5098** (`moduleResolution` node -> bundler, required by the RN base config's `customConditions`).
- **Stale TypeScript (5.0.4 pnpm-global) misreads `SliderProps`** (`onSlidingStart`/`onSlidingComplete` invisible though identically declared; proven via minimal probes) — resolved with a safe declaration merge at `mobile/src/types/slider-augment.d.ts`.

### Tooling
- **Node IPv6 stall root-caused** (system-wide): Node preferred IPv6 on a broken-IPv6 network while curl fell back to IPv4 — npm installs stalled silently >15 min. `NODE_OPTIONS=--dns-result-order=ipv4first` (persisted at user level) turns it into a 3-minute install; every future node/npm process inherits it.

### Verified
- `go test ./...` green (tests/integration 7/7 — previously 2 compiled-broken + 5 crashed; tests/compatibility green). Mobile: `tsc --noEmit` 0 errors (was 5); jest 2/2 suites, 2/2 tests.


## [v3.26.0] - 2026-11-08
### Added
- **Automated Dependency Grooming & Module Hygiene**: Cleaned and reconciled `go.mod` and `go.sum` via `go mod tidy` ensuring zero extraneous dependencies or mismatched checksums.
- **Master Studio Console Version Governance Sync**: Bumped and aligned runtime dashboard badge in `pkg/ux/dashboard/ui.go` and `VERSION.md` to `v3.26.0 Active`.
- **Integrated Multi-Package Test Suite Validation**: Re-verified multi-package test suites across `pkg/engine` (CollabHub LWW sync, Link bridge clock phase calculations), `pkg/vst` (parameter lock, undo/redo history, mutation/randomization, MIDI CC mappings, macro assignments), and `tests/compatibility` with 100% pass rates.
- **Workspace Sanitization & Governance Documentation**: Pruned dangling temporary test artifacts, updated `ROADMAP.md`, `TODO.md`, `MEMORY.md`, and `HANDOFF.md` to capture multi-user collaborative synchronization and randomized sound design parameter engines.

## [v3.25.0] - 2026-11-08
### Added
- **Multi-User Studio Jam Parameter Sync Hub & Realtime Collab Engine**: Implemented `CollabHub` in `pkg/engine/collab.go` managing multi-peer registration, non-blocking parameter event fan-out, and Last-Write-Wins (LWW) timestamp conflict resolution.
- **Master Studio Console Studio Jam Indicator**: Added prominent `👥 Studio Jam: 1 Peer` live collaboration badge to the Master Header in `pkg/ux/dashboard/ui.go` with contextual tooltips and version upgrade to `v3.25.0 Active`.
- **Mobile Touch Remote Jam Sync Indicator**: Added `👥 Jam Sync` badge directly inside the header of `mobile/src/screens/PluginScreen.tsx`.
- **Comprehensive Collab Unit Testing**: Added `TestCollabHub_PeerLifecycle` and `TestCollabHub_BroadcastAndLWW` in `pkg/engine/collab_test.go` verifying peer joins/leaves, broadcast distribution, and timestamp-based conflict rejection.

## [v3.24.0] - 2026-11-08
### Added
- **VST3 Parameter Direct Randomizer & Mutation Engine**: Implemented `RandomizeParams` in `pkg/vst/scanner.go` featuring constrained mutation delta scaling (`mutationAmount` 0.0 to 1.0), lock preservation (`onlyUnlocked`), read-only protection, and automatic recording onto the undo history stack for reversible sound design.
- **Master Studio Console Mutation & Randomization Controls**: Updated header badge to `v3.24.0 Active` in `pkg/ux/dashboard/ui.go`. Added interactive `🧬 Mutate` (±25% range) and `🎲 Randomize` buttons in the Sound Design Macro toolbar, wired to client-side history recording and DAW parameter synchronization.
- **Mobile Touch Remote Mutation Controls**: Added `🧬 Mutate` and `🎲 Rnd` touch buttons to the Sound Design Macros header in `mobile/src/screens/PluginScreen.tsx`.
- **Randomizer & Mutator Unit Tests**: Added `TestScanner_RandomizeAndMutateParams` in `pkg/vst/scanner_test.go` verifying parameter lock safeguards, boundary clamping, step resolution, and undo stack integration.

## [v3.23.0] - 2026-11-08
### Added
- **VST3 Parameter History Stack & Undo/Redo Engine**: Implemented `ParamChangeRecord`, `RecordParamChange`, `UndoParamChange`, `RedoParamChange`, and `GetParamHistory` in `pkg/vst/scanner.go` with thread safety and cache synchronization.
- **Master Console Undo/Redo Controls**: Added tactile `↶ Undo` and `↷ Redo` buttons to the Sound Design Macro toolbar in `pkg/ux/dashboard/ui.go` with state tracking and parameter restoring.
- **Mobile Touch Remote Undo/Redo Controls**: Added tactile `↶ Undo` and `↷ Redo` buttons in `mobile/src/screens/PluginScreen.tsx` for touch parameter rollback.
- **Comprehensive Undo/Redo Unit Tests**: Added `TestScanner_ParamUndoRedoHistory` in `pkg/vst/scanner_test.go` covering record tracking, undo value restoration, redo reapplication, and empty stack error handling.

## [v3.22.0] - 2026-11-08
### Added
- **VST3 Parameter MIDI Continuous Controller (CC) Mapping Engine**: Extended `ParamMetadata` with `MidiCC int` in `pkg/vst/scanner.go` (-1 if unassigned, 0-127 when mapped). Implemented `AssignParamMidiCC(pluginName, paramIndex, cc)` with strict bounds validation and automatic conflict resolution (unmapping conflicting parameters), alongside `GetParamByMidiCC(pluginName, cc)` for direct hardware controller lookups.
- **Pre-Calibrated MIDI CC Synthesizer & FX Mappings**: Automatically mapped standard synth parameters to canonical MIDI CC numbers: Master Volume (CC 7), Filter Cutoff (CC 74), Filter Resonance (CC 71), Amp Attack (CC 73), Amp Decay (CC 75), Amp Release (CC 72), LFO 1 Depth (CC 1 Modulation), FX Chorus Depth (CC 93), and FX Reverb Mix (CC 91).
- **Master Console MIDI CC Badges & MIDI Learn Interaction**: Parameter cards in `pkg/ux/dashboard/ui.go` now prominently display cyan-tinted `🎛️ CC <number>` badges next to macro modulations and polarity pills. The interactive `🎹 LEARN` button prompts users for custom CC assignment and triggers dynamic conflict resolution.
- **Mobile Touch Remote MIDI CC Indicators**: Updated `mobile/src/screens/PluginScreen.tsx` with `midiCc?: number` in `PluginParam` model and rendered purple `CC <number>` pill badges directly beside parameter titles for immediate touch visibility.
- **Comprehensive MIDI CC Mapping Test Suite**: Added `TestScanner_MidiCCMapping` in `pkg/vst/scanner_test.go` verifying default mapping seeding, conflict resolution, custom assignment, unmapping (-1), boundary rejection (>127), and persistence across cache reloads.

## [v3.21.0] - 2026-11-08
### Added
- **VST3 Macro Parameter Modulation Link & Mapping Matrix**: Extended `ParamMetadata` with `MacroAssignments map[string]float32` in `pkg/vst/scanner.go`, accompanied by `AssignParamMacro` (weight clamping `[-1.0, 1.0]`, dynamic unassignment on `0.0`) and `GetMacroParams` methods on `*Scanner`. Automatically seeds standard macro modulation links: Cutoff (`brighten`: 1.0), Resonance (`brighten`: 0.3), Drive (`warmth`: 0.85), Attack (`punch`: -0.8), Decay (`punch`: 0.6), Filter Env Amount (`punch`: 0.75), Reverb Mix (`space`: 1.0), and Delay Mix (`space`: 0.6).
- **Master Console Macro Link Visual Badges & Dynamic Modulation**: In `pkg/ux/dashboard/ui.go`, parameter cards now render distinct macro link badges (e.g. `✨ brighten (+100%)`, `✨ brighten (+30%)`, `🔥 warmth (+85%)`, `🥊 punch (-80%)`). Sound design macro triggers (`✨ BRIGHTEN`, `🔥 WARMTH`, `🌌 SPACE OUT`, `🥊 SNAPPY / PUNCH`) dynamically discover weighted parameter targets and apply calibrated proportional delta modulation.
- **Mobile Touch Remote Macro Modulation Links**: Updated `mobile/src/screens/PluginScreen.tsx` with `macroAssignments` representation and weighted multi-parameter scaling for touch macro control.
- **Macro Modulation Link Test Suite**: Added `TestScanner_MacroAssignments` in `pkg/vst/scanner_test.go` verifying initial preset weights, query filtering, custom assignment updates, zero-weight cleanup, and persistent cache disk serialization.

## [v3.20.0] - 2026-11-08
### Added
- **VST3 Parameter Tagging & Favorites Engine**: Added `IsFavorite` boolean flag and `Tags []string` to `ParamMetadata` in `pkg/vst/scanner.go`, accompanied by `SetParamFavorite`, `AddParamTag`, and `GetFavoriteParams` methods on `*Scanner`. Automatically seeds standard semantic tags (`Gain`, `Master`, `Filter`, `Tone`, `Pitch`, `Tuning`, `Mod`, `Time`, `Space`, `FX`) and default favorites for fast access.
- **Master Console Favorites Filter & Tag Pill Badges**: Integrated a dedicated `⭐ Favorites` filter tab in the Plugin Inspector toolbar in `pkg/ux/dashboard/ui.go`. Parameters display interactive favorite star toggle buttons (`⭐`/`☆`) and semantic tag pills next to their names. Parameter search matches custom tag names.
- **Mobile Touch Remote Favorites Filtering**: Added `isFavorite` and `tags` support to `mobile/src/screens/PluginScreen.tsx` with a tactile `⭐ Favorites` pill toggle button and interactive star toggles on touch parameter cards.
- **Tagging & Favorites Test Suite**: Added `TestScanner_ParamFavoritesAndTagging` to `pkg/vst/scanner_test.go` verifying favorite toggling, tag appending, and persistent disk cache serialization across scanner instances.

## [v3.19.0] - 2026-11-08
### Added
- **Parameter Lock Engine & Batch Update Safeguards**: Added `IsLocked` flag to `ParamMetadata`, alongside `SetParamLock`, `GetParamLock`, and `BatchUpdateParams` methods on `*Scanner` in `pkg/vst/scanner.go`. `BatchUpdateParams` guarantees that locked parameters remain invariant while simultaneously updating unlocked parameters within min/max boundaries.
- **Master Console Parameter Lock UX**: Integrated tactile lock toggle buttons (`🔒`/`🔓`) on each parameter card in `pkg/ux/dashboard/ui.go`. When locked, controls display a protective badge and sliders/inputs are disabled. Guarded macros, randomize, reset, and A/B morphing from modifying locked parameters.
- **Mobile Touch Remote Parameter Locking**: Added parameter lock toggles to `mobile/src/screens/PluginScreen.tsx` with disabled states and safeguard checks preventing touch changes from modifying locked parameters.
- **Comprehensive Unit Testing**: Added `TestScanner_ParamLockAndBatchUpdate` in `pkg/vst/scanner_test.go` covering lock toggling, batch update rejection for locked values, parameter clamping, and unlock validation.

## [v3.18.0] - 2026-11-08
### Added
- **Visual Parameter Transfer Curve Sparklines**: Added `GenerateCurvePoints` to `ParamMetadata` in `pkg/vst/scanner.go` computing normalized response coordinates across curves (logarithmic, decibel, S-curve, linear).
- **Master Console Mini Curve Canvases**: Added dynamic response curve sparklines on each parameter card in `pkg/ux/dashboard/ui.go` providing immediate visual feedback of parameter response characteristics.

## [v3.17.0] - 2026-11-08
### Added
- **Mobile Touch Remote Snapshot Banks & Continuous Morphing**: Fully integrated snapshot banks (Slot A, Slot B, Slot C, Slot D) and real-time A ⟷ B morph slider (0-100%) in `mobile/src/screens/PluginScreen.tsx`.
- **Mobile Precision Parameter Reset**: Added tactile individual parameter reset buttons (`↺`) to `mobile/src/screens/PluginScreen.tsx` restoring calibrated defaults.

## [v3.16.0] - 2026-11-08
### Added
- **Fine-Grained Parameter Metadata & Polarity Badging**: Added `IsBipolar`, `SmoothingMs`, `CanAutomate`, and `IsReadOnly` fields to `ParamMetadata` with helper methods `ClampValue` and `ResetToDefault` in `pkg/vst/scanner.go`.
- **Plugin Inspector Double-Click & Single Parameter Reset**: Added individual parameter reset buttons (`↺`) and double-click reset directly on parameter faders in Master Console (`pkg/ux/dashboard/ui.go`) and mobile remote (`pkg/ux/dashboard/remote.go`).
- **Visual Polarity & Slew Rate Indicators**: Added visual `± Bipolar` / `+ Uni` and `~Smoothing` pills on each parameter card in the Master Console.

## [v3.15.0] - 2026-11-08
### Added
- **Unified Master Console Preset Snapshot Banks & Continuous Morphing**: Fully integrated snapshot bank slot buttons (Slot A, Slot B, Slot C, Slot D) with visual active indicators and a continuous A ⟷ B morph slider into the Master Console Sound Design section in `pkg/ux/dashboard/ui.go`.
- **Dynamic Cross-Parameter State Morphing**: Implemented real-time parameter interpolation logic (`morphBankParameters`) crossfading between Slot A and Slot B with live percentage readout and DAW automation dispatch.

## [v3.14.0] - 2026-11-08
### Added
- **Mobile Touch Remote Fine-Nudge Controls**: Added tactile -0.05 and +0.05 step nudging buttons directly inside `mobile/src/screens/PluginScreen.tsx` for precise touch modulation without slider jumping.
- **Synchronized Mobile & Web Remote Stepping**: Unified stepping behavior across React Native and Web `/remote` interfaces.

## [v3.13.0] - 2026-11-08
### Added
- **Bidirectional Parameter Curve Conversion & Snapping**: Implemented `NormalizedToPhysical`, `PhysicalToNormalized`, and `SnapToStep` methods on `ParamMetadata` in `pkg/vst/scanner.go` supporting Logarithmic, Decibel, Sigmoidal S-Curve, and Stepped snapping.
- **Enhanced Curve Visualization**: Added distinct mathematical curve icons (📐 logarithmic, 🔊 decibel, 〰️ scurve, 📈 linear) and interactive badges in the Master Console Plugin Inspector (`pkg/ux/dashboard/ui.go`).
- **Comprehensive Curve Test Suite**: Added `TestParamMetadata_CurveConversionsAndSnapping` in `pkg/vst/scanner_test.go` verifying round-trip fidelity and boundary clamping.

## [v3.12.0] - 2026-11-08
### Added
- **VST3 Parameter Modulation Routing & Automation Engine**: Implemented `SetParamModulation` and `GetParamModulation` in `pkg/vst/scanner.go` supporting LFO 1/2, Envelope 1/2, Velocity, and Aftertouch modulation sources with bipolar depth scaling (-100% to +100%).
- **MCP Modulation Protocol Tools**: Registered `superdaw_set_plugin_param_mod` and `superdaw_get_plugin_param_mod` MCP tools for programmatic AI modulation patching.
- **Enhanced Master Console & Mobile Inspector Controls**: Integrated interactive modulation source dropdowns and bipolar depth sliders directly beneath each parameter card on the Master Console (`pkg/ux/dashboard/ui.go`) and mobile remote (`pkg/ux/dashboard/remote.go`).

## [v3.11.0] - 2026-11-08
### Added
- **Universal Link Synchronization & Studio Clock**: Expanded `LinkBridge` in `pkg/engine/link.go` with synchronized tempo ramping, quantization phase alignment, beat calculation, and peer monitoring.
- **MCP Link Protocol Tools**: Registered `superdaw_link_sync` and `superdaw_link_status` in protocol schemas and MCP message dispatch loop.
- **Master Console Universal Link Clock HUD**: Integrated real-time beat counter, 4/4 bar phase readout, tempo pulse LED, and bidirectional tempo sync into `pkg/ux/dashboard/ui.go`.

## [v3.10.0] - 2026-11-08
### Added
- **Desktop System Tray Controller (`scripts/superdaw_tray.py`)**: Implemented status inspection, port monitoring (HTTP 8081, OSC 12001, TCP 12002), and graceful shutdown integration via `/api/quit`.
- **Studio Health Diagnostic Fix (`scripts/studio_health.py`)**: Fixed `get_studio_status` integration to properly report active DAW connections and transport statuses.

## [v3.9.0] - 2026-11-07
### Added
- **Unified Master Console Preset Snapshot Banks & Continuous Morphing**: Added snapshot slot buttons (Slot A, Slot B, Slot C, Slot D) and continuous parameter interpolation morph slider in `pkg/ux/dashboard/ui.go`.
- **Touch Mobile Remote Preset Morphing Integration**: Fully wired React Native `mobile/src/screens/PluginScreen.tsx` with snapshot slots A/B/C/D, continuous morph slider, and tactile step buttons.
- **Robust Stdio Mode Detection**: Added command-line flag awareness (`--headless`/`--daemon`) in `cmd/superdaw/main.go` to support automated testing while guaranteeing background server persistence.

## [v3.8.0] - 2026-11-07
### Added
- **Bidirectional Mathematical Curve Engine**: Implemented `NormalizedToPhysical` and `PhysicalToNormalized` across Logarithmic, Decibel, and S-Curves.
- **Preset State Snapshots Engine**: Added `PresetManager` with snapshot bank slots (A, B, C, D) and continuous state morphing.

## [v3.7.0] - 2026-11-07
### Added
- **Consolidated Unified Dashboard Page**: Merged separate subpages into a high-visibility, single responsive command console with priority-ranked cards and tooltips.

## [v3.6.0] - 2026-11-06
### Added
- **Human-Readable Parameter Readout & Display Value Formatting**: Added `FormatDisplayValue` in `pkg/vst/scanner.go` formatting raw parameter floats into musical frequencies ("kHz/Hz"), decibel gains ("dB"), percentages, envelope time units ("ms/s"), and waveform shape names.
- **Dynamic Display Readout & MIDI Learn in Plugin Inspector**: Live formatted value readouts next to parameter inputs, interactive MIDI Learn simulation buttons for hardware CC controller mapping, and tempo-synced musical division pickers (1/4, 1/8d, 1/16, etc.).

## [v3.5.0] - 2026-11-06
### Added
- **Touch Mobile Remote VST3 Touch Inspector**: Added touch-friendly plugin selector, macro buttons (Brighten, Warmth, Space Out, Punch), and live parameter faders on the `/remote` endpoint (`pkg/ux/dashboard/remote.go`).
- **React Native Mobile Plugin Inspector Screen**: Implemented `mobile/src/screens/PluginScreen.tsx` with VST3 parameter modulation sliders, macro buttons, and wired `setPluginParam` in `mobile/src/hooks/useMcp.ts` and `mobile/App.tsx`.
- **Daemon Background Persistence**: Refined daemon standard input handling to prevent premature exit on EOF and sustain background HTTP, OSC, and TCP gateway operations.

## [v3.4.0] - 2026-11-06
### Added
- **Enhanced VST3 Parameter Mapping Accuracy**: Added logarithmic, decibel, and linear response curve classifications and precision step resolutions (`Step`, `Curve`) across synths, dynamics processors (compressors, limiters), and filters.
- **Plugin Inspector Sound Design & State Tools**: Added A/B Comparison state toggling (storing and toggling parameter snapshots A vs B), controlled musical parameter randomization (`±25%` safe margin), and factory default reset.
- **Dynamic Step & Curve Labels**: Parameter sliders now dynamically adapt their step resolution and display parameter curve types (e.g. logarithmic frequency, dB gain) alongside unit badges.

## [v3.3.0] - 2026-11-06
### Added
- **Refined VST3 Discovery & Sound Design Macro Controls**: Expanded VST3 heuristic parameter generation with multi-oscillator parameters (Osc 1 Waveform, Osc 1 Octave, Osc 2 Detune, Sub Osc Level) and binary signature heuristics.
- **Interactive Macro Knobs in Plugin Inspector**: Added real-time sound design macro buttons (✨ Brighten, 🔥 Warmth, 🌌 Space Out, 🥊 Snappy / Punch) connected to the active plugin parameter bus.
- **Granular Category Filtering & Bidirectional Synchronization**: Filter parameter controls by functional category (Filter/Tone, Envelopes, Mod/LFO, FX/Mix, Master) with live search and slider-input sync.

## [v3.2.0] - 2026-11-06
### Added
- **Consolidated Master Studio Console**: Redesigned the entire dashboard into a single, unified responsive control surface organized by high-value functional domains.
- **Deep VST3 Parameter Discovery**: Implemented moduleinfo.json parsing, binary header probing heuristics, preset enumeration, and calibrated parameter ranges.
- **Categorized Parameter Inspector UX**: Added functional group filter tabs (Filter/Tone, Envelopes, Mod/LFO, FX/Mix, Master), instant search bar, and bidirectional numeric input sync with parameter sliders.
- **Synchronous Plugin Query API**: Added `/api/plugins` endpoint supporting direct querying of all plugins, single plugin parameter sets, and triggerable deep scans (`?deep=true`).
- **Graceful Server Shutdown & Process Control**: Added `/api/quit` endpoint and dashboard button to shut down background servers, TCP gateways, and OSC bridges cleanly.
- **Interactive VST3 Control Surface**: Dynamic parameter sliders with real-time numeric readouts, unit labels, and preset selector wired directly to DAW parameter automation.
- **Comprehensive Tooltip System**: Added contextual tooltip descriptions across all console controls, transport buttons, patching fields, and generative parameters.

### Fixed
- Fixed compilation failures in `pkg/daw/logic.go` and `pkg/daw/protools.go` caused by duplicate method definitions (`SendCC`, `SetPluginParameter`) and redundant imports.
- Archived conflicting root-level `test_*.go` scripts into `archive/test_scripts.tar.gz` to restore clean Go workspace testing.
- Resolved git merge conflict markers in `TODO.md`.

## [v3.1.0] - 2026-06-17
### Added
- Initial VST3 heuristic parameter discovery and basic Plugin Inspector module.
- Ableton Live 10 Standard instrument mapping and deferred loading.
- Submodule audit and clean consolidation into native core drivers.

## [v3.0.0] - 2026-04-12
### Added
- Multi-instance connection manager and bidirectional OSC telemetry.
- TCP JSON-RPC Gateway on port 12002.
