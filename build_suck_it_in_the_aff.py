#!/usr/bin/env python3
"""
"suck it in the aff" - FULL ON psytrance builder for Ableton Live 10
Standard via SuperDAW OSC (sibling of build_psytrance_surge.py).

147 BPM, F# root, 128 bars, sectioned arrangement:
  INTRO   bars   0-15    GROOVE bars 16-31    BUILD  bars 32-47
  DROP 1  bars 48-63     BREAK  bars 64-79    DROP 2 bars 80-111
  OUTRO   bars 112-127
Full-on signatures vs the earlier 148/A build:
- ROLLING bass: continuous driving 16ths on F#1 (MIDI 30) with octave
  pops - not the offbeat pattern of build_psytrance_surge.py.
- A written lead MELODY (F# Dorian motifs A/B with transposed
  variations) in the drops - not just arps.
- Extra FX track ("Impacts"): section-start booms + tonal whooshes.
Surge XT tracks load with Init Saw here; role patches are applied to
the saved .als afterwards by surge_patches.py (Psy Bass / Full-On Lead
/ Psy Pad / Psy Arp / Psy FX), because Surge exposes no patch
parameters to Live's API (verified 2026-12-03). Effect chains, mix and
CC automation are applied afterwards by polish_psytrance.py.
"""

import socket
import struct
import time
import json
import tempfile
import os

# --- OSC Transport (identical conventions to build_psytrance_surge.py) ---
UDP_HOST = "127.0.0.1"
UDP_PORT = 11000


def pad4(data):
    data = data + b"\x00"
    extra = (4 - len(data) % 4) % 4
    return data + b"\x00" * extra


def send_osc(address, *args):
    addr_bytes = pad4(address.encode("utf-8"))
    type_tag = b","
    data = b""
    for arg in args:
        if isinstance(arg, int):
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


def wait(secs):
    time.sleep(secs)


def get_track_index():
    path = os.path.join(tempfile.gettempdir(), "superdaw_track_created.txt")
    try:
        with open(path, "r") as f:
            return int(f.read().strip())
    except Exception:
        return -1


def create_track(name, track_type="midi"):
    send_osc("/superdaw/track/create", name, track_type)
    wait(1.5)
    idx = get_track_index()
    print(f"  Created track '{name}' at index {idx}")
    return idx


def load_instrument(track_idx, instrument_name):
    send_osc("/superdaw/track/instrument", track_idx, instrument_name)
    wait(8)
    print(f"  Loaded '{instrument_name}' on track {track_idx}")


def load_vst(track_idx, plugin_name):
    send_osc("/superdaw/track/vst", track_idx, plugin_name)
    wait(20)  # VST browser load measured ~14 s on pink
    print(f"  Loaded VST '{plugin_name}' on track {track_idx}")


def write_clip_from_file(track_idx, clip_idx, name, length, notes):
    clip_notes = []
    for n in notes:
        clip_notes.append({
            "pitch": n[0], "velocity": n[1], "duration": n[2],
            "start_beat": n[3], "mute": n[4],
        })
    clip_file = os.path.join(
        tempfile.gettempdir(), "superdaw_clip_%d_%d.json" % (track_idx, clip_idx))
    with open(clip_file, "w") as f:
        json.dump(clip_notes, f)
    send_osc("/superdaw/clip/fromfile", track_idx, clip_idx, clip_file)
    wait(2)


def set_volume(track_idx, volume_linear):
    send_osc("/superdaw/track/volume", track_idx, volume_linear)


def set_pan(track_idx, pan):
    send_osc("/superdaw/track/pan", track_idx, pan)


def transport(playing, bpm):
    send_osc("/superdaw/transport/tempo", float(bpm))
    send_osc("/superdaw/transport/play", 1 if playing else 0)


# --- Musical constants ---
BPM = 147
BARS = 128
BEATS = BARS * 4  # 512

# Sections: name -> (first_bar, last_bar_exclusive)
SECTIONS = {
    "INTRO": (0, 16), "GROOVE": (16, 32), "BUILD": (32, 48),
    "DROP1": (48, 64), "BREAK": (64, 80), "DROP2": (80, 112),
    "OUTRO": (112, 128),
}


