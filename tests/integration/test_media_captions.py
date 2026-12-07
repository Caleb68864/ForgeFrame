"""Rendered proofs for word captions on synthetic videos."""
from __future__ import annotations

import subprocess
from pathlib import Path
from uuid import uuid4

import pytest

from tests._testkit import call_tool, make_test_clip, requires_ffmpeg_ffprobe
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.pipelines._common import escape_filter_path
from workshop_video_brain.edit_mcp.server.bundles.media_captions import media_captions

pytestmark = requires_ffmpeg_ffprobe


def _fixture(tmp_path: Path):
    source = make_test_clip(tmp_path / "in.mp4", kind="color", color="blue", size=(360, 640), duration=4.0,
                            with_audio=True)
    values = [("so", .2, .5), ("today", .6, 1.1), ("we", 1.2, 1.5), ("are", 1.6, 1.9),
              ("making", 2.0, 2.5), ("a", 2.6, 2.7), ("bag", 2.8, 3.4)]
    words = [WordTiming(word=w, start=s, end=e) for w, s, e in values]
    transcript = tmp_path / "words.json"
    transcript.write_text(Transcript(asset_id=uuid4(), segments=[TranscriptSegment(start_seconds=.2, end_seconds=3.4,
                                  text="so today we are making a bag", words=words)]).to_json(), encoding="utf-8")
    return source, transcript


def _data(result):
    assert result["status"] == "success", result
    return result["data"]


@pytest.mark.parametrize("preset", ["classic", "sweep", "pop"])
def test_08_burn_makes_a_file_of_the_right_length(tmp_path, preset):
    source, transcript = _fixture(tmp_path)
    data = _data(call_tool(media_captions, str(source), str(transcript), preset=preset,
                           output_dir=str(tmp_path / "out")))
    asset = probe_media(Path(data["output_path"]))
    assert Path(data["output_path"]).is_file()
    assert asset.duration_seconds == pytest.approx(4.0, abs=.25)
    assert (asset.width, asset.height) == (360, 640)
    assert asset.channels > 0


def _frame(path, at, target, PIL):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", str(path), "-frames:v", "1", str(target)],
                   check=True, capture_output=True, timeout=60)
    with PIL.open(target) as image:
        return image.convert("L")


def test_09_burn_changes_the_picture(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    source, transcript = _fixture(tmp_path)
    data = _data(call_tool(media_captions, str(source), str(transcript), preset="pop",
                           output_dir=str(tmp_path / "out")))
    output = Path(data["output_path"])
    with _frame(source, .8, tmp_path / "source-caption.png", PIL) as a, \
            _frame(output, .8, tmp_path / "output-caption.png", PIL) as b:
        assert sum(abs(x - y) for x, y in zip(a.getdata(), b.getdata())) / (a.width * a.height) > .5
    with _frame(source, 3.8, tmp_path / "source-clear.png", PIL) as a, \
            _frame(output, 3.8, tmp_path / "output-clear.png", PIL) as b:
        assert sum(abs(x - y) for x, y in zip(a.getdata(), b.getdata())) / (a.width * a.height) < 2.0


def test_10_window_burn_is_shorter(tmp_path):
    source, transcript = _fixture(tmp_path)
    data = _data(call_tool(media_captions, str(source), str(transcript), start_seconds=1.0, end_seconds=3.0,
                           output_dir=str(tmp_path / "out")))
    assert probe_media(Path(data["output_path"])).duration_seconds == pytest.approx(2.0, abs=.25)
    assert data["word_count"] == 6


def test_11_file_mode_output_is_loadable(tmp_path):
    source, transcript = _fixture(tmp_path)
    data = _data(call_tool(media_captions, str(source), str(transcript), output="file",
                           output_dir=str(tmp_path / "out")))
    command = ["ffmpeg", "-v", "error", "-i", str(source), "-vf",
               f"ass={escape_filter_path(data['ass_path'])}",
               "-frames:v", "1", "-f", "null", "-"]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
