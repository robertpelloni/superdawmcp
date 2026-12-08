package daw

import "testing"

// stubDriver is a distinguishable DAWDriver placeholder. It embeds the interface
// so it satisfies DAWDriver without implementing 30+ methods; the manager only
// stores/retrieves drivers and never calls their methods in these tests, so the
// nil embedded interface is never dereferenced. The `name` field lets us assert
// which instance the registry returned.
type stubDriver struct {
	DAWDriver
	name string
}

func newManagerWith(t *testing.T, ids ...string) (*ConnectionManager, map[string]*stubDriver) {
	t.Helper()
	m := NewConnectionManager()
	drivers := make(map[string]*stubDriver)
	for _, id := range ids {
		d := &stubDriver{name: id}
		drivers[id] = d
		m.Register(id, d)
	}
	return m, drivers
}

func TestConnectionManager_RegisterDefaults(t *testing.T) {
	m, _ := newManagerWith(t, "a", "b")

	// First registration becomes the default.
	if got := m.ResolveID(""); got != "a" {
		t.Errorf("ResolveID(\"\") = %q, want %q (first registration is default)", got, "a")
	}
	// RegisterWithRoom defaults an empty room to "default".
	m.RegisterWithRoom("c", &stubDriver{name: "c"}, "")
	info, err := m.GetInfo("c")
	if err != nil {
		t.Fatalf("GetInfo(c): %v", err)
	}
	if info.RoomID != "default" {
		t.Errorf("RoomID = %q, want %q (empty room collapses to default)", info.RoomID, "default")
	}
}

func TestConnectionManager_GetAndDefault(t *testing.T) {
	m, drivers := newManagerWith(t, "a", "b")

	// Get by explicit id returns that instance.
	if d, err := m.Get("b"); err != nil || d.(*stubDriver) != drivers["b"] {
		t.Errorf("Get(b) = %v, %v; want the b instance", d, err)
	}
	// Get("") falls back to the default instance ("a").
	if d, err := m.Get(""); err != nil || d.(*stubDriver) != drivers["a"] {
		t.Errorf("Get(\"\") = %v, %v; want the default a instance", d, err)
	}
	// Get on an unknown id errors (does not silently return default).
	if _, err := m.Get("nope"); err == nil {
		t.Error("Get(\"nope\") expected an error for unknown instance")
	}
}

func TestConnectionManager_SetDefault(t *testing.T) {
	m, drivers := newManagerWith(t, "a", "b")

	if err := m.SetDefault("b"); err != nil {
		t.Fatalf("SetDefault(b): %v", err)
	}
	if d, _ := m.Get(""); d.(*stubDriver) != drivers["b"] {
		t.Error("after SetDefault(b), Get(\"\") should return b")
	}
	if err := m.SetDefault("nope"); err == nil {
		t.Error("SetDefault on unknown id should error")
	}
}

func TestConnectionManager_Unregister(t *testing.T) {
	m, _ := newManagerWith(t, "a", "b", "c")

	// Unregistering a non-default leaves the default intact.
	m.Unregister("b")
	if got := m.ResolveID(""); got != "a" {
		t.Errorf("after Unregister(b), default = %q, want %q", got, "a")
	}
	if _, err := m.Get("b"); err == nil {
		t.Error("Get(b) after Unregister(b) should error")
	}

	// Unregistering the default reassigns to a remaining instance.
	m.Unregister("a")
	if got := m.ResolveID(""); got != "c" {
		t.Errorf("after Unregister(default a), default = %q, want %q", got, "c")
	}

	// Unregistering the last instance clears the default (ResolveID -> "").
	m.Unregister("c")
	if got := m.ResolveID(""); got != "" {
		t.Errorf("after unregistering all, default = %q, want empty", got)
	}
	if _, err := m.Get(""); err == nil {
		t.Error("Get(\"\") with no instances should error")
	}
}

func TestConnectionManager_TransportStateCache(t *testing.T) {
	m, _ := newManagerWith(t, "a")

	// Uncached: not found.
	if _, ok := m.GetCachedTransportState("a"); ok {
		t.Error("expected no cached state before CacheTransportState")
	}
	// Round-trip.
	m.CacheTransportState("a", true, 145.0)
	s, ok := m.GetCachedTransportState("a")
	if !ok {
		t.Fatal("expected cached state after CacheTransportState")
	}
	if !s.Playing || s.BPM != 145.0 {
		t.Errorf("cached state = %+v, want {Playing:true BPM:145}", s)
	}
	// A different id is independently not-found.
	if _, ok := m.GetCachedTransportState("b"); ok {
		t.Error("cache should be keyed per-id")
	}
}

func TestConnectionManager_GetAll(t *testing.T) {
	m, _ := newManagerWith(t, "a", "b")
	all := m.GetAll()
	if len(all) != 2 {
		t.Errorf("GetAll() len = %d, want 2", len(all))
	}
	if _, ok := all["a"]; !ok {
		t.Error("GetAll() missing a")
	}
}