def section_of(bar):
    for name, (a, b) in SECTIONS.items():
        if a <= bar < b:
            return name
    return "OUTRO"


def note(pitch, velocity, start_beat, duration_beats):
    return [pitch, velocity, duration_beats, start_beat, 0]


# F# Dorian: F# G# A B C# D# E (semitone offsets from root)
DORIAN = [0, 2, 3, 5, 7, 9, 10]
FS1 = 30   # F#1 - rolling bass root
FS4 = 66   # F#4 - lead/arp base


def scale_pitch(base, degree):
    """MIDI pitch for a Dorian scale degree (wraps by octave)."""
    return base + 12 * (degree // 7) + DORIAN[degree % 7]


# --- Patterns (section-aware) ---

def kick_pattern():
    notes = []
    for bar in range(BARS):
        sec = section_of(bar)
        if sec == "BREAK" and bar < 72:
            continue  # breakdown: kick out for the first half
        beats = range(4)
        if sec == "BREAK":
            beats = (0, 2)  # heartbeat kick in late breakdown
        for beat in beats:
            notes.append(note(36, 120, bar * 4.0 + beat, 0.25))
    return notes


def hats_pattern():
    notes = []
    for bar in range(BARS):
        sec = section_of(bar)
        base = bar * 4.0
        if sec == "INTRO" and bar < 8:
            continue
        if sec == "BREAK" and bar < 72:
            continue
        # closed 16ths (42); sparser in intro/outro/late-break (8ths)
        step = 2 if sec in ("INTRO", "OUTRO", "BREAK") else 1
        for i in range(0, 16, step):
            vel = 100 if i % 4 == 0 else (78 if i % 2 == 0 else 55)
            notes.append(note(42, vel, base + i * 0.25, 0.08))
        if sec not in ("INTRO", "OUTRO", "BREAK"):
            for i in range(2, 16, 4):  # offbeat open hats
                notes.append(note(46, 88, base + i * 0.25, 0.22))
    return notes


def snare_pattern():
    notes = []
    for bar in range(BARS):
        sec = section_of(bar)
        base = bar * 4.0
        if sec == "INTRO":
            continue
        if sec == "BREAK" and bar < 72:
            continue
        for beat in (1, 3):
            notes.append(note(38, 105, base + beat, 0.25))
            if sec in ("DROP1", "DROP2"):
                notes.append(note(39, 92, base + beat, 0.25))  # clap layer
        # crescendo rolls into the drops (last bar of BUILD / BREAK)
        if bar in (47, 79):
            for i in range(8):
                vel = int(55 + i * 9)
                notes.append(note(38, vel, base + 2.0 + i * 0.25, 0.12))
    return notes


def bass_pattern():
    """THE full-on rolling bass: continuous 16ths on F#1 with octave
    pops, section-aware density."""
    notes = []

    def rolling(bar, vel_scale=1.0, sparse=False):
        base = bar * 4.0
        for i in range(16):
            if sparse and i % 4 != 0:
                continue
            pitch = FS1 + 12 if i in (7, 15) else FS1  # octave pops
            vel = 112 if i % 4 == 0 else 96
            if pitch > FS1:
                vel = 108
            notes.append(note(pitch, int(vel * vel_scale),
                              base + i * 0.25, 0.22))

    for bar in range(BARS):
        sec = section_of(bar)
        if sec == "INTRO":
            if bar >= 4:
                rolling(bar, vel_scale=0.8, sparse=(bar < 8))
        elif sec in ("GROOVE", "BUILD", "DROP1", "DROP2"):
            rolling(bar)
        elif sec == "BREAK":
            if bar >= 76:
                rolling(bar, vel_scale=0.85, sparse=True)
        elif sec == "OUTRO":
            if bar < 124:
                rolling(bar, vel_scale=0.95)
            else:
                rolling(bar, vel_scale=0.7, sparse=True)
    return notes


# Lead melody motifs: (eighth_index, dorian_degree, len_eighths, vel)
# One motif = 4 bars = 32 eighth slots.
MOTIF_A = [
    (0, 0, 2, 100), (2, 2, 1, 95), (3, 3, 1, 95), (4, 4, 2, 105),
    (6, 3, 1, 90), (7, 2, 1, 90),
    (8, 4, 2, 105), (10, 5, 1, 100), (11, 4, 1, 95), (12, 6, 3, 110),
    (15, 5, 1, 95),
    (16, 4, 2, 100), (18, 3, 1, 95), (19, 2, 1, 90), (20, 0, 2, 100),
    (22, 2, 1, 90), (23, 3, 1, 95),
    (24, 4, 2, 105), (26, 5, 1, 100), (27, 6, 1, 105), (28, 7, 4, 115),
]
MOTIF_B = [
    (0, 7, 2, 110), (2, 6, 1, 100), (3, 5, 1, 95), (4, 4, 2, 105),
    (6, 5, 1, 95), (7, 6, 1, 100),
    (8, 7, 2, 112), (10, 6, 1, 100), (11, 5, 1, 95), (12, 4, 3, 105),
    (15, 3, 1, 90),
    (16, 2, 2, 95), (18, 3, 1, 95), (19, 4, 1, 100), (20, 5, 2, 105),
    (22, 4, 1, 95), (23, 3, 1, 90),
    (24, 2, 2, 95), (26, 3, 1, 95), (27, 2, 1, 90), (28, 0, 4, 110),
]


def place_motif(notes, motif, start_bar, transpose=0, vel_scale=1.0,
                first_eighths=None):
    for eighth, degree, length, vel in motif:
        if first_eighths is not None and eighth >= first_eighths:
            continue
        start = start_bar * 4.0 + eighth * 0.5
        pitch = scale_pitch(FS4, degree + transpose)
        notes.append(note(pitch, int(vel * vel_scale), start,
                          length * 0.5 * 0.9))


def lead_pattern():
    """Written full-on melody: motifs in the drops, teaser in the
    build, long tones in the breakdown, echo in the outro."""
    notes = []
    # BUILD teaser: first 2 bars of A, twice, bars 44-47
    place_motif(notes, MOTIF_A, 44, vel_scale=0.9, first_eighths=16)
    place_motif(notes, MOTIF_A, 46, vel_scale=0.95, first_eighths=16)
    # DROP 1 (bars 48-63): A A B A
    for j, motif in enumerate((MOTIF_A, MOTIF_A, MOTIF_B, MOTIF_A)):
        place_motif(notes, motif, 48 + j * 4)
    # BREAK (bars 64-79): long held tones + re-entry teaser at bar 78
    for k, degree in enumerate((0, 3, 4, 2)):
        notes.append(note(scale_pitch(FS4, degree), 72,
                          (64 + k * 4) * 4.0, 11.0))
    place_motif(notes, MOTIF_A, 78, vel_scale=0.7, first_eighths=16)
    # DROP 2 (bars 80-111): A B A+oct B A B+oct A+2oct
    seq = [(MOTIF_A, 0), (MOTIF_B, 0), (MOTIF_A, 7), (MOTIF_B, 0),
           (MOTIF_A, 0), (MOTIF_B, 7), (MOTIF_A, 7), (MOTIF_A, 14)]
    for j, (motif, tr) in enumerate(seq):
        place_motif(notes, motif, 80 + j * 4, transpose=tr)
    # OUTRO (bars 112-115): motif A, softer
    place_motif(notes, MOTIF_A, 112, vel_scale=0.7)
    return notes


# Pad chords (close voicings, rising top line): F#m - A - B - C#m
PAD_CHORDS = [
    [54, 57, 61],  # F#m
    [57, 61, 64],  # A
    [59, 63, 66],  # B
    [61, 64, 68],  # C#m
]
PAD_VEL = {"INTRO": 62, "GROOVE": 55, "BUILD": 58, "DROP1": 50,
           "BREAK": 68, "DROP2": 50, "OUTRO": 58}


def pad_pattern():
    notes = []
    for bar in range(BARS):
        if bar % 4:
            continue
        chord = PAD_CHORDS[(bar // 4) % 4]
        vel = PAD_VEL[section_of(bar)]
        if bar >= 124:
            vel = 45
        for pitch in chord:
            notes.append(note(pitch, vel, bar * 4.0, 15.8))
    return notes


def arp_pattern():
    notes = []
    cycle = [0, 2, 4, 6, 4, 2]
    for bar in range(BARS):
        sec = section_of(bar)
        base = bar * 4.0
        if sec == "INTRO" and bar < 8:
            continue
        if sec == "BREAK" and bar < 72:
            continue
        step = 0.5 if sec in ("INTRO", "GROOVE", "OUTRO", "BREAK") else 0.25
        transpose = 7 if (sec == "DROP2" and bar >= 96) else 0
        i = 0
        t = 0.0
        while t < 4.0:
            degree = cycle[i % len(cycle)] + transpose
            vel = 65 + (i % 4) * 10
            notes.append(note(scale_pitch(FS4, degree), vel,
                              base + t, 0.11))
            i += 1
            t += step
    return notes


def riser_pattern():
    notes = []
    # rising sweeps in the 4 bars before DROP 1 / DROP 2 / DROP-2 lift
    for start_bar in (44, 76, 108):
        for bar in range(4):
            b = start_bar + bar
            for i in range(16):
                pitch = 55 + bar * 8 + i // 2
                vel = int(55 + ((bar * 16 + i) / 64.0) * 65)
                notes.append(note(pitch, vel, b * 4.0 + i * 0.25, 0.2))
    # down-sweeps on the drop hits
    for b in (48, 80):
        for i in range(16):
            pitch = 84 - i * 1.5
            vel = int(95 - i * 3)
            notes.append(note(int(pitch), vel, b * 4.0 + i * 0.25, 0.2))
    return notes


def impacts_pattern():
    notes = []
    # section-start booms: sub thump + octave knock, long decay
    for bar in (16, 32, 48, 64, 80, 96, 112):
        notes.append(note(FS1, 127, bar * 4.0, 7.5))
        notes.append(note(FS1 + 12, 100, bar * 4.0, 7.5))
    # tonal whooshes rising into the drops
    for start_bar in (47, 79, 111):
        for i in range(16):
            vel = int(40 + (i / 15.0) * 70)
            notes.append(note(72 + i // 2, vel,
                              start_bar * 4.0 + i * 0.25, 0.2))
    return notes


# --- Build ---

TRACKS = [
    # (name, kind, pattern_fn, volume, pan)
    ("Kick", "808", kick_pattern, 0.85, 0.0),
    ("HiHats", "808", hats_pattern, 0.70, 0.3),
    ("Snare", "808", snare_pattern, 0.75, -0.2),
    ("Psy Bass", "surge", bass_pattern, 0.80, 0.0),
    ("Full-On Lead", "surge", lead_pattern, 0.62, 0.2),
    ("Pad", "surge", pad_pattern, 0.50, -0.3),
    ("Arp", "surge", arp_pattern, 0.55, 0.4),
    ("Riser", "surge", riser_pattern, 0.40, 0.0),
    ("Impacts", "surge", impacts_pattern, 0.45, -0.1),
]


def build():
    print("=" * 60)
    print('SUPERDAW BUILDER - "suck it in the aff" (FULL ON psytrance)')
    print("=" * 60)
    print(f"BPM: {BPM}  Root: F#  Bars: {BARS} "
          f"({BARS * 4 / BPM * 60:.1f} seconds)")
    transport(False, BPM)
    wait(1)

    indices = {}
    for n, (name, kind, fn, vol, pan) in enumerate(TRACKS, 1):
        print(f"[{n}/{len(TRACKS)}] Creating '{name}'...")
        idx = create_track(name, "midi")
        if kind == "808":
            load_instrument(idx, "808 Core Kit")
        else:
            load_vst(idx, "Surge XT")
        notes = fn()
        print(f"  pattern: {len(notes)} notes")
        write_clip_from_file(idx, 0, name + " Main", BEATS, notes)
        set_volume(idx, vol)
        set_pan(idx, pan)
        indices[name] = idx
        print()

    print("Launching clips...")
    for idx in indices.values():
        send_osc("/superdaw/clip/launch", idx, 0)
        wait(0.3)
    print()
    print("Starting playback...")
    transport(True, BPM)
    print(f"Playing at {BPM} BPM!")
    print("Track layout:")
    for name, idx in indices.items():
        print(f"  Track {idx}: {name}")
    print(json.dumps(indices))


if __name__ == "__main__":
    build()
