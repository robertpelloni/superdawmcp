package main

// Exhaustive MCP tool dispatch test (v3.28.0).
//
// Why this exists: the product's contract with every MCP client is the tool
// manifest + the return payload. A tool that silently returns nil (an unwired
// no-op), panics on unexpected args, is registered twice, or whose manifest
// schema diverges from what handleToolCall actually reads is a real
// client-facing bug. This test drives every registered tool through the real
// dispatch path with a recording stub driver and reports each return payload so
// schema/switch mismatches are visible. It fails on panics, duplicate
// registrations, and empty manifests; nil/void returns are reported for review.

import (
	"fmt"
	"os"
	"path/filepath"
	"testing"

	"github.com/robertpelloni/superdaw-mcp/pkg/daw"
	"github.com/robertpelloni/superdaw-mcp/pkg/engine"
	"github.com/robertpelloni/superdaw-mcp/pkg/mcp"
	"github.com/robertpelloni/superdaw-mcp/pkg/ux/dashboard"
	"github.com/robertpelloni/superdaw-mcp/pkg/vst"
)

// recStub is a recording DAWDriver: it satisfies every interface method with a
// valid zero-value and records the method name so we can confirm tools reach the
// driver layer instead of dying earlier in dispatch.
type recStub struct {
	calls []string
}

func (r *recStub) rec(name string) { r.calls = append(r.calls, name) }

func (r *recStub) GetType() string                                    { r.rec("GetType"); return "stub" }
func (r *recStub) Connect(endpoint string) error                       { r.rec("Connect"); return nil }
func (r *recStub) Disconnect() error                                   { r.rec("Disconnect"); return nil }
func (r *recStub) SetTransportState(playing bool, bpm float64) error   { r.rec("SetTransportState"); return nil }
func (r *recStub) GetTransportState() (bool, float64, error)           { r.rec("GetTransportState"); return false, 120.0, nil }
func (r *recStub) GetTracks() ([]daw.TrackConfig, error)               { r.rec("GetTracks"); return []daw.TrackConfig{}, nil }
func (r *recStub) CreateTrack(name, trackType string) (string, error)  { r.rec("CreateTrack"); return "t1", nil }
func (r *recStub) SetTrackVolume(trackID string, volume float32) error { r.rec("SetTrackVolume"); return nil }
func (r *recStub) SetTrackPan(trackID string, pan float32) error       { r.rec("SetTrackPan"); return nil }
func (r *recStub) SetTrackInstrument(trackID string, instrument string) error {
	r.rec("SetTrackInstrument")
	return nil
}
func (r *recStub) WriteMIDIClip(trackID string, clipIndex int, notes []daw.MIDINote) error {
	r.rec("WriteMIDIClip")
	return nil
}
func (r *recStub) ListClips(trackID string) ([]daw.ClipInfo, error) { r.rec("ListClips"); return []daw.ClipInfo{}, nil }
func (r *recStub) DeleteClip(trackID string, clipIndex int) error   { r.rec("DeleteClip"); return nil }
func (r *recStub) SetPluginParameter(trackID string, pluginID string, paramIndex int, value float32) error {
	r.rec("SetPluginParameter")
	return nil
}
func (r *recStub) SendCC(trackID string, controller int, value int) error { r.rec("SendCC"); return nil }
func (r *recStub) ExecuteCustomCommand(command string, args map[string]interface{}) (interface{}, error) {
	r.rec("ExecuteCustomCommand")
	return "stub-ok:" + command, nil
}
func (r *recStub) SetNotifyHandler(handler func(method string, params interface{})) {
	r.rec("SetNotifyHandler")
}

// placeholderFor returns a type-correct dummy value for a JSON-schema property.
// Numeric placeholders are always float64 to mirror how encoding/json decodes
// JSON-RPC numbers into map[string]interface{}, so the dispatch switch's
// `args["x"].(float64)` reads succeed exactly as they do in production.
func placeholderFor(prop interface{}) interface{} {
	m, _ := prop.(map[string]interface{})
	typ, _ := m["type"].(string)
	switch typ {
	case "string":
		return "test"
	case "number", "integer":
		return 1.0
	case "boolean":
		return true
	case "array":
		return []interface{}{}
	case "object":
		return map[string]interface{}{}
	default:
		return "test"
	}
}

// buildArgs fills every declared property (required + optional) with a typed
// placeholder so the dispatch switch exercises as many read paths as possible.
// Routing fields (`daw`, `room_id`) are deliberately left unset: they select
// which registered DAW instance handles the call, and the test registers a
// single default driver, so injecting a placeholder instance id would just
// produce a misleading "DAW instance not found" for every tool.
func buildArgs(t *mcp.Tool) map[string]interface{} {
	args := map[string]interface{}{}
	schema, _ := t.InputSchema.(map[string]interface{})
	props, _ := schema["properties"].(map[string]interface{})
	for field, prop := range props {
		if field == "daw" || field == "room_id" {
			continue
		}
		// Session save/load tools write/read a real file. Point `filename` at a
		// temp path so the smoke test never drops state dumps into the source tree.
		if field == "filename" {
			args[field] = filepath.Join(os.TempDir(), "superdaw_tooltest_session.json")
			continue
		}
		args[field] = placeholderFor(prop)
	}
	return args
}

func truncate(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return s[:n] + "..."
}

func TestAllMCPToolsDispatch(t *testing.T) {
	scanner := vst.NewScanner(t.TempDir() + "/vst_cache.json")
	dash, _ := dashboard.StartDashboard(0, scanner) // ephemeral port, avoids conflicts
	router := daw.NewAudioRouter("127.0.0.1", 12000)
	genImporter := engine.NewGenerativeImporter()
	link := engine.NewLinkBridge()
	manager := daw.NewConnectionManager()
	stub := &recStub{}
	manager.Register("", stub)

	manifest := mcp.GenerateManifest()
	if len(manifest.Tools) == 0 {
		t.Fatal("manifest has zero tools")
	}

	seen := map[string]int{}
	var wired, unwired []string

	for i := range manifest.Tools {
		tool := &manifest.Tools[i]
		seen[tool.Name]++
		args := buildArgs(tool)

		var res interface{}
		func() {
			defer func() {
				if p := recover(); p != nil {
					t.Errorf("tool %s PANICKED on args %v: %v", tool.Name, args, p)
				}
			}()
			res = handleToolCall(tool.Name, args, manager, scanner, dash, genImporter, link, router)
		}()

		if res == nil {
			unwired = append(unwired, tool.Name)
		} else {
			wired = append(wired, fmt.Sprintf("%s => %T %q", tool.Name, res, truncate(fmt.Sprintf("%v", res), 90)))
		}
	}

	for name, n := range seen {
		if n > 1 {
			t.Errorf("tool %q registered %d times (duplicate registration)", name, n)
		}
	}

	t.Logf("manifest tools: %d", len(manifest.Tools))
	t.Logf("WIRED (non-nil return) = %d", len(wired))
	for _, w := range wired {
		t.Logf("  %s", w)
	}
	t.Logf("UNWIRED (nil return) = %d", len(unwired))
	for _, u := range unwired {
		t.Logf("  %s", u)
	}
	if len(unwired) > 0 {
		t.Errorf("UNWIRED (nil return) = %d: %v — every manifest tool must return a real payload (v3.29.0 silent-nil class)", len(unwired), unwired)
	}
}
