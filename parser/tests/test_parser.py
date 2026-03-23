"""
Unit tests for parser.py.

Uses a synthetic in-memory .als (gzipped XML) so tests run without any
real Ableton project files. Covers the full parse pipeline and error paths.
"""

import gzip
import json
import sys
import textwrap
from io import BytesIO
from pathlib import Path
from unittest.mock import mock_open, patch

import pytest

# Make sure the parser module is importable from the tests/ directory
sys.path.insert(0, str(Path(__file__).parent.parent))

from parser import (
    extract_tempo,
    extract_time_signature,
    extract_tracks,
    extract_version,
    load_als,
    parse_als,
)
import xml.etree.ElementTree as ET


# ── Fixtures ──────────────────────────────────────────────────────────────────

MINIMAL_ALS_XML = textwrap.dedent("""\
    <?xml version="1.0" encoding="UTF-8"?>
    <Ableton MajorVersion="11" MinorVersion="11.3.2r1" Creator="Ableton Live 11.3.2">
      <LiveSet>
        <Tracks>
          <AudioTrack id="0">
            <Name>
              <EffectiveName Value="Kick" />
            </Name>
            <DeviceChain>
              <AudioOutputRouting />
            </DeviceChain>
            <ClipSlotList>
              <ClipSlot id="0"><ClipSlot.ClipSlot><AudioClip /></ClipSlot.ClipSlot></ClipSlot>
              <ClipSlot id="1"><ClipSlot.ClipSlot><AudioClip /></ClipSlot.ClipSlot></ClipSlot>
            </ClipSlotList>
          </AudioTrack>
          <MidiTrack id="1">
            <Name>
              <EffectiveName Value="Bass" />
            </Name>
            <DeviceChain />
            <ClipSlotList>
              <ClipSlot id="0"><ClipSlot.ClipSlot><MidiClip /></ClipSlot.ClipSlot></ClipSlot>
            </ClipSlotList>
          </MidiTrack>
        </Tracks>
        <MasterTrack>
          <DeviceChain>
            <Mixer>
              <Tempo>
                <Value Value="140.0" />
              </Tempo>
              <TimeSignature>
                <TimeSignatures>
                  <RemoteableTimeSignature>
                    <Numerator Value="4" />
                    <Denominator Value="2" />
                  </RemoteableTimeSignature>
                </TimeSignatures>
              </TimeSignature>
            </Mixer>
          </DeviceChain>
        </MasterTrack>
      </LiveSet>
    </Ableton>
""")


def make_als_bytes(xml: str = MINIMAL_ALS_XML) -> bytes:
    """Compress XML string as gzip bytes, mimicking a real .als file."""
    buf = BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(xml.encode("utf-8"))
    return buf.getvalue()


def make_root(xml: str = MINIMAL_ALS_XML) -> ET.Element:
    return ET.fromstring(xml)


# ── extract_version ───────────────────────────────────────────────────────────

class TestExtractVersion:
    def test_standard_version(self):
        root = make_root()
        assert extract_version(root) == "11.11.3.2"

    def test_missing_major(self):
        root = ET.fromstring('<Ableton MinorVersion="10.1.0r5" />')
        version = extract_version(root)
        assert "10.1.0" in version

    def test_no_version_attributes(self):
        root = ET.fromstring("<Ableton />")
        version = extract_version(root)
        assert version  # should not crash, returns something


# ── extract_tempo ─────────────────────────────────────────────────────────────

class TestExtractTempo:
    def test_reads_tempo_from_value_child(self):
        root = make_root()
        live_set = root.find("LiveSet")
        assert extract_tempo(live_set) == 140.0

    def test_returns_none_when_missing(self):
        live_set = ET.fromstring("<LiveSet><MasterTrack /></LiveSet>")
        assert extract_tempo(live_set) is None

    def test_non_integer_tempo(self):
        xml = textwrap.dedent("""\
            <LiveSet>
              <MasterTrack>
                <DeviceChain>
                  <Mixer>
                    <Tempo><Value Value="93.5" /></Tempo>
                  </Mixer>
                </DeviceChain>
              </MasterTrack>
            </LiveSet>
        """)
        live_set = ET.fromstring(xml)
        assert extract_tempo(live_set) == 93.5


# ── extract_time_signature ────────────────────────────────────────────────────

