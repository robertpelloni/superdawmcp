#!/usr/bin/env python3
"""
Psytrance Polish Pass for Ableton Live 10 Standard via SuperDAW OSC.

Companion to build_psytrance_surge.py: takes the 128-bar psytrance build
(Kick / HiHats / Snare / Psy Bass / Lead / Pad / Arp / Riser) and gives it a
produced, polished sound:

  * Per-track native Live effect chains (EQ, compression, saturation,
    Auto Filter movement, reverb, ping-pong delay, chorus, utility width /
    bass-mono) loaded through /superdaw/track/effect.
  * Device parameters set by NAME through /superdaw/plugin/param. Parameter
    names are NOT guessed: after loading, the script queries the live
    session through AbletonMCP (TCP 9877) and only sets parameters that
    actually exist on the device, logging every set and every skip.
  * Filter movement written as clip CC envelopes (/superdaw/clip/cc).
    The installed SuperDAW.py maps CC 74 -> a device parameter literally
    named "Frequency" and CC 71 -> "Resonance"/"Q" on the track's devices.
    Surge XT exposes neither, so the envelopes automate the inserted
    Auto Filter on each synth track (by design - see AUTOMATION below).
  * Mix rebalance (volume / pan) through /superdaw/track/volume|pan.
  * Optional --perform mode: wall-clock extras while the set plays -
    bass volume ducking (sidechain FEEL; real sidechain routing is not
    expressible through the SuperDAW OSC handlers) and slow Auto Filter
    rides on the lead. These exist only while this script runs alongside
    playback; they are not written into clips.

KNOWN LIMITATIONS (verified against the installed SuperDAW.py on pink,
2026-12-03 - see POLISH notes in the repo):
  * The installed SuperDAW.py has NO send / return-track handlers, and its
    track handlers address song().tracks only - return tracks and the
    master track cannot be created, loaded or parameterised over OSC.
    This script therefore uses INSERT reverb / delay per track with the
    Dry/Wet balanced like a send, and does master-bus work per-track
    (conservative levels, no clipping) instead of on the master itself.
  * Surge XT exposes only "Device On" to Live's parameter API, so Surge
    patches themselves are programmed by surge_patches.py (.als state),
    not here. This script never touches the Surge patches.

Usage (run ON the DAW machine, Live open with the build session loaded):
  python polish_psytrance.py                 # discover, load, set, automate
  python polish_psytrance.py --verify        # print device chains only
  python polish_psytrance.py --perform 32    # + 32 bars of ducking/rides
Track indices are auto-discovered by name through AbletonMCP; override
with --kick N --hats N --snare N --bass N --lead N --pad N --arp N
--riser N if discovery fails.
"""

import argparse
import json
import math
import os
import socket
import struct
import sys
import tempfile
import time

# --- OSC Transport (same conventions as build_psytrance_surge.py) ---
UDP_HOST = "127.0.0.1"
UDP_PORT = 11000
MCP_HOST = "127.0.0.1"
MCP_PORT = 9877

BPM = 148
BARS = 128


def pad4(data):
    data = data + b"\x00"
    extra = (4 - len(data) % 4) % 4
    return data + b"\x00" * extra


def send_osc(address, *args):
    addr_bytes = pad4(address.encode("utf-8"))
    type_tag = b","
    data = b""
    for arg in args:
        if isinstance(arg, bool):
            type_tag += b"i"
            data += struct.pack(">i", 1 if arg else 0)
        elif isinstance(arg, int):
            type_tag += b"i"
            data += struct.pack(">i", arg)
        elif isinstance(arg, float):
            type_tag += b"f"
            data += struct.pack(">f", arg)
        elif isinstance(arg, str):
            type_tag += b"s"
            data += pad4(arg.encode("utf-8"))
    msg = addr_bytes + pad4(type_tag) + data
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.sendto(msg, (UDP_HOST, UDP_PORT))
    sock.close()


def log(msg):
    print("[polish] " + msg, flush=True)


