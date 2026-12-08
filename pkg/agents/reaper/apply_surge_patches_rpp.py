#!/usr/bin/env python3
"""
apply_surge_patches_rpp.py - Transfer the SuperDAW psytrance Surge XT role
patches into a REAPER project (.rpp).

WHY THIS WORKS (verified on pink, 2026-12-03):
- REAPER stores a VST3 plugin's state in the .rpp <VST ...> chunk as two
  base64 blocks: a short REAPER config line, then the plugin's own state
  stream. For Surge XT that stream is:
      8-byte REAPER prefix (d1c40000 01000000) + the exact "sub3" stream
      Ableton stores as ProcessorState (sub3 + u32 len + 24 zeros + the
      revision-24 patch XML + trailer).
- So the patch designs from surge_patches.py (repo root) apply unchanged:
  this tool decodes each Surge chunk, rewrites the XML parameter values
  per track role with surge_patches.modify_state(), and re-encodes.
- Synth roles (bass/lead/pad/arp, riser->lead) are IDENTICAL to the
  Ableton set's patches. Drum roles are NEW Surge-synthesized one-shot
  patches (kick/hats/snare below): the Ableton build used the sampled
  808 Core Kit, which REAPER does not have, so there is no Ableton patch
  to match for drums - these are the port's documented drum strategy.

Usage:
    apply_surge_patches_rpp.py apply  <in.rpp> <out.rpp>
    apply_surge_patches_rpp.py verify <file.rpp>
"""

import base64
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, REPO_ROOT)

import surge_patches as sp  # noqa: E402  (repo root)

# --- drum patch designs (same Surge parameter space as surge_patches) ------
DRUM_PATCHES = {
    # Synthesized kick: dark sine-ish thump via low cutoff + huge env sweep,
    # zero sustain - a one-shot. (Oscillator stays saw; the filter/env do
    # the work - documented approximation, no samples involved.)
    "kick": {
        "meta_name": "Psy Kick",
        "params": {
            "a_filter1_cutoff": -0.50,
            "a_filter1_resonance": 0.20,
            "a_filter1_envmod": 24.0,
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -8.0, "a_env1_decay": -4.5,
            "a_env1_sustain": 0.0, "a_env1_release": -5.0,
            "a_env2_attack": -8.0, "a_env2_decay": -3.5,
            "a_env2_sustain": 0.0, "a_env2_release": -5.0,
            "a_polymode": 1,
            "a_portamento": -8.0,
            "a_osc1_param5": 0.05,
            "a_osc1_param6": 1,
        },
    },
    # Synthesized hats: bright, very short, zero sustain ticks.
    "hats": {
        "meta_name": "Psy Hats",
        "params": {
            "a_filter1_cutoff": 3.30,
            "a_filter1_resonance": 0.10,
            "a_filter1_envmod": 0.0,
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -8.0, "a_env1_decay": -5.0,
            "a_env1_sustain": 0.0, "a_env1_release": -6.0,
            "a_env2_attack": -8.0, "a_env2_decay": -5.5,
            "a_env2_sustain": 0.0, "a_env2_release": -6.0,
            "a_polymode": 1,
            "a_portamento": -8.0,
            "a_osc1_param5": 0.05,
            "a_osc1_param6": 1,
        },
    },
    # Synthesized snare: mid-bright burst, short decay, no sustain.
    "snare": {
        "meta_name": "Psy Snare",
        "params": {
            "a_filter1_cutoff": 2.20,
            "a_filter1_resonance": 0.30,
            "a_filter1_envmod": 8.0,
            "a_filter1_keytrack": 0.0,
            "a_env1_attack": -8.0, "a_env1_decay": -4.0,
            "a_env1_sustain": 0.10, "a_env1_release": -5.0,
            "a_env2_attack": -8.0, "a_env2_decay": -4.0,
            "a_env2_sustain": 0.0, "a_env2_release": -5.0,
            "a_polymode": 1,
            "a_portamento": -8.0,
            "a_osc1_param5": 0.05,
            "a_osc1_param6": 1,
        },
    },
}
sp.PATCHES.update(DRUM_PATCHES)

