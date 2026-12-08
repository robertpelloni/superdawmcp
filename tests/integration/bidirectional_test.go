package integration

import (
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"

	"github.com/robertpelloni/superdaw-mcp/pkg/mcp"
)

func TestIntegration_BidirectionalSync(t *testing.T) {
	binPath := "./superdaw-bidirectional-test"
	if runtime.GOOS == "windows" {
		// Windows exec requires a .exe name (go build -o keeps the exact name)
		binPath += ".exe"
	}
	buildServerBinary(t, binPath)
	defer os.Remove(binPath)

	mockDAW := NewMockDAW(11000)
	go mockDAW.Start()
	defer mockDAW.Stop()

	cmd := exec.Command(func() string { a, _ := filepath.Abs(binPath); return a }())
	stdin, _ := cmd.StdinPipe()
	stdout, _ := cmd.StdoutPipe()
	cmd.Start()
	defer cmd.Process.Kill()

	// The server binary's Ableton driver binds its OSC listener (UDP 11001) during
	// startup. The old fixed 200ms sleep + fire-and-forget UDP send raced that bind
	// on a cold Windows exe and made this test consistently fail (datagrams dropped
	// before the socket existed). We now re-send the OSC state updates and poll the
	// MCP read-back until it lands, with a hard deadline — robust to startup timing.
	time.Sleep(200 * time.Millisecond) // initial settle; the retry loop covers the bind race

	dec := json.NewDecoder(stdout) // reuse one decoder to avoid stream-buffer loss
	getState := func(reqID string) string {
		req := mcp.JSONRPCRequest{
			JSONRPC: "2.0",
			Method:  "tools/call",
			Params:  json.RawMessage(`{"name": "superdaw_get_transport_state", "arguments": {"daw": "ableton"}}`),
			ID:      reqID,
		}
		reqBytes, _ := json.Marshal(req)
		fmt.Fprintf(stdin, "%s\n", string(reqBytes))

		var res mcp.JSONRPCResponse
		for {
			if err := dec.Decode(&res); err != nil {
				t.Fatalf("Failed to decode response: %v", err)
			}
			if res.ID == reqID {
				break
			}
		}
		if res.Error != nil {
			t.Fatalf("Error from server: %+v", *res.Error)
		}
		resultMap, ok := res.Result.(map[string]interface{})
		if !ok {
			responseJSON, _ := json.Marshal(res)
			t.Fatalf("Unexpected result format: %v\nFull Response: %s", res.Result, string(responseJSON))
		}
		content, _ := resultMap["content"].([]interface{})
		textMap, _ := content[0].(map[string]interface{})
		text, _ := textMap["text"].(string)
		return text
	}

	deadline := time.Now().Add(10 * time.Second)
	var text string
	for reqID := 1; ; reqID++ {
		// Re-send each attempt so the OSC survives the listener-bind race.
		if err := mockDAW.SendMessage("127.0.0.1", 11001, "/superdaw/state/tempo", float32(145.0)); err != nil {
			t.Fatalf("Failed to send mock state update: %v", err)
		}
		if err := mockDAW.SendMessage("127.0.0.1", 11001, "/superdaw/state/playing", int32(1)); err != nil {
			t.Fatalf("Failed to send mock state update: %v", err)
		}
		time.Sleep(300 * time.Millisecond)

		text = getState(fmt.Sprintf("%d", reqID))
		if strings.Contains(text, "145") && strings.Contains(text, "true") {
			break
		}
		if time.Now().After(deadline) {
			t.Errorf("State sync failed after retries. Got: %s", text)
			return
		}
	}
}
