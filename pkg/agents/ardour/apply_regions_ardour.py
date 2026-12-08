#!/usr/bin/env python3
"""apply_regions_ardour.py -- Phase 2 Ardour port, step 2 (superdawmcp).

Patches a session produced by build_psytrance_ardour.lua:
  1. Splits psytrance_128.mid into per-track SMF files (channel normalized
     to 0) and copies them into interchange/<session>/midifiles/.
  2. Adds a <Source type="midi"> per track, a whole-file <Region> in
     <Regions>, and a placed <Region> in each track's playlist. (Ardour 8's
     headless Lua cannot create MIDI sources/regions -- RegionFactory only
     offers clone_region -- so the saved session XML is patched directly;
     Ardour then loads the regions as ordinary imported MIDI.)
  3. Sets the session tempo to 148 BPM in <TempoMap>.
  4. Applies the per-role Surge XT patches (surge_patches.py) to each
     track's VST3 <chunk> component state, and sets track volume/pan from
     the manifest.
The .ardour file is backed up to <name>.ardour.prepatch first.

Usage: apply_regions_ardour.py <session_dir> <session_name> <psytrance_128.mid> <manifest.json>
"""
import base64
import json
import math
import shutil
import struct
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # repo root: surge_patches.py
import surge_patches  # noqa: E402

SUPERCLOCK = 282_240_000  # Ardour Temporal superclocks per second
TEMPO_BPM = 148.0
TOTAL_BEATS = 512.0  # 128 bars of 4/4


# Drum patch designs: identical to pkg/agents/reaper/apply_surge_patches_rpp.py
# (synthesized one-shots; the Ableton build used the sampled 808 Core Kit,
# which neither REAPER nor Ardour has). Kept in sync by hand -- single design,
# two hosts.
DRUM_PATCHES = {
    "kick": {"meta_name": "Psy Kick", "params": {
        "a_filter1_cutoff": -0.50, "a_filter1_resonance": 0.20,
        "a_filter1_envmod": 24.0, "a_filter1_keytrack": 0.0,
        "a_env1_attack": -8.0, "a_env1_decay": -4.5, "a_env1_sustain": 0.0, "a_env1_release": -5.0,
        "a_env2_attack": -8.0, "a_env2_decay": -3.5, "a_env2_sustain": 0.0, "a_env2_release": -5.0,
        "a_polymode": 1, "a_portamento": -8.0, "a_osc1_param5": 0.05, "a_osc1_param6": 1}},
    "hats": {"meta_name": "Psy Hats", "params": {
        "a_filter1_cutoff": 3.30, "a_filter1_resonance": 0.10,
        "a_filter1_envmod": 0.0, "a_filter1_keytrack": 0.0,
        "a_env1_attack": -8.0, "a_env1_decay": -5.0, "a_env1_sustain": 0.0, "a_env1_release": -6.0,
        "a_env2_attack": -8.0, "a_env2_decay": -5.5, "a_env2_sustain": 0.0, "a_env2_release": -6.0,
        "a_polymode": 1, "a_portamento": -8.0, "a_osc1_param5": 0.05, "a_osc1_param6": 1}},
    "snare": {"meta_name": "Psy Snare", "params": {
        "a_filter1_cutoff": 2.20, "a_filter1_resonance": 0.30,
        "a_filter1_envmod": 8.0, "a_filter1_keytrack": 0.0,
        "a_env1_attack": -8.0, "a_env1_decay": -4.0, "a_env1_sustain": 0.10, "a_env1_release": -5.0,
        "a_env2_attack": -8.0, "a_env2_decay": -4.0, "a_env2_sustain": 0.0, "a_env2_release": -5.0,
        "a_polymode": 1, "a_portamento": -8.0, "a_osc1_param5": 0.05, "a_osc1_param6": 1}},
}
surge_patches.PATCHES.update(DRUM_PATCHES)

TRACK_SLUGS = {  # Ardour track name -> (mid file slug, surge role)
    "Kick": ("kick", "kick"), "HiHats": ("hihats", "hats"), "Snare": ("snare", "snare"),
    "Psy Bass": ("psy_bass", "bass"), "Lead": ("lead", "lead"), "Pad": ("pad", "pad"),
    "Arp": ("arp", "arp"), "Riser": ("riser", "lead"),  # riser uses the lead design (as in Ableton + REAPER)
}


