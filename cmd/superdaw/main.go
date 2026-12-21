package main

import (
	"bufio"
	"net/http"

	"encoding/json"
	"fmt"
	"io"
	"net"
	_ "net/http/pprof"
	"os"
	"runtime"
	"strings"

	"github.com/hypebeast/go-osc/osc"
	"github.com/robertpelloni/superdaw-mcp/pkg/daw"
	"github.com/robertpelloni/superdaw-mcp/pkg/engine"
	"github.com/robertpelloni/superdaw-mcp/pkg/mcp"
	"github.com/robertpelloni/superdaw-mcp/pkg/ux/dashboard"
	"github.com/robertpelloni/superdaw-mcp/pkg/vst"
	"sync"
	"time"
)

var stdoutMu sync.Mutex

func main() {
	// Start pprof server for profiling latency bottlenecks
	go func() {
		http.ListenAndServe("localhost:6060", nil)
	}()
	reader := bufio.NewReader(os.Stdin)
	scanner := vst.NewScanner("vst_cache.json")

	dash, dashMux := dashboard.StartDashboard(8081, scanner)
	dashboard.RegisterMobileRemote(dashMux)

	router := daw.NewAudioRouter("127.0.0.1", 12000)
	genImporter := engine.NewGenerativeImporter()
	link := engine.NewLinkBridge()

	manager := daw.NewConnectionManager()

	// Register default instances
	manager.RegisterWithRoom("ableton", daw.NewAbletonDriver("127.0.0.1", 11000, 11001), "default")
	manager.RegisterWithRoom("reaper", daw.NewReaperDriver("127.0.0.1", 8000, 8080), "default")
	manager.RegisterWithRoom("ardour", daw.NewArdourDriver("127.0.0.1", 3819), "default")
	manager.RegisterWithRoom("bitwig", daw.NewBitwigDriver("127.0.0.1", 8181), "default")
	manager.RegisterWithRoom("flstudio", daw.NewFLStudioDriver("127.0.0.1", 9000), "default")
	manager.RegisterWithRoom("logic", daw.NewLogicProDriver("127.0.0.1", 12100, 12101), "default")
	manager.RegisterWithRoom("cubase", daw.NewCubaseDriver("127.0.0.1", 7001), "default")
	manager.RegisterWithRoom("protools", daw.NewProToolsDriver("127.0.0.1", 7002), "default")

	manager.SetDefault("ableton")

	for id, drv := range manager.GetAll() {
		instanceID := id
		drv.SetNotifyHandler(func(method string, params interface{}) {
			notif := map[string]interface{}{
				"jsonrpc": "2.0",
				"method":  method,
				"params":  params,
			}
			writeResponseRaw(notif)

			// Collaborative updates use the room assigned to the driver
			info, _ := manager.GetInfo(instanceID)
			roomID := info.RoomID

			if method == "superdaw/arrangement_update" {
				if p, ok := params.(map[string]interface{}); ok {
					if arr, ok := p["arrangement"].(string); ok {
						dash.UpdateArrangement(roomID, instanceID, arr)
					}
				}
			}

			jobs := genImporter.GetJobs()
			jList := make([]interface{}, len(jobs))
			for i, j := range jobs {
				jList[i] = j
			}
			dash.UpdateJobs(roomID, jList)
		})
	}

	go func() {
		disp := osc.NewStandardDispatcher()
		handler := func(m *osc.Message) {
			parts := strings.Split(m.Address, "/")
			if len(parts) < 4 {
				return
			}
			instanceID := parts[2]
			cmd := parts[3]
			driver, err := manager.Get(instanceID)
			if err != nil {
				return
			}
			switch cmd {
			case "transport":
				if len(m.Arguments) > 0 {
					p, _ := m.Arguments[0].(int32)
					driver.SetTransportState(p == 1, link.GetTempo()) // was hardcoded 120.0 (fixed 2026-12-03)
				}
			case "volume":
				if len(m.Arguments) > 1 {
					id, _ := m.Arguments[0].(string)
					vol, _ := m.Arguments[1].(float32)
					driver.SetTrackVolume(id, vol)
				}
			case "pan":
				if len(m.Arguments) > 1 {
					id, _ := m.Arguments[0].(string)
					p, _ := m.Arguments[1].(float32)
					driver.SetTrackPan(id, p)
				}
			case "track_create":
				if len(m.Arguments) > 1 {
					name, _ := m.Arguments[0].(string)
					t, _ := m.Arguments[1].(string)
					driver.CreateTrack(name, t)
				}
			}
		}
		disp.AddMsgHandler("/superdaw/*/transport", handler)
		disp.AddMsgHandler("/superdaw/*/volume", handler)
		disp.AddMsgHandler("/superdaw/*/pan", handler)
		disp.AddMsgHandler("/superdaw/*/track_create", handler)
		disp.AddMsgHandler("/superdaw/transport/play", func(m *osc.Message) {
			if len(m.Arguments) > 0 {
				p, _ := m.Arguments[0].(int32)
				if drv, err := manager.Get(""); err == nil {
					drv.SetTransportState(p == 1, link.GetTempo()) // was hardcoded 120.0 (fixed 2026-12-03)
				}
			}
		})
		server := &osc.Server{Addr: "0.0.0.0:12001", Dispatcher: disp}
		server.ListenAndServe()
	}()

	vstDirs := []string{}
	if runtime.GOOS == "darwin" {
		vstDirs = append(vstDirs, "/Library/Audio/Plug-Ins/VST3")
	} else if runtime.GOOS == "windows" {
		vstDirs = append(vstDirs, `C:\Program Files\Common Files\VST3`)
	} else {
		vstDirs = append(vstDirs, "/usr/lib/vst3", "/usr/local/lib/vst3")
	}
	scanner.ScanDirectories(vstDirs)

	// TCP MCP Gateway (Remote SDK Access)
	activeConnections := make(map[net.Conn]bool)
	var connMutex sync.Mutex

	// Goroutine to periodically push state syncs down to all TCP clients
	go func() {
		for {
			time.Sleep(1 * time.Second)
			if engine.GlobalStudioSession == nil {
				continue
			}

			// Normally we fetch this directly from DAW drivers, but for stub we push simple heartbeat state
			statePayload := map[string]interface{}{
				"jsonrpc": "2.0",
				"method":  "superdaw_state_update",
				"params":  map[string]interface{}{"playing": false, "bpm": 145},
			}
			data, _ := json.Marshal(statePayload)

			connMutex.Lock()
			for conn := range activeConnections {
				conn.Write(append(data, '\n'))
			}
			connMutex.Unlock()
		}
	}()

	go func() {
		ln, err := net.Listen("tcp", "127.0.0.1:12002")
		if err != nil {
			fmt.Fprintf(os.Stderr, "TCP Gateway failed: %v\n", err)
			return
		}

		for {
			conn, err := ln.Accept()
			if err != nil {
				continue
			}

			connMutex.Lock()
			activeConnections[conn] = true
			connMutex.Unlock()

			go func(c net.Conn) {
				defer func() {
					connMutex.Lock()
					delete(activeConnections, c)
					connMutex.Unlock()
					c.Close()
				}()
				tcpScanner := bufio.NewScanner(c)
				for tcpScanner.Scan() {
					line := tcpScanner.Text()
					var req mcp.JSONRPCRequest
					if err := json.Unmarshal([]byte(line), &req); err != nil {
						continue
					}

					if req.Method == "tools/call" {
						var params struct {
							Name      string                 `json:"name"`
							Arguments map[string]interface{} `json:"arguments"`
						}
						json.Unmarshal(req.Params, &params)
						res := handleToolCall(params.Name, params.Arguments, manager, scanner, dash, genImporter, link, router)

						resp := mcp.JSONRPCResponse{
							JSONRPC: "2.0",
							ID:      req.ID,
							Result:  map[string]interface{}{"content": []interface{}{map[string]interface{}{"type": "text", "text": fmt.Sprintf("%v", res)}}},
						}
						data, _ := json.Marshal(resp)
						c.Write(append(data, '\n'))
					}
				}
			}(conn)
		}
	}()

	go func() {
		for cmd := range dashboard.CommandBus {
			handleToolCallWithRoom(cmd.RoomID, cmd.Name, cmd.Arguments, manager, scanner, dash, genImporter, link, router)
		}
	}()

	if drv, err := manager.Get("bitwig"); err == nil {
		go func() {
			if err := drv.Connect("127.0.0.1:8181"); err != nil {
				fmt.Fprintf(os.Stderr, "Failed to connect to Bitwig: %v\n", err)
			}
		}()
	}

	version := "3.2.0"
	versionData, err := os.ReadFile("VERSION.md")
	if err == nil {
		version = strings.TrimSpace(string(versionData))
	}

	for {
		line, err := reader.ReadString('\n')
		if err != nil {
			// In stdio MCP mode, EOF indicates parent process closed standard input
			// Check if standard input was connected to a pipe or closed by client
			if err == io.EOF {
				// If launched with --headless or detached daemon flag, block to keep HTTP/OSC running
				for _, arg := range os.Args {
					if arg == "--headless" || arg == "--daemon" {
						select {}
					}
				}
				return
			}
			continue
		}
		var req mcp.JSONRPCRequest
		if err := json.Unmarshal([]byte(line), &req); err != nil {
			continue
		}
		if req.Method == "initialize" {
			res := mcp.JSONRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result: map[string]interface{}{
					"protocolVersion": "2024-11-05",
					"capabilities":    map[string]interface{}{"tools": map[string]interface{}{"listChanged": true}},
					"serverInfo":      map[string]interface{}{"name": "SuperDAW-MCP", "version": version},
				},
			}
			writeResponse(res)
		} else if req.Method == "tools/list" {
			res := mcp.JSONRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result:  mcp.GenerateManifest(),
			}
			writeResponse(res)
		} else if req.Method == "tools/call" {
			var params struct {
				Name      string                 `json:"name"`
				Arguments map[string]interface{} `json:"arguments"`
			}
			if err := json.Unmarshal(req.Params, &params); err != nil {
				sendError(req.ID, -32602, "Invalid params")
				continue
			}
			// MCP standard tools default to "default" room
			result := handleToolCallWithRoom("default", params.Name, params.Arguments, manager, scanner, dash, genImporter, link, router)
			var content []interface{}
			if text, ok := result.(string); ok {
				content = append(content, map[string]interface{}{"type": "text", "text": text})
			} else {
				jsonRes, _ := json.Marshal(result)
				content = append(content, map[string]interface{}{"type": "text", "text": string(jsonRes)})
			}
			res := mcp.JSONRPCResponse{
				JSONRPC: "2.0",
				ID:      req.ID,
				Result:  map[string]interface{}{"content": content},
			}
			writeResponse(res)
		}
	}
}

