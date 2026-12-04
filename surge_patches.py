#!/usr/bin/env python3
"""
surge_patches.py - Program real Surge XT patches for the SuperDAW psytrance build.

WHY THIS WORKS THE WAY IT DOES (all verified live on pink, 2026-12-03):
- Surge XT exposes exactly ONE parameter to Ableton Live ("Device On").
  No oscillator/filter/envelope parameter is settable via Live's
  DeviceParameter API or the SuperDAW /superdaw/plugin/param handler.
  (Evidence: /superdaw/track/devices dump on a Surge XT track.)
- Live 10's browser contains no VST3 preset items, so factory presets
  cannot be loaded by name/URI either. (Evidence: AbletonMCP browser walk.)
- BUT: a Surge XT instance's full patch is stored inside the .als file as
  the VST3 ProcessorState: hex-encoded bytes =
      "sub3" + u32le length + 24 zero bytes + XML document + trailer
  The XML document is Surge's own revision-24 patch format:
      <patch revision="24"><meta name="Init Saw" .../><parameters>
      <a_filter1_cutoff type="2" value="3.00000000000000"/> ... (558 params)
  Editing those values produces a patch in exactly the format Surge XT
  1.3.4 itself writes, and Surge loads it when the set is opened.

So this tool programs patches at the .als level:
    build in Live -> save .als -> surge_patches.py apply -> reopen in Live

Parameter units (Surge streaming space, calibrated against the Init Saw
state Surge itself saved):
- a_filter1_cutoff: log2(freq/440)  (Init 3.0 ~= 3.5 kHz; 0.67 ~= 700 Hz)
- a_filter1_resonance: 0..1
- a_filter1_envmod: filter-EG amount (semitone-ish scale, clamped by Surge)
- envelope times (a_env1_*/a_env2_*): log2(seconds)  (-8 ~= 4 ms, 0 = 1 s)
  env1 = filter EG, env2 = amp EG (both are set coherently per role)
- a_oscN_param5: unison detune 0..1 ; a_oscN_param6: unison voices (int)
- a_portamento: log2(seconds), -8 = off

Usage:
    surge_patches.py apply  <in.als> <out.als>   # apply role patches by track name
    surge_patches.py verify <file.als>           # print per-track patch summary
Track-name -> role mapping is in TRACK_ROLES below (substring match).
"""

import gzip
import re
import struct
import sys

