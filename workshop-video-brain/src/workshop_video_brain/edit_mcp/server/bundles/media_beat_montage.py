"""Render a montage from source videos using selected music beats as cut points."""
from __future__ import annotations

import json
import math
from pathlib import Path

from workshop_video_brain.server import mcp
from workshop_video_brain.edit_mcp.server.bundles._media_shell import ffmpeg_ok_or_error, source_path
from workshop_video_brain.edit_mcp.server.errors import invalid_input, media_unreadable, missing_file, tool_guard
from workshop_video_brain.edit_mcp.server.tools_helpers import _ok


@mcp.tool()
@tool_guard
def media_beat_montage(
    sources: str, music: str, intensity: str = "medium", every_n: int = 0, beats: str = "",
    sensitivity: float = 0.5, max_seconds: float = 0.0, width: int = 0, height: int = 0, fps: float = 0.0,
    output_path: str = "", output_dir: str = "", overwrite: bool = False,
) -> dict:
    """Render a montage from source videos using selected music beats as cut points.

    ``sources`` is a JSON list of video paths. ``music`` is an audio path.
    ``beats`` is an optional JSON list of beat times in seconds; empty detects
    beats from the music. ``max_seconds`` limits the output duration. Output
    defaults to ``<first source>_montage.mp4``.
    """
    from workshop_video_brain.edit_mcp.pipelines import beat_grid
    from workshop_video_brain.edit_mcp.pipelines.beat_montage import render_montage
    from workshop_video_brain.edit_mcp.pipelines.beat_sync import INTENSITY_STRIDE, select_beats
    from workshop_video_brain.edit_mcp.pipelines.media_files import output_summary, resolve_output

    try:
        paths = json.loads(sources)
    except (json.JSONDecodeError, TypeError):
        return invalid_input("sources must be a JSON list of video paths", 'Example: ["clip1.mp4", "clip2.mp4"].')
    if not isinstance(paths, list) or not paths:
        return invalid_input("sources must be a JSON list with at least one video path", 'Example: ["clip1.mp4"].')
    if any(not isinstance(path, str) or not path.strip() for path in paths):
        return invalid_input("each source must be a non-empty file path", 'Pass a JSON list of video paths.')
    source_files = []
    for path in paths:
        source = Path(path).expanduser()
        if not source.is_file():
            return missing_file(str(source), "source")
        source_files.append(source.resolve())
    music_path = source_path(music, "music")
    if isinstance(music_path, dict):
        return music_path
    if isinstance(max_seconds, bool) or not math.isfinite(max_seconds) or max_seconds < 0:
        return invalid_input(
            f"max_seconds must be >= 0; got {max_seconds}", "Pass 0 for no limit or a positive duration."
        )
    if isinstance(sensitivity, bool) or not math.isfinite(sensitivity) or not 0 <= sensitivity <= 1:
        return invalid_input("sensitivity must be finite and between 0 and 1", "Pass a value from 0 to 1.")
    if beats:
        try:
            beat_values = json.loads(beats)
        except (json.JSONDecodeError, TypeError):
            return invalid_input("beats must be a JSON list of times", 'Example: [0.5, 1.0, 1.5].')
        if not isinstance(beat_values, list) or any(
            isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value)
            for value in beat_values
        ):
            return invalid_input("beats must be a JSON list of finite beat times", 'Example: [0.5, 1.0, 1.5].')
    else:
        beat_values = beat_grid.analyze_beats(music_path, sensitivity)["beats"]
    if not beat_values:
        return invalid_input("no beats found in the music", "Provide beat times or use music with a detectable rhythm.")
    try:
        cut_times = select_beats(beat_values, intensity, every_n, end_s=max_seconds or None)
        out = resolve_output(
            source_files[0], output_path, output_dir, suffix="_montage", ext=".mp4", overwrite=overwrite
        )
        done = render_montage(source_files, music_path, out, cut_times, max_seconds or None, width, height, fps)
    except ValueError as exc:
        if str(exc).startswith("source has no"):
            return media_unreadable(str(exc).split(":", 1)[-1].strip(), exc)
        return invalid_input(str(exc), "Check the source media, beat selection, and output options.")
    problem = ffmpeg_ok_or_error(done["result"], out, "Beat montage")
    if problem:
        return problem
    segments = done["segments"]
    return _ok({
        **output_summary(out), "sources": [str(path) for path in source_files], "music": str(music_path),
        "segment_count": len(segments), "segments": segments, "cut_count": len(cut_times),
    })