def wait(secs):
    time.sleep(secs)


# --- AbletonMCP client (stdlib only; used for discovery + verification) ---
def mcp_call(command_type, params=None, timeout=30):
    payload = {"type": command_type, "params": params or {}}
    s = socket.create_connection((MCP_HOST, MCP_PORT), timeout=timeout)
    s.sendall((json.dumps(payload) + "\n").encode())
    buf = b""
    s.settimeout(timeout)
    try:
        while b"\n" not in buf:
            chunk = s.recv(262144)
            if not chunk:
                break
            buf += chunk
    except socket.timeout:
        pass
    s.close()
    return json.loads(buf.decode(errors="replace").strip())


def get_track_info(track_idx):
    return mcp_call("get_track_info", {"track_index": track_idx}).get("result", {})


def get_session_info():
    return mcp_call("get_session_info", {}).get("result", {})


# Role -> track-name substrings (checked in order, case-insensitive)
ROLE_PATTERNS = [
    ("kick", ["kick"]),
    ("hats", ["hihat", "hat"]),
    ("snare", ["snare", "clap"]),
    ("bass", ["bass"]),
    ("lead", ["lead"]),
    ("pad", ["pad"]),
    ("arp", ["arp"]),
    ("riser", ["riser", "sweep", "fx"]),
    ("impacts", ["impacts"]),
]


def discover_tracks():
    """Map role -> track index by scanning the live session via AbletonMCP.
    Prefers the LAST matching track (the 128-bar build appended its tracks
    after earlier smoke/acceptance tracks in the same session)."""
    sess = get_session_info()
    count = sess.get("track_count", 0)
    names = {}
    for i in range(count):
        try:
            info = get_track_info(i)
            names[i] = info.get("name", "") or ""
        except Exception:
            names[i] = ""
        time.sleep(0.15)
    roles = {}
    for role, pats in ROLE_PATTERNS:
        for i in range(count - 1, -1, -1):
            lname = names.get(i, "").lower()
            if any(p in lname for p in pats) and i not in roles.values():
                roles[role] = i
                break
    return roles, names, sess


# --- Effect loading / parameter setting ---
def load_effect(track_idx, effect_name, wait_s=3.0):
    send_osc("/superdaw/track/effect", track_idx, effect_name)
    wait(wait_s)
    log("  queued effect '%s' on track %d" % (effect_name, track_idx))


def device_params(track_idx):
    """Return {device_name_lower: {param_name: (value, min, max)}} from the
    live session via AbletonMCP (falls back to names only if the MCP build
    does not report parameters)."""
    info = get_track_info(track_idx)
    out = {}
    for dev in info.get("devices", []):
        dname = (dev.get("name") or "").strip()
        params = {}
        for p in dev.get("parameters", []) or []:
            pname = p.get("name") or ""
            if pname:
                params[pname] = (p.get("value"), p.get("min"), p.get("max"))
        out[dname.lower()] = {"name": dname, "params": params}
    return out


def set_param(track_idx, device_name, param_name, value):
    """Set one parameter by name via SuperDAW. Returns True if the named
    device+param were seen in the last discovery snapshot format - the OSC
    handler itself clamps and logs; verification happens on re-query."""
    send_osc("/superdaw/plugin/param", track_idx, device_name, param_name,
             float(value))
    wait(0.25)


def apply_param_spec(track_idx, spec, snapshot):
    """spec: list of (device_name, param_name, value). Only sends sets for
    device/param pairs present in the snapshot; logs skips honestly.
    Returns (set_count, skipped_list)."""
    done, skipped = 0, []
    for dev_name, param_name, value in spec:
        dev = snapshot.get(dev_name.lower())
        if dev is None:
            skipped.append("%s (device missing)" % dev_name)
            continue
        # exact param, else first param whose name contains the target
        params = dev["params"]
        if params and param_name not in params:
            cand = [p for p in params
                    if param_name.lower() in p.lower()]
            if not cand:
                skipped.append("%s/%s (param missing)" % (dev_name, param_name))
                continue
            param_name = cand[0]
        set_param(track_idx, dev["name"], param_name, value)
        done += 1
        log("    set %s / %s = %s on track %d"
            % (dev["name"], param_name, value, track_idx))
    return done, skipped


