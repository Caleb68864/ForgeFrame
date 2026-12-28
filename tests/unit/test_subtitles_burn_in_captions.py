"""Unit tests for the workspace word-caption burn-in mode."""
from __future__ import annotations

import inspect
from pathlib import Path
from uuid import uuid4

from tests._testkit import call_tool, unwrap
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.adapters.ffmpeg.runner import FFmpegResult
from workshop_video_brain.edit_mcp.server.bundles import subtitle_track


def _workspace(tmp_path: Path) -> tuple[Path, Path]:
    ws = tmp_path / "workspace"
    ws.mkdir()
    media = ws / "video.mp4"
    media.touch()
    return ws, media


def _transcript(path: Path, word_timing: bool = True) -> Path:
    words = [WordTiming(word=text, start=i * 0.5, end=i * 0.5 + 0.4)
             for i, text in enumerate(("one", "two", "three"))]
    segment = TranscriptSegment(start_seconds=0, end_seconds=1.4, text="one two three",
                                words=words if word_timing else [])
    path.write_text(Transcript(asset_id=uuid4(), segments=[segment]).to_json(), encoding="utf-8")
    return path


def _mock_burn(monkeypatch, ass_seen: list[str], args_seen: list[list[str]] | None = None) -> None:
    monkeypatch.setattr(subtitle_track.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    monkeypatch.setattr(subtitle_track, "probe_media", lambda _: type("Media", (), {"width": 360, "height": 640})())

    def fake_run_ffmpeg(args, input_path, output_path, **kwargs):
        if args_seen is not None:
            args_seen.append(args)
        ass_path = Path(args[1].split("=", 1)[1])
        ass_seen.append(ass_path.read_text(encoding="utf-8"))
        Path(output_path).touch()
        return FFmpegResult(success=True, input_path=str(input_path), output_path=str(output_path), command=[])

    monkeypatch.setattr(subtitle_track, "run_ffmpeg", fake_run_ffmpeg)


def test_01_default_mode_unchanged(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    reports = ws / "reports"
    reports.mkdir()
    (reports / "x.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nSRT cue text\n", encoding="utf-8")
    seen: list[str] = []
    args: list[list[str]] = []
    _mock_burn(monkeypatch, seen, args)
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media))
    assert result["status"] == "success", result
    assert result["data"].get("caption_preset") is None
    assert args[0][0] == "-vf" and args[0][1].startswith("ass=")
    assert "SRT cue text" in seen[0]


def test_02_caption_mode_writes_word_ass(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    transcript = _transcript(ws / "words.json")
    seen: list[str] = []
    _mock_burn(monkeypatch, seen)
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="classic",
                       transcript_path=str(transcript))
    assert result["status"] == "success", result
    assert seen[0].startswith("[Script Info]") and "{\\k" in seen[0]
    assert all(word in seen[0] for word in ("one", "two", "three"))


def test_03_caption_mode_payload(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    transcript = _transcript(ws / "words.json")
    _mock_burn(monkeypatch, [])
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="classic",
                       transcript_path=str(transcript))
    assert result["status"] == "success", result
    assert result["data"]["caption_preset"] == "classic" and result["data"]["word_count"] == 3
    assert Path(result["data"]["output_path"]).name == "video_subtitled.mp4"


def test_04_requires_transcript(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    _mock_burn(monkeypatch, [])
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="pop")
    assert result["error_type"] == "invalid_input"


def test_05_bad_preset(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    _mock_burn(monkeypatch, [])
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="neon",
                       transcript_path="x.json")
    assert result["error_type"] == "invalid_input" and all(name in result["message"] for name in ("classic", "pop", "sweep"))


def test_06_missing_transcript(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    _mock_burn(monkeypatch, [])
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="pop",
                       transcript_path="missing.json")
    assert result["status"] == "error" and result["error_type"] == "missing_file"


def test_07_segment_only_transcript(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    transcript = _transcript(ws / "segment.json", word_timing=False)
    _mock_burn(monkeypatch, [])
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media), caption_preset="pop",
                       transcript_path=str(transcript))
    assert result["error_type"] == "invalid_input" and "word timings" in result["message"]


def test_08_signature_order():
    parameters = list(inspect.signature(unwrap(subtitle_track.subtitles_burn_in)).parameters)
    assert parameters[-2:] == ["caption_preset", "transcript_path"]
    assert parameters[:5] == ["workspace_path", "project_file_or_media", "srt_path", "style", "output_name"]


def test_srt_burn_in_sizes_the_ass_canvas_to_the_video(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    (ws / "reports").mkdir()
    (ws / "reports" / "x.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\ncue\n", encoding="utf-8")
    seen: list[str] = []
    _mock_burn(monkeypatch, seen)  # probe reports 360x640
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media))
    assert result["status"] == "success", result
    assert "PlayResX: 360" in seen[0] and "PlayResY: 640" in seen[0]


def test_srt_burn_in_falls_back_when_probe_fails(tmp_path, monkeypatch):
    ws, media = _workspace(tmp_path)
    (ws / "reports").mkdir()
    (ws / "reports" / "x.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\ncue\n", encoding="utf-8")
    seen: list[str] = []
    _mock_burn(monkeypatch, seen)

    def boom(_):
        raise RuntimeError("ffprobe missing")

    monkeypatch.setattr(subtitle_track, "probe_media", boom)
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), str(media))
    assert result["status"] == "success", result
    assert "PlayResX: 1920" in seen[0]
