"""Pure planning and tool validation tests for beat montage."""
from __future__ import annotations

from pathlib import Path

from workshop_video_brain.edit_mcp.pipelines.beat_montage import Segment, build_montage_graph, plan_montage
from workshop_video_brain.edit_mcp.server.bundles.media_beat_montage import media_beat_montage
from tests._testkit import call_tool


def test_01_plan_rotates_sources():
    segments = plan_montage([1, 2, 3], [2.5, 10.0])
    assert segments == [Segment(0, 0.0, 1.0), Segment(1, 0.0, 1.0), Segment(0, 1.0, 1.0)]


def test_02_plan_wraps_when_source_runs_out():
    segments = plan_montage([1.0, 2.0, 3.0, 4.0], [2.5])
    assert [segment.in_seconds for segment in segments] == [0.0, 1.0, 0.0, 1.0]


def test_03_plan_total_extends_last_segment():
    segments = plan_montage([1.0, 2.0, 4.0], [10.0], total=3.0)
    assert segments == [Segment(0, 0.0, 1.0), Segment(0, 1.0, 1.0), Segment(0, 2.0, 1.0)]


def test_04_plan_skips_too_close_boundary():
    segments = plan_montage([1.0, 1.1, 2.0], [10.0])
    assert len(segments) == 2


def test_05_plan_errors():
    import pytest

    with pytest.raises(ValueError):
        plan_montage([1], [])
    with pytest.raises(ValueError, match="need at least one cut"):
        plan_montage([], [10])
    with pytest.raises(ValueError, match="no source is at least"):
        plan_montage([2], [1])
    with pytest.raises(ValueError, match="61 segments is too many"):
        plan_montage(list(range(1, 62)), [100])


def test_06_plan_skips_short_source():
    assert plan_montage([1], [0.5, 10])[0].source_index == 1


def test_07_graph_shape():
    graph = build_montage_graph([Segment(0, 0, 1), Segment(1, 0, 1)], 320, 240, 25, 2)
    assert "[0:v]trim=start=0.000:end=1.000," in graph
    assert "[1:v]trim=" in graph
    assert "concat=n=2:v=1:a=0[v]" in graph
    assert "[2:a]atrim=start=0:end=2.000,asetpts=PTS-STARTPTS[a]" in graph


def test_08_tool_rejects_bad_input(tmp_path):
    import pytest

    src, music = tmp_path / "src.mp4", tmp_path / "music.mp3"
    src.write_bytes(b"x")
    music.write_bytes(b"x")
    cases = [
        ("nope", {}), ("[]", {}),
        (json_sources(src), {"intensity": "wild", "beats": "[1, 2, 3]"}),
        (json_sources(src), {"max_seconds": -1}),
    ]
    for source_value, params in cases:
        result = call_tool(media_beat_montage, source_value, str(music), **params)
        assert result["status"] == "error" and result["error_type"] == "invalid_input"
    result = call_tool(media_beat_montage, json_sources(tmp_path / "missing.mp4"), str(music), beats="[1]")
    assert result["error_type"] == "missing_file"


def json_sources(path: Path) -> str:
    import json
    return json.dumps([str(path)])


def test_09_tool_detects_beats_when_not_given(tmp_path, monkeypatch):
    import json
    from workshop_video_brain.edit_mcp.pipelines import beat_grid

    src, music = tmp_path / "src.mp4", tmp_path / "music.mp3"
    src.write_bytes(b"x")
    music.write_bytes(b"x")
    calls = []
    def fake_analyze(path, sensitivity):
        calls.append((path, sensitivity))
        return {"beats": []}

    monkeypatch.setattr(beat_grid, "analyze_beats", fake_analyze)
    result = call_tool(media_beat_montage, json.dumps([str(src)]), str(music), beats="")
    assert result["error_type"] == "invalid_input"
    assert len(calls) == 1 and calls[0][0] == music.resolve()
