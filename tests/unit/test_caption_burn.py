"""Pure and tool-shell checks for caption file and burn orchestration."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from tests._testkit import assert_registered, call_tool
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.adapters.ffmpeg.runner import FFmpegResult
from workshop_video_brain.edit_mcp.pipelines.caption_ass import CaptionWord
from workshop_video_brain.edit_mcp.pipelines import caption_burn
from workshop_video_brain.edit_mcp.server.bundles.media_captions import media_captions


def _transcript(path: Path, word_timing: bool = True) -> Path:
    words = [WordTiming(word=w, start=float(i), end=float(i + 1)) for i, w in enumerate(("one", "two", "three"))]
    segments = [TranscriptSegment(start_seconds=0.0, end_seconds=3.0, text="one two three",
                                  words=words if word_timing else [])]
    path.write_text(Transcript(asset_id=uuid4(), segments=segments).to_json(), encoding="utf-8")
    return path


def _probe(monkeypatch, width=360, height=640):
    monkeypatch.setattr(caption_burn, "probe_media", lambda _: SimpleNamespace(width=width, height=height,
                                                                                 duration_seconds=4.0,
                                                                                 video_codec="h264"))


def test_01_load_words(tmp_path):
    path = _transcript(tmp_path / "words.json")
    assert caption_burn.load_caption_words(path) == [CaptionWord("one", 0, 1), CaptionWord("two", 1, 2),
                                                     CaptionWord("three", 2, 3)]
    segment = _transcript(tmp_path / "segment.json", False)
    with pytest.raises(ValueError, match="word timings"):
        caption_burn.load_caption_words(segment)


def test_02_clip_ass_is_shifted():
    ass = caption_burn.captions_ass_for_clip([CaptionWord("one", 0, 1), CaptionWord("two", 1, 2),
                                              CaptionWord("three", 2, 3)], "classic", 360, 640, 1.0, 2.0)
    dialogue = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
    assert dialogue and dialogue[0].startswith("Dialogue: 0,0:00:00.00,")
    assert all("two" in line for line in dialogue) and all("one" not in line and "three" not in line
                                                            for line in dialogue)


def test_03_file_mode_writes_ass(tmp_path, monkeypatch):
    _probe(monkeypatch)
    transcript = _transcript(tmp_path / "words.json")
    output = tmp_path / "captions.ass"
    result = caption_burn.caption_file(tmp_path / "input.mp4", transcript, "pop", output, mode="file")
    content = output.read_text(encoding="utf-8")
    assert content.startswith("[Script Info]") and "PlayResX: 360" in content
    assert result["word_count"] == 3 and result["group_count"] == 1


def test_04_burn_args(tmp_path, monkeypatch):
    calls = []
    result = FFmpegResult(success=True, input_path="in", output_path="out", command=[])
    monkeypatch.setattr(caption_burn, "run_ffmpeg", lambda *args, **kwargs: calls.append((args, kwargs)) or result)
    caption_burn.burn_captions(tmp_path / "in.mp4", tmp_path / "a.ass", tmp_path / "out.mp4", 1.0, 1.0)
    assert calls[-1][0][0][0] == "-vf" and calls[-1][0][0][1].startswith("ass=")
    assert calls[-1][1]["pre_input_args"] == ["-ss", "1.000"]
    assert "-t" in calls[-1][0][0] and "1.000" in calls[-1][0][0]
    caption_burn.burn_captions(tmp_path / "in.mp4", tmp_path / "a.ass", tmp_path / "out.mp4")
    assert calls[-1][1]["pre_input_args"] is None


def test_05_tool_rejects_bad_input(tmp_path, monkeypatch):
    _probe(monkeypatch)
    source = tmp_path / "video.mp4"
    source.touch()
    transcript = _transcript(tmp_path / "words.json")
    for args in ({"output": "gif"}, {"preset": "neon"}, {"start_seconds": -1},
                 {"start_seconds": 1, "end_seconds": 1}, {"start_seconds": float("nan")}):
        result = call_tool(media_captions, str(source), str(transcript), **args)
        assert result["status"] == "error" and result["error_type"] == "invalid_input"
    segment = _transcript(tmp_path / "segment.json", False)
    result = call_tool(media_captions, str(source), str(segment))
    assert result["error_type"] == "invalid_input"
    result = call_tool(media_captions, str(source), str(transcript), start_seconds=10, end_seconds=12)
    assert result["error_type"] == "invalid_input"
    result = call_tool(media_captions, str(tmp_path / "missing.mp4"), str(transcript))
    assert result["error_type"] == "missing_file"


def test_06_tool_file_mode(tmp_path, monkeypatch):
    _probe(monkeypatch)
    source = tmp_path / "video.mp4"
    source.touch()
    transcript = _transcript(tmp_path / "words.json")
    result = call_tool(media_captions, str(source), str(transcript), output="file", output_dir=str(tmp_path / "out"))
    assert result["status"] == "success" and result["data"]["mode"] == "file"
    assert Path(result["data"]["ass_path"]).name == "video_captions.ass"
    again = call_tool(media_captions, str(source), str(transcript), output="file", output_dir=str(tmp_path / "out"))
    assert again["error_type"] == "invalid_input"


def test_07_registered():
    assert_registered("media_captions")
