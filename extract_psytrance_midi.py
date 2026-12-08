#!/usr/bin/env python3
"""
extract_psytrance_midi.py - DAW-agnostic source extraction for the SuperDAW
128-bar psytrance build (Phase 2 ports to REAPER / Ardour / anything).

Imports the pattern generators from build_psytrance_surge.py (same folder) so
the note data is NEVER retyped - it comes from the exact functions the
Ableton build used - and writes:

    psytrance_128.mid            Standard MIDI File, format 1, 148 BPM,
                                 128 bars, one track per role
    psytrance_128.manifest.json  track names / roles / note counts /
                                 volumes / pans / pitches summary

Stdlib only. Usage:
    python extract_psytrance_midi.py [out_dir]      # write .mid + manifest
    python extract_psytrance_midi.py --verify <file.mid> [manifest.json]
"""

import importlib.util
import json
import os
import struct
import sys

PPQ = 480
BPM = 148
BARS = 128
TOTAL_BEATS = BARS * 4

HERE = os.path.dirname(os.path.abspath(__file__))


def load_builder():
    path = os.path.join(HERE, "build_psytrance_surge.py")
    spec = importlib.util.spec_from_file_location("build_psytrance_surge", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # build only runs under __main__, safe
    return mod


# role -> (track name, builder call, volume, pan, instrument strategy)
def track_specs(b):
    return [
        ("Kick",    "Kick",    lambda: b.psykick_pattern(BARS),          0.85,  0.0, "drum-808"),
        ("HiHats",  "HiHats",  lambda: b.hihat_pattern(BARS),            0.70,  0.3, "drum-808"),
        ("Snare",   "Snare",   lambda: b.snare_pattern(BARS),            0.75, -0.2, "drum-808"),
        ("Psy Bass", "bass",   lambda: b.psybass_pattern(b.midi_pitch("A1"), BARS), 0.80, 0.0, "surge:bass"),
        ("Lead",    "lead",    lambda: b.lead_pattern(BARS),             0.60,  0.2, "surge:lead"),
        ("Pad",     "pad",     lambda: b.pad_pattern(BARS),              0.50, -0.3, "surge:pad"),
        ("Arp",     "arp",     lambda: b.arp_pattern(BARS),              0.55,  0.4, "surge:arp"),
        ("Riser",   "riser",   lambda: b.fx_riser_pattern(BARS),         0.40,  0.0, "surge:lead"),
    ]


def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append(0x80 | (n & 0x7F))
        n >>= 7
    return bytes(reversed(out))


def track_chunk(events):
    """events: list of (tick, bytes) already time-ordered; returns MTrk bytes."""
    data = bytearray()
    last = 0
    for tick, ev in events:
        data += vlq(tick - last)
        data += ev
        last = tick
    data += vlq(0) + b"\xff\x2f\x00"  # end of track
    return b"MTrk" + struct.pack(">I", len(data)) + bytes(data)


def name_event(name):
    raw = name.encode("utf-8")
    return b"\xff\x03" + vlq(len(raw)) + raw


def build_midi(tracks):
    """tracks: list of dicts with name + notes ([pitch, vel, dur, start, mute])."""
    chunks = []
    # Conductor track: tempo + time signature
    tempo_us = int(round(60_000_000 / BPM))
    ev = [
        (0, b"\xff\x58\x04\x04\x02\x18\x08"),                       # 4/4
        (0, b"\xff\x51\x03" + tempo_us.to_bytes(3, "big")),        # tempo
    ]
    chunks.append(track_chunk(ev))
    for ch, t in enumerate(tracks):
        events = [(0, name_event(t["name"]))]
        for (pitch, vel, dur, start, mute) in t["notes"]:
            if mute:
                continue
            on_tick = int(round(start * PPQ))
            off_tick = int(round((start + dur) * PPQ))
            events.append((on_tick, bytes([0x90 | ch, pitch, vel])))
            events.append((off_tick, bytes([0x80 | ch, pitch, 0])))
        # stable sort by tick; note-offs before note-ons at the same tick
        events.sort(key=lambda e: (e[0], 0 if e[1][0] & 0xF0 == 0x80 else 1))
        chunks.append(track_chunk(events))
    header = b"MThd" + struct.pack(">IHHH", 6, 1, len(chunks), PPQ)
    return header + b"".join(chunks)


def parse_midi(path):
    with open(path, "rb") as f:
        data = f.read()
    assert data[:4] == b"MThd", "not a MIDI file"
    fmt, ntrk, ppq = struct.unpack(">HHH", data[8:14])
    pos = 14
    tracks = []
    for _ in range(ntrk):
        assert data[pos:pos + 4] == b"MTrk", "bad track chunk"
        ln = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + ln]
        pos += 8 + ln
        tick = 0
        i = 0
        name = None
        notes = 0
        last_tick = 0
        running = None
        while i < len(body):
            # delta time
            delta = 0
            while True:
                byte = body[i]; i += 1
                delta = (delta << 7) | (byte & 0x7F)
                if not byte & 0x80:
                    break
            tick += delta
            last_tick = max(last_tick, tick)
            status = body[i]
            if status == 0xFF:
                mtype = body[i + 1]
                i += 2
                mlen = 0
                while True:
                    byte = body[i]; i += 1
                    mlen = (mlen << 7) | (byte & 0x7F)
                    if not byte & 0x80:
                        break
                payload = body[i:i + mlen]
                i += mlen
                if mtype == 0x03:
                    name = payload.decode("utf-8", "replace")
                running = None
            elif status in (0xF0, 0xF7):
                i += 1
                mlen = 0
                while True:
                    byte = body[i]; i += 1
                    mlen = (mlen << 7) | (byte & 0x7F)
                    if not byte & 0x80:
                        break
                i += mlen
                running = None
            else:
                if status & 0x80:
                    running = status
                    i += 1
                else:
                    status = running
                hi = status & 0xF0
                if hi in (0x80, 0x90, 0xA0, 0xB0, 0xE0):
                    if hi == 0x90 and body[i + 1] > 0:
                        notes += 1
                    i += 2
                elif hi in (0xC0, 0xD0):
                    i += 1
                else:
                    raise ValueError(f"unexpected status {status:#x}")
        tracks.append({"name": name, "notes": notes, "last_tick": last_tick})
    return {"format": fmt, "ppq": ppq, "tracks": tracks}


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--verify":
        mid = sys.argv[2]
        info = parse_midi(mid)
        print(json.dumps(info, indent=1))
        total_beats = max(t["last_tick"] for t in info["tracks"]) / info["ppq"]
        print(f"duration_beats={total_beats} bars={total_beats / 4}")
        return
    out_dir = sys.argv[1] if len(sys.argv) >= 2 else HERE
    os.makedirs(out_dir, exist_ok=True)
    b = load_builder()
    tracks = []
    manifest_tracks = []
    for name, role, gen, vol, pan, instr in track_specs(b):
        notes = gen()
        tracks.append({"name": name, "notes": notes})
        pitches = sorted({n[0] for n in notes})
        manifest_tracks.append({
            "name": name, "role": role, "instrument": instr,
            "note_count": len(notes),
            "pitches": pitches,
            "volume": vol, "pan": pan,
        })
        print(f"{name}: {len(notes)} notes")
    mid_path = os.path.join(out_dir, "psytrance_128.mid")
    with open(mid_path, "wb") as f:
        f.write(build_midi(tracks))
    manifest = {
        "title": "SuperDAW Psytrance 128",
        "bpm": BPM, "bars": BARS, "beats": TOTAL_BEATS,
        "ppq": PPQ, "source": "build_psytrance_surge.py pattern generators",
        "tracks": manifest_tracks,
        "total_notes": sum(t["note_count"] for t in manifest_tracks),
    }
    man_path = os.path.join(out_dir, "psytrance_128.manifest.json")
    with open(man_path, "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"wrote {mid_path}")
    print(f"wrote {man_path}")
    print(f"total notes: {manifest['total_notes']}")


if __name__ == "__main__":
    main()
