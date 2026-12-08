package daw

// OSC argument coercion helpers.
//
// Why these exist: the go-osc dispatcher surfaces an OSC type tag as a Go value,
// but the concrete width depends on the encoder/decoder path (an OSC 'i' can
// arrive as int, int32 or int64; an OSC 'f' as float32 or float64; OSC has no
// native bool so a "playing" flag travels as an int 0/1 or a float). The original
// drivers used strict single-type asserts like `v.(int32)` / `v.(float32)`, which
// SILENTLY dropped a state update whenever the width didn't match — the handler
// just returned without storing anything. That made state sync look broken with no
// error. These helpers coerce across every plausible numeric width and report
// ok=false only when the value genuinely isn't interpretable, so both the Ableton
// and Logic drivers share one robust, well-tested conversion path instead of two
// copies of fragile inline switches.

// oscBool coerces an OSC argument to bool. OSC encodes booleans as an int 0/1 (or
// sometimes a float), so we accept any numeric width plus a real Go bool.
func oscBool(v interface{}) (bool, bool) {
	switch x := v.(type) {
	case bool:
		return x, true
	case int:
		return x == 1, true
	case int32:
		return x == 1, true
	case int64:
		return x == 1, true
	case float32:
		return x == 1, true
	case float64:
		return x == 1, true
	}
	return false, false
}

// oscFloat32 coerces an OSC argument to float32 across numeric widths (tempo, etc).
func oscFloat32(v interface{}) (float32, bool) {
	switch x := v.(type) {
	case float32:
		return x, true
	case float64:
		return float32(x), true
	case int:
		return float32(x), true
	case int32:
		return float32(x), true
	case int64:
		return float32(x), true
	}
	return 0, false
}

// oscInt coerces an OSC argument to int across numeric widths (track indices, etc).
func oscInt(v interface{}) (int, bool) {
	switch x := v.(type) {
	case int:
		return x, true
	case int32:
		return int(x), true
	case int64:
		return int(x), true
	case float32:
		return int(x), true
	case float64:
		return int(x), true
	}
	return 0, false
}
