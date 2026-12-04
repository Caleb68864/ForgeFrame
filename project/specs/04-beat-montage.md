# Spec 04 — `media_beat_montage`: a montage cut to the beat from a list of sources

Task: F04
Depends: none
Locks: montage
Verify: tests/unit/test_beat_montage.py tests/integration/test_media_beat_montage.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/beat_montage.py workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_beat_montage.py tests/unit/test_beat_montage.py tests/integration/test_media_beat_montage.py

## Goal

`beat_cut`/`beat_zoom`/`beat_flash` edit clips already on a Kdenlive timeline. The
roadmap lists one idea as not done: a beat-synced montage built from a list of source
videos. Add a plain-file tool (no workspace, no Kdenlive project): give it several video
files and a music file; it cuts between the sources on selected beats and writes one
video with the music as its sound track. Decided by agent (owner may revisit): the
result is a rendered file, not a Kdenlive timeline; the sources' own audio is dropped;
sources rotate in order and each source advances through its own footage. Reverse by:
deleting the two new modules.

## Read

- `edit_mcp/pipelines/beat_sync.py` (`select_beats`, `INTENSITY_STRIDE`) and
  `edit_mcp/pipelines/beat_grid.py` (`analyze_beats(source, sensitivity)` returns a dict
  with `beats` in seconds), all under `workshop-video-brain/src/workshop_video_brain/`.
- `edit_mcp/pipelines/media_files.py` (`resolve_output`, `require_streams`, `has_audio`,
  `output_summary`, `ENCODE_VIDEO_ARGS`, `ENCODE_AUDIO_ARGS`), `edit_mcp/adapters/ffmpeg/runner.py`
  (`run_ffmpeg`, `extra_inputs`) and `edit_mcp/server/bundles/media_reframe.py` as the
  model for a plain-file tool shell.
- `tests/unit/test_reframe_pure.py` and `tests/integration/test_media_reframe.py` for style.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/beat_montage.py` (new)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_beat_montage.py` (new)
- `tests/unit/test_beat_montage.py` (new)
- `tests/integration/test_media_beat_montage.py` (new)
- `project/specs/reports/04.md`

Must not change: `beat_sync.py`, `beat_grid.py`, `media_files.py`, any existing bundle.

## Behaviour

`pipelines/beat_montage.py`:

- `MAX_SEGMENTS = 60`, `MIN_SEGMENT_SECONDS = 0.25`
- `@dataclass(frozen=True, slots=True) class Segment: source_index: int; in_seconds: float; duration: float`
- `plan_montage(cut_times: list[float], durations: list[float], total: float | None = None) -> list[Segment]`
  - `durations[k]` is source k's length in seconds. Needs at least one source
    (`ValueError`).
  - Boundaries: sort the cut times and keep those `> 0` and, when `total` is given,
    `< total`; skip any that is less than `MIN_SEGMENT_SECONDS` after the previously
    kept boundary (starting from 0.0). The end of the montage is `total` if given, else
    the last kept cut (which is then removed from the start list). Segments run from
    each start boundary (the first is 0.0) to the next start or to the end. If the end is
    less than `MIN_SEGMENT_SECONDS` after the last start, drop that last start. No
    segment left: `ValueError("need at least one cut after 0 seconds")`. More than
    `MAX_SEGMENTS`: `ValueError(f"{n} segments is too many (limit 60); use a lower intensity or max_seconds")`.
  - Segment i (0-based) of length L goes to source `i % n`; if L is longer than that
    source, try the next source (`(i + 1) % n`, and so on, at most n tries); if none is
    long enough: `ValueError(f"no source is at least {L:.2f}s long for segment {i + 1}")`.
    Each source keeps a cursor (seconds already used, starting 0.0): the segment starts at
    the cursor if `cursor + L <= duration`, else at 0.0 (wrap); then cursor becomes
    start + L. `in_seconds` is that start.
  - Worked examples (checked): cuts `[1, 2, 3]`, durations `[2.5, 10.0]`, no total:
    `(0, 0.0, 1.0)`, `(1, 0.0, 1.0)`, `(0, 1.0, 1.0)`. Cuts `[1, 2, 3, 4, 5]`, durations
    `[2.5, 2.5]`: `(0, 0.0, 1.0)`, `(1, 0.0, 1.0)`, `(0, 1.0, 1.0)`, `(1, 1.0, 1.0)`, then
    `(0, 0.0, 1.0)` (source 0 has 2.0 s used, 2.0 + 1.0 > 2.5, so it wraps to 0.0).
