"""Plan and render a video montage synchronized to selected music beats."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.adapters.ffmpeg.runner import run_ffmpeg
from workshop_video_brain.edit_mcp.pipelines.media_files import ENCODE_AUDIO_ARGS, ENCODE_VIDEO_ARGS, require_streams

MAX_SEGMENTS = 60
MIN_SEGMENT_SECONDS = 0.25


@dataclass(frozen=True, slots=True)
class Segment:
    """A source range assigned to one output montage segment."""

    source_index: int
    in_seconds: float
    duration: float


def plan_montage(cut_times: list[float], durations: list[float], total: float | None = None) -> list[Segment]:
    """Split selected boundaries into source ranges, rotating and wrapping source cursors."""
    if not durations:
        raise ValueError("need at least one source")
    starts = [0.0]
    for cut in sorted(cut_times):
        if cut <= 0 or (total is not None and cut >= total):
            continue
        if cut - starts[-1] < MIN_SEGMENT_SECONDS:
            continue
        starts.append(cut)
    end = total if total is not None else starts.pop() if len(starts) > 1 else 0.0
    if end - starts[-1] < MIN_SEGMENT_SECONDS:
        starts.pop()
    if end < MIN_SEGMENT_SECONDS or not starts:
        raise ValueError("need at least one cut after 0 seconds")
    boundaries = [*starts, end]
    spans = [b - a for a, b in zip(boundaries, boundaries[1:])]
    if len(spans) > MAX_SEGMENTS:
        raise ValueError(f"{len(spans)} segments is too many (limit 60); use a lower intensity or max_seconds")
    cursors = [0.0] * len(durations)
    segments: list[Segment] = []
    for i, length in enumerate(spans):
        chosen = None
        for offset in range(len(durations)):
            candidate = (i + offset) % len(durations)
            if durations[candidate] >= length:
                chosen = candidate
                break
        if chosen is None:
            raise ValueError(f"no source is at least {length:.2f}s long for segment {i + 1}")
        in_seconds = cursors[chosen] if cursors[chosen] + length <= durations[chosen] else 0.0
        cursors[chosen] = in_seconds + length
        segments.append(Segment(chosen, in_seconds, length))
    return segments


def build_montage_graph(segments: list[Segment], width: int, height: int, fps: float, total: float) -> str:
    """Build an ffmpeg graph that normalizes, concatenates, and trims montage media."""
    filters = []
    # Frame counts come from cumulative boundaries, so rounding never accumulates
    # and the frame total equals round(total * fps).
    frames = []
    elapsed = 0.0
    for segment in segments:
        before = round(elapsed * fps)
        elapsed += segment.duration
        frames.append(max(round(elapsed * fps) - before, 0))
    for i, segment in enumerate(segments):
        end = segment.in_seconds + segment.duration
        filters.append(
            f"[{i}:v]trim=start={segment.in_seconds:.3f}:end={end:.3f},setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
            f"fps={fps:g},tpad=stop_mode=clone:stop=-1,trim=end_frame={frames[i]},setpts=PTS-STARTPTS,"
            f"setsar=1,format=yuv420p[v{i}]"
        )
    count = len(segments)
    filters.append(f"{''.join(f'[v{i}]' for i in range(count))}concat=n={count}:v=1:a=0[v]")
    filters.append(f"[{count}:a]atrim=start=0:end={total:.3f},asetpts=PTS-STARTPTS[a]")
    return ";".join(filters)


def render_montage(
    sources: list[Path], music: Path, output: Path, cut_times: list[float], total: float | None = None,
    width: int = 0, height: int = 0, fps: float = 0.0,
) -> dict:
    """Probe inputs, plan segments, then render video with the music as its soundtrack."""
    assets = [probe_media(Path(source)) for source in sources]
    music_asset = probe_media(Path(music))
    for asset in assets:
        require_streams(asset, video=True)
    require_streams(music_asset, audio=True)
    w = width or (assets[0].width // 2 * 2)
    h = height or (assets[0].height // 2 * 2)
    rate = fps or assets[0].fps or 25.0
    durations = [asset.duration_seconds or 0.0 for asset in assets]
    segments = plan_montage(cut_times, durations, total)
    total_seconds = sum(segment.duration for segment in segments)
    graph = build_montage_graph(segments, w, h, rate, total_seconds)
    paths = [Path(sources[segment.source_index]) for segment in segments]
    done = run_ffmpeg(
        ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", *ENCODE_VIDEO_ARGS, *ENCODE_AUDIO_ARGS],
        paths[0], Path(output), overwrite=True, pre_input_args=["-hide_banner"],
        extra_inputs=[*paths[1:], Path(music)],
    )
    return {
        "result": done,
        "segments": [{"source_index": s.source_index, "in_seconds": s.in_seconds, "duration": s.duration}
                     for s in segments],
        "width": w, "height": h, "fps": rate, "total_seconds": total_seconds,
    }
