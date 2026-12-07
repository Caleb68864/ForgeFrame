# Spec 02 — `media_cut_fillers` tool: dry run and real cut

Task: G02
Depends: 01
Verify: tests/unit/test_media_cut_fillers.py tests/integration/test_media_cut_fillers.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut_apply.py workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_cut_fillers.py tests/unit/test_media_cut_fillers.py tests/integration/test_media_cut_fillers.py

## Goal

A plain-file tool that reads a word-timed transcript, plans cuts with spec 01's `plan_cuts`, and
either lists them (dry run) or writes a tightened copy of the media, in the same way
`media_remove_silence` does.

## Read

- `edit_mcp/pipelines/filler_cut.py` (spec 01, done), `edit_mcp/pipelines/text_edit.py`
  (`load_transcript`, `units_of`), `edit_mcp/pipelines/silence_cut.py` (`render_keep_ranges`, returns a
  dict with `success`, `output_path`, `kept_seconds`, `removed_seconds`, or `error` and
  `error_type`), `edit_mcp/server/bundles/media_remove_silence.py` and
  `edit_mcp/server/tools/text_edit.py` (`media_text_edit`) as models; `edit_mcp/pipelines/media_files.py`
  (`resolve_output`), `edit_mcp/server/bundles/_pipeline_errors.py` (`error_from_pipeline_result`).
- `tests/integration/test_media_beat_montage.py` for real-ffmpeg style.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut_apply.py` (new)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_cut_fillers.py` (new)
- `tests/unit/test_media_cut_fillers.py` (new)
- `tests/integration/test_media_cut_fillers.py` (new)
- `project/specs/reports/02.md`

Must not change: `filler_cut.py`, `silence_cut.py`, `text_edit.py`, `media_remove_silence.py`,
`media_text_edit` or any existing file.

## Behaviour

`pipelines/filler_cut_apply.py` (import `probe_media` at module level as
`from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media` and
`render_keep_ranges` via `from workshop_video_brain.edit_mcp.pipelines import silence_cut` and
call `silence_cut.render_keep_ranges(...)`, so unit tests can monkeypatch both):

- `load_timed_words(transcript_path: Path) -> list[TimedWord]`: `text_edit.load_transcript` then
  `units_of`; granularity must be `"word"`, else `ValueError("the transcript has no word timings; run
  transcribe_file with word timestamps")`.
- `cut_file(source: Path, transcript_path: Path, output: Path | None, *, dry_run: bool, **plan_options) -> dict`:
  probe `source` for `duration_seconds` (`ValueError("source has no readable duration")` when
  falsy); a transcript whose last word ends more than 1.0 s after the duration is a `ValueError`
  (message: "The transcript runs to X.XXs but the media is Y.YYs long"). Plan with
  `plan_cuts(words, duration, **plan_options)`. Payload keys (always): `dry_run`, `source_duration`,
  `cuts` (list of `{"start","end","reason","text","word_indices"}`), `cut_count`, `keep_ranges`
  (list of `[start, end]`), `removed_seconds` (sum of cut lengths, 3 decimals), `output_path`
  (`None` unless a file was written), `changed` (bool). Dry run stops there. With no cuts, nothing
  is rendered (`changed=False`). Otherwise call `silence_cut.render_keep_ranges(source, ranges,
  output)`; a result with `success` false is returned as `{"success": False, "error":
  ..., "error_type": ...}` so the shell can map it; success adds `kept_seconds`.
  If `keep_ranges` would be empty, `ValueError("nothing would be left after these cuts")`.

`server/bundles/media_cut_fillers.py`: one tool

`media_cut_fillers(source: str, transcript_path: str, output_path: str = "", output_dir: str = "", overwrite: bool = False, dry_run: bool = False, remove_fillers: bool = True, remove_retakes: bool = True, pause_seconds: float = 0.2, min_retake_words: int = 3, extra_fillers: str = "") -> dict`

Docstring: first line one sentence (it is the capabilities row), then the parameters; say that
fillers are um/uh/er/erm/ah/hmm/mm, "like" only when isolated by pauses, that a retake means the
same three or more words started again after a pause and the **last** take is kept, and that
`pause_seconds` is the silence left at each cut.
- `source` and `transcript_path` through `source_path(...)` from `_media_shell`.
- `extra_fillers`: optional JSON list of strings (`bad_json_param("extra_fillers", '["basically"]', value)` on bad JSON or non-list).
- Both `remove_*` false: `invalid_input`. Numbers: `nonfinite_guard(pause_seconds=...)`; `ValueError` from the pipeline: message starting "source has no" -> `media_unreadable`, else `invalid_input`.
- Output (not a dry run): `resolve_output(src, output_path, output_dir, suffix="_clean", ext=src.suffix, overwrite=overwrite)`;
  its `ValueError` is `invalid_input`. A dry run writes nothing and creates no folders.