class TestExtractTimeSignature:
    def test_standard_4_4(self):
        root = make_root()
        live_set = root.find("LiveSet")
        # Denominator Value="2" → 2^2 = 4, so 4/4
        assert extract_time_signature(live_set) == "4/4"

    def test_3_4(self):
        xml = textwrap.dedent("""\
            <LiveSet>
              <MasterTrack>
                <DeviceChain>
                  <Mixer>
                    <TimeSignature>
                      <TimeSignatures>
                        <RemoteableTimeSignature>
                          <Numerator Value="3" />
                          <Denominator Value="2" />
                        </RemoteableTimeSignature>
                      </TimeSignatures>
                    </TimeSignature>
                  </Mixer>
                </DeviceChain>
              </MasterTrack>
            </LiveSet>
        """)
        live_set = ET.fromstring(xml)
        assert extract_time_signature(live_set) == "3/4"

    def test_returns_none_when_missing(self):
        live_set = ET.fromstring("<LiveSet><MasterTrack /></LiveSet>")
        assert extract_time_signature(live_set) is None


# ── extract_tracks ────────────────────────────────────────────────────────────

class TestExtractTracks:
    def test_extracts_audio_and_midi_tracks(self):
        root = make_root()
        live_set = root.find("LiveSet")
        tracks = extract_tracks(live_set)
        types = [t["type"] for t in tracks]
        assert "AudioTrack" in types
        assert "MidiTrack" in types

    def test_track_names(self):
        root = make_root()
        live_set = root.find("LiveSet")
        tracks = extract_tracks(live_set)
        names = {t["name"] for t in tracks}
        assert "Kick" in names
        assert "Bass" in names

    def test_clip_counts(self):
        root = make_root()
        live_set = root.find("LiveSet")
        tracks = extract_tracks(live_set)
        kick = next(t for t in tracks if t["name"] == "Kick")
        bass = next(t for t in tracks if t["name"] == "Bass")
        assert kick["clip_count"] == 2
        assert bass["clip_count"] == 1

    def test_no_tracks_node(self):
        live_set = ET.fromstring("<LiveSet />")
        assert extract_tracks(live_set) == []

    def test_plugin_flag_false_when_no_plugins(self):
        root = make_root()
        live_set = root.find("LiveSet")
        tracks = extract_tracks(live_set)
        for track in tracks:
            assert track["has_third_party_plugins"] is False

    def test_plugin_flag_true_when_vst_present(self):
        xml = textwrap.dedent("""\
            <LiveSet>
              <Tracks>
                <AudioTrack id="0">
                  <Name><EffectiveName Value="Synth" /></Name>
                  <DeviceChain>
                    <DeviceChain.DeviceChain>
                      <PluginDevice id="0">
                        <VstPluginInfo><FileName Value="Serum.vst" /></VstPluginInfo>
                      </PluginDevice>
                    </DeviceChain.DeviceChain>
                  </DeviceChain>
                </AudioTrack>
              </Tracks>
            </LiveSet>
        """)
        live_set = ET.fromstring(xml)
        tracks = extract_tracks(live_set)
        assert tracks[0]["has_third_party_plugins"] is True


# ── parse_als (integration — uses temp .als file) ─────────────────────────────

class TestParseAls:
    def test_full_parse_pipeline(self, tmp_path):
        als_file = tmp_path / "project.als"
        als_file.write_bytes(make_als_bytes())

        result = parse_als(str(als_file))

        assert "ableton_version" in result
        assert result["tempo"] == 140.0
        assert result["time_signature"] == "4/4"
        assert result["track_count"] == 2
        assert result["clip_count_total"] == 3  # 2 audio + 1 midi
        assert len(result["tracks"]) == 2

    def test_result_is_json_serialisable(self, tmp_path):
        als_file = tmp_path / "project.als"
        als_file.write_bytes(make_als_bytes())

        result = parse_als(str(als_file))
        serialised = json.dumps(result)  # should not raise
        assert serialised

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            parse_als("/nonexistent/path/project.als")

    def test_wrong_extension(self, tmp_path):
        bad_file = tmp_path / "project.txt"
        bad_file.write_text("not an als")
        with pytest.raises(ValueError, match="Expected a .als file"):
            parse_als(str(bad_file))

    def test_not_gzip(self, tmp_path):
        als_file = tmp_path / "corrupt.als"
        als_file.write_text("this is not gzipped xml")
        with pytest.raises(ValueError, match="Not a valid gzip file"):
            parse_als(str(als_file))

    def test_gzip_but_not_ableton_xml(self, tmp_path):
        als_file = tmp_path / "wrong.als"
        als_file.write_bytes(make_als_bytes("<NotAbleton />"))
        with pytest.raises(ValueError, match="Unexpected XML root tag"):
            parse_als(str(als_file))

    def test_no_live_set_element(self, tmp_path):
        xml = '<Ableton MajorVersion="11" MinorVersion="11.0.0r1"></Ableton>'
        als_file = tmp_path / "empty.als"
        als_file.write_bytes(make_als_bytes(xml))
        with pytest.raises(ValueError, match="no <LiveSet> element"):
            parse_als(str(als_file))
