# Spec 04 — `media_captions`: burn word captions into a video, or write the `.ass`

Task: G04
Depends: 03
Verify: tests/unit/test_caption_burn.py tests/integration/test_media_captions.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/caption_burn.py workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_captions.py tests/unit/test_caption_burn.py tests/integration/test_media_captions.py

## Goal

A plain-file tool: give it a video and a word-timed transcript; it either burns animated word-by-word
captions into the video (optionally only a time window, as a social clip would need) or writes the
`.ass` file for use elsewhere (Kdenlive subtitle track, another player).

## Read

- `edit_mcp/pipelines/caption_ass.py` (spec 03, done: `CaptionWord`, `get_preset`, `shift_words`,
  `words_to_ass`), `edit_mcp/pipelines/text_edit.py` (`load_transcript`, `units_of`),
  `edit_mcp/pipelines/_common.py` (`escape_filter_path`), `edit_mcp/adapters/ffmpeg/runner.py`
  (`run_ffmpeg`, `pre_input_args`), `edit_mcp/pipelines/media_files.py`
  (`resolve_output`, `output_summary`, `ENCODE_VIDEO_ARGS`), `edit_mcp/server/bundles/_media_shell.py`
  (`source_path`, `ffmpeg_ok_or_error`), and how `subtitles_burn_in` in
  `edit_mcp/server/bundles/subtitle_track.py` calls `ass=` (read only). Paths under
  `workshop-video-brain/src/workshop_video_brain/`.
- `tests/integration/test_media_beat_montage.py` for real-ffmpeg style.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/caption_burn.py` (new)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_captions.py` (new)
- `tests/unit/test_caption_burn.py` (new)
- `tests/integration/test_media_captions.py` (new)
- `project/specs/reports/04.md`

Must not change: `caption_ass.py`, `subtitle_track.py` (either one), `subtitles_burn_in`, any existing file.

## Behaviour

`pipelines/caption_burn.py` (import `probe_media` and `run_ffmpeg` at module level so tests can monkeypatch them):

- `load_caption_words(transcript_path: Path) -> list[CaptionWord]`: `text_edit.load_transcript` +
  `units_of`; granularity must be `"word"`, else `ValueError("the transcript has no word timings; run
  transcribe_file with word timestamps")`. Words come from the units' `text`, `start`, `end`.
- `captions_ass_for_clip(words, preset, width, height, start=0.0, end=0.0) -> str`:
  `words_to_ass(shift_words(words, start, end), preset, width, height)`.
- `burn_captions(source: Path, ass_path: Path, output: Path, start: float = 0.0, duration: float = 0.0) -> FFmpegResult`:
  `run_ffmpeg(["-vf", f"ass={escape_filter_path(ass_path)}", "-c:a", "copy"] , source, output, overwrite=True,
  pre_input_args=["-ss", f"{start:.3f}"] if start > 0 else None)`; when `duration > 0` put `-t {duration:.3f}` into the
  args. If `-c:a copy` fails for a source with no audio the call still works (ffmpeg ignores it); video is
  encoded with `ENCODE_VIDEO_ARGS`.
- `caption_file(source: Path, transcript_path: Path, preset: str, output: Path, mode: str = "burn", start: float = 0.0, end: float = 0.0, ass_output: Path | None = None) -> dict`:
  probe the source (`ValueError("source has no video stream")` when it has no width/height and mode is
  `burn`; for `mode="file"` a missing size falls back to 1080x1920); window validation
  (`end == 0` or `end > start >= 0`, else `ValueError`); build the ASS with the video's width and height
  (PlayRes = the real pixel size, so sizes scale); `mode="file"` writes the `.ass` at `output` (UTF-8) and returns
  `{"ass_path", "preset", "word_count", "group_count"}`; `mode="burn"` writes the `.ass` to a
  temporary directory (`tempfile.TemporaryDirectory`), runs `burn_captions` (duration = `end - start` when
  `end > 0`), and returns `{"result": FFmpegResult, "preset", "word_count"}`. `word_count` = words after
  `shift_words`. Zero words after shifting is a `ValueError("no words fall inside the clip window")`.

`server/bundles/media_captions.py`: one tool
`media_captions(source: str, transcript_path: str, preset: str = "pop", output: str = "burn", start_seconds: float = 0.0, end_seconds: float = 0.0, output_path: str = "", output_dir: str = "", overwrite: bool = False) -> dict`
Docstring first line: one sentence about word-by-word highlighted captions; then say what each preset looks like in
one line, and that nobody has judged the look yet.
- `output` is `"burn"` or `"file"` else `invalid_input`. `get_preset` `ValueError` -> `invalid_input`.
  `nonfinite_guard(start_seconds=..., end_seconds=...)`. Negative start or `end <= start` (when end given) is `invalid_input`.