- Success: `_ok(payload)`; a failed render goes through `error_from_pipeline_result(result, "Filler cut failed", path=source)`
  and leaves no output file.

## Tests

Unit, `tests/unit/test_media_cut_fillers.py` (no ffmpeg; monkeypatch
`filler_cut_apply.probe_media` to return an object with `duration_seconds`, and
`silence_cut.render_keep_ranges` where a render would run):

1. `test_01_dry_run_lists_cuts`: transcript built from spec 01's Fixture A; `dry_run=True`: success,
   `cuts[0]` is `{"start": 0.4, "end": 1.3, "reason": "filler", "text": "um", "word_indices": [1]}`,
   `keep_ranges == [[0.0, 0.4], [1.3, 3.5]]`, `output_path is None`, `changed` false, and the fake
   render was not called.
2. `test_02_dry_run_writes_nothing`: with `output_dir` pointing at a non-existent folder, the folder
   still does not exist afterwards.
3. `test_03_no_cuts_is_not_a_render`: a transcript with no fillers or retakes, `dry_run=False`:
   success, `cut_count == 0`, `changed` false, fake render not called, no file written.
4. `test_04_render_called_with_keep_ranges`: the fake `render_keep_ranges` records `(source, ranges,
   output)`; ranges equal `[(0.0, 0.4), (1.3, 3.5)]`, output name `<stem>_clean<ext>` in `output_dir`.
5. `test_05_segment_only_transcript_rejected`: a transcript whose segments have no `words`:
   `invalid_input` mentioning word timings.
6. `test_06_bad_inputs`: both switches false; `extra_fillers="nope"`; `pause_seconds=float("nan")`;
   `min_retake_words=1`; a transcript running 5 s past the media duration: each `invalid_input`
   (bad JSON is also `invalid_input`); a missing source or transcript path is `missing_file`.
7. `test_07_output_may_not_overwrite_source_or_existing`: `output_path` equal to the source and an
   existing output without `overwrite` are `invalid_input`.
8. `test_08_registered_and_flags`: `assert_registered("media_cut_fillers")`; `extra_fillers='["basically"]'`
   adds that word to the plan (a transcript containing `basically` yields a cut).

Integration, `tests/integration/test_media_cut_fillers.py` (`pytestmark = requires_ffmpeg_ffprobe`):

9. `test_09_real_cut_shortens_by_the_cut`: make a 7.0 s clip with `make_test_clip(tmp_path / "in.mp4",
   kind="video", duration=7.0, with_audio=True)` and a transcript with these words:
   `so` 0.0-0.3, `um` 0.6-0.9, `the` 1.5-1.7, `zipper` 1.8-2.2, `today` 3.2-3.6, `we` 3.7-4.0,
   `today` 5.0-5.4, `we` 5.5-5.8, `go` 5.9-6.2. Call with `min_retake_words=2` and
   `output_dir=str(tmp_path / "out")`. Expected (checked by hand) two cuts: `um` -> `(0.4, 1.4)`
   and the first `today we` -> `(2.3, 4.9)`. Assert: success; exactly those two cuts; the output
   exists; its probed duration is `7.0 - 3.6 = 3.4` within 0.25 s; it has audio and video; the
   source file is unchanged (size and mtime).
10. `test_10_dry_run_matches_real_run`: the `cuts` list from a dry run equals the `cuts` list from the
    real run on the same inputs.
11. `test_11_audio_only_source`: the same 7.0 s words on a tone-only `.wav` (`make_test_clip(..., kind="tone", duration=7.0)`; audio-only is a valid source): the call
    succeeds and the output duration is 3.4 within 0.25 s. (`render_keep_ranges`
    supports audio-only files.)

## Acceptance

- Every numbered test exists and passes; `Verify:` passes.
- `media_cut_fillers` is in the registry (`assert_registered`).
- Report says what is unverified: real transcripts from Whisper (tests use hand-written word
  timings), how cuts sound (no listening test), a Kdenlive timeline output (not offered; `jump_cut.build_jump_cut`
  accepts explicit ranges, which would be the way to add it).
