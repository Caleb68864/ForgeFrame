from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tests._testkit import call_tool, requires_ffmpeg_ffprobe
from workshop_video_brain.edit_mcp.server.bundles.media_reframe import media_reframe

pytestmark = requires_ffmpeg_ffprobe
PIL = pytest.importorskip("PIL.Image")
KEYS = '[{"t": 0, "x": 0.297}, {"t": 2, "x": 0.703}]'


def _source(tmp_path: Path) -> Path:
    src = tmp_path / "moving-box.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                    "color=c=black:s=640x360:r=25:d=4", "-f", "lavfi", "-i",
                    "color=c=white:s=40x40:r=25:d=4", "-filter_complex", "[0][1]overlay=x='40+130*t':y=150",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)], check=True, capture_output=True,
                   timeout=60)
    return src


def _render(src: Path, tmp_path: Path, **kwargs) -> dict:
    result = call_tool(media_reframe, str(src), aspect="9:16", height=320, start_seconds=1.0,
                       duration_seconds=2.0, output_dir=str(tmp_path / "out"), **kwargs)
    assert result["status"] == "success", result
    return result["data"]


def _white_columns(video: Path, at: float, png: Path) -> tuple[int, int] | None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(video), "-frames:v", "1", str(png)],
                   check=True, capture_output=True, timeout=60)
    with PIL.open(png) as image:
        gray = image.convert("L")
        width, height = gray.size
        xs = [x for x in range(width) for y in range(0, height, 4) if gray.getpixel((x, y)) > 200]
    return (min(xs), max(xs)) if xs else None


def test_04_keyframed_crop_follows_the_box(tmp_path):
    src = _source(tmp_path)
    data = _render(src, tmp_path, mode="crop", focus_keyframes=KEYS)

    for index, at in enumerate((0.0, 1.0, 1.9)):
        columns = _white_columns(Path(data["output_path"]), at, tmp_path / f"frame-{index}.png")
        assert columns is not None
        assert abs(sum(columns) / 2 - data["width"] / 2) <= 20


def test_05_static_crop_misses_the_box_at_start(tmp_path):
    src = _source(tmp_path)
    data = _render(src, tmp_path, mode="crop", focus_x=0.5)

    assert _white_columns(Path(data["output_path"]), 0.0, tmp_path / "static.png") is None


def test_06_smart_with_keyframes_reports_crop(tmp_path):
    src = _source(tmp_path)
    data = _render(src, tmp_path, mode="smart", focus_keyframes=KEYS)

    assert data["mode"] == "crop"
    assert data["focus_keyframes"] == 2


def test_07_output_size_and_duration(tmp_path):
    src = _source(tmp_path)
    data = _render(src, tmp_path, mode="crop", focus_keyframes=KEYS)

    assert data["height"] == 320
    assert data["width"] == 180
    assert data["duration_seconds"] == pytest.approx(2.0, abs=0.15)


def test_08_pad_with_keyframes_is_rejected_by_the_tool(tmp_path):
    src = _source(tmp_path)
    result = call_tool(media_reframe, str(src), aspect="9:16", height=320, mode="pad", focus_keyframes=KEYS,
                       output_dir=str(tmp_path / "out"))

    assert result["status"] == "error"
    assert "focus_keyframes" in result["message"]
    assert list((tmp_path / "out").glob("*.mp4")) == []