PATCHES = {
    # Tight rolling psy bass: dark, punchy, mono, minimal detune.
    "bass": {
        "meta_name": "Psy Bass",
        "params": {
            "a_filter1_cutoff": 0.67,        # ~700 Hz
            "a_filter1_resonance": 0.35,
            "a_filter1_envmod": 18.0,        # strong filter-EG punch
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -8.0, "a_env1_decay": -3.5,
            "a_env1_sustain": 0.40, "a_env1_release": -5.0,
            "a_env2_attack": -8.0, "a_env2_decay": -3.0,
            "a_env2_sustain": 0.70, "a_env2_release": -5.0,
            "a_polymode": 1,                 # Mono
            "a_portamento": -8.0,            # off - tight
            "a_osc1_param5": 0.05,           # unison detune ~ none
            "a_osc1_param6": 1,              # 1 voice
        },
    },
    # Bright squelchy lead: high resonant cutoff, glide, longer release.
    "lead": {
        "meta_name": "Psy Lead",
        "params": {
            "a_filter1_cutoff": 3.30,        # ~4.3 kHz
            "a_filter1_resonance": 0.55,
            "a_filter1_envmod": 10.0,
            "a_filter1_keytrack": 0.33,
            "a_env1_attack": -8.0, "a_env1_decay": -1.5,
            "a_env1_sustain": 0.60, "a_env1_release": -3.0,
            "a_env2_attack": -8.0, "a_env2_decay": -1.0,
            "a_env2_sustain": 0.80, "a_env2_release": -2.5,
            "a_polymode": 1,                 # Mono
            "a_portamento": -3.0,            # ~125 ms glide
            "a_osc1_param5": 0.18,           # unison detune
            "a_osc1_param6": 3,              # 3 voices
            "a_mute_o2": 0,                  # osc2 on for thickness
            "a_level_o2": 0.50,
            "a_osc2_pitch": 0.07,            # +7 cents
            "a_osc2_param6": 1,
        },
    },
    # Wide slow pad: detuned unison saws x2 oscs, slow attack, long release.
    "pad": {
        "meta_name": "Psy Pad",
        "params": {
            "a_filter1_cutoff": 1.80,        # ~1.5 kHz
            "a_filter1_resonance": 0.15,
            "a_filter1_envmod": 4.0,
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -1.5, "a_env1_decay": -0.5,
            "a_env1_sustain": 0.85, "a_env1_release": 0.5,
            "a_env2_attack": -1.0, "a_env2_decay": -0.5,
            "a_env2_sustain": 0.90, "a_env2_release": 1.0,
            "a_polymode": 0,                 # Poly
            "a_portamento": -8.0,
            "a_osc1_param5": 0.38,           # wide detune
            "a_osc1_param6": 7,              # 7 voices
            "a_mute_o2": 0,
            "a_level_o2": 0.70,
            "a_osc2_pitch": -0.05,
            "a_osc2_param5": 0.30,
            "a_osc2_param6": 7,
            "a_drift": 0.25,                 # analog drift for movement
        },
    },
    # Full-On Lead (added 2026-12-03 for "suck it in the aff"):
    # brighter and wider than Psy Lead - higher cutoff, more resonance,
    # 5-voice unison, shorter glide, longer singing release.
    "fullon_lead": {
        "meta_name": "Full-On Lead",
        "params": {
            "a_filter1_cutoff": 3.60,        # ~5.2 kHz
            "a_filter1_resonance": 0.62,
            "a_filter1_envmod": 12.0,
            "a_filter1_keytrack": 0.33,
            "a_env1_attack": -8.0, "a_env1_decay": -1.2,
            "a_env1_sustain": 0.65, "a_env1_release": -2.8,
            "a_env2_attack": -8.0, "a_env2_decay": -0.8,
            "a_env2_sustain": 0.85, "a_env2_release": -2.2,
            "a_polymode": 1,                 # Mono
            "a_portamento": -3.3,            # ~100 ms glide
            "a_osc1_param5": 0.24,           # unison detune
            "a_osc1_param6": 5,              # 5 voices
            "a_mute_o2": 0,                  # osc2 on
            "a_level_o2": 0.45,
            "a_osc2_pitch": 0.10,            # +10 cents
            "a_osc2_param5": 0.20,
            "a_osc2_param6": 3,
        },
    },
    # Psy FX (added 2026-12-03): impacts / whooshes - huge slow filter
    # sweep from a dark base, long tails.
    "fx": {
        "meta_name": "Psy FX",
        "params": {
            "a_filter1_cutoff": 0.20,        # ~490 Hz base, env sweeps it
            "a_filter1_resonance": 0.60,
            "a_filter1_envmod": 26.0,        # massive filter-EG sweep
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -2.0, "a_env1_decay": 0.8,
            "a_env1_sustain": 0.25, "a_env1_release": 1.2,
            "a_env2_attack": -6.0, "a_env2_decay": 0.6,
            "a_env2_sustain": 0.50, "a_env2_release": 1.4,
            "a_polymode": 0,                 # Poly
            "a_portamento": -8.0,
            "a_osc1_param5": 0.05,
            "a_osc1_param6": 1,
            "a_drift": 0.10,
        },
    },
    # Plucky arp: bright-ish, resonant, zero-sustain envelopes.
    "arp": {
        "meta_name": "Psy Arp",
        "params": {
            "a_filter1_cutoff": 2.60,        # ~2.7 kHz
            "a_filter1_resonance": 0.45,
            "a_filter1_envmod": 14.0,
            "a_filter1_keytrack": 0.33,
            "a_env1_attack": -8.0, "a_env1_decay": -4.0,
            "a_env1_sustain": 0.10, "a_env1_release": -4.0,
            "a_env2_attack": -8.0, "a_env2_decay": -3.5,
            "a_env2_sustain": 0.00, "a_env2_release": -4.0,
            "a_polymode": 1,                 # Mono - no pile-up at 32nd notes
            "a_portamento": -8.0,
            "a_osc1_param5": 0.10,
            "a_osc1_param6": 1,
        },
    },
}

# Track name (substring, case-insensitive) -> role
TRACK_ROLES = [
    ("full-on lead", "fullon_lead"),
    ("impacts", "fx"),
    ("psy bass", "bass"),
    ("bass", "bass"),
    ("psy lead", "lead"),
    ("lead", "lead"),
    ("riser", "lead"),
    ("pad", "pad"),
    ("arp", "arp"),
]

