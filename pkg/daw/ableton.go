package daw

import (
	"encoding/json"
	"fmt"
	"github.com/hypebeast/go-osc/osc"
	"sync"
)

type AbletonLiveDriver struct {
	OSCClient     *osc.Client
	notifyHandler func(method string, params interface{})
	state         struct {
		playing     bool
		tempo       float32
		arrangement string
		trackCount  int
		mu          sync.RWMutex
	}
}

func NewAbletonDriver(host string, port int, localPort int) *AbletonLiveDriver {
	d := &AbletonLiveDriver{OSCClient: osc.NewClient(host, port)}
	go d.listen(localPort)
	return d
}

func (a *AbletonLiveDriver) listen(port int) {
	dispatcher := osc.NewStandardDispatcher()
	dispatcher.AddMsgHandler("/superdaw/state/playing", func(msg *osc.Message) {
		a.state.mu.Lock()
		defer a.state.mu.Unlock()
		if len(msg.Arguments) > 0 {
			// Robust coercion: go-osc can surface an OSC int/float as int32, int,
			// float32 or float64 depending on the encoder. A strict `.(int32)` assert
			// silently dropped the update on mismatch, so coerce across numeric types.
			var b bool
			switch val := msg.Arguments[0].(type) {
			case bool:
				b = val
			case int:
				b = val == 1
			case int32:
				b = val == 1
			case int64:
				b = val == 1
			case float32:
				b = val == 1
			case float64:
				b = val == 1
			default:
				return
			}
			a.state.playing = b
			if a.notifyHandler != nil {
				a.notifyHandler("superdaw/transport_update", map[string]interface{}{"daw": "ableton", "playing": b})
			}
		}
	})
	dispatcher.AddMsgHandler("/superdaw/state/arrangement", func(msg *osc.Message) {
		a.state.mu.Lock()
		defer a.state.mu.Unlock()
		if len(msg.Arguments) > 0 {
			if s, ok := msg.Arguments[0].(string); ok {
				a.state.arrangement = s
				if a.notifyHandler != nil {
					a.notifyHandler("superdaw/arrangement_update", map[string]interface{}{"daw": "ableton", "arrangement": s})
				}
			}
		}
	})
	dispatcher.AddMsgHandler("/superdaw/state/tempo", func(msg *osc.Message) {
		a.state.mu.Lock()
		defer a.state.mu.Unlock()
		if len(msg.Arguments) > 0 {
			// Robust numeric coercion (see the playing handler note): accept any
			// integer/float width so an OSC-encoded tempo is never silently dropped.
			var f float32
			switch val := msg.Arguments[0].(type) {
			case float32:
				f = val
			case float64:
				f = float32(val)
			case int:
				f = float32(val)
			case int32:
				f = float32(val)
			case int64:
				f = float32(val)
			default:
				return
			}
			a.state.tempo = f
			if a.notifyHandler != nil {
				a.notifyHandler("superdaw/transport_update", map[string]interface{}{"daw": "ableton", "tempo": f})
			}
		}
	})
	dispatcher.AddMsgHandler("/superdaw/state/track_count", func(msg *osc.Message) {
		a.state.mu.Lock()
		defer a.state.mu.Unlock()
		if len(msg.Arguments) > 0 {
			if i, ok := msg.Arguments[0].(int32); ok {
				a.state.trackCount = int(i)
			}
		}
	})
	dispatcher.AddMsgHandler("/superdaw/state/track_created", func(msg *osc.Message) {
		a.state.mu.Lock()
		defer a.state.mu.Unlock()
		if len(msg.Arguments) > 0 {
			if i, ok := msg.Arguments[0].(int32); ok {
				a.state.trackCount = int(i) + 1
			}
		}
	})
	dispatcher.AddMsgHandler("/superdaw/state/plugin/params", func(msg *osc.Message) {
		if len(msg.Arguments) >= 3 {
			trackIdx, _ := msg.Arguments[0].(int32)
			deviceName, _ := msg.Arguments[1].(string)
			paramsJSON, _ := msg.Arguments[2].(string)
			if a.notifyHandler != nil {
				a.notifyHandler("superdaw/plugin_params_update", map[string]interface{}{
					"daw":         "ableton",
					"track_index": trackIdx,
					"plugin_name": deviceName,
					"parameters":  paramsJSON,
				})
			}
		}
	})

	server := &osc.Server{Addr: fmt.Sprintf("0.0.0.0:%d", port), Dispatcher: dispatcher}
	server.ListenAndServe()
}

