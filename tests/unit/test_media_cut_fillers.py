"""Unit tests for the transcript driven filler cutter tool."""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from tests._testkit import assert_registered, call_tool
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.server.bundles.media_cut_fillers import media_cut_fillers
from workshop_video_brain.edit_mcp.pipelines import filler_cut_apply


def _transcript(path, words=True):
    timings = [WordTiming(word=w, start=s, end=e) for w, s, e in
               [("so", 0.0, 0.3), ("um", 0.5, 0.8), ("today", 1.4, 1.8), ("I", 1.85, 1.95),
                ("like", 2.0, 2.3), ("the", 2.35, 2.5), ("zipper", 2.55, 3.0)]]
    seg = TranscriptSegment(start_seconds=0, end_seconds=3, text="so um today I like the zipper",
                             words=timings if words else [])
    path.write_text(Transcript(asset_id=uuid4(), segments=[seg]).to_json(), encoding="utf-8")
    return path


@pytest.fixture
def setup(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"media")
    transcript = _transcript(tmp_path / "transcript.json")
    monkeypatch.setattr(filler_cut_apply, "probe_media", lambda _path: SimpleNamespace(duration_seconds=3.5))
    calls = []

    def render(src, ranges, output):
        calls.append((src, ranges, output))
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"rendered")
        return {"success": True, "output_path": str(output), "kept_seconds": 2.6}

    monkeypatch.setattr(filler_cut_apply.silence_cut, "render_keep_ranges", render)
    return source, transcript, calls


def _ok(result):
    assert result["status"] == "success", result
    return result["data"]


def test_01_dry_run_lists_cuts(setup):
    source, transcript, calls = setup
    data = _ok(call_tool(media_cut_fillers, str(source), str(transcript), dry_run=True, remove_retakes=False))
    assert data["cuts"][0] == {"start": 0.4, "end": 1.3, "reason": "filler", "text": "um", "word_indices": [1]}
    assert data["keep_ranges"] == [[0.0, 0.4], [1.3, 3.5]]
    assert data["output_path"] is None and not data["changed"] and not calls


def test_02_dry_run_writes_nothing(setup, tmp_path):
    source, transcript, _ = setup
    output_dir = tmp_path / "does-not-exist"
    _ok(call_tool(media_cut_fillers, str(source), str(transcript), output_dir=str(output_dir), dry_run=True,
                  remove_retakes=False))
    assert not output_dir.exists()


def test_03_no_cuts_is_not_a_render(setup):
    source, transcript, calls = setup
    _transcript(transcript, words=True)
    # Use a transcript without recognized fillers.
    transcript.write_text(Transcript(asset_id=uuid4(), segments=[TranscriptSegment(start_seconds=0, end_seconds=1, text="hello",
                                words=[WordTiming(word="hello", start=0.1, end=0.5)])]).to_json(), encoding="utf-8")
    data = _ok(call_tool(media_cut_fillers, str(source), str(transcript), dry_run=False))
    assert data["cut_count"] == 0 and not data["changed"] and not calls


def test_04_render_called_with_keep_ranges(setup, tmp_path):
    source, transcript, calls = setup
    outdir = tmp_path / "out"
    data = _ok(call_tool(media_cut_fillers, str(source), str(transcript), output_dir=str(outdir), remove_retakes=False))
    assert calls[0] == (source.resolve(), [(0.0, 0.4), (1.3, 3.5)], outdir / "source_clean.mp4")
    assert data["output_path"] == str(outdir / "source_clean.mp4")


def test_05_segment_only_transcript_rejected(setup):
    source, transcript, _ = setup
    _transcript(transcript, words=False)
    result = call_tool(media_cut_fillers, str(source), str(transcript))
    assert result["status"] == "error" and "word timings" in result["message"]


def test_06_bad_inputs(setup, tmp_path):
    source, transcript, _ = setup
    bad = [
        call_tool(media_cut_fillers, str(source), str(transcript), remove_fillers=False, remove_retakes=False),
        call_tool(media_cut_fillers, str(source), str(transcript), pause_seconds=float("nan")),
        call_tool(media_cut_fillers, str(source), str(transcript), min_retake_words=1),
    ]
    malformed = call_tool(media_cut_fillers, str(source), str(transcript), extra_fillers="nope")
    too_late = Transcript(asset_id=uuid4(), segments=[TranscriptSegment(start_seconds=0, end_seconds=9, text="late",
                    words=[WordTiming(word="late", start=8.0, end=8.5)])])
    transcript.write_text(too_late.to_json(), encoding="utf-8")
    bad.append(call_tool(media_cut_fillers, str(source), str(transcript)))
    assert all(item["status"] == "error" and item["error_type"] == "invalid_input" for item in bad), bad
    assert malformed["status"] == "error" and malformed["error_type"] == "bad_json_param"
    assert call_tool(media_cut_fillers, str(tmp_path / "missing"), str(transcript))["error_type"] == "missing_file"
    assert call_tool(media_cut_fillers, str(source), str(tmp_path / "missing.json"))["error_type"] == "missing_file"


def test_07_output_may_not_overwrite_source_or_existing(setup, tmp_path):
    source, transcript, _ = setup
    same = call_tool(media_cut_fillers, str(source), str(transcript), output_path=str(source), remove_retakes=False)
    assert same["status"] == "error" and same["error_type"] == "invalid_input"
    out = tmp_path / "exists.mp4"
    out.write_bytes(b"existing")
    exists = call_tool(media_cut_fillers, str(source), str(transcript), output_path=str(out), remove_retakes=False)
    assert exists["status"] == "error" and exists["error_type"] == "invalid_input"


def test_08_registered_and_flags(setup):
    source, transcript, _ = setup
    assert_registered("media_cut_fillers")
    custom = Transcript(asset_id=uuid4(), segments=[TranscriptSegment(start_seconds=0, end_seconds=1, text="basically fine",
        words=[WordTiming(word="basically", start=0.2, end=0.5), WordTiming(word="fine", start=0.8, end=1.0)])])
    transcript.write_text(custom.to_json(), encoding="utf-8")
    result = call_tool(media_cut_fillers, str(source), str(transcript), dry_run=True, remove_retakes=False,
                       extra_fillers='["basically"]')
    assert _ok(result)["cuts"][0]["text"] == "basically"