- Output path: `resolve_output(src, output_path, output_dir, suffix="_captioned" (burn) or "_captions" (file), ext=".mp4"-like source suffix for burn or ".ass" for file, overwrite=overwrite)`.
- ffmpeg failure: `ffmpeg_ok_or_error(done["result"], out, "Caption burn")`. `ValueError` from the pipeline: message
  starting "source has no" is `media_unreadable`, else `invalid_input`.
- Success burn: `_ok({**output_summary(out), "mode": "burn", "preset": ..., "word_count": n})`; file:
  `_ok({"mode": "file", "ass_path": ..., "preset": ..., "word_count": n, "group_count": g})`.

## Tests

Unit, `tests/unit/test_caption_burn.py` (no ffmpeg; monkeypatch `caption_burn.probe_media` with an object
having `width`, `height`, `duration_seconds`, `video_codec`; and `caption_burn.burn_captions` where a burn would run):

1. `test_01_load_words`: a word-timed transcript (preamble recipe) gives `CaptionWord`s in order; a
   segment-only transcript raises `ValueError` mentioning word timings.
2. `test_02_clip_ass_is_shifted`: three words 0-3 s, window `start=1.0, end=2.0`: the `Dialogue` times in the
   generated ASS start at `0:00:00.00` and the text holds only the words inside the window.
3. `test_03_file_mode_writes_ass`: `caption_file(..., mode="file")` writes UTF-8 text starting with
   `[Script Info]`, `PlayResX` equals the faked probe width, and the returned counts are right.
4. `test_04_burn_args`: monkeypatch `caption_burn.run_ffmpeg` to record its call: the `-vf` argument starts
   with `ass=`, `pre_input_args` is `["-ss", "1.000"]` for `start=1.0` and `None` for `start=0`, and `-t 1.000`
   is present for a 1 s window.
5. `test_05_tool_rejects_bad_input`: `output="gif"`, `preset="neon"`, `start_seconds=-1`, `end_seconds=1,
   start_seconds=2`, NaN start, a segment-only transcript, a window with no words: each `invalid_input`;
   a missing source is `missing_file`.
6. `test_06_tool_file_mode`: with the probe faked, `output="file"` writes `<stem>_captions.ass` in `output_dir`
   and returns `mode == "file"`; existing output without `overwrite` is `invalid_input`.
7. `test_07_registered`: `assert_registered("media_captions")`.

Integration, `tests/integration/test_media_captions.py` (`pytestmark = requires_ffmpeg_ffprobe`; generate
`make_test_clip(tmp_path / "in.mp4", kind="color", color="blue", size=(360, 640), duration=4.0, with_audio=True)`
with words `so` 0.2-0.5, `today` 0.6-1.1, `we` 1.2-1.5, `are` 1.6-1.9, `making` 2.0-2.5, `a` 2.6-2.7, `bag` 2.8-3.4):

8. `test_08_burn_makes_a_file_of_the_right_length`: for each preset (`classic`, `sweep`, `pop`; use
   `pytest.mark.parametrize`) call the tool with `output_dir=str(tmp_path / "out")`: success; the output
   exists; probed duration is 4.0 within 0.25 s; width/height are 360x640; it has audio.
9. `test_09_burn_changes_the_picture`: for `pop`, a frame at 0.8 s of the output differs from the same frame
   of the source (Pillow: mean absolute difference of the grayscale images greater than 0.5), and a frame at
   3.8 s (after the last word) is within 2.0 of the source frame (captions are gone). (`PIL = pytest.importorskip("PIL.Image")`.)
10. `test_10_window_burn_is_shorter`: `start_seconds=1.0, end_seconds=3.0` gives an output of 2.0 s within 0.25 s
    and success with `word_count` equal to the number of words that overlap the window.
11. `test_11_file_mode_output_is_loadable`: `output="file"` then run
    `ffmpeg -v error -i <source> -vf ass=<escaped ass path> -frames:v 1 -f null -` with `subprocess.run(..., timeout=60)`:
    return code 0 (the `.ass` parses in libass).

## Acceptance

- Every numbered test exists and passes; `Verify:` passes; `media_captions` is registered.
- A path in the filter graph goes through `escape_filter_path` (grep proves it).
- Report: the burn was proven only by file duration, size and a pixel difference; **the look of the three presets
  has not been judged by a human**. Say so in "Not verified". Also say whether the sandbox had a usable font
  (the pixel-difference test is the proof; if text did not draw, say that rather than weakening the test).
