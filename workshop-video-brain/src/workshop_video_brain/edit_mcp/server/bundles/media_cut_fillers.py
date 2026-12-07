"""Cut filler words and earlier repeated takes from a media file."""
from __future__ import annotations

import json

from workshop_video_brain.server import mcp
from workshop_video_brain.edit_mcp.server.bundles._media_shell import source_path
from workshop_video_brain.edit_mcp.server.bundles._pipeline_errors import error_from_pipeline_result
from workshop_video_brain.edit_mcp.server.errors import bad_json_param, invalid_input, media_unreadable, tool_guard
from workshop_video_brain.edit_mcp.server.errors import nonfinite_guard
from workshop_video_brain.edit_mcp.server.tools_helpers import _ok


@mcp.tool()
@tool_guard
def media_cut_fillers(
    source: str,
    transcript_path: str,
    output_path: str = "",
    output_dir: str = "",
    overwrite: bool = False,
    dry_run: bool = False,
    remove_fillers: bool = True,
    remove_retakes: bool = True,
    pause_seconds: float = 0.2,
    min_retake_words: int = 3,
    extra_fillers: str = "",
) -> dict:
    """Plan or render cuts for fillers and repeated takes in a transcript.

    Fillers are um/uh/er/erm/ah/hmm/mm; "like" is cut only when isolated by pauses. A retake means the same three or
    more words started again after a pause, and the last take is kept. ``pause_seconds`` is the silence left at each
    cut.

    Args:
        source: Media file to process.
        transcript_path: Transcript file with word timestamps.
        output_path: Optional explicit output file.
        output_dir: Optional directory for the default output name.
        overwrite: Whether to replace an existing output.
        dry_run: List planned cuts without writing files.
        remove_fillers: Include filler words in the plan.
        remove_retakes: Include earlier repeated takes in the plan.
        pause_seconds: Silence left at each cut.
        min_retake_words: Minimum repeated words that identify a retake.
        extra_fillers: Optional JSON list of additional filler words.
    """
    src = source_path(source)
    if isinstance(src, dict):
        return src
    transcript = source_path(transcript_path, "transcript_path")
    if isinstance(transcript, dict):
        return transcript
    if not remove_fillers and not remove_retakes:
        return invalid_input("At least one of remove_fillers or remove_retakes must be true.",
                             "Enable one cut type.")
    if extra_fillers:
        try:
            fillers = json.loads(extra_fillers)
        except (TypeError, json.JSONDecodeError):
            return bad_json_param("extra_fillers", '["basically"]', str(extra_fillers))
        if not isinstance(fillers, list) or any(not isinstance(word, str) for word in fillers):
            return bad_json_param("extra_fillers", '["basically"]', str(extra_fillers))
    else:
        fillers = []
    number_error = nonfinite_guard(pause_seconds=pause_seconds)
    if number_error:
        return number_error
    try:
        # Plan first: a dry run and a no-op never create output folders.
        from workshop_video_brain.edit_mcp.pipelines import filler_cut_apply

        options = {"fillers": remove_fillers, "retakes": remove_retakes, "pause_seconds": pause_seconds,
                   "min_retake_words": min_retake_words, "extra_fillers": tuple(fillers)}
        if dry_run:
            result = filler_cut_apply.cut_file(src, transcript, None, dry_run=True, **options)
        else:
            # First plan without resolving output; no-op edits should not touch the filesystem.
            planned = filler_cut_apply.cut_file(src, transcript, None, dry_run=True, **options)
            if planned["cut_count"] == 0:
                result = {**planned, "dry_run": False}
            else:
                from workshop_video_brain.edit_mcp.pipelines.media_files import resolve_output

                out = resolve_output(src, output_path, output_dir, suffix="_clean", ext=src.suffix,
                                     overwrite=overwrite)
                result = filler_cut_apply.cut_file(src, transcript, out, dry_run=False, **options)
    except ValueError as exc:
        if str(exc).startswith("source has no"):
            return media_unreadable(str(src), str(exc))
        return invalid_input(str(exc), "Check the transcript timestamps and cut options.")
    if not result.get("success", True):
        return error_from_pipeline_result(result, "Filler cut failed", path=str(src))
    return _ok(result)
