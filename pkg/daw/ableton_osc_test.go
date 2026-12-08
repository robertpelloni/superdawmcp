package daw

import (
	"testing"
	"time"

	"github.com/hypebeast/go-osc/osc"
)

// TestAbletonDriver_OSCStateRoundTrip isolates the OSC -> driver-state path that
// TestIntegration_BidirectionalSync exercises end-to-end. It removes the
// subprocess/nested-build/200ms-startup-race variables so we can tell whether the
// OSC state update is a real driver bug or a test-timing artifact: here we talk
// to the driver's OSC listener directly.
//
// If this passes while BidirectionalSync fails, the failure is test-startup timing
// (the OSC is sent before the server binary's driver has bound 11001). If this
// fails, the driver's OSC decode/store path is genuinely broken.
func TestAbletonDriver_OSCStateRoundTrip(t *testing.T) {
	listenPort := 41999
	sendPort := 41998 // the driver's OSCClient sends here; unused in this test
	d := NewAbletonDriver("127.0.0.1", sendPort, listenPort)

	// Allow the background `go d.listen(localPort)` goroutine to bind its UDP
	// socket before we fire datagrams at it. 300ms is generous for a local bind.
	time.Sleep(300 * time.Millisecond)

	client := osc.NewClient("127.0.0.1", listenPort)
	tempoMsg := osc.NewMessage("/superdaw/state/tempo")
	tempoMsg.Append(float32(145.0))
	if err := client.Send(tempoMsg); err != nil {
		t.Fatalf("send tempo: %v", err)
	}
	playingMsg := osc.NewMessage("/superdaw/state/playing")
	playingMsg.Append(int32(1))
	if err := client.Send(playingMsg); err != nil {
		t.Fatalf("send playing: %v", err)
	}

	// Give the dispatcher handlers a beat to run and store state.
	time.Sleep(300 * time.Millisecond)

	playing, bpm, err := d.GetTransportState()
	if err != nil {
		t.Fatalf("GetTransportState: %v", err)
	}
	if !playing {
		t.Errorf("playing = false, want true (OSC /superdaw/state/playing did not land)")
	}
	if bpm != 145.0 {
		t.Errorf("bpm = %v, want 145.0 (OSC /superdaw/state/tempo did not land)", bpm)
	}
}
