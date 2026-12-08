package mcp

import (
	"encoding/json"
	"strings"
	"testing"
)

// TestGenerateManifest_Contract validates the client-facing MCP tool manifest.
// This catalog is what every MCP client sees, so schema drift (a dropped tool, a
// duplicate name, an empty description, a "required" field with no matching
// property, or an untyped property) breaks clients in ways the dispatch tests in
// cmd/superdaw won't catch. This guards the historical duplicate-tool /
// inconsistent-required-field bug class.
func TestGenerateManifest_Contract(t *testing.T) {
	manifest := GenerateManifest()
	if len(manifest.Tools) == 0 {
		t.Fatal("manifest has no tools")
	}

	seen := make(map[string]bool)
	for _, tool := range manifest.Tools {
		if tool.Name == "" {
			t.Error("tool with empty Name")
			continue
		}
		if seen[tool.Name] {
			t.Errorf("duplicate tool name %q", tool.Name)
		}
		seen[tool.Name] = true

		if !strings.HasPrefix(tool.Name, "superdaw_") {
			t.Errorf("tool %q does not use the superdaw_ prefix", tool.Name)
		}
		if strings.TrimSpace(tool.Description) == "" {
			t.Errorf("tool %q has an empty Description", tool.Name)
		}

		// InputSchema must be a JSON-Schema-style object with a properties map.
		schema, ok := tool.InputSchema.(map[string]interface{})
		if !ok {
			t.Errorf("tool %q InputSchema is %T, want map[string]interface{}", tool.Name, tool.InputSchema)
			continue
		}
		if typ, _ := schema["type"].(string); typ != "object" {
			t.Errorf("tool %q schema type = %v, want \"object\"", tool.Name, schema["type"])
		}
		props, ok := schema["properties"].(map[string]interface{})
		if !ok {
			t.Errorf("tool %q schema has no properties map", tool.Name)
			continue
		}

		// Every required field must actually exist in properties (the bug class
		// where a tool advertised a required arg it never declared).
		if reqRaw, exists := schema["required"]; exists {
			req, ok := reqRaw.([]string)
			if !ok {
				t.Errorf("tool %q required is %T, want []string", tool.Name, reqRaw)
				continue
			}
			for _, r := range req {
				if _, ok := props[r]; !ok {
					t.Errorf("tool %q requires %q which is not declared in properties", tool.Name, r)
				}
			}
		}

		// Each property must be an object declaring a type.
		for pname, praw := range props {
			p, ok := praw.(map[string]interface{})
			if !ok {
				t.Errorf("tool %q property %q is %T, want object", tool.Name, pname, praw)
				continue
			}
			if _, ok := p["type"]; !ok {
				t.Errorf("tool %q property %q has no type", tool.Name, pname)
			}
		}
	}

	// Pin the advertised tool count so a silently dropped/added tool is caught.
	// (Update this deliberately when the tool set legitimately changes.)
	if len(manifest.Tools) != 34 {
		t.Errorf("manifest has %d tools, want 34", len(manifest.Tools))
	}
}

// TestJSONRPCWireFormat round-trips the request/response envelopes so the JSON
// field names and the raw-params passthrough stay stable for MCP stdio clients.
func TestJSONRPCWireFormat(t *testing.T) {
	req := JSONRPCRequest{
		JSONRPC: "2.0",
		Method:  "tools/call",
		Params:  json.RawMessage(`{"name":"superdaw_get_transport_state","arguments":{"daw":"ableton"}}`),
		ID:      "1",
	}
	b, err := json.Marshal(req)
	if err != nil {
		t.Fatalf("marshal request: %v", err)
	}
	var decoded JSONRPCRequest
	if err := json.Unmarshal(b, &decoded); err != nil {
		t.Fatalf("unmarshal request: %v", err)
	}
	if decoded.Method != "tools/call" || decoded.ID != "1" {
		t.Errorf("request round-trip lost fields: %+v", decoded)
	}
	// Params is opaque RawMessage — it must survive verbatim for the dispatcher.
	if string(decoded.Params) != string(req.Params) {
		t.Errorf("params mutated:\n got %s\nwant %s", decoded.Params, req.Params)
	}

	resp := JSONRPCResponse{
		JSONRPC: "2.0",
		Result:  map[string]interface{}{"content": []interface{}{map[string]interface{}{"text": "ok"}}},
		ID:      "1",
	}
	rb, err := json.Marshal(resp)
	if err != nil {
		t.Fatalf("marshal response: %v", err)
	}
	var rdec JSONRPCResponse
	if err := json.Unmarshal(rb, &rdec); err != nil {
		t.Fatalf("unmarshal response: %v", err)
	}
	if rdec.ID != "1" || rdec.Error != nil {
		t.Errorf("response round-trip incorrect: %+v", rdec)
	}
}
