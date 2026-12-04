"""Rendered proof for the plain-file beat montage tool."""
from __future__ import annotations

import json
import subprocess

import pytest

from tests._testkit import assert_registered, call_tool, make_test_clip, requires_ffmpeg_ffprobe
from workshop_video_brain.edit_mcp.server.bundles.media_beat_montage import media_beat_montage

pytestmark = requires_ffmpeg_ffprobe


def _inputs(tmp_path):
    red = make_test_clip(tmp_path / "red.mp4", kind="color", color="red", size=(320, 240), fps=30, duration=3.0)
    blue = make_test_clip(tmp_path / "blue.mp4", kind="color", color="blue", size=(640, 360), fps=25, duration=3.0)
    music = make_test_clip(tmp_path / "m.mp3", kind="tone", duration=6.0)
    return red, blue, music


def _ok(result):
    assert result["status"] == "success", result
    return result["data"]


def _center_pixel(video, at, png, PIL):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(video), "-frames:v", "1", str(png)],
                   check=True, capture_output=True, timeout=60)
    with PIL.open(png) as image:
        return image.convert("RGB").getpixel((image.width // 2, image.height // 2))


def test_10_montage_cuts_on_the_beats(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    red, blue, music = _inputs(tmp_path)
    assert_registered("media_beat_montage")
    data = _ok(call_tool(media_beat_montage, json.dumps([str(red), str(blue)]), str(music),
                         beats="[1.0, 2.0, 3.0]", intensity="aggressive", output_dir=str(tmp_path / "out")))
    assert data["segment_count"] == 3
    assert (data["width"], data["height"]) == (320, 240)
    assert data["duration_seconds"] == pytest.approx(3.0, abs=0.2)
    assert data["has_audio"]
    colors = [_center_pixel(data["output_path"], at, tmp_path / f"{at}.png", PIL) for at in (0.5, 1.5, 2.5)]
    assert colors[0][0] > 200 and colors[0][2] < 80
    assert colors[1][2] > 200 and colors[1][0] < 80
    assert colors[2][0] > 200 and colors[2][2] < 80


def test_11_max_seconds_limits_the_length(tmp_path):
    red, blue, music = _inputs(tmp_path)
    data = _ok(call_tool(media_beat_montage, json.dumps([str(red), str(blue)]), str(music),
                         beats="[1, 2, 3, 4, 5]", intensity="aggressive", max_seconds=2.0,
                         output_dir=str(tmp_path / "out")))
    assert data["duration_seconds"] == pytest.approx(2.0, abs=0.2)
    assert data["segment_count"] == 2


def test_12_source_without_video_is_unreadable(tmp_path):
    tone = make_test_clip(tmp_path / "t.wav", kind="tone", duration=3.0)
    music = make_test_clip(tmp_path / "m.mp3", kind="tone", duration=6.0)
    result = call_tool(media_beat_montage, json.dumps([str(tone)]), str(music), beats="[1, 2]",
                       output_dir=str(tmp_path / "out"))
    assert result["status"] == "error" and result["error_type"] == "media_unreadable"
    assert not list((tmp_path / "out").glob("*.mp4"))