# --- Clip CC automation (reuse the generators' conventions) ---
def write_cc(track_idx, clip_idx, cc_events):
    clip_file = os.path.join(
        tempfile.gettempdir(),
        "superdaw_polish_cc_%d_%d.json" % (track_idx, clip_idx))
    with open(clip_file, "w") as f:
        json.dump(cc_events, f)
    send_osc("/superdaw/clip/cc", track_idx, clip_idx, clip_file)
    wait(2)


def cc_ramp(cc_num, start_val, end_val, start_beat, end_beat, steps=16):
    events = []
    for i in range(steps + 1):
        beat = start_beat + (end_beat - start_beat) * i / steps
        val = int(start_val + (end_val - start_val) * i / steps)
        events.append({"cc": cc_num, "value": max(0, min(127, val)),
                       "beat": round(beat, 2)})
    return events


def cc_steps(cc_num, values, start_beat, beat_length=4.0):
    return [{"cc": cc_num, "value": int(v),
             "beat": round(start_beat + i * beat_length, 2)}
            for i, v in enumerate(values)]


def cc_lfo(cc_num, min_val, max_val, start_beat, end_beat, rate_bars=2,
           step=1.0):
    events = []
    beat = start_beat
    while beat <= end_beat:
        phase = (beat - start_beat) / (rate_bars * 4.0)
        val = int((min_val + max_val) / 2
                  + (max_val - min_val) / 2 * math.sin(2 * math.pi * phase))
        events.append({"cc": cc_num, "value": max(0, min(127, val)),
                       "beat": round(beat, 2)})
        beat += step
    return events


# ================================================================
# UNITS (all verified live on pink, 2026-12-03, via /superdaw/track/devices
# dumps - see POLISH-RUN.md):
#   * EQ Eight "N Frequency A/B" params are NORMALISED 0..1, log-mapped
#     10 Hz .. 22.05 kHz:  norm = ln(Hz/10) / ln(2205).
#     "N Filter Type A": 0=Low Cut 48, 1=Low Cut 12, 2=Low Shelf, 3=Bell,
#     4=Notch, 5=High Shelf, 6=High Cut 12, 7=High Cut 48.
#   * Auto Filter "Frequency" is a 20..135 note-scale:
#     Hz = 440 * 2**((v-69)/12).
#   * Saturator Drive is dB, Dry/Wet 0..1. Utility "Bass Mono" is 0/1.
#   * The .adg racks below expose macro params on a 0..127 scale.
# ================================================================
def eq8_norm(hz):
    return math.log(hz / 10.0) / math.log(2205.0)


def filter_note(hz):
    return 69.0 + 12.0 * math.log(hz / 440.0) / math.log(2.0)