# Exact track name -> role (the Phase 2 track layout is fixed by the manifest)
TRACK_ROLES = {
    "Kick": "kick",
    "HiHats": "hats",
    "Snare": "snare",
    "Psy Bass": "bass",
    "Lead": "lead",
    "Pad": "pad",
    "Arp": "arp",
    "Riser": "lead",
}

B64_LINE = re.compile(rb"^[A-Za-z0-9+/=]+$")
TRACK_NAME = re.compile(rb"^    NAME (.+?)\r?$")
VST_HEADER = re.compile(rb"^(\s*)<VST \"VST3i: Surge XT")


def wrap_b64(raw, indent, crlf=False):
    enc = base64.b64encode(raw)
    tail = b"\r" if crlf else b""
    return [indent + enc[i:i + 128] + tail for i in range(0, len(enc), 128)]


def process(lines, apply_changes):
    """Walk .rpp lines; yield (out_lines, rows). rows: per-Surge-chunk info."""
    out = []
    rows = []
    track_name = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m = TRACK_NAME.match(line)
        if m:
            track_name = m.group(1).strip().strip(b'"').decode("utf-8", "replace")
        vm = VST_HEADER.match(line)
        if not vm:
            out.append(line)
            i += 1
            continue
        indent = vm.group(1) + b"  "
        crlf = line.endswith(b"\r")
        # header, then 1 config b64 line, then state b64 lines
        out.append(line)
        i += 1
        out.append(lines[i])  # config line, untouched
        i += 1
        all_lines = []
        all_raw = []
        while i < len(lines) and B64_LINE.match(lines[i].strip()):
            all_lines.append(lines[i].strip())
            all_raw.append(lines[i])
            i += 1
        # The chunk holds TWO base64 streams: the component state (ends at
        # the first line containing '=' padding) and a short tail stream
        # (Surge: one line, 6 zero bytes - the controller state). Merging
        # them makes strict base64 decoders (Python 3.15) fail with
        # "excess data after padding", and would corrupt the tail.
        cut = next((k for k, s in enumerate(all_lines) if b"=" in s), len(all_lines) - 1)
        state_lines, tail_lines = all_lines[:cut + 1], all_lines[cut + 1:]
        raw = base64.b64decode(b"".join(state_lines))
        prefix, sub = raw[:8], raw[8:]
        assert sub.startswith(b"sub3"), f"unexpected Surge state on track {track_name}"
        role = TRACK_ROLES.get(track_name or "")
        if apply_changes and role:
            sub = sp.modify_state(sub, role)
            raw = prefix + sub
            out.extend(wrap_b64(raw, indent, crlf))
            out.extend(all_raw[cut + 1:])
        else:
            out.extend(all_raw)
        # read-back info from the (possibly modified) state
        _, doc, _ = sp.split_patch_doc(sub)
        row = {"track": track_name, "role": role, "patch": sp.patch_name(doc)}
        for k in sp.KEY_PARAMS:
            row[k] = sp.get_param(doc, k)
        rows.append(row)
    return out, rows


def read_lines(path):
    with open(path, "rb") as f:
        return f.read().split(b"\n")


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "apply":
        lines = read_lines(sys.argv[2])
        out, rows = process(lines, apply_changes=True)
        with open(sys.argv[3], "wb") as f:
            f.write(b"\n".join(out))
        for r in rows:
            print(f"patched {r['track']}: role={r['role']} patch={r['patch']} "
                  f"cutoff={r['a_filter1_cutoff']} reso={r['a_filter1_resonance']}")
        print(f"{len(rows)} Surge chunk(s) processed")
    elif len(sys.argv) >= 2 and sys.argv[1] == "verify":
        lines = read_lines(sys.argv[2])
        _, rows = process(lines, apply_changes=False)
        for r in rows:
            print(r)
        print(f"{len(rows)} Surge chunk(s) found")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