func (a *AbletonLiveDriver) GetType() string               { return "ableton" }
func (a *AbletonLiveDriver) Connect(endpoint string) error { return nil }
func (a *AbletonLiveDriver) Disconnect() error             { return nil }

func (a *AbletonLiveDriver) SetTransportState(playing bool, bpm float64) error {
	m := osc.NewMessage("/superdaw/transport/play")
	v := int32(0)
	if playing {
		v = 1
	}
	m.Append(v)
	a.OSCClient.Send(m)
	if bpm > 0 {
		m2 := osc.NewMessage("/superdaw/transport/tempo")
		m2.Append(float32(bpm))
		return a.OSCClient.Send(m2)
	}
	return nil
}

func (a *AbletonLiveDriver) GetTransportState() (bool, float64, error) {
	a.state.mu.RLock()
	defer a.state.mu.RUnlock()
	return a.state.playing, float64(a.state.tempo), nil
}

func (a *AbletonLiveDriver) GetTracks() ([]TrackConfig, error) {
	a.state.mu.RLock()
	count := a.state.trackCount
	a.state.mu.RUnlock()
	tracks := make([]TrackConfig, count)
	for i := 0; i < count; i++ {
		tracks[i] = TrackConfig{ID: fmt.Sprintf("%d", i), Name: fmt.Sprintf("Track %d", i)}
	}
	return tracks, nil
}

func (a *AbletonLiveDriver) CreateTrack(name, trackType string) (string, error) {
	m := osc.NewMessage("/superdaw/track/create")
	m.Append(name)
	m.Append(trackType)
	return "id", a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SetTrackVolume(id string, volume float32) error {
	m := osc.NewMessage("/superdaw/track/volume")
	m.Append(id)
	m.Append(volume)
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SetTrackPan(id string, pan float32) error {
	m := osc.NewMessage("/superdaw/track/pan")
	m.Append(id)
	m.Append(pan)
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SetTrackInstrument(id string, instrument string) error {
	m := osc.NewMessage("/superdaw/track/instrument")
	m.Append(id)
	m.Append(instrument)
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) WriteMIDIClip(id string, idx int, notes []MIDINote) error {
	m := osc.NewMessage("/superdaw/clip/write")
	m.Append(id)
	m.Append(int32(idx))
	data, _ := json.Marshal(notes)
	m.Append(string(data))
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) ListClips(id string) ([]ClipInfo, error) { return []ClipInfo{}, nil }

func (a *AbletonLiveDriver) DeleteClip(id string, idx int) error {
	m := osc.NewMessage("/superdaw/clip/delete")
	m.Append(id)
	m.Append(int32(idx))
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SetNotifyHandler(handler func(method string, params interface{})) {
	a.notifyHandler = handler
}

func (a *AbletonLiveDriver) ExecuteCustomCommand(cmd string, args map[string]interface{}) (interface{}, error) {
	switch cmd {
	case "fire_scene":
		idx, ok := args["scene_index"].(float64)
		if !ok {
			return nil, fmt.Errorf("missing scene_index")
		}
		m := osc.NewMessage("/live/scene/fire")
		m.Append(int32(idx))
		return "Fired scene", a.OSCClient.Send(m)
	}

	// Generic dispatch for dynamically loaded tools (Ableton remote script handles these via /superdaw/custom/...)
	m := osc.NewMessage("/superdaw/custom/" + cmd)
	return "Sent to Ableton Live", a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SetPluginParameter(trackID string, pluginID string, paramIndex int, value float32) error {
	m := osc.NewMessage("/superdaw/plugin/param")
	m.Append(trackID)
	m.Append(pluginID)
	m.Append(int32(paramIndex))
	m.Append(value)
	return a.OSCClient.Send(m)
}

func (a *AbletonLiveDriver) SendCC(trackID string, controller int, value int) error {
	m := osc.NewMessage("/superdaw/midi/cc")
	m.Append(trackID)
	m.Append(int32(controller))
	m.Append(int32(value))
	return a.OSCClient.Send(m)
}