# --- minimal SMF reader/writer (stdlib only), mirrors extract_psytrance_midi.py ---
def read_vlq(data, pos):
    value = 0
    while True:
        b = data[pos]; pos += 1
        value = (value << 7) | (b & 0x7F)
        if not (b & 0x80):
            return value, pos


def write_vlq(value):
    out = bytearray([value & 0x7F]); value >>= 7
    while value:
        out.insert(0, 0x80 | (value & 0x7F)); value >>= 7
    return bytes(out)


def parse_smf(path):
    data = Path(path).read_bytes()
    assert data[:4] == b"MThd"
    _fmt, ntrks, ppq = struct.unpack(">HHH", data[8:14])
    pos = 14
    tracks = []
    for _ in range(ntrks):
        assert data[pos:pos + 4] == b"MTrk"
        tlen = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        pos += 8
        end = pos + tlen
        events, tick, status = [], 0, None
        name = None
        while pos < end:
            delta, pos = read_vlq(data, pos)
            tick += delta
            b = data[pos]
            if b & 0x80:
                status = b; pos += 1
            if status == 0xFF:
                mtype = data[pos]; pos += 1
                mlen, pos = read_vlq(data, pos)
                payload = data[pos:pos + mlen]; pos += mlen
                if mtype == 0x03:
                    name = payload.decode("utf-8", "replace")
                events.append((tick, bytes([0xFF, mtype]) + write_vlq(mlen) + payload))
            elif status in (0xF0, 0xF7):
                mlen, pos = read_vlq(data, pos)
                payload = data[pos:pos + mlen]; pos += mlen
                events.append((tick, bytes([status]) + write_vlq(mlen) + payload))
            else:
                n = 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
                payload = data[pos:pos + n]; pos += n
                events.append((tick, bytes([status]) + payload))
        tracks.append((name, events))
    return ppq, tracks


def write_track_mid(path, name, events, ppq=480):
    """Single-track SMF, all channel messages forced to channel 0, tempo 148."""
    evs = []
    for tick, msg in events:
        if msg[0] == 0xFF and msg[1] == 0x2F:
            continue  # drop original end-of-track; re-added below
        if msg[0] < 0xF0:
            msg = bytes([(msg[0] & 0xF0)]) + msg[1:]  # channel -> 0
        evs.append((tick, msg))
    tempo_us = int(round(60_000_000 / TEMPO_BPM))
    head = [(0, b"\xff\x03" + write_vlq(len(name)) + name.encode()),
            (0, b"\xff\x51\x03" + tempo_us.to_bytes(3, "big"))]
    body = bytearray(); last = 0
    for tick, msg in sorted(head + evs, key=lambda e: e[0]):
        body += write_vlq(tick - last) + msg; last = tick
    body += b"\x00\xff\x2f\x00"
    Path(path).write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, ppq)
                           + b"MTrk" + struct.pack(">I", len(body)) + bytes(body))


def region_elem(rid, name, source_id, length_sc, whole):
    return ET.Element("Region", {
        "name": name, "muted": "0", "opaque": "1", "locked": "0", "video-locked": "0",
        "automatic": "0", "whole-file": whole, "import": "0", "external": "0",
        "sync-marked": "0", "left-of-split": "0", "right-of-split": "0", "hidden": "0",
        "position-locked": "0", "valid-transients": "0", "start": "a0",
        "length": f"a{length_sc}@a0", "sync-position": "a0", "ancestral-start": "a0",
        "ancestral-length": "a0@a0", "stretch": "1", "shift": "1", "layering-index": "0",
        "id": str(rid), "type": "midi", "first-edit": "nothing",
        "source-0": str(source_id), "master-source-0": str(source_id), "channels": "1"})


