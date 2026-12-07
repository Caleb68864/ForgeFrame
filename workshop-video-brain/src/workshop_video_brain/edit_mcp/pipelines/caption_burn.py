"""Prepare and render word-timed captions for plain video files."""
from __future__ import annotations

import tempfile
from pathlib import Path

from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.adapters.ffmpeg.runner import FFmpegResult, run_ffmpeg
from workshop_video_brain.edit_mcp.pipelines._common import escape_filter_path
from workshop_video_brain.edit_mcp.pipelines.caption_ass import (
    CaptionWord,
    get_preset,
    group_words,
    shift_words,
    words_to_ass,
)
from workshop_video_brain.edit_mcp.pipelines.media_files import ENCODE_VIDEO_ARGS
from workshop_video_brain.edit_mcp.pipelines.text_edit import load_transcript, units_of


def load_caption_words(transcript_path: Path) -> list[CaptionWord]:
    """Load word timings from a ForgeFrame transcript."""
    units, granularity = units_of(load_transcript(Path(transcript_path)))
    if granularity != "word":
        raise ValueError("the transcript has no word timings; run transcribe_file with word timestamps")
    return [CaptionWord(text=unit.text, start=unit.start, end=unit.end) for unit in units]


def captions_ass_for_clip(words, preset: str, width: int, height: int, start: float = 0.0,
                          end: float = 0.0) -> str:
    """Create an ASS document with timings clipped and shifted to a window."""
    return words_to_ass(shift_words(words, start, end), preset, width, height)


def burn_captions(source: Path, ass_path: Path, output: Path, start: float = 0.0,
                  duration: float = 0.0) -> FFmpegResult:
    """Burn an ASS file into video, optionally seeking and limiting duration."""
    args = ["-vf", f"ass={escape_filter_path(ass_path)}", *ENCODE_VIDEO_ARGS, "-c:a", "copy"]
    if duration > 0:
        args.extend(["-t", f"{duration:.3f}"])
    return run_ffmpeg(args, source, output, overwrite=True,
                      pre_input_args=["-ss", f"{start:.3f}"] if start > 0 else None)


def caption_file(source: Path, transcript_path: Path, preset: str, output: Path, mode: str = "burn",
                 start: float = 0.0, end: float = 0.0, ass_output: Path | None = None) -> dict:
    """Write an ASS caption file or burn its captions into a video."""
    selected = get_preset(preset)
    if mode not in ("burn", "file"):
        raise ValueError("mode must be 'burn' or 'file'")
    if start < 0 or end < 0 or (end and end <= start):
        raise ValueError("end must be zero or greater than start >= 0")
    asset = probe_media(Path(source))
    if mode == "burn" and (not asset.width or not asset.height):
        raise ValueError("source has no video stream")
    width, height = (asset.width or 1080), (asset.height or 1920)
    shifted = shift_words(load_caption_words(Path(transcript_path)), start, end)
    if not shifted:
        raise ValueError("no words fall inside the clip window")
    content = words_to_ass(shifted, selected.name, width, height)
    groups = len(group_words(shifted, selected.max_words))
    if mode == "file":
        destination = Path(ass_output) if ass_output is not None else Path(output)
        destination.write_text(content, encoding="utf-8")
        return {"ass_path": str(destination), "preset": selected.name.lower(), "word_count": len(shifted),
                "group_count": groups}
    with tempfile.TemporaryDirectory(prefix="wvb-captions-") as temp_dir:
        ass_path = Path(temp_dir) / "captions.ass"
        ass_path.write_text(content, encoding="utf-8")
        result = burn_captions(Path(source), ass_path, Path(output), start=start,
                               duration=end - start if end > 0 else 0.0)
    return {"result": result, "preset": selected.name.lower(), "word_count": len(shifted)}
