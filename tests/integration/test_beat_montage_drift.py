"""Rendered proofs that montage frame conversion does not accumulate drift."""
from __future__ import annotations

import json

import pytest

from tests._testkit import call_tool, make_test_clip, requires_ffmpeg_ffprobe
from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.server.bundles.media_beat_montage import media_beat_montage

pytestmark = requires_ffmpeg_ffprobe


def _render(tmp_path, fps: int) -> dict:
    """Render four quarter-second segments through the public montage tool."""
    source = make_test_clip(tmp_path / "source.mp4", kind="color", color="red", size=(320, 240), fps=30,
                            duration=3.0)
    music = make_test_clip(tmp_path / "music.mp3", kind="tone", duration=3.0)
    result = call_tool(
        media_beat_montage,
        json.dumps([str(source)]),
        str(music),
        intensity="aggressive",
        beats="[0.25, 0.5, 0.75, 1.0]",
        max_seconds=1.0,
        fps=fps,
        output_dir=str(tmp_path / "out"),
    )
    assert result["status"] == "success", result
    return result["data"]


def test_01_duration_matches_music(tmp_path):
    data = _render(tmp_path, fps=25)
    assert probe_media(data["output_path"]).duration_seconds == pytest.approx(1.0, abs=0.02)


def test_02_aligned_case_unchanged(tmp_path):
    data = _render(tmp_path, fps=30)
    assert probe_media(data["output_path"]).duration_seconds == pytest.approx(1.0, abs=0.02)