- `build_montage_graph(segments: list[Segment], width: int, height: int, fps: float, total: float) -> str`:
  one input per segment (input i is segment i; the music is input `len(segments)`):
  for each segment
  `[{i}:v]trim=start={in:.3f}:end={in + dur:.3f},setpts=PTS-STARTPTS,scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps:g},setsar=1,format=yuv420p[v{i}]`,
  joined with `;`, then `;[v0][v1]...concat=n={N}:v=1:a=0[v];[{N}:a]atrim=start=0:end={total:.3f},asetpts=PTS-STARTPTS[a]`.
  (This exact shape was run with ffmpeg and works.)
- `render_montage(sources: list[Path], music: Path, output: Path, cut_times: list[float], total: float | None = None, width: int = 0, height: int = 0, fps: float = 0.0) -> dict`:
  probe each source and the music (`probe_media`); `require_streams(asset, video=True)` for
  each source and `require_streams(music_asset, audio=True)`; sizes default to the first
  source's width/height rounded down to even, fps to the first source's fps or 25.0;
  `plan_montage`; `run_ffmpeg(["-filter_complex", graph, "-map", "[v]", "-map", "[a]"] + ENCODE_VIDEO_ARGS + ENCODE_AUDIO_ARGS, <segment 0's source path>, output, overwrite=True, pre_input_args=["-hide_banner"], extra_inputs=[<each other segment's source path>, ..., music])`.
  `total_seconds` for the graph is the last segment's end boundary (sum of durations).
  Return `{"result": FFmpegResult, "segments": [ {source_index, in_seconds, duration}... ], "width": w, "height": h, "fps": fps, "total_seconds": total}`.

`server/bundles/media_beat_montage.py`: one tool
`media_beat_montage(sources: str, music: str, intensity: str = "medium", every_n: int = 0, beats: str = "", sensitivity: float = 0.5, max_seconds: float = 0.0, width: int = 0, height: int = 0, fps: float = 0.0, output_path: str = "", output_dir: str = "", overwrite: bool = False) -> dict`
(decorators as in the preamble). Docstring: first line one sentence (it becomes the
capabilities table row), then the parameters.
- `sources`: JSON list of at least one video file path; each must exist (`missing_file`
  on the first that does not; bad JSON or empty list is `invalid_input`).
- `music` via `source_path(music, "music")` from `_media_shell`.
- `beats`: optional JSON list of beat times in seconds (what `music_beat_grid` writes
  under `beats`); when empty, detect with `beat_grid.analyze_beats(music, sensitivity)`
  and use its `["beats"]`. Call it as `from workshop_video_brain.edit_mcp.pipelines import beat_grid` then
  `beat_grid.analyze_beats(...)` so a test can monkeypatch it. No beats found: `invalid_input`.
- `cut_times = select_beats(beats, intensity, every_n, end_s=(max_seconds or None))`;
  `intensity` must be in `INTENSITY_STRIDE` (select_beats raises `ValueError`, map to
  `invalid_input`); `max_seconds < 0` is `invalid_input`; `total = max_seconds or None`.
- Output via `resolve_output(first_source, output_path, output_dir, suffix="_montage", ext=".mp4", overwrite=overwrite)`.
- `ValueError` from the pipeline: message starting "source has no" is `media_unreadable`,
  else `invalid_input`. ffmpeg failure: `ffmpeg_ok_or_error(done["result"], out, "Beat montage")`.
