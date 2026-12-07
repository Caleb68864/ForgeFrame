"""Tests for clip-relative social caption files."""
from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

import pytest

from tests._testkit import call_tool
from workshop_video_brain.core.models.social import ClipCandidate
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.pipelines.social_captions import (
    add_caption_files,
    workspace_words,
    write_clip_captions,
)
from workshop_video_brain.edit_mcp.server.tools.social_publish import social_generate_package


def _workspace(root: Path, words: list[tuple[str, float, float]] | None = None) -> Path:
    """Create a tiny workspace containing one transcript."""
    (root / "transcripts").mkdir(parents=True, exist_ok=True)
    timings = [WordTiming(word=text, start=start, end=end) for text, start, end in (words or [])]
    transcript = Transcript(
        asset_id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
        segments=[TranscriptSegment(
            start_seconds=timings[0].start if timings else 0,
            end_seconds=timings[-1].end if timings else 1,
            text=" ".join(word.word for word in timings) or "segment only",
            words=timings,
        )],
    )
    (root / "transcripts" / "one_transcript.json").write_text(transcript.to_json(), encoding="utf-8")
    return root


def _manifest(root: Path, clips: list[dict]) -> Path:
    """Write a package manifest for test clips."""
    path = root / "reports" / "social" / "clips_manifest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clips), encoding="utf-8")
    return path


def test_01_workspace_words(tmp_path: Path):
    """Transcript words are sorted by filename and malformed data is skipped."""
    _workspace(tmp_path, [("later", 2, 3)])
    first = Transcript(
        asset_id=UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"),
        segments=[TranscriptSegment(start_seconds=0, end_seconds=1, text="first", words=[
            WordTiming(word="first", start=0, end=1), WordTiming(word="bad", start=1, end=1),
        ])],
    )
    (tmp_path / "transcripts" / "a_transcript.json").write_text(first.to_json(), encoding="utf-8")
    (tmp_path / "transcripts" / "z_transcript.json").write_bytes(b"not json")
    assert [word.text for word in workspace_words(tmp_path)] == ["first", "later"]


def test_02_clip_file_is_clip_relative(tmp_path: Path):
    """ASS times start at zero relative to the source clip."""
    _workspace(tmp_path, [("hello", 11, 11.4), ("world", 12, 12.5)])
    records = write_clip_captions(tmp_path, [{"clip_id": "clip_a", "start_seconds": 10, "end_seconds": 14}], "pop")
    text = (tmp_path / records[0]["caption_file"]).read_text(encoding="utf-8")
    dialogue = next(line for line in text.splitlines() if line.startswith("Dialogue:"))
    assert dialogue.startswith("Dialogue: 0,0:00:01.00,")
    assert "HELLO" in text and "WORLD" in text


def test_03_clip_without_words_skipped(tmp_path: Path):
    """Clips without overlapping words are reported and get no ASS file."""
    _workspace(tmp_path, [("hello", 1, 2)])
    _manifest(tmp_path, [{"clip_id": "clip_a", "start_seconds": 10, "end_seconds": 12}])
    result = add_caption_files(tmp_path, "pop")
    assert result["clips_without_words"] == ["clip_a"]
    assert result["caption_files"] == []
    assert not (tmp_path / "reports" / "social" / "clip_a.ass").exists()


def test_04_manifest_gets_caption_file(tmp_path: Path):
    """Adding captions leaves entry order and non-caption data intact."""
    _workspace(tmp_path, [("one", 1, 1.5), ("two", 2, 2.5)])
    original = [
        {"clip_id": "clip_a", "start_seconds": 1, "end_seconds": 2, "custom": 7},
        {"clip_id": "clip_b", "start_seconds": 2, "end_seconds": 3, "title": "Second"},
    ]
    manifest = _manifest(tmp_path, original)
    add_caption_files(tmp_path, "pop")
    updated = json.loads(manifest.read_text(encoding="utf-8"))
    assert [entry["clip_id"] for entry in updated] == ["clip_a", "clip_b"]
    assert updated[0] == {**original[0], "caption_file": "reports/social/clip_a.ass"}
    assert updated[1] == {**original[1], "caption_file": "reports/social/clip_b.ass"}


def test_05_clip_id_cannot_escape(tmp_path: Path):
    """Hostile clip ids are reduced to a safe basename."""
    _workspace(tmp_path, [("word", 1, 2)])
    records = write_clip_captions(tmp_path, [{"clip_id": "../evil", "start_seconds": 0, "end_seconds": 3}], "pop")
    path = tmp_path / records[0]["caption_file"]
    assert path.name == "evil.ass"
    assert path.parent == tmp_path / "reports" / "social"


def test_06_aspect_sizes(tmp_path: Path):
    """Each supported aspect ratio selects its corresponding PlayRes."""
    _workspace(tmp_path, [("word", 1, 2)])
    clips = [
        {"clip_id": "landscape", "start_seconds": 0, "end_seconds": 3, "aspect_ratio": "16:9"},
        {"clip_id": "square", "start_seconds": 0, "end_seconds": 3, "aspect_ratio": "1:1"},
        {"clip_id": "portrait", "start_seconds": 0, "end_seconds": 3},
    ]
    for record in write_clip_captions(tmp_path, clips, "pop"):
        text = (tmp_path / record["caption_file"]).read_text(encoding="utf-8")
        if record["clip_id"] == "landscape":
            assert "PlayResX: 1920" in text
        elif record["clip_id"] == "square":
            assert "PlayResY: 1080" in text
        else:
            assert "PlayResX: 1080" in text and "PlayResY: 1920" in text


def test_07_tool_default_unchanged(tmp_path: Path):
    """The default tool call does not include caption payload keys."""
    ws = _workspace(tmp_path, [])
    result = call_tool(social_generate_package, str(ws))
    assert result["status"] == "success"
    assert not {"caption_preset", "caption_files", "clips_without_words"} & result["data"].keys()


def test_08_tool_with_preset(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """The tool writes an ASS file when clip words are available."""
    from workshop_video_brain.edit_mcp.pipelines import social_clips

    ws = _workspace(tmp_path, [(f"word{i}", float(i), float(i) + 0.4) for i in range(20)])
    monkeypatch.setattr(social_clips, "find_highlight_segments", lambda *args, **kwargs: [
        ClipCandidate(start_seconds=0, end_seconds=10, duration_seconds=10,
                      hook_text="A useful hook", content_summary="Useful content")
    ])
    result = call_tool(social_generate_package, str(ws), caption_preset="pop")
    assert result["status"] == "success"
    assert result["data"]["caption_preset"] == "pop"
    assert len(result["data"]["caption_files"]) == 1
    assert result["data"]["clips_without_words"] == []
    assert (ws / result["data"]["caption_files"][0]["caption_file"]).is_file()


def test_09_bad_preset_does_nothing(tmp_path: Path):
    """An unknown preset is rejected before the package writes files."""
    ws = _workspace(tmp_path, [])
    result = call_tool(social_generate_package, str(ws), caption_preset="neon")
    assert result["status"] == "error"
    assert result["error_type"] == "invalid_input"
    assert not (ws / "reports" / "social").exists()


def test_10_manifest_missing(tmp_path: Path):
    """A missing package manifest is a value error."""
    with pytest.raises(ValueError, match="manifest"):
        add_caption_files(tmp_path, "pop")