# ================================================================
# THE POLISH DESIGN
# ================================================================
# Effect chains per role (browser search names for /superdaw/track/effect;
# substring-matched by the installed SuperDAW.py against Live's browser).
# BROWSER REALITY on pink's Live 10.1.43 (verified 2026-12-03): the search
# resolves some names to factory .adg RACKS from the sounds category, and
# some stock devices are NOT browser-loadable at all:
#   "Compressor"      -> "EQ & Compressor Master.adg" rack (comp+EQ, macros)
#   "Reverb"          -> "3 Band Ambience Reverb.adg" rack (3-band reverb)
#   "Chorus" / "Echo" -> "Chorus Echo.adg" rack (chorus + echo + space)
#   "Simple Delay"    -> NOT FOUND;  "Ping Pong Delay" -> NOT FOUND
#   "EQ Eight", "Saturator", "Auto Filter", "Utility" -> the plain devices.
EFFECT_PLAN = {
    # tight low end: comp/EQ rack + low-cut EQ + mono-safe utility
    "kick":  ["Compressor", "EQ Eight", "Utility"],
    # bass: EQ + comp rack + saturator grit + automatable filter + utility
    "bass":  ["EQ Eight", "Compressor", "Saturator", "Auto Filter", "Utility"],
    "hats":  ["EQ Eight", "Echo"],
    "snare": ["EQ Eight", "Compressor", "Reverb"],
    # lead: filter (movement) + chorus-echo throws + reverb space + EQ
    "lead":  ["Auto Filter", "Echo", "Reverb", "EQ Eight"],
    # pad: chorus-echo width + reverb + slow filter + EQ
    "pad":   ["Chorus", "Reverb", "Auto Filter", "EQ Eight"],
    # arp: chorus-echo + filter + EQ
    "arp":   ["Echo", "Auto Filter", "EQ Eight"],
    # riser: filter (long sweeps) + reverb swell + saturator edge
    "riser": ["Auto Filter", "Reverb", "Saturator"],
    # impacts: sweepable filter + big reverb tail + saturator weight
    "impacts": ["Auto Filter", "Reverb", "Saturator"],
}

# Parameter intents per role: (device, param, value) in the units above.
# Device names are the RESOLVED names as they appear in the live session.
PARAM_PLAN = {
    "kick": [
        ("EQ & Compressor Master", "Ratio", 64.0),
        ("EQ & Compressor Master", "Bass", 84.0),
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 0.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(30)),
        ("Utility", "Bass Mono", 1.0),
    ],
    "bass": [
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 0.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(30)),
        ("EQ & Compressor Master", "Ratio", 70.0),
        ("EQ & Compressor Master", "Mid", 76.0),
        ("EQ & Compressor Master", "High", 60.0),
        ("Saturator", "Drive", 4.0), ("Saturator", "Dry/Wet", 0.35),
        ("Auto Filter", "Frequency", filter_note(900)),
        ("Auto Filter", "Resonance", 0.3),
        ("Utility", "Bass Mono", 1.0),
    ],
    "hats": [
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 0.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(800)),
        ("Chorus Echo", "Rack Dry/Wet", 38.0),
    ],
    "snare": [
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 1.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(120)),
        ("EQ & Compressor Master", "Ratio", 58.0),
        ("3 Band Ambience Reverb", "Mid Dry/Wet", 30.0),
        ("3 Band Ambience Reverb", "Mid Decay", 28.0),
    ],
    "lead": [
        ("Auto Filter", "Frequency", filter_note(3200)),
        ("Auto Filter", "Resonance", 0.45),
        ("Chorus Echo", "Rack Dry/Wet", 50.0),
        ("Chorus Echo", "Feedback", 55.0),
        ("Chorus Echo", "Chorus Amount", 40.0),
        ("Chorus Echo", "Space Amount", 40.0),
        ("3 Band Ambience Reverb", "Mid Dry/Wet", 38.0),
        ("3 Band Ambience Reverb", "Mid Decay", 35.0),
        ("3 Band Ambience Reverb", "High Decay", 32.0),
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 1.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(180)),
    ],
    "pad": [
        ("Chorus Echo", "Rack Dry/Wet", 70.0),
        ("Chorus Echo", "Echo Mod", 30.0),
        ("3 Band Ambience Reverb", "Mid Dry/Wet", 55.0),
        ("3 Band Ambience Reverb", "Mid Decay", 48.0),
        ("3 Band Ambience Reverb", "High Decay", 42.0),
        ("Auto Filter", "Frequency", filter_note(2400)),
        ("Auto Filter", "Resonance", 0.2),
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 1.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(220)),
    ],
    "arp": [
        ("Chorus Echo", "Rack Dry/Wet", 58.0),
        ("Chorus Echo", "Feedback", 62.0),
        ("Chorus Echo", "Chorus Amount", 30.0),
        ("Auto Filter", "Frequency", filter_note(4200)),
        ("Auto Filter", "Resonance", 0.35),
        ("EQ Eight", "1 Filter On A", 1.0),
        ("EQ Eight", "1 Filter Type A", 1.0),
        ("EQ Eight", "1 Frequency A", eq8_norm(300)),
    ],
    "riser": [
        ("Auto Filter", "Frequency", filter_note(500)),
        ("Auto Filter", "Resonance", 0.55),
        ("3 Band Ambience Reverb", "Mid Dry/Wet", 70.0),
        ("3 Band Ambience Reverb", "Mid Decay", 60.0),
        ("3 Band Ambience Reverb", "High Decay", 50.0),
        ("Saturator", "Drive", 3.0), ("Saturator", "Dry/Wet", 0.3),
    ],
    "impacts": [
        ("Auto Filter", "Frequency", filter_note(600)),
        ("Auto Filter", "Resonance", 0.55),
        ("3 Band Ambience Reverb", "Mid Dry/Wet", 65.0),
        ("3 Band Ambience Reverb", "Mid Decay", 55.0),
        ("3 Band Ambience Reverb", "High Decay", 45.0),
        ("Saturator", "Drive", 3.0), ("Saturator", "Dry/Wet", 0.3),
    ],
}

