#!/usr/bin/env python3
"""Verify SuperDAW._process_pending_instruments against a MOCKED Live API.

Why this exists: the real instrument load only runs inside Ableton Live's GUI
(its C++ `Live` module + `_Framework`), so it can't be exercised headlessly. This
unit-tests the actual shipped logic — the queued `/superdaw/track/instrument`
request is resolved by traversing `app.browser.<category>.children` recursively
and calling `browser.load_item(item)` on the selected track — against a mock
browser, so we can confirm correctness WITHOUT a running DAW. The pattern mirrors
the reference AbletonMCP script (Live 10 browser API: `instruments` root,
`.children`, `.name`, `.is_loadable`, `browser.load_item`).

The Live/_Framework/SuperDAW wiring below is deliberately dynamic (sys.modules
monkey-patching + a runtime import), so it uses setattr()/importlib — which stay
opaque to static analysis — rather than attribute assignment the type-checker
would (wrongly) flag on these intentional mocks.

Run:  python3 scripts/test_instrument_loading.py   (exit 0 = all pass)
"""
import importlib
import os
import sys
import types

# ---- Mock the Live C++ module + _Framework BEFORE importing SuperDAW ----
SCRIPTS_DIR = os.path.join(
    "C:", os.sep, "ProgramData", "Ableton", "Live 10 Standard", "Resources",
    "MIDI Remote Scripts", "SuperDAW")


class MockItem:
    def __init__(self, name, loadable=False, children=None):
        self.name = name
        self.is_loadable = loadable
        self.is_device = loadable
        self.children = children or []


class MockBrowser:
    def __init__(self):
        # instruments: direct devices + a folder containing a nested loadable device
        self.instruments = MockItem("Instruments", children=[
            MockItem("Operator", loadable=True),
            MockItem("Analog", loadable=True),
            MockItem("Wavetable", loadable=True),
            MockItem("Simpler", loadable=True),
            MockItem("Instrument Rack", children=[
                MockItem("Nested Sub Device", loadable=True),
            ]),
        ])
        self.drums = MockItem("Drums", children=[MockItem("Drum Rack", loadable=True)])
        self.plugins = MockItem("Plugins", children=[])
        self.sounds = MockItem("Sounds", children=[])
        self.loaded = []

    def load_item(self, item):
        self.loaded.append(item.name)


mock_browser = MockBrowser()
mock_app = types.SimpleNamespace(browser=mock_browser)
mock_live = types.ModuleType("Live")
setattr(mock_live, "Application",
        types.SimpleNamespace(get_application=lambda: mock_app))
sys.modules["Live"] = mock_live

mock_fw = types.ModuleType("_Framework")
mock_cs = types.ModuleType("_Framework.ControlSurface")


class ControlSurface:
    def __init__(self, c_instance=None):
        self._c_instance = c_instance

    def log_message(self, msg):
        pass


setattr(mock_cs, "ControlSurface", ControlSurface)
sys.modules["_Framework"] = mock_fw
sys.modules["_Framework.ControlSurface"] = mock_cs

# ---- Import the shipped SuperDAW script (runtime path -> importlib) ----
sys.path.insert(0, SCRIPTS_DIR)
sd = importlib.import_module("SuperDAW")


def make_handler():
    """Build a SuperDAW instance without running __init__ (no Live c_instance).

    `song` is provided as a bound lambda on the instance (setattr keeps it opaque
    to static analysis) so no `_song` attribute / base-class accessor is needed.
    """
    obj = sd.SuperDAW.__new__(sd.SuperDAW)
    song = types.SimpleNamespace(
        tracks=[types.SimpleNamespace(name="T0")],
        view=types.SimpleNamespace(selected_track=None))
    setattr(obj, "_pending_instruments", [])
    setattr(obj, "_log", lambda m: None)
    setattr(obj, "song", lambda: song)
    return obj


def run(instrument, expect_loaded):
    mock_browser.loaded.clear()
    h = make_handler()
    h._pending_instruments.append((0, instrument))
    h._process_pending_instruments()
    drained = (h._pending_instruments == [])  # queue must be popped after processing
    ok = (mock_browser.loaded == expect_loaded) and drained
    print(f"  {instrument!r:26} -> loaded={mock_browser.loaded!s:22} "
          f"expect={expect_loaded!s:22} queue_drained={drained}  "
          f"{'PASS' if ok else 'FAIL'}")
    return ok


def main():
    print("SuperDAW instrument-loading logic vs mocked Live 10 browser API:")
    checks = [
        # name match (device_map: 'operator' -> 'Operator')
        run("operator", ["Operator"]),
        run("analog", ["Analog"]),
        # device_map translation: 'drums' -> 'Drum Rack'
        run("drums", ["Drum Rack"]),
        run("drum rack", ["Drum Rack"]),
        # raw name not in the map falls through to a substring search
        run("Simpler", ["Simpler"]),
        # recursion into a folder's children
        run("sub device", ["Nested Sub Device"]),
        # not found -> nothing loaded, queue still drained
        run("prophet-9000", []),
    ]
    print("RESULT:", f"PASS (all {len(checks)})" if all(checks) else "FAIL")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main())