- Success: `_ok({**output_summary(out), "sources": [...str paths], "music": str(music), "segment_count": N, "segments": [...], "cut_count": len(cut_times)})`.

## Tests

Unit, `tests/unit/test_beat_montage.py` (no ffmpeg):

1. `test_01_plan_rotates_sources`: the worked example above.
2. `test_02_plan_wraps_when_source_runs_out`: durations `[2.5]`, cuts `[1.0, 2.0, 3.0, 4.0]`
   give in-points `0.0, 1.0, 0.0, 1.0`.
3. `test_03_plan_total_extends_last_segment`: cuts `[1.0, 2.0]`, `total=3.0`, one source of
   10 s: three segments, the last `(0, 2.0, 1.0)`; cuts beyond `total` are ignored.
4. `test_04_plan_skips_too_close_boundary`: cuts `[1.0, 1.1, 2.0]`: two segments
   (boundaries 1.0 and 2.0).
5. `test_05_plan_errors`: no sources; no cuts; a segment longer than every source; 61
   one-second segments (all `ValueError`).
6. `test_06_plan_skips_short_source`: durations `[0.5, 10.0]` and a 1 s first segment
   goes to source 1.
7. `test_07_graph_shape`: `build_montage_graph` for two segments contains
   `[0:v]trim=start=0.000:end=1.000,`, `[1:v]trim=`, `concat=n=2:v=1:a=0[v]` and
   `[2:a]atrim=start=0:end=2.000,asetpts=PTS-STARTPTS[a]`.
8. `test_08_tool_rejects_bad_input`: with dummy files (`b"x"`) as sources and music:
   `sources="nope"`, `sources="[]"`, `intensity="wild"` (with `beats="[1, 2, 3]"`),
   `max_seconds=-1` each give `status == "error"` and `error_type == "invalid_input"`;
   a missing source path gives `error_type` `missing_file`.
9. `test_09_tool_detects_beats_when_not_given`: monkeypatch
   `workshop_video_brain.edit_mcp.pipelines.beat_grid.analyze_beats` to return
   `{"beats": []}` and call with dummy files and `beats=""`: result is `invalid_input`
   (no beats), and the fake was called once with the music path.

Integration, `tests/integration/test_media_beat_montage.py`
(`pytestmark = requires_ffmpeg_ffprobe`; sources via `make_test_clip(kind="color")`:
`red.mp4` red 320x240 fps 30 duration 3.0, `blue.mp4` blue 640x360 fps 25 duration 3.0;
music `make_test_clip(tmp_path / "m.mp3", kind="tone", duration=6.0)`):

10. `test_10_montage_cuts_on_the_beats`: `beats="[1.0, 2.0, 3.0]"`, `intensity="aggressive"`,
    `output_dir=str(tmp_path / "out")`: success; `segment_count == 3`; width/height
    320x240 (first source); duration 3.0 within 0.2; `has_audio` true. Frames at 0.5 s,
    1.5 s and 2.5 s (extract with ffmpeg + Pillow as in the preamble) are red, blue,
    red: classify by the centre pixel (red: R > 200 and B < 80; blue: B > 200 and R < 80).
11. `test_11_max_seconds_limits_the_length`: `beats="[1, 2, 3, 4, 5]"`, `max_seconds=2.0`,
    aggressive: duration is 2.0 within 0.2 and `segment_count == 2`.
12. `test_12_source_without_video_is_unreadable`: use a tone file (`make_test_clip(tmp_path / "t.wav", kind="tone", duration=3.0)`) as a source:
    `status == "error"` and `error_type == "media_unreadable"`; no output file left.

## Acceptance

- Every numbered test exists and passes; both verify paths pass.
- The new tool appears in the registry: `assert_registered("media_beat_montage")` is
  inside `test_10`.
- Report says what is unverified: beat detection on real music (tests use given beat
  times), a Kdenlive timeline version of the montage.

## Not in this spec

A Kdenlive-project output, audio from the sources, transitions between segments,
beat-time editing of an existing timeline (already `beat_cut`).
