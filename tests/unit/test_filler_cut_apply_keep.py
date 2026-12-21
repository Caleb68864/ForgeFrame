from __future__ import annotations

from types import SimpleNamespace

from workshop_video_brain.edit_mcp.pipelines import filler_cut_apply
from workshop_video_brain.edit_mcp.pipelines.filler_cut import TimedWord


def test_01_short_islands_kept(tmp_path, monkeypatch):
    """Keep spoken words shorter than the default minimum range length."""
    source = tmp_path / "source.mp4"
    transcript = tmp_path / "transcript.json"
    words = [
        TimedWord("a", 0.0, 0.05),
        TimedWord("um", 0.2, 0.4),
        TimedWord("b", 0.6, 0.65),
        TimedWord("uh", 0.8, 1.0),
        TimedWord("c", 1.2, 1.5),
    ]
    monkeypatch.setattr(filler_cut_apply, "probe_media", lambda _: SimpleNamespace(duration_seconds=1.5))
    monkeypatch.setattr(filler_cut_apply, "load_timed_words", lambda _: words)

    result = filler_cut_apply.cut_file(
        source, transcript, None, dry_run=True, retakes=False, pause_seconds=0
    )

    assert result["keep_ranges"] == [[0.0, 0.05], [0.6, 0.65], [1.2, 1.5]]


def test_trailing_cut_adds_no_empty_range():
    from workshop_video_brain.edit_mcp.pipelines import filler_cut

    cut = filler_cut.Cut(start=1.0, end=1.5, reason="filler", text="um", word_indices=(1,))
    assert filler_cut.keep_ranges([cut], 1.5, min_keep=0.0) == [(0.0, 1.0)]
    assert filler_cut.keep_ranges([filler_cut.Cut(start=0.0, end=1.5, reason="filler", text="um", word_indices=(0,))], 1.5, min_keep=0.0) == []