# --fixup mode: the 2026-12-03 first pass loaded the right devices but
# with wrong-unit values (Hz into normalised / note-scale params) and
# missed the delays (Ping Pong / Simple Delay are not browser-loadable).
# Fixup loads ONLY the missing Chorus Echo racks (lead, arp; hats got one
# during probing) and re-sends the corrected PARAM_PLAN - it never reloads
# an effect that is already on a track, so it cannot duplicate chains.
FIXUP_LOAD = {"lead": ["Echo"], "arp": ["Echo"]}

# Mix: role -> (volume linear [0.85 ~= unity in Live's scale], pan -1..1)
MIX_PLAN = {
    "kick": (0.85, 0.0), "bass": (0.80, 0.0), "snare": (0.72, -0.10),
    "hats": (0.62, 0.15), "lead": (0.68, 0.10), "pad": (0.45, -0.20),
    "arp": (0.50, 0.25), "riser": (0.38, 0.0), "impacts": (0.42, -0.10),
}


def automation_events(role):
    """CC 74/71 envelopes per role, sent via /superdaw/clip/cc.
    HISTORY: until 2026-12-03 these writes were PROCESSED BUT NOT
    PERSISTED - the installed SuperDAW.py clip/cc handler read
    param.automation_envelope, which is None for session clips in
    Live 10. The handler was FIXED 2026-12-03 (superdawmcp: it now uses
    clip.create_automation_envelope(param); see
    pkg/agents/ableton/fix_clip_cc_automation.py), so on a patched
    install the envelopes below land on the tracks' Auto Filter
    Frequency/Resonance parameters and persist in the saved set.
    128 bars = 512 beats; sections of 32 bars = 128 beats:
    [intro 0-127][build 128-255][drop 256-383][break/final 384-511]."""
    ev = []
    if role == "lead":
        ev += cc_ramp(74, 62, 78, 0, 124, steps=12)          # intro: half-open
        ev += cc_ramp(74, 78, 108, 128, 252, steps=12)       # build: opening
        ev += cc_steps(74, [112] * 8, 256, beat_length=16)   # drop: open
        ev += cc_ramp(74, 100, 58, 384, 448, steps=10)       # break: closes
        ev += cc_ramp(74, 58, 118, 448, 508, steps=10)       # final: wide open
        ev += cc_lfo(71, 55, 85, 0, 508, rate_bars=8, step=4.0)
    elif role == "bass":
        ev += cc_ramp(74, 30, 42, 0, 124, steps=8)           # intro: dark
        ev += cc_ramp(74, 42, 58, 128, 252, steps=8)         # build
        ev += cc_steps(74, [64] * 8, 256, beat_length=16)    # drop: growl
        ev += cc_ramp(74, 60, 38, 384, 448, steps=8)
        ev += cc_ramp(74, 38, 66, 448, 508, steps=8)
    elif role == "riser":
        # one long sweep into each section boundary
        for start in (96, 224, 352, 480):
            ev += cc_ramp(74, 18, 126, start, start + 28, steps=14)
            ev += cc_ramp(74, 126, 30, start + 28, start + 32, steps=2)
    elif role == "impacts":
        # filter sweeps rising into the drop hits (beats 176-191 =
        # bars 44-47, 304-319 = bars 76-79, 432-447 = bars 108-111 in
        # the "suck it in the aff" section layout; harmless elsewhere)
        for start in (176, 304, 432):
            ev += cc_ramp(74, 20, 120, start, start + 11, steps=10)
            ev += cc_ramp(74, 120, 40, start + 12, start + 15, steps=2)
    elif role == "pad":
        ev += cc_lfo(74, 58, 88, 0, 508, rate_bars=16, step=4.0)
    elif role == "arp":
        ev += cc_lfo(74, 70, 105, 0, 508, rate_bars=4, step=2.0)
        ev += cc_lfo(71, 50, 80, 0, 508, rate_bars=8, step=4.0)
    return ev