func writeResponse(res mcp.JSONRPCResponse) { writeResponseRaw(res) }
func writeResponseRaw(res interface{}) {
	stdoutMu.Lock()
	defer stdoutMu.Unlock()
	out, _ := json.Marshal(res)
	os.Stdout.Write(append(out, '\n'))
}
func sendError(id interface{}, code int, message string) {
	res := mcp.JSONRPCResponse{
		JSONRPC: "2.0",
		ID:      id,
		Error:   &mcp.RPCError{Code: code, Message: message},
	}
	writeResponse(res)
}

func handleToolCall(name string, args map[string]interface{}, manager *daw.ConnectionManager, scanner *vst.Scanner, dash *dashboard.DashboardState, genImporter *engine.GenerativeImporter, link *engine.LinkBridge, router *daw.AudioRouter) interface{} {
	return handleToolCallWithRoom("default", name, args, manager, scanner, dash, genImporter, link, router)
}

func handleToolCallWithRoom(roomID string, name string, args map[string]interface{}, manager *daw.ConnectionManager, scanner *vst.Scanner, dash *dashboard.DashboardState, genImporter *engine.GenerativeImporter, link *engine.LinkBridge, router *daw.AudioRouter) interface{} {
	instanceID := ""
	if id, ok := args["daw"].(string); ok {
		instanceID = id
	}

	// If roomID is explicitly provided in arguments, prioritize it
	if r, ok := args["room_id"].(string); ok {
		roomID = r
	}

	driver, err := manager.Get(instanceID)
	if err != nil {
		return err.Error()
	}

	// Dynamic-schema (DSL) tools: any superdaw_dsl_* name maps to bridge command
	// "dsl_<rest>" and dispatches through the connected DAW's extension channel.
	// The driver's own confirmation string is returned VERBATIM (REAPER: "Dispatched
	// to REAPER Bridge: <cmd>", Ableton: "Sent to Ableton Live") — the integration
	// tests assert on those exact strings, so do not wrap or replace them.
	// (Before this existed, DSL calls fell through to a silent "Success" no-op.)
	if strings.HasPrefix(name, "superdaw_dsl_") {
		res, err := driver.ExecuteCustomCommand(strings.TrimPrefix(name, "superdaw_"), args)
		if err != nil {
			return err.Error()
		}
		return res
	}

	var result interface{}
	switch name {
	case "superdaw_set_mixer":
		id, _ := args["track_id"].(string)
		vol, _ := args["volume"].(float64)
		if derr := driver.SetTrackVolume(id, float32(vol)); derr != nil {
			result = fmt.Sprintf("Mixer error: %v", derr)
		} else {
			panVal := 0.0
			if p, ok := args["pan"].(float64); ok {
				if perr := driver.SetTrackPan(id, float32(p)); perr != nil {
					result = fmt.Sprintf("Mixer error: %v", perr)
				} else {
					panVal = p
					result = fmt.Sprintf("Set track %s volume=%v pan=%v", id, vol, panVal)
				}
			} else {
				result = fmt.Sprintf("Set track %s volume=%v pan=%v", id, vol, panVal)
			}
		}
	case "superdaw_set_instrument":
		id, _ := args["track_id"].(string)
		inst, _ := args["instrument"].(string)
		if derr := driver.SetTrackInstrument(id, inst); derr != nil {
			result = fmt.Sprintf("Instrument error: %v", derr)
		} else {
			result = fmt.Sprintf("Loaded %s on track %s", inst, id)
		}
	case "superdaw_write_midi":
		id, _ := args["track_id"].(string)
		clipIdx := 0
		if idx, ok := args["clip_index"].(float64); ok {
			clipIdx = int(idx)
		}
		notesJSON, _ := json.Marshal(args["notes"])
		var notes []daw.MIDINote
		json.Unmarshal(notesJSON, &notes)
		if derr := driver.WriteMIDIClip(id, clipIdx, notes); derr != nil {
			result = fmt.Sprintf("Write MIDI error: %v", derr)
		} else {
			result = fmt.Sprintf("Wrote %d notes to clip %d on track %s", len(notes), clipIdx, id)
		}
	case "superdaw_create_track":
		n, _ := args["name"].(string)
		t, _ := args["type"].(string)
		if _, derr := driver.CreateTrack(n, t); derr != nil {
			result = fmt.Sprintf("Create track error: %v", derr)
		} else {
			result = fmt.Sprintf("Created track: %s (%s)", n, t)
		}
	case "superdaw_generate_euclidean":
		id, _ := args["track_id"].(string)
		hits, _ := args["hits"].(float64)
		steps, _ := args["steps"].(float64)
		pitch, _ := args["pitch"].(float64)
		if pitch == 0 {
			pitch = 60
		}
		velocity := 100
		if v, ok := args["velocity"].(float64); ok {
			velocity = int(v)
		}
		rotation := 0
		if r, ok := args["rotation"].(float64); ok {
			rotation = int(r)
		}
		length := float32(4.0)
		if l, ok := args["length"].(float64); ok {
			length = float32(l)
		}
		notes := engine.GenerateEuclidean(int(hits), int(steps), int(pitch), velocity, rotation, length)
		if derr := driver.WriteMIDIClip(id, 0, notes); derr != nil {
			result = fmt.Sprintf("Write MIDI error: %v", derr)
		} else {
			result = fmt.Sprintf("Generated %d/%d Euclidean rhythm on track %s", int(hits), int(steps), id)
		}
	case "superdaw_transport_control":
		p, _ := args["playing"].(bool)
		b, ok := args["bpm"].(float64)
		if !ok {
			b = link.GetTempo()
		} // was 120.0: a stop call without bpm stomped Live tempo to 120 (fixed 2026-12-03)
		if derr := driver.SetTransportState(p, b); derr != nil {
			result = fmt.Sprintf("Transport error: %v", derr)
		} else {
			dash.UpdateDAW(roomID, instanceID, p, b)
			link.Sync(p, b)
			manager.CacheTransportState(manager.ResolveID(instanceID), p, b)
			msg := "Transport: Play"
			if !p {
				msg = "Transport: Stop"
			}
			dash.AddEvent(roomID, msg)
			result = fmt.Sprintf("%s @ %.2f BPM", msg, b)
		}
	case "superdaw_get_tracks":
		tracks, _ := driver.GetTracks()
		result = tracks
	case "superdaw_get_transport_state":
		if s, ok := manager.GetCachedTransportState(manager.ResolveID(instanceID)); ok {
			result = map[string]interface{}{"playing": s.Playing, "bpm": s.BPM}
		} else {
			p, b, _ := driver.GetTransportState()
			result = map[string]interface{}{"playing": p, "bpm": b}
		}
	case "superdaw_list_clips":
		id, _ := args["track_id"].(string)
		result, _ = driver.ListClips(id)
	case "superdaw_delete_clip":
		id, _ := args["track_id"].(string)
		idx, _ := args["clip_idx"].(float64)
		if derr := driver.DeleteClip(id, int(idx)); derr != nil {
			result = fmt.Sprintf("Delete clip error: %v", derr)
		} else {
			result = fmt.Sprintf("Deleted clip %d on track %s", int(idx), id)
		}
	case "superdaw_list_plugins":
		result = scanner.ListPlugins()
	case "superdaw_get_plugin_params":
		name, _ := args["plugin_name"].(string)
		result, _ = scanner.GetPluginMetadata(name)
	case "superdaw_set_plugin_param_mod":
		pName, _ := args["plugin_name"].(string)
		idx, _ := args["param_index"].(float64)
		src, _ := args["source"].(string)
		depth, _ := args["depth"].(float64)
		err := scanner.SetParamModulation(pName, int(idx), src, float32(depth))
		if err != nil {
			result = fmt.Sprintf("Error setting modulation: %v", err)
		} else {
			result = fmt.Sprintf("Assigned mod %s (depth %.2f) to param %d on %s", src, depth, int(idx), pName)
		}
	case "superdaw_get_plugin_param_mod":
		pName, _ := args["plugin_name"].(string)
		idx, _ := args["param_index"].(float64)
		mod, err := scanner.GetParamModulation(pName, int(idx))
		if err != nil {
			result = fmt.Sprintf("Error getting modulation: %v", err)
		} else {
			result = mod
		}
	case "superdaw_set_plugin_parameter":
		pName, _ := args["plugin_name"].(string)
		paramName, _ := args["parameter_name"].(string)
		val, _ := args["value"].(float64)
		trackID, _ := args["track_id"].(string)
		meta, ok := scanner.GetPluginMetadata(pName)
		if !ok {
			result = "Plugin not found."
		} else {
			idx := -1
			for _, pm := range meta.Parameters {
				if strings.EqualFold(pm.Name, paramName) {
					idx = pm.Index
					break
				}
			}
			if idx == -1 {
				result = "Parameter not found."
			} else {
				if derr := driver.SetPluginParameter(trackID, pName, idx, float32(val)); derr != nil {
				result = fmt.Sprintf("Set parameter error: %v", derr)
			} else {
				result = fmt.Sprintf("Set %s:%s to %f", pName, paramName, val)
			}
			}
		}
	case "superdaw_send_cc":
		id, _ := args["track_id"].(string)
		ctrl, _ := args["controller"].(float64)
		val, _ := args["value"].(float64)
		if derr := driver.SendCC(id, int(ctrl), int(val)); derr != nil {
			result = fmt.Sprintf("Send CC error: %v", derr)
		} else {
			result = fmt.Sprintf("Sent CC %d:%d to track %s", int(ctrl), int(val), id)
		}
	case "superdaw_fire_scene":
		if res, err := driver.ExecuteCustomCommand("fire_scene", args); err != nil {
			result = fmt.Sprintf("Fire scene error: %v", err)
		} else {
			result = res
		}
	case "superdaw_separate_stems":
		in, _ := args["input_path"].(string)
		out, _ := args["output_dir"].(string)
		stems, ok := args["stems"].(float64)
		if !ok {
			stems = 4
		}
		if r, err := engine.SeparateStems(in, out, int(stems)); err != nil {
			result = err.Error()
		} else {
			result = r
		}
	case "superdaw_custom_command":
		cmd, _ := args["command"].(string)
		cargs, _ := args["args"].(map[string]interface{})
		if res, err := driver.ExecuteCustomCommand(cmd, cargs); err != nil {
			result = fmt.Sprintf("Custom command error: %v", err)
		} else {
			result = res
		}
	case "superdaw_patch_audio":
		srcDaw, _ := args["source_daw"].(string)
		srcTrack, _ := args["source_track"].(string)
		dstDaw, _ := args["dest_daw"].(string)
		dstTrack, _ := args["dest_track"].(string)
		router.Patch(srcDaw, srcTrack, dstDaw, dstTrack)
		dash.AddPatch(roomID, dashboard.AudioPatch{SourceDAW: srcDaw, SourceTrack: srcTrack, DestDAW: dstDaw, DestTrack: dstTrack})
		dash.AddEvent(roomID, fmt.Sprintf("Patched %s:%s to %s:%s", srcDaw, srcTrack, dstDaw, dstTrack))
		result = fmt.Sprintf("Patched %s:%s to %s:%s", srcDaw, srcTrack, dstDaw, dstTrack)
	case "superdaw_unpatch_audio":
		srcDaw, _ := args["source_daw"].(string)
		srcTrack, _ := args["source_track"].(string)
		dstDaw, _ := args["dest_daw"].(string)
		dstTrack, _ := args["dest_track"].(string)
		router.Unpatch(srcDaw, srcTrack, dstDaw, dstTrack)
		dash.RemovePatch(roomID, dashboard.AudioPatch{SourceDAW: srcDaw, SourceTrack: srcTrack, DestDAW: dstDaw, DestTrack: dstTrack})
		dash.AddEvent(roomID, fmt.Sprintf("Unpatched %s:%s", srcDaw, srcTrack))
		result = fmt.Sprintf("Unpatched %s:%s", srcDaw, srcTrack)
	case "superdaw_import_generative":
		prompt, _ := args["prompt"].(string)
		target, _ := args["target_daw"].(string)
		result, _ = genImporter.ImportStems(prompt, target)
	case "superdaw_list_generative_jobs":
		result = genImporter.GetJobs()
	case "superdaw_save_session":
		fname, _ := args["filename"].(string)
		if fname == "" {
			fname = "studio_session.json"
		}
		data, merr := json.Marshal(dash.GetState(roomID))
		if merr != nil {
			result = fmt.Sprintf("Save error: %v", merr)
		} else if werr := os.WriteFile(fname, data, 0644); werr != nil {
			result = fmt.Sprintf("Save error: %v", werr)
		} else {
			result = "Session saved."
		}
	case "superdaw_load_session":
		fname, _ := args["filename"].(string)
		if fname == "" {
			fname = "studio_session.json"
		}
		data, rerr := os.ReadFile(fname)
		if rerr != nil {
			result = fmt.Sprintf("Load error: %v", rerr)
		} else {
			var state dashboard.RoomData
			if uerr := json.Unmarshal(data, &state); uerr != nil {
				result = fmt.Sprintf("Load error: %v", uerr)
			} else {
				dash.SetState(roomID, state)
				result = "Session loaded."
			}
		}
	case "superdaw_generate_music":
		style, _ := args["style"].(string)
		bars, _ := args["bars"].(float64)
		trackID, _ := args["track_id"].(string)
		notes := engine.GenerateMusic(style, int(bars))
		if derr := driver.WriteMIDIClip(trackID, 0, notes); derr != nil {
			result = fmt.Sprintf("Write MIDI error: %v", derr)
		} else {
			result = fmt.Sprintf("Generated %d bars of %s music.", int(bars), style)
		}
	case "superdaw_link_sync":
		play, _ := args["playing"].(bool)
		bpm, _ := args["bpm"].(float64)
		if bpm <= 0 {
			bpm = 120.0
		}
		link.Sync(play, bpm)
		result = link.GetStatus()
	case "superdaw_link_status":
		result = link.GetStatus()

	// --- v3.29.0: wire advertised-but-unimplemented tools to their real backends.
	// These six names were present in the MCP manifest but had no switch case, so
	// every call fell through to `default` and returned "Unknown tool" — a
	// manifest/dispatcher mismatch that broke the advertised client contract. Each
	// now dispatches to its existing engine/vst backend (reasoning sidecar, studio
	// session, preset translator, scanner.DeepScan).
	case "superdaw_translate_preset":
		presetJSON, _ := args["preset_json"].(string)
		targetFormat, _ := args["target_format"].(string)
		var src vst.Preset
		if err := json.Unmarshal([]byte(presetJSON), &src); err != nil {
			result = fmt.Sprintf("Invalid preset_json: %v", err)
		} else if translated, terr := vst.TranslatePreset(src, targetFormat); terr != nil {
			result = fmt.Sprintf("Translate error: %v", terr)
		} else {
			result = translated.DumpJSON()
		}
	case "superdaw_analyze_project":
		stateDump, _ := args["state_dump"].(string)
		result = engine.GlobalReasoningSidecar.AnalyzeProjectState(stateDump)
	case "superdaw_get_suggestions":
		result = engine.GlobalReasoningSidecar.GetSuggestions()
	case "superdaw_session_join":
		userID, _ := args["user_id"].(string)
		uname, _ := args["name"].(string)
		role, _ := args["role"].(string)
		if role == "" {
			role = "member"
		}
		engine.GlobalStudioSession.Join(userID, uname, role)
		result = fmt.Sprintf("User %s joined session %s as %s", uname, engine.GlobalStudioSession.SessionID, role)
	case "superdaw_session_sync":
		result = string(engine.GlobalStudioSession.GetSessionDump())
	case "superdaw_vst_deep_scan":
		pluginName, _ := args["plugin_name"].(string)
		if meta, derr := scanner.DeepScan(pluginName); derr != nil {
			result = fmt.Sprintf("Deep scan error: %v", derr)
		} else {
			result = meta
		}
	default:
		// Fail honest: an unrecognized tool must never silently report success.
		// The pre-fix fallback `result = "Success"` hid exactly this gap (the
		// unimplemented superdaw_dsl_track_create returned fake success for weeks).
		result = fmt.Sprintf("Unknown tool: %s", name)
	}
	return result
}
