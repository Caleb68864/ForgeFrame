"""Load timed words, plan filler cuts, and optionally render the kept ranges."""
from __future__ import annotations

from pathlib import Path

from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.pipelines import filler_cut, silence_cut, text_edit


def load_timed_words(transcript_path: Path) -> list[filler_cut.TimedWord]:
    """Load a transcript and require its word-level timestamps."""
    transcript = text_edit.load_transcript(Path(transcript_path))
    units, granularity = text_edit.units_of(transcript)
    if granularity != "word":
        raise ValueError("the transcript has no word timings; run transcribe_file with word timestamps")
    return [filler_cut.TimedWord(text=unit.text, start=unit.start, end=unit.end) for unit in units]


def cut_file(
    source: Path,
    transcript_path: Path,
    output: Path | None,
    *,
    dry_run: bool,
    **plan_options,
) -> dict:
    """Plan cuts for a media file and render them unless this is a dry run."""
    source, transcript_path = Path(source), Path(transcript_path)
    duration = probe_media(source).duration_seconds
    if not duration:
        raise ValueError("source has no readable duration")
    words = load_timed_words(transcript_path)
    if words and words[-1].end > duration + 1.0:
        raise ValueError(f"The transcript runs to {words[-1].end:.2f}s but the media is {duration:.2f}s long")
    cuts = filler_cut.plan_cuts(words, duration, **plan_options)
    ranges = filler_cut.keep_ranges(cuts, duration, min_keep=0.0)
    if cuts and not ranges:
        raise ValueError("nothing would be left after these cuts")
    payload = {
        "dry_run": dry_run,
        "source_duration": duration,
        "cuts": [
            {"start": cut.start, "end": cut.end, "reason": cut.reason, "text": cut.text,
             "word_indices": list(cut.word_indices)}
            for cut in cuts
        ],
        "cut_count": len(cuts),
        "keep_ranges": [list(item) for item in ranges],
        "removed_seconds": round(sum(cut.end - cut.start for cut in cuts), 3),
        "output_path": None,
        "changed": False,
    }
    if dry_run or not cuts:
        return payload
    if output is None:
        raise ValueError("output is required when rendering cuts")
    rendered = silence_cut.render_keep_ranges(source, ranges, Path(output))
    if not rendered.get("success"):
        return {"success": False, "error": rendered.get("error", "render failed"),
                "error_type": rendered.get("error_type", "operation_failed")}
    payload.update({"output_path": rendered.get("output_path", str(output)), "changed": True,
                    "kept_seconds": rendered.get("kept_seconds", round(sum(e - s for s, e in ranges), 3))})
    return payload