KEY_PARAMS = [
    "a_filter1_cutoff", "a_filter1_resonance", "a_filter1_envmod",
    "a_env1_attack", "a_env1_decay", "a_env1_sustain", "a_env1_release",
    "a_env2_attack", "a_env2_sustain", "a_env2_release",
    "a_polymode", "a_portamento", "a_osc1_param5", "a_osc1_param6",
]


def fmt(v):
    if isinstance(v, int):
        return str(v)
    return f"{v:.14f}"


def decode_state(hex_bytes):
    return bytes.fromhex(re.sub(rb"\s+", b"", hex_bytes).decode())


def encode_state(state):
    return state.hex().encode()


def split_patch_doc(state):
    """Return (prefix, xml_doc, trailer) for a Surge ProcessorState."""
    ln = struct.unpack("<I", state[4:8])[0]
    return state[:32], state[32:32 + ln], state[32 + ln:]


def set_param(doc, name, value):
    pat = re.compile(rb"(<" + name.encode() + rb' type="\d+" value=")[^"]*(")')
    new, n = pat.subn(rb"\g<1>" + fmt(value).encode() + rb"\g<2>", doc)
    if n != 1:
        raise ValueError(f"param {name}: {n} occurrences")
    return new


def get_param(doc, name):
    m = re.search(rb"<" + name.encode() + rb' type="\d+" value="([^"]*)"', doc)
    return m.group(1).decode() if m else None


def patch_name(doc):
    m = re.search(rb'<meta name="([^"]*)"', doc)
    return m.group(1).decode() if m else "?"


def modify_state(state, role):
    spec = PATCHES[role]
    prefix, doc, trailer = split_patch_doc(state)
    doc = re.sub(rb'(<meta name=")[^"]*(")',
                 rb"\g<1>" + spec["meta_name"].encode() + rb"\g<2>", doc, count=1)
    for k, v in spec["params"].items():
        doc = set_param(doc, k, v)
    return prefix[:4] + struct.pack("<I", len(doc)) + prefix[8:] + doc + trailer


def track_segments(xml):
    """Yield (track_name, start, end) for each MidiTrack/AudioTrack element span."""
    segs = []
    for m in re.finditer(rb"<(MidiTrack|AudioTrack)[ >]", xml):
        segs.append(m.start())
    segs.append(len(xml))
    out = []
    for i in range(len(segs) - 1):
        seg = xml[segs[i]:segs[i + 1]]
        nm = re.search(rb"<Name>\s*<EffectiveName Value=\"([^\"]*)\"", seg)
        out.append((nm.group(1).decode() if nm else "?", segs[i], segs[i + 1]))
    return out


def role_for(track_name):
    low = track_name.lower()
    for sub, role in TRACK_ROLES:
        if sub in low:
            return role
    return None


def apply(in_path, out_path):
    with gzip.open(in_path, "rb") as f:
        xml = f.read()
    edits = []
    # Work from the end backwards so offsets stay valid.
    for name, start, end in reversed(track_segments(xml)):
        role = role_for(name)
        if not role:
            continue
        seg = xml[start:end]
        m = re.search(rb"<ProcessorState>(.*?)</ProcessorState>", seg, re.S)
        if not m:
            continue
        state = decode_state(m.group(1))
        if not state.startswith(b"sub3"):
            continue
        new_state = modify_state(state, role)
        seg_new = seg[:m.start(1)] + b"\r\n" + encode_state(new_state) + b"\r\n" + seg[m.end(1):]
        xml = xml[:start] + seg_new + xml[end:]
        edits.append((name, role))
    with gzip.open(out_path, "wb") as f:
        f.write(xml)
    return edits


def verify(path):
    with gzip.open(path, "rb") as f:
        xml = f.read()
    rows = []
    for name, start, end in track_segments(xml):
        seg = xml[start:end]
        for m in re.finditer(rb"<ProcessorState>(.*?)</ProcessorState>", seg, re.S):
            state = decode_state(m.group(1))
            if not state.startswith(b"sub3"):
                continue
            _, doc, _ = split_patch_doc(state)
            row = {"track": name, "patch": patch_name(doc)}
            for k in KEY_PARAMS:
                row[k] = get_param(doc, k)
            rows.append(row)
    return rows


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "apply":
        edits = apply(sys.argv[2], sys.argv[3])
        for name, role in edits:
            print(f"patched track '{name}' -> role '{role}'")
        print(f"{len(edits)} track(s) patched")
    elif len(sys.argv) >= 2 and sys.argv[1] == "verify":
        for row in verify(sys.argv[2]):
            print(row)
    else:
        print(__doc__)
        sys.exit(2)
