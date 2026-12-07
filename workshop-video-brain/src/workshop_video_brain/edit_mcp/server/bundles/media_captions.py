"""Burn highlighted word-by-word captions into video or write an ASS subtitle file."""
from __future__ import annotations

from workshop_video_brain.server import mcp
from workshop_video_brain.edit_mcp.pipelines.caption_ass import get_preset
from workshop_video_brain.edit_mcp.pipelines.caption_burn import caption_file
from workshop_video_brain.edit_mcp.pipelines.media_files import output_summary, resolve_output
from workshop_video_brain.edit_mcp.server.bundles._media_shell import ffmpeg_ok_or_error, source_path
from workshop_video_brain.edit_mcp.server.errors import (
    invalid_input,
    media_unreadable,
    nonfinite_guard,
    tool_guard,
)
from workshop_video_brain.edit_mcp.server.tools_helpers import _ok


@mcp.tool()
@tool_guard
def media_captions(source: str, transcript_path: str, preset: str = "pop", output: str = "burn",
                   start_seconds: float = 0.0, end_seconds: float = 0.0, output_path: str = "",
                   output_dir: str = "", overwrite: bool = False) -> dict:
    """Burn word-by-word highlighted captions or write a subtitle file.

    Presets: classic highlights each word, sweep fills each word, and pop enlarges the current word;
    nobody has judged the look yet.
    """
    src = source_path(source)
    if isinstance(src, dict):
        return src
    if output not in ("burn", "file"):
        return invalid_input("output must be 'burn' or 'file'", "Choose output='burn' or output='file'.")
    bad_number = nonfinite_guard(start_seconds=start_seconds, end_seconds=end_seconds)
    if bad_number:
        return bad_number
    if start_seconds < 0 or end_seconds < 0 or (end_seconds and end_seconds <= start_seconds):
        return invalid_input("end_seconds must be zero or greater than start_seconds >= 0",
                             "Pass a non-negative start and an end greater than start, or leave end at zero.")
    transcript = source_path(transcript_path, "transcript_path")
    if isinstance(transcript, dict):
        return transcript
    try:
        selected = get_preset(preset)
        ext = ".ass" if output == "file" else (src.suffix or ".mp4")
        out = resolve_output(src, output_path, output_dir,
                             suffix="_captions" if output == "file" else "_captioned", ext=ext,
                             overwrite=overwrite)
        done = caption_file(src, transcript, selected.name, out, mode=output,
                            start=start_seconds, end=end_seconds)
    except ValueError as exc:
        if str(exc).startswith("source has no"):
            return media_unreadable(str(src), exc)
        return invalid_input(str(exc), "Check the transcript, preset, and caption time window.")
    if output == "file":
        return _ok({"mode": "file", **done})
    problem = ffmpeg_ok_or_error(done["result"], out, "Caption burn")
    if problem:
        return problem
    return _ok({**output_summary(out), "mode": "burn", "preset": done["preset"],
                "word_count": done["word_count"]})
