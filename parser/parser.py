#!/usr/bin/env python3
"""
Layer — Ableton .als file parser.

Usage:
    python parser.py <path/to/project.als>

Decompresses the gzip-wrapped XML, extracts semantic metadata, and prints
structured JSON. Safe to round-trip: does not modify the source file.
"""

import gzip
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


# Fields that Ableton updates on every save regardless of creative changes.
# These must be stripped before diffing so the changeset reflects actual edits.
VOLATILE_FIELDS = {
    "OverwriteProtectionNumber",
    "LastModifiedDate",
    "LivePackName",
    "LivePackId",
}

TRACK_TYPES = {"AudioTrack", "MidiTrack", "ReturnTrack", "MasterTrack"}


def load_als(path: str) -> ET.Element:
    """Decompress and parse an .als file, returning the XML root element."""
    p = Path(path)

    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")

    if p.suffix.lower() != ".als":
        raise ValueError(f"Expected a .als file, got: {p.suffix!r}")

    try:
        with gzip.open(p, "rb") as f:
            raw_xml = f.read()
    except gzip.BadGzipFile:
        raise ValueError(f"Not a valid gzip file — may not be an Ableton .als: {path}")
    except OSError as e:
        raise ValueError(f"Could not read file: {e}")

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as e:
        raise ValueError(f"XML parse error — file may be corrupt: {e}")

    if root.tag != "Ableton":
        raise ValueError(
            f"Unexpected XML root tag {root.tag!r}; expected 'Ableton'. "
            "This may not be an Ableton project file."
        )

    return root


def extract_version(root: ET.Element) -> str:
    """Extract the Ableton Live version from the XML root attributes."""
    major = root.get("MajorVersion", "?")
    minor = root.get("MinorVersion", "?")
    # MinorVersion looks like "11.3.2r1" — take the numeric prefix
    minor_clean = minor.split("r")[0] if minor != "?" else minor
    return f"{major}.{minor_clean}" if major != "?" else minor_clean


def extract_tempo(live_set: ET.Element) -> float | None:
    """
    Tempo lives at:
    LiveSet > MasterTrack > DeviceChain > Mixer > Tempo > AutomationTarget + Value
    The actual BPM is on a child <Value> element's Value attribute.
    """
    path = "MasterTrack/DeviceChain/Mixer/Tempo/Value"
    node = live_set.find(path)
    if node is not None:
        try:
            return float(node.get("Value", ""))
        except (ValueError, TypeError):
            pass

    # Fallback: some versions store it directly on Tempo
    tempo_node = live_set.find("MasterTrack/DeviceChain/Mixer/Tempo")
    if tempo_node is not None:
        try:
            return float(tempo_node.get("Value", ""))
        except (ValueError, TypeError):
            pass

    return None


def extract_time_signature(live_set: ET.Element) -> str | None:
    """
    Time signature numerator/denominator live under:
    LiveSet > MasterTrack > DeviceChain > Mixer > TimeSignature
    Denominator is stored as a power-of-2 index (0=1, 1=2, 2=4, 3=8, 4=16).
    """
    ts_node = live_set.find("MasterTrack/DeviceChain/Mixer/TimeSignature")
    if ts_node is None:
        return None

    num_node = ts_node.find("TimeSignatures/RemoteableTimeSignature/Numerator")
    den_node = ts_node.find("TimeSignatures/RemoteableTimeSignature/Denominator")

    if num_node is None or den_node is None:
        # Older schema: attributes directly on TimeSignature
        num = ts_node.get("Numerator")
        den = ts_node.get("Denominator")
    else:
        num = num_node.get("Value")
        den = den_node.get("Value")

    if num is None or den is None:
        return None

    try:
        numerator = int(num)
        den_index = int(den)
        denominator = 2**den_index if den_index >= 0 else int(den)
        return f"{numerator}/{denominator}"
    except (ValueError, TypeError):
        return f"{num}/{den}"


def extract_tracks(live_set: ET.Element) -> list[dict]:
    """Extract track metadata from LiveSet > Tracks."""
    tracks_node = live_set.find("Tracks")
    if tracks_node is None:
        return []

    tracks = []
    for track_type in TRACK_TYPES:
        for track in tracks_node.findall(track_type):
            name_node = track.find("Name/EffectiveName")
            name = name_node.get("Value", "Unnamed") if name_node is not None else "Unnamed"

            # Count clips across all clip slots
            clip_count = (
                len(track.findall(".//AudioClip"))
                + len(track.findall(".//MidiClip"))
            )

            # Flag third-party plugin presence (stored as opaque hex blobs)
            has_plugins = bool(
                track.findall(".//PluginDevice")
                or track.findall(".//VstPluginInfo")
                or track.findall(".//Vst3PluginInfo")
                or track.findall(".//AuPluginInfo")
            )

            tracks.append(
                {
                    "name": name,
                    "type": track_type,
                    "clip_count": clip_count,
                    "has_third_party_plugins": has_plugins,
                }
            )

    return tracks


def parse_als(path: str) -> dict:
    """
    Full parse pipeline: decompress → parse XML → extract metadata → return dict.

    Does not modify the source file. Safe to call on any .als file.
    """
    root = load_als(path)

    live_set = root.find("LiveSet")
    if live_set is None:
        raise ValueError("Malformed .als: no <LiveSet> element found inside <Ableton>")

    tracks = extract_tracks(live_set)
    clip_count_total = sum(t["clip_count"] for t in tracks)

    return {
        "ableton_version": extract_version(root),
        "tempo": extract_tempo(live_set),
        "time_signature": extract_time_signature(live_set),
        "track_count": len(tracks),
        "clip_count_total": clip_count_total,
        "tracks": tracks,
    }


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage: python parser.py <path/to/project.als>", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]

    try:
        result = parse_als(path)
        print(json.dumps(result, indent=2))
    except (FileNotFoundError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
