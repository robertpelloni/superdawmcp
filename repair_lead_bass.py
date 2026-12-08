#!/usr/bin/env python3
"""Repair the index collision from build_suck_it_in_the_aff.py run 1:
the 'Full-On Lead' create landed on real track 8, but its VST load + clip
went to track 7 (stale temp-file index), overwriting the Psy Bass clip and
its volume/pan. Fix against the build module's real API. Idempotent."""
import sys, time
sys.path.insert(0, r"C:\Users\hyper\workspace\superdawmcp")
import build_suck_it_in_the_aff as b

LEAD = 8
BASS = 7

print("Stopping transport...")
b.transport(False, b.BPM)
time.sleep(1)

print("Loading Surge XT on real lead track %d..." % LEAD)
b.load_vst(LEAD, "Surge XT")

lead_notes = b.lead_pattern()
print("Writing lead clip (%d notes) to track %d..." % (len(lead_notes), LEAD))
b.write_clip_from_file(LEAD, 0, "Full-On Lead Main", b.BEATS, lead_notes)

bass_notes = b.bass_pattern()
print("Rewriting bass clip (%d notes) on track %d..." % (len(bass_notes), BASS))
b.write_clip_from_file(BASS, 0, "Psy Bass Main", b.BEATS, bass_notes)

print("Restoring mix settings (bass 0.80/0.0, lead 0.62/0.2)...")
b.set_volume(BASS, 0.80); b.set_pan(BASS, 0.0)
b.set_volume(LEAD, 0.62); b.set_pan(LEAD, 0.2)

print("Launching clips + play at 147...")
for idx in range(4, 13):
    b.send_osc("/superdaw/clip/launch", idx, 0)
    time.sleep(0.3)
b.transport(True, b.BPM)
print("REPAIR DONE")