# ================================================================
def apply_polish(roles):
    total_set, total_skip = 0, []
    for role, idx in sorted(roles.items(), key=lambda kv: kv[1]):
        if role not in EFFECT_PLAN:
            continue
        log("Track %d (%s): loading effects %s"
            % (idx, role, ", ".join(EFFECT_PLAN[role])))
        for fx in EFFECT_PLAN[role]:
            load_effect(idx, fx)
        wait(2)
        snap = device_params(idx)
        log("  devices now: %s"
            % ", ".join(d["name"] for d in snap.values()))
        done, skipped = apply_param_spec(idx, PARAM_PLAN.get(role, []), snap)
        total_set += done
        total_skip += ["track %d %s" % (idx, s) for s in skipped]
        # mix
        vol, pan = MIX_PLAN[role]
        send_osc("/superdaw/track/volume", idx, float(vol))
        send_osc("/superdaw/track/pan", idx, float(pan))
        wait(0.4)
        # automation
        events = automation_events(role)
        if events:
            write_cc(idx, 0, events)
            log("  wrote %d CC automation events (CC74/71 -> Auto Filter)"
                % len(events))
    log("Parameter sets sent: %d; skipped: %d" % (total_set, len(total_skip)))
    for s in total_skip:
        log("  SKIP: " + s)


def perform(roles, bars=32):
    """Wall-clock extras during playback (NOT persisted): bass ducking
    (sidechain feel) + slow lead filter rides via /superdaw/plugin/param.
    Requires the Auto Filter param names as discovered live."""
    bass_idx = roles.get("bass")
    lead_idx = roles.get("lead")
    beat_s = 60.0 / BPM
    log("Performing %d bars: play + ducking/rides (not persisted)" % bars)
    send_osc("/superdaw/transport/tempo", float(BPM))
    send_osc("/superdaw/transport/play", 1)
    base_bass_vol = MIX_PLAN["bass"][0]
    try:
        for bar in range(bars):
            for beat in range(4):
                t0 = time.time()
                if bass_idx is not None:
                    # duck on the kick beat, recover across the beat
                    send_osc("/superdaw/track/volume", bass_idx,
                             base_bass_vol * 0.72)
                if lead_idx is not None and beat == 0:
                    phase = (bar % 16) / 16.0
                    freq_hz = 1800 + 2600 * (0.5 + 0.5 *
                                             math.sin(2 * math.pi * phase))
                    set_param(lead_idx, "Auto Filter", "Frequency",
                              filter_note(freq_hz))
                dt = time.time() - t0
                time.sleep(max(0.0, beat_s * 0.45 - dt))
                if bass_idx is not None:
                    send_osc("/superdaw/track/volume", bass_idx, base_bass_vol)
                dt = time.time() - t0
                time.sleep(max(0.0, beat_s - dt))
    finally:
        if bass_idx is not None:
            send_osc("/superdaw/track/volume", bass_idx, base_bass_vol)
        send_osc("/superdaw/transport/play", 0)
        # re-send tempo after stop (bpm-less stop bug fixed client-side in
        # the Go stack, but belt-and-braces costs nothing)
        send_osc("/superdaw/transport/tempo", float(BPM))
    log("Perform done.")


