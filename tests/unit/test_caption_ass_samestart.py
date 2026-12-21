"""Regression tests for pop captions with words sharing a start time."""
from __future__ import annotations

from workshop_video_brain.edit_mcp.pipelines.caption_ass import CaptionWord, words_to_ass


def _dialogues(document: str) -> list[list[str]]:
    """Return the parsed start and end columns from each Dialogue line."""
    return [line.split(",", 9) for line in document.splitlines() if line.startswith("Dialogue:")]


def _seconds(timestamp: str) -> float:
    """Parse an ASS H:MM:SS.cc timestamp into seconds."""
    hours, minutes, seconds = timestamp.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def test_01_pop_same_start_no_empty_event():
    document = words_to_ass([CaptionWord("one", 0, .5), CaptionWord("two", 0, .5)], preset="pop")
    dialogues = _dialogues(document)

    assert dialogues
    assert all(_seconds(fields[1]) < _seconds(fields[2]) for fields in dialogues)


def test_02_pop_distinct_starts_unchanged():
    document = words_to_ass([
        CaptionWord("one", 0, .3), CaptionWord("two", .3, .6), CaptionWord("three", .6, .9),
    ], preset="pop")

    assert len(_dialogues(document)) == 3


def test_03_pop_sub_centisecond_gap_skipped():
    from workshop_video_brain.edit_mcp.pipelines.caption_ass import CaptionWord, words_to_ass

    ass = words_to_ass([CaptionWord("a", 1.231, 1.5), CaptionWord("b", 1.234, 1.5)], preset="pop")
    for line in (l for l in ass.splitlines() if l.startswith("Dialogue")):
        f = line.split(",")
        assert f[1] != f[2]
