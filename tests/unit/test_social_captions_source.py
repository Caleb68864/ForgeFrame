"""Source-specific transcript selection for social captions."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.pipelines.social_captions import workspace_words


def _write_transcript(path: Path, word: str) -> None:
    """Write one word-timed transcript fixture."""
    transcript = Transcript(
        asset_id=uuid4(),
        segments=[TranscriptSegment(
            start_seconds=0,
            end_seconds=1,
            text=word,
            words=[WordTiming(word=word, start=0, end=1)],
        )],
    )
    path.write_text(transcript.to_json(), encoding="utf-8")


def test_01_only_matching_transcript_used(tmp_path: Path) -> None:
    """A source filename stem selects only its corresponding transcript."""
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    _write_transcript(transcripts / "a_transcript.json", "ALPHA")
    _write_transcript(transcripts / "b_transcript.json", "OTHER_RECORDING")

    words = workspace_words(tmp_path, source=tmp_path / "media" / "raw" / "a.mp4")

    assert [word.text for word in words] == ["ALPHA"]


def test_02_single_transcript_unchanged(tmp_path: Path) -> None:
    """A lone transcript remains usable even when its name differs from source."""
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    _write_transcript(transcripts / "recording_transcript.json", "ONLY")

    assert [word.text for word in workspace_words(tmp_path, source=tmp_path / "other.mp4")] == ["ONLY"]


def test_03_ambiguous_raises_value_error(tmp_path: Path) -> None:
    """Multiple unmatched transcripts require an explicit matching transcript."""
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    _write_transcript(transcripts / "a_transcript.json", "ALPHA")
    _write_transcript(transcripts / "b_transcript.json", "BETA")

    with pytest.raises(ValueError, match=r"a_transcript.json.*b_transcript.json.*matching transcript"):
        workspace_words(tmp_path, source=tmp_path / "c.mp4")


def test_04_prefix_stem_does_not_match(tmp_path: Path) -> None:
    """Source `a` must not pick up `ab_transcript.json`."""
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    _write_transcript(transcripts / "ab_transcript.json", "WRONG")
    _write_transcript(transcripts / "b_transcript.json", "OTHER")

    with pytest.raises(ValueError):
        workspace_words(tmp_path, source=tmp_path / "media" / "raw" / "a.mp4")


def test_05_spaced_source_name_matches_safe_transcript(tmp_path: Path) -> None:
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    _write_transcript(transcripts / "Shop-Day-1_transcript.json", "RIGHT")
    _write_transcript(transcripts / "b_transcript.json", "OTHER")
    words = workspace_words(tmp_path, source=tmp_path / "media" / "raw" / "Shop Day 1.mp4")
    assert [w.text for w in words] == ["RIGHT"]