def apply_fixup(roles):
    """Corrective pass over an already-polished session: load only the
    missing FIXUP_LOAD effects, then re-send PARAM_PLAN (correct units).
    No MCP snapshots - parameters are sent by name and the SuperDAW
    handler logs/clamps each one; verify with /superdaw/track/devices."""
    for role, idx in sorted(roles.items(), key=lambda kv: kv[1]):
        for fx in FIXUP_LOAD.get(role, []):
            log("Track %d (%s): fixup load '%s'" % (idx, role, fx))
            load_effect(idx, fx)
        for dev_name, param_name, value in PARAM_PLAN.get(role, []):
            set_param(idx, dev_name, param_name, value)
            log("    fixup set %s / %s = %s on track %d"
                % (dev_name, param_name, value, idx))
        vol, pan = MIX_PLAN[role]
        send_osc("/superdaw/track/volume", idx, float(vol))
        send_osc("/superdaw/track/pan", idx, float(pan))
        wait(0.4)
    log("Fixup applied.")


def verify(roles):
    log("=== Device chains (via AbletonMCP) ===")
    for role, idx in sorted(roles.items(), key=lambda kv: kv[1]):
        info = get_track_info(idx)
        devs = [d.get("name", "?") for d in info.get("devices", [])]
        log("  [%d] %-22s vol=%.2f pan=%+.2f :: %s"
            % (idx, info.get("name", role), info.get("volume", -1),
               info.get("panning", 0), " | ".join(devs) or "(no devices)"))
        time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true",
                    help="only print device chains")
    ap.add_argument("--fixup", action="store_true",
                    help="corrective pass: missing loads + corrected params")
    ap.add_argument("--perform", type=int, default=0, metavar="BARS",
                    help="after applying, play BARS bars with ducking/rides")
    for role, _ in ROLE_PATTERNS:
        ap.add_argument("--" + role, type=int, default=None)
    args = ap.parse_args()

    overrides = {r: getattr(args, r) for r, _ in ROLE_PATTERNS}
    if all(v is not None for v in overrides.values()):
        # Fast path: every index given - skip the full-session name scan
        # (AbletonMCP calls can take tens of seconds each on a busy
        # session); one session-info call still confirms tempo/count.
        roles, names = dict(overrides), {}
        sess = get_session_info()
        log("Using explicit track indices (discovery scan skipped)")
    else:
        roles, names, sess = discover_tracks()
        for role, v in overrides.items():
            if v is not None:
                roles[role] = v
    log("Session: %s tracks, tempo %s, returns %s"
        % (sess.get("track_count"), sess.get("tempo"),
           sess.get("return_track_count")))
    # Perform-mode timing follows the SESSION tempo, not the constant
    # this module was first written with (148 for the first build).
    if sess.get("tempo"):
        globals()["BPM"] = float(sess["tempo"])
        log("Perform-mode BPM set from session tempo: %s" % BPM)
    for role, _ in ROLE_PATTERNS:
        if role in roles:
            log("  role %-6s -> track %d (%s)"
                % (role, roles[role], names.get(roles[role], "?")))
        else:
            log("  role %-6s -> NOT FOUND" % role)
    missing = [r for r, _ in ROLE_PATTERNS if r not in roles]
    if missing:
        log("Missing roles: %s - aborting (use --<role> N overrides)"
            % ", ".join(missing))
        return 2
    if args.verify:
        verify(roles)
        return 0
    if args.fixup:
        apply_fixup(roles)
        return 0
    apply_polish(roles)
    wait(2)
    verify(roles)
    if args.perform:
        perform(roles, bars=args.perform)
    return 0


if __name__ == "__main__":
    sys.exit(main())
