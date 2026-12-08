package daw

import "testing"

// These tests pin the shared OSC coercion semantics that both the Ableton and
// Logic drivers rely on. The bug they guard against: a strict single-type assert
// (v.(int32) / v.(float32)) silently dropped a state update whenever the OSC
// decoder surfaced a different numeric width. Every plausible width must convert.
func TestOscBool(t *testing.T) {
	cases := []struct {
		name string
		in   interface{}
		want bool
		ok   bool
	}{
		{"bool true", true, true, true},
		{"bool false", false, false, true},
		{"int 1", int(1), true, true},
		{"int 0", int(0), false, true},
		{"int32 1", int32(1), true, true},
		{"int32 0", int32(0), false, true},
		{"int64 1", int64(1), true, true},
		{"float32 1", float32(1), true, true},
		{"float64 1", float64(1), true, true},
		{"float64 0", float64(0), false, true},
		{"int 2 is not 1", int(2), false, true},
		{"string rejected", "1", false, false},
		{"nil rejected", nil, false, false},
	}
	for _, c := range cases {
		got, ok := oscBool(c.in)
		if ok != c.ok || got != c.want {
			t.Errorf("oscBool(%v) = (%v, %v), want (%v, %v)", c.in, got, ok, c.want, c.ok)
		}
	}
}

func TestOscFloat32(t *testing.T) {
	cases := []struct {
		name string
		in   interface{}
		want float32
		ok   bool
	}{
		{"float32", float32(145.5), 145.5, true},
		{"float64", float64(145.5), 145.5, true},
		{"int", int(145), 145, true},
		{"int32", int32(145), 145, true},
		{"int64", int64(145), 145, true},
		{"string rejected", "145", 0, false},
		{"nil rejected", nil, 0, false},
	}
	for _, c := range cases {
		got, ok := oscFloat32(c.in)
		if ok != c.ok || got != c.want {
			t.Errorf("oscFloat32(%v) = (%v, %v), want (%v, %v)", c.in, got, ok, c.want, c.ok)
		}
	}
}

func TestOscInt(t *testing.T) {
	cases := []struct {
		name string
		in   interface{}
		want int
		ok   bool
	}{
		{"int", int(3), 3, true},
		{"int32", int32(3), 3, true},
		{"int64", int64(3), 3, true},
		{"float32", float32(3), 3, true},
		{"float64", float64(3), 3, true},
		{"string rejected", "3", 0, false},
		{"bool rejected", true, 0, false},
	}
	for _, c := range cases {
		got, ok := oscInt(c.in)
		if ok != c.ok || got != c.want {
			t.Errorf("oscInt(%v) = (%v, %v), want (%v, %v)", c.in, got, ok, c.want, c.ok)
		}
	}
}
