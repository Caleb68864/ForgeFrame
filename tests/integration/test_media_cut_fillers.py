"""Rendered media proofs for transcript based filler cuts."""
from __future__ import annotations

import pytest
from uuid import uuid4

from tests._testkit import call_tool, make_test_clip, requires_ffmpeg_ffprobe
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.server.bundles.media_cut_fillers import media_cut_fillers

pytestmark = requires_ffmpeg_ffprobe


def _transcript(path):
    items = [("so", 0.0, 0.3), ("um", 0.6, 0.9), ("the", 1.5, 1.7), ("zipper", 1.8, 2.2),
             ("today", 3.2, 3.6), ("we", 3.7, 4.0), ("today", 5.0, 5.4), ("we", 5.5, 5.8),
             ("go", 5.9, 6.2)]
    words = [WordTiming(word=w, start=s, end=e) for w, s, e in items]
    segment = TranscriptSegment(start_seconds=0, end_seconds=6.2, text=" ".join(w for w, _, _ in items), words=words)
    path.write_text(Transcript(asset_id=uuid4(), segments=[segment]).to_json(), encoding="utf-8")
    return path


def _ok(result):
    assert result["status"] == "success", result
    return result["data"]


def test_09_real_cut_shortens_by_the_cut(tmp_path):
    source = make_test_clip(tmp_path / "in.mp4", kind="video", duration=7.0, with_audio=True)
    transcript = _transcript(tmp_path / "words.json")
    before = (source.stat().st_size, source.stat().st_mtime_ns)
    data = _ok(call_tool(media_cut_fillers, str(source), str(transcript), output_dir=str(tmp_path / "out"),
                         min_retake_words=2))
    assert [(c["start"], c["end"]) for c in data["cuts"]] == [(0.4, 1.4), (2.3, 4.9)]
    output = tmp_path / "out" / "in_clean.mp4"
    assert output.is_file()
    asset = probe_media(output)
    assert asset.duration_seconds == pytest.approx(3.4, abs=0.25)
    assert asset.audio_codec and asset.video_codec
    assert (source.stat().st_size, source.stat().st_mtime_ns) == before


def test_10_dry_run_matches_real_run(tmp_path):
    source = make_test_clip(tmp_path / "in.mp4", kind="video", duration=7.0, with_audio=True)
    transcript = _transcript(tmp_path / "words.json")
    dry = _ok(call_tool(media_cut_fillers, str(source), str(transcript), dry_run=True, min_retake_words=2))
    real = _ok(call_tool(media_cut_fillers, str(source), str(transcript), output_dir=str(tmp_path / "out"),
                         min_retake_words=2))
    assert dry["cuts"] == real["cuts"]


def test_11_audio_only_source(tmp_path):
    source = make_test_clip(tmp_path / "tone.wav", kind="tone", duration=7.0)
    transcript = _transcript(tmp_path / "words.json")
    data = _ok(call_tool(media_cut_fillers, str(source), str(transcript), output_dir=str(tmp_path / "out"),
                         min_retake_words=2))
    assert probe_media(data["output_path"]).duration_seconds == pytest.approx(3.4, abs=0.25)
