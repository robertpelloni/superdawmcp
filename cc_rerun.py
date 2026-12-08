#!/usr/bin/env python3
"""Re-send ONLY the polish CC automation (filter/resonance sweeps) for
"suck it in the aff", after the SuperDAW clip_cc handler fixes
(create_automation_envelope + delete_all_steps guard) and a Live
restart. Imports polish_psytrance so the event data is identical to
the polish run. Run as hyper (CC temp files land in hyper's Temp)."""
import sys
sys.path.insert(0, r"C:\Users\hyper\workspace\superdawmcp")
import polish_psytrance as p

ROLES = {"bass": 7, "lead": 8, "pad": 9, "arp": 10, "riser": 11, "impacts": 12}
for role, idx in sorted(ROLES.items(), key=lambda kv: kv[1]):
    events = p.automation_events(role)
    if events:
        p.write_cc(idx, 0, events)
        print("re-sent %d CC events for %s (track %d)" % (len(events), role, idx))
print("CC RERUN DONE")
