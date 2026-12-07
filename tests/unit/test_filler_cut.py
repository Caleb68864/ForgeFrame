"""Pure filler and retake cut planning tests."""
from __future__ import annotations

import math

import pytest

from workshop_video_brain.edit_mcp.pipelines.filler_cut import Cut, TimedWord, keep_ranges, plan_cuts


def _words(items):
    return [TimedWord(*item) for item in items]


def _fixture_a():
    return _words([("so", 0, .3), ("um", .5, .8), ("today", 1.4, 1.8), ("I", 1.85, 1.95),
                   ("like", 2, 2.3), ("the", 2.35, 2.5), ("zipper", 2.55, 3)])


def _fixture_c():
    return _words([("so", 0, .2), ("today", .25, .6), ("I", .65, .75), ("want", .8, 1),
                   ("so", 2, 2.2), ("today", 2.25, 2.6), ("I", 2.65, 2.75), ("want", 2.8, 3),
                   ("to", 3.05, 3.2), ("show", 3.25, 3.6)])


def test_01_filler_um_fixture_a():
    cuts = plan_cuts(_fixture_a(), 3.5, retakes=False)
    assert cuts == [Cut(.4, 1.3, "filler", (1,), "um")]
    assert keep_ranges(cuts, 3.5) == [(0, .4), (1.3, 3.5)]


def test_02_like_in_speech_kept_isolated_like_cut():
    assert all(4 not in cut.word_indices for cut in plan_cuts(_fixture_a(), 3.5, retakes=False))
    words = _words([("so", 0, .3), ("like", .9, 1.1), ("the", 1.7, 1.9), ("zipper", 1.95, 2.4)])
    assert plan_cuts(words, 3, retakes=False) == [Cut(.4, 1.6, "filler", (1,), "like")]


def test_03_retake_fixture_c():
    cuts = plan_cuts(_fixture_c(), 4, fillers=False)
    assert cuts == [Cut(0, 1.9, "retake", (0, 1, 2, 3), "so today I want")]
    assert keep_ranges(cuts, 4) == [(1.9, 4)]


def test_04_three_takes_keep_last():
    phrase = [("so", 0, .2), ("today", .25, .6), ("I", .65, .75), ("want", .8, 1)]
    words = _words(phrase + [(w, s + 2, e + 2) for w, s, e in phrase] +
                   [(w, s + 4, e + 4) for w, s, e in phrase] + [("to", 5.05, 5.2), ("show", 5.25, 5.6)])
    cuts = plan_cuts(words, 6, fillers=False)
    assert cuts == [Cut(0, 3.9, "retake", tuple(range(8)), "so today I want so today I want")]


def test_05_filler_inside_false_start():
    words = _words([("so", 0, .2), ("um", .25, .4), ("today", .45, .7), ("I", .75, .85), ("want", .9, 1.1),
                    ("so", 2, 2.2), ("today", 2.25, 2.5), ("I", 2.55, 2.65), ("want", 2.7, 2.9),
                    ("to", 2.95, 3.1), ("show", 3.15, 3.5)])
    cuts = plan_cuts(words, 4)
    assert len(cuts) == 1 and cuts[0].reason == "filler+retake"
    assert cuts[0].word_indices == (0, 1, 2, 3, 4)
    assert cuts[0] == Cut(0, 1.9, "filler+retake", (0, 1, 2, 3, 4), "so um today I want")


def test_06_short_repeat_not_a_retake():
    words = _words([("go", 0, .2), ("left", .25, .45), ("then", .5, .7), ("go", .75, .95),
                    ("left", 1, 1.2), ("again", 1.25, 1.5)])
    assert plan_cuts(words, 2, fillers=False) == []
    words = _words([("go", 0, .2), ("left", .25, .45), ("then", .5, .7), ("go", 1.2, 1.4),
                    ("left", 1.45, 1.65), ("again", 1.7, 1.9)])
    cuts = plan_cuts(words, 2, fillers=False, min_retake_words=2)
    assert cuts[0].word_indices == (0, 1, 2)


def test_07_gap_already_short():
    assert plan_cuts(_words([("a", 0, .2), ("um", .225, .275), ("b", .35, .55)]), 1, retakes=False) == []


def test_08_edges():
    first = plan_cuts(_words([("um", .1, .2), ("word", .5, .8)]), 1, retakes=False)
    assert first[0].start == 0
    last = plan_cuts(_words([("word", .1, .3), ("um", .5, .7)]), 1, retakes=False)
    assert last[0].end == 1
    assert keep_ranges([Cut(.05, .95, "filler", (0,), "um")], 1, min_keep=.1) == []


def test_09_extra_fillers_and_switches():
    basically = _words([("basically", .2, .5), ("fine", .8, 1)])
    assert plan_cuts(basically, 2, extra_fillers=("basically",), retakes=False)[0].text == "basically"
    assert plan_cuts(_words([("um", .2, .4)]), 1, fillers=False, retakes=False) == []
    assert plan_cuts(_fixture_c(), 4, retakes=False) == []
    assert len(plan_cuts(_words([("Um,", .2, .4), ("UH.", .6, .8)]), 1, retakes=False)) == 1


def test_10_validation():
    with pytest.raises(ValueError):
        plan_cuts(_words([("b", 1, 2), ("a", 0, .5)]), 3)
    for bad_words in (
        _words([("x", .2, .2)]),
        _words([("x", math.nan, 1)]),
        _words([("x", 0, math.inf)]),
        _words([("x", -0.1, .2)]),
        [TimedWord("x", True, 1)],
    ):
        with pytest.raises(ValueError):
            plan_cuts(bad_words, 3)
    for duration in (math.nan, math.inf, -1, True):
        with pytest.raises(ValueError):
            plan_cuts([], duration)
    for duration in (0,):
        with pytest.raises(ValueError):
            plan_cuts([], duration)
    for kwargs in (
        {"min_retake_words": 1},
        {"min_retake_words": True},
        {"pause_seconds": 3},
        {"pause_seconds": -1},
        {"pause_seconds": True},
        {"pause_seconds": math.nan},
        {"pause_seconds": math.inf},
        {"retake_window_seconds": -1},
        {"retake_window_seconds": True},
        {"retake_window_seconds": math.nan},
        {"retake_window_seconds": math.inf},
        {"min_retake_gap": -1},
        {"min_retake_gap": True},
        {"min_retake_gap": math.inf},
        {"min_retake_gap": math.nan},
        {"like_gap": -1},
        {"like_gap": True},
        {"like_gap": math.nan},
        {"like_gap": math.inf},
    ):
        with pytest.raises(ValueError):
            plan_cuts([], 1, **kwargs)
    assert plan_cuts([], 1) == []


def test_11_pause_is_exact():
    for pause, expected in ((.2, (.4, 1.3)), (.5, (.55, 1.15))):
        cut = plan_cuts(_fixture_a(), 3.5, retakes=False, pause_seconds=pause)[0]
        assert (cut.start, cut.end) == expected
        ranges = keep_ranges([cut], 3.5)
        assert ranges == [(0, cut.start), (cut.end, 3.5)]
        assert (ranges[0][1] - .3) + (1.4 - ranges[1][0]) == pytest.approx(pause)
