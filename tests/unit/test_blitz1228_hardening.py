"""Sibling gaps left by the 2026-12-21 hardening pass (#28), found in review."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

import pytest

from tests._testkit import call_tool
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.pipelines.social_captions import add_caption_files, write_clip_captions


def _transcript(path: Path, word: str, start: float = 1.0, end: float = 2.0) -> None:
    segment = TranscriptSegment(start_seconds=start, end_seconds=end, text=word,
                                words=[WordTiming(word=word, start=start, end=end)])
    path.write_text(Transcript(asset_id=uuid4(), segments=[segment]).to_json(), encoding="utf-8")


def _two_recordings(root: Path) -> None:
    (root / "transcripts").mkdir(parents=True)
    _transcript(root / "transcripts" / "a_transcript.json", "ALPHA")
    _transcript(root / "transcripts" / "b_transcript.json", "BRAVO")
    raw = root / "media" / "raw"
    raw.mkdir(parents=True)
    (raw / "a.mp4").write_bytes(b"x")
    (raw / "b.mp4").write_bytes(b"x")


def _manifest(root: Path, clips: list[dict]) -> Path:
    path = root / "reports" / "social" / "clips_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clips), encoding="utf-8")
    return path


CLIP = {"clip_id": "c1", "start_seconds": 0, "end_seconds": 4}


def test_clip_captions_use_only_the_named_source(tmp_path: Path):
    _two_recordings(tmp_path)
    records = write_clip_captions(tmp_path, [CLIP], "pop", source=tmp_path / "media" / "raw" / "b.mp4")
    text = (tmp_path / records[0]["caption_file"]).read_text(encoding="utf-8")
    assert "BRAVO" in text and "ALPHA" not in text


def test_clip_captions_refuse_to_merge_recordings(tmp_path: Path):
    _two_recordings(tmp_path)
    with pytest.raises(ValueError, match="a_transcript.json.*b_transcript.json"):
        write_clip_captions(tmp_path, [CLIP], "pop")


def test_add_caption_files_uses_source_video_from_manifest(tmp_path: Path):
    _two_recordings(tmp_path)
    _manifest(tmp_path, [{**CLIP, "source_video": "media/raw/a.mp4"}])
    result = add_caption_files(tmp_path, "pop")
    text = (tmp_path / result["caption_files"][0]["caption_file"]).read_text(encoding="utf-8")
    assert "ALPHA" in text and "BRAVO" not in text


def test_add_caption_files_ambiguous_source_writes_none_and_warns(tmp_path: Path):
    _two_recordings(tmp_path)
    _manifest(tmp_path, [CLIP])  # two videos in media/raw, nothing names one
    result = add_caption_files(tmp_path, "pop")
    assert result["caption_files"] == [] and "which recording" in result["caption_warning"]
    assert result["clips_without_words"] == ["c1"]
    assert "caption_file" not in json.loads((tmp_path / "reports/social/clips_manifest.json").read_text())[0]


def test_corrupt_transcript_does_not_count_as_a_second_recording(tmp_path: Path):
    (tmp_path / "transcripts").mkdir()
    _transcript(tmp_path / "transcripts" / "a_transcript.json", "ALPHA")
    (tmp_path / "transcripts" / "bad_transcript.json").write_bytes(b"not json")
    records = write_clip_captions(tmp_path, [CLIP], "pop")
    assert "ALPHA" in (tmp_path / records[0]["caption_file"]).read_text(encoding="utf-8")


def test_social_render_clip_id_cannot_escape_output_folder(tmp_path: Path, monkeypatch):
    from types import SimpleNamespace

    from workshop_video_brain.edit_mcp.adapters.ffmpeg import probe
    from workshop_video_brain.edit_mcp.pipelines import reframe
    from workshop_video_brain.edit_mcp.server.bundles.social_render import media_render_social_clips

    ws = tmp_path / "ws"
    out_dir = ws / "reports" / "social" / "out"
    out_dir.mkdir(parents=True)
    manifest = _manifest(ws, [{"clip_id": "../../../escaped", "start_seconds": 0, "end_seconds": 3}])
    source = tmp_path / "source.mp4"
    source.write_bytes(b"s")
    monkeypatch.setattr(probe, "probe_media", lambda p: SimpleNamespace(duration_seconds=30.0, width=360, height=640, fps=30.0, has_audio=True, audio_codec="aac", sample_rate=48000, channels=2))

    def fake_reframe(src, out, *a, **k):
        Path(out).write_bytes(b"v")
        return {"result": SimpleNamespace(success=True, stderr_tail=""), "focus_x": 0.5}

    monkeypatch.setattr(reframe, "reframe_file", fake_reframe)
    result = call_tool(media_render_social_clips, source=str(source), manifest_path=str(manifest), output_dir=str(out_dir))
    assert result["status"] == "success", result
    assert list(out_dir.glob("*escaped*.mp4"))
    assert [p for p in tmp_path.rglob("*.mp4") if p != source and out_dir not in p.parents] == []


BAD = ["../escape.mp4", "/tmp/escape.mp4", "sub/dir.mp4", "..\\escape.mp4"]


@pytest.mark.parametrize("name", BAD)
def test_slideshow_rejects_traversing_output_name(tmp_path: Path, monkeypatch, name):
    from workshop_video_brain.edit_mcp.server.bundles import slideshow

    ws = tmp_path / "ws"
    images = ws / "imgs"
    images.mkdir(parents=True)
    (images / "frame_001.png").write_bytes(b"x")
    monkeypatch.setattr("shutil.which", lambda _: "/usr/bin/ffmpeg")
    result = call_tool(slideshow.media_slideshow,
                       str(ws), "imgs", output_name=name)
    assert result["status"] == "error"
    assert "plain file name" in result["message"]


@pytest.mark.parametrize("name", BAD)
def test_subtitles_burn_in_rejects_traversing_output_name(tmp_path: Path, name):
    from workshop_video_brain.edit_mcp.server.bundles import subtitle_track

    ws = tmp_path / "ws"
    ws.mkdir()
    result = call_tool(subtitle_track.subtitles_burn_in, str(ws), output_name=name)
    assert result["status"] == "error"
    assert "plain file name" in result["message"]
