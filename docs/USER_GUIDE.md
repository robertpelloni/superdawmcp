# SuperDAW-MCP User Guide

Welcome to SuperDAW-MCP, the Universal DAW Control Protocol. This guide will help you set up the MCP server, connect it to your favorite Digital Audio Workstations (DAWs), and start automating your music production workflows using AI and natural language.

## 1. Introduction

SuperDAW-MCP acts as a universal bridge between Large Language Models (LLMs) and DAWs like Ableton Live, REAPER, Bitwig Studio, Logic Pro, and more. It translates high-level commands (e.g., "Create a bass track and add a compressor") into the specific API calls required by each DAW.

### Architecture Overview

- **Core Daemon:** A high-performance Go application that runs the MCP server.
- **Tool contract:** 34 static `superdaw_*` tools from `pkg/mcp/protocol.go` `GenerateManifest()` plus `superdaw_dsl_*` passthrough to each driver's `ExecuteCustomCommand`. `data/schemas/` holds third-party server descriptors for reference only and is not loaded at runtime.
- **DAW Agents:** Lightweight scripts (Lua, Python, Java) that run inside your DAW to execute commands received from the core daemon.

## 2. Installation and Setup

### Prerequisites
- Go 1.23 or higher
- Python 3.9+ (for some DAW agents)
- Supported DAW (Ableton Live 11/12, REAPER 6+, Bitwig Studio 5+, FL Studio 21+, Logic Pro, Cubase 13, Ardour 8)

### Building the Server
Clone the repository and build the core daemon:
```bash
git clone https://github.com/robertpelloni/superdaw-mcp.git
cd superdaw-mcp
make build
```

### Installing DAW Agents

**REAPER:**
Copy `pkg/agents/reaper/superdaw_bridge.lua` to your REAPER Scripts folder and run it within REAPER.

**Ableton Live:**
Copy `pkg/agents/ableton/SuperDAW` to your Ableton MIDI Remote Scripts folder. Select "SuperDAW" as a Control Surface in Ableton's Link/MIDI preferences.

**Bitwig Studio:**
Copy `pkg/agents/bitwig/SuperDAW.bwextension` to your Extensions folder.

## 3. Connecting the MCP Server

Configure your AI assistant (e.g., Claude Desktop, Cursor) to use the SuperDAW-MCP server. Add the following to your MCP configuration file:

```json
{
  "mcpServers": {
    "superdaw": {
      "command": "/path/to/superdaw-mcp/bin/superdaw-mcp",
      "args": []
    }
  }
}
```

## 4. Usage and Workflows

Once connected, your AI assistant has the 34-tool `superdaw_*` contract plus per-DAW `superdaw_dsl_*` custom commands.

### Example Natural Language Commands

- **Track Management:** "Create 4 new MIDI tracks and name them Kick, Snare, Bass, and Lead."
- **Mixing:** "Set the volume of the Bass track to -6dB and pan the Snare slightly to the left."
- **Transport:** "Set the project tempo to 128 BPM and start playing."
- **Generative:** "Generate a 4-bar Euclidean rhythm for the Kick track."
- **Routing:** "Route the output of the Lead track into the Reverb bus."

### Dynamic Tools Dispatch
Thanks to the dynamic schema system, specialized commands native to specific DAWs (e.g., triggering scenes in Ableton, executing custom actions in REAPER) are automatically parsed and routed via generic dispatch. You don't need to configure anything extra to use them!

## 5. User Interface: One UI, Themes & White-Label

The Master Console (`/`) and the mobile touch remote (`/remote`) share one design-token system, so themes behave identically on every surface. There is one interface: every section (transport, plugin inspector, mixer, routing, generative, arrangement, performance) is always visible, ordered by frequency of use.

### One UI (Dec 18 FINAL ruling: no mode toggle)
- No Parity/Super toggle exists. Advanced capabilities (audio routing matrix, generative AI + Euclidean, arrangement timeline, Studio Jam, Sound Design Macros) live on the same surface as the baseline, organized with sections and anchors — organizing is not hiding.
- Your theme choice is remembered between sessions; there is no view-mode choice to remember.

### Themes, skins & white-label branding
- The **theme switcher** (`⚡ SuperDAW` dropdown) re-skins the whole app live: `⚡ SuperDAW` (default neon), `🎹 Studio Light` (light, professional), `⬡ Flat Modern` (dark, distraction-free), and `🏷️ White-Label` (tenant demo).
- Theming runs on shared CSS variables (colors, accent, corner radius, font). **White-label** deployments swap only those variables — brand name, accent color, radius, font — so a tenant gets their own look with no code changes and no regressed features.
- The mobile remote uses the same tokens and theme switcher, so a theme selected on one surface applies to all.

## 6. Troubleshooting

- **Connection Issues:** Ensure the DAW agent is running and listening on the correct ports. Dashboard: `127.0.0.1:8081`. Daemon listen ports: OSC `0.0.0.0:12001`, TCP gateway `127.0.0.1:12002`, audio router `127.0.0.1:12000`. Per-DAW agent legs differ — e.g. Ableton Live OSC `127.0.0.1:11000/11001` (`NewAbletonDriver`), Logic `12100/12101`. If the console loads but a DAW doesn't respond, check that DAW's leg, not the daemon ports.
- **Missing Tools:** Call `tools/list` and confirm the 34 `superdaw_*` names from `pkg/mcp/protocol.go`; `superdaw_dsl_*` names route to the connected driver's `ExecuteCustomCommand`.
- **Latency:** SuperDAW is highly optimized (tool dispatch < 0.2ms). If you experience latency, check your system's audio buffer size or network routing.
