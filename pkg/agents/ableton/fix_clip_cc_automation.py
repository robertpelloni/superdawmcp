#!/usr/bin/env python3
"""
fix_clip_cc_automation.py - Make SuperDAW clip CC automation PERSIST.

Two bugs, both verified live on pink (2026-12-03):

Bug 1 (POLISH-RUN.md): the installed SuperDAW MIDI Remote Script's
`_cmd_clip_cc` handler obtained the automation envelope via

    envelope = param.automation_envelope

`DeviceParameter.automation_envelope` is None for session clips in
Ableton Live 10, so every CC74/71 envelope sent through
`/superdaw/clip/cc` (polish_psytrance.py's filter/resonance sweeps) was
silently dropped: Log.txt showed "CC automation processed" but no
"Automated ..." lines and nothing survived into the saved set.

Fix 1: obtain the envelope through the clip, the documented Live API,
which both creates and returns a persistent envelope:

    try:
        envelope = clip.create_automation_envelope(param)
    except Exception:
        envelope = getattr(param, 'automation_envelope', None)

Bug 2 (found live 2026-12-03 18:41, after fix 1): the handler then
called `envelope.delete_all_steps()` before inserting steps. Live 10's
AutomationEnvelope object has NO `delete_all_steps` method
(Log.txt: "Param Frequency error: 'AutomationEnvelope' object has no
attribute 'delete_all_ste..."), so every parameter still failed.

Fix 2: guard the clear with getattr. Envelopes freshly created by
create_automation_envelope start empty, so skipping the clear is
correct there; for a pre-existing envelope the steps at the written
times are overwritten by insert_step.

This script applies exactly these two changes - and nothing else - to
the installed SuperDAW.py (the full ProgramData build, which is NEWER
than the stub in pkg/agents/ableton/SuperDAW/). It is idempotent,
makes a timestamped backup next to the original before changing
anything, and syntax-checks the result. Restart Ableton Live
afterwards so the remote script reloads.

Usage:
    python fix_clip_cc_automation.py [path-to-SuperDAW.py]
    (default: the Live 10 Standard ProgramData install location)
"""

import shutil
import sys
import time

DEFAULT_TARGET = (
    r"C:\ProgramData\Ableton\Live 10 Standard"
    r"\Resources\MIDI Remote Scripts\SuperDAW\SuperDAW.py"
)

# --- Fix 1: envelope acquisition inside _cmd_clip_cc ---
OLD1 = "                            envelope = param.automation_envelope\r\n"
NEW1 = (
    "                            # FIXED 2026-12-03 (superdawmcp clip_cc fix):\r\n"
    "                            # param.automation_envelope is None for session\r\n"
    "                            # clips in Live 10 - the working API is\r\n"
    "                            # clip.create_automation_envelope(param), which\r\n"
    "                            # creates AND returns a persistent envelope.\r\n"
    "                            try:\r\n"
    "                                envelope = clip.create_automation_envelope(param)\r\n"
    "                            except Exception:\r\n"
    "                                envelope = getattr(param, 'automation_envelope', None)\r\n"
)

# --- Fix 2: delete_all_steps guard inside _cmd_clip_cc ---
OLD2 = "                                envelope.delete_all_steps()\r\n"
NEW2 = (
    "                                # FIXED 2026-12-03 (clip_cc fix 2): Live 10's\r\n"
    "                                # AutomationEnvelope has no delete_all_steps\r\n"
    "                                # method; a fresh envelope is already empty.\r\n"
    "                                _delete_steps = getattr(envelope, 'delete_all_steps', None)\r\n"
    "                                if _delete_steps is not None:\r\n"
    "                                    _delete_steps()\r\n"
)


def _clip_cc_span(data):
    """Return (start, end) char span of the _cmd_clip_cc function body."""
    start = data.index("def _cmd_clip_cc")
    nxt = data.find("\r\n    def ", start)
    return start, (nxt if nxt != -1 else len(data))


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_TARGET
    with open(target, "rb") as f:
        data = f.read().decode("utf-8")

    changed = []

    # Fix 1 (whole-file anchor: the buggy line is unique to _cmd_clip_cc)
    if "create_automation_envelope(param)" not in data:
        if data.count(OLD1) != 1:
            print("ABORT fix1: expected exactly 1 occurrence of the buggy "
                  "line, found %d" % data.count(OLD1))
            return 1
        data = data.replace(OLD1, NEW1)
        changed.append("fix1: create_automation_envelope")

    # Fix 2 (scoped to the _cmd_clip_cc span: delete_all_steps also
    # appears in _cmd_midi_cc, which is a different, unused-by-polish
    # handler and is deliberately left alone)
    start, end = _clip_cc_span(data)
    span = data[start:end]
    if "delete_all_steps" in span and "_delete_steps" not in span:
        if span.count(OLD2) != 1:
            print("ABORT fix2: expected exactly 1 delete_all_steps call "
                  "in _cmd_clip_cc, found %d" % span.count(OLD2))
            return 1
        span = span.replace(OLD2, NEW2)
        data = data[:start] + span + data[end:]
        changed.append("fix2: delete_all_steps guard")

    if not changed:
        print("ALREADY PATCHED (both fixes present):", target)
        return 0

    backup = target + ".bak-" + time.strftime("%Y-%m-%d") + "-clipcc"
    shutil.copyfile(target, backup)
    print("backup written:", backup)
    with open(target, "wb") as f:
        f.write(data.encode("utf-8"))
    import py_compile
    py_compile.compile(target, doraise=True)
    print("PATCHED OK (%s; py_compile passed): %s"
          % ("; ".join(changed), target))
    print("Restart Ableton Live so the remote script reloads.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