def patch_surge_chunk(processor, role):
    """Patch the Surge component state inside Ardour's VST3 chunk.

    The chunk is a Steinberg VST3 PresetFile: a 48-byte header ('VST3',
    version, class id, int64 chunk-list offset), the 'Comp' component-state
    blob (which for Surge starts with the 'sub3' stream surge_patches knows),
    and a trailing 'List' index giving each chunk's offset/size. If the
    patched XML changes length, the header's list offset and the Comp size
    MUST be adjusted by the same delta, or Ardour rejects the chunk with
    "failed to load chunk-data" (found the hard way: 6 of 8 patches were
    silently dropped on load before this fix).
    """
    chunk_el = processor.find("./vst3/chunk")
    if chunk_el is None or not chunk_el.text:
        return False
    raw = base64.b64decode(chunk_el.text.strip())
    if raw[:4] != b"VST3":
        return False
    list_off = struct.unpack_from("<q", raw, 40)[0]
    if raw[list_off:list_off + 4] != b"List":
        return False
    count = struct.unpack_from("<i", raw, list_off + 4)[0]
    comp_off = comp_size = size_field_at = None
    p = list_off + 8
    for _ in range(count):
        cid = raw[p:p + 4]
        off, size = struct.unpack_from("<qq", raw, p + 4)
        if cid == b"Comp":
            comp_off, comp_size, size_field_at = off, size, p + 12
        p += 20
    if comp_off is None:
        return False
    comp = raw[comp_off:comp_off + comp_size]
    if not comp.startswith(b"sub3"):
        return False
    new_comp = surge_patches.modify_state(comp, role)
    delta = len(new_comp) - len(comp)
    out = bytearray(raw[:comp_off] + new_comp + raw[comp_off + comp_size:])
    struct.pack_into("<q", out, 40, list_off + delta)
    struct.pack_into("<q", out, size_field_at + delta, comp_size + delta)
    chunk_el.text = base64.b64encode(bytes(out)).decode()
    return True


def main():
    session_dir = Path(sys.argv[1]); session_name = sys.argv[2]
    mid_path = Path(sys.argv[3]); manifest = json.loads(Path(sys.argv[4]).read_text())
    ardour_file = session_dir / f"{session_name}.ardour"
    backup = session_dir / f"{session_name}.ardour.prepatch"
    shutil.copyfile(ardour_file, backup)
    print(f"backup: {backup}")

    ppq, smf_tracks = parse_smf(mid_path)
    notes_by_name = {}
    for name, events in smf_tracks:
        if name:
            notes_by_name[name] = events
    midifiles = session_dir / "interchange" / session_dir.name / "midifiles"
    midifiles.mkdir(parents=True, exist_ok=True)
    volpan = {t["name"]: (t["volume"], t["pan"]) for t in manifest["tracks"]}

    tree = ET.parse(ardour_file)
    root = tree.getroot()
    ident = int(root.get("id-counter"))

    # tempo
    tempo_el = root.find("./TempoMap/Tempos/Tempo")
    tempo_el.set("npm", "148"); tempo_el.set("enpm", "148")
    print("tempo set to 148")

    sources_el = root.find("Sources"); regions_el = root.find("Regions")
    playlists = {p.get("id"): p for p in root.find("Playlists")}
    length_sc = int(round(TOTAL_BEATS * (60.0 / TEMPO_BPM) * SUPERCLOCK))

    for route in root.find("Routes"):
        tname = route.get("name")
        if tname not in TRACK_SLUGS:
            continue
        slug, role = TRACK_SLUGS[tname]
        events = notes_by_name[tname]
        mid_name = f"{slug}.mid"
        write_track_mid(midifiles / mid_name, tname, events, ppq)
        sid, wid, rid = ident, ident + 1, ident + 2
        ident += 3
        sources_el.append(ET.Element("Source", {
            "name": mid_name, "take-id": "", "type": "midi", "flags": "", "id": str(sid),
            "origin": "", "captured-for": "", "channel": "0", "gain": "1"}))
        regions_el.append(region_elem(wid, slug, sid, length_sc, "1"))
        playlist = playlists[route.get("midi-playlist")]
        playlist.append(region_elem(rid, slug, sid, length_sc, "0"))
        # Surge patch
        proc = route.find(".//Processor[@name='Surge XT']")
        ok = patch_surge_chunk(proc, role) if proc is not None else False
        print(f"{tname}: mid={mid_name} source={sid} regions={wid}/{rid} surge_patch={ok}")
        # volume / pan
        vol, pan = volpan[tname]
        amp = route.find(".//Processor[@type='amp']")
        if amp is not None:
            gc = amp.find(".//Controllable[@name='gain']")
            if gc is not None:
                gc.set("value", repr(float(vol)))
        paz = route.find(".//Pannable/Controllable[@name='pan-azimuth']")
        if paz is not None:
            paz.set("value", repr((float(pan) + 1.0) / 2.0))
        print(f"   volume={vol} pan={pan} applied")

    root.set("id-counter", str(ident))
    tree.write(ardour_file, encoding="UTF-8", xml_declaration=True)
    print(f"wrote {ardour_file} ({ardour_file.stat().st_size} bytes), id-counter -> {ident}")


if __name__ == "__main__":
    main()
