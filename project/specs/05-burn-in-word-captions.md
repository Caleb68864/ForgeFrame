# Spec 05 — `subtitles_burn_in` can burn word-by-word captions

Task: G05
Depends: 04
Verify: tests/unit/test_subtitles_burn_in_captions.py tests/integration/test_subtitle_attach.py
Requires: tests/unit/test_subtitles_burn_in_captions.py

## Goal

`subtitles_burn_in` (workspace tool) burns an SRT today. Add an optional word-captions mode so a
finished video in a workspace can get the Shorts-style captions without a second tool. The existing
behaviour must not change.

## Read

- `edit_mcp/server/bundles/subtitle_track.py` (the whole `subtitles_burn_in` function; read
  everything it does before editing; `_resolve_srt`, `_resolve`, `_resolve_project`), and
  `edit_mcp/pipelines/caption_burn.py` + `caption_ass.py` (specs 03 and 04, done). Paths under
  `workshop-video-brain/src/workshop_video_brain/`.
- `tests/integration/test_subtitle_attach.py` (the existing `subtitles_burn_in` tests; must keep passing).

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/subtitle_track.py` (edit: `subtitles_burn_in` only)
- `tests/unit/test_subtitles_burn_in_captions.py` (new)
- `project/specs/reports/05.md`

Must not change: any other function in `subtitle_track.py`, `caption_*.py`, the pipeline `subtitle_track.py`,
existing tests.

## Behaviour

Add two parameters **at the end** of `subtitles_burn_in`: `caption_preset: str = ""` and
`transcript_path: str = ""`. Document them in the docstring (first line unchanged).

- `caption_preset == ""` (default): the function behaves byte-for-byte as before (the SRT path). Do not
  restructure it.
- `caption_preset` set: `get_preset` must accept it (else `invalid_input`); `transcript_path` is required
  (`invalid_input` if empty; it is resolved like `srt_path` is, relative paths under the workspace root, via
  `_resolve`; a missing file is `err(..., error_type="missing_file")` like the media-not-found branch).
  Words come from `caption_burn.load_caption_words` (`ValueError` -> `invalid_input`). The SRT is **not** read
  in this mode (do not call `_resolve_srt`). Where the SRT mode writes `subs.ass` from `st.srt_to_ass(...)`, this
  mode writes `caption_ass.words_to_ass(words, caption_preset, width, height)`, with the width and height probed
  from the media that will be burned (`probe_media` on `media_input`, imported at the top of the module as `from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media` so tests can monkeypatch it; fall back to 1080x1920 when it has no size or probing raises);
  everything else (project rendering with melt, output name, `processed/` folder, the `ass=` filter through
  `escape_filter_path`) is shared with the existing path. Success payload gains `"caption_preset"` and
  `"word_count"` only in this mode.
  To keep the diff small, add one private helper in `subtitle_track.py` named `_word_caption_ass(...)` and one
  `if` at the place where the ASS text is produced.
- Add `caption_preset` and `transcript_path` to the docstring's Args block.

## Tests (`tests/unit/test_subtitles_burn_in_captions.py`; no ffmpeg or melt)

Unit tests monkeypatch `workshop_video_brain.edit_mcp.server.bundles.subtitle_track.run_ffmpeg` (check the
name the module really imports; record it) to capture the call and to write the output file, and
`shutil.which` is satisfied by monkeypatching it to return a path. Use `call_tool`.

1. `test_01_default_mode_unchanged`: a workspace with `reports/x.srt` and a dummy media file, no caption
   arguments: the captured `-vf` is `ass=...`, the payload has no `caption_preset` key, and the
   `.ass` text written (captured through the fake: read the path inside the fake) contains the SRT cue text.
2. `test_02_caption_mode_writes_word_ass`: with `caption_preset="classic"` and a word transcript
   (preamble recipe) the captured ASS (read inside the fake) starts with `[Script Info]`, contains
   `{\k` and the transcript's words, and does **not** need any `.srt` (the workspace has none).
3. `test_03_caption_mode_payload`: payload has `caption_preset == "classic"` and `word_count == 3` for a 3-word
   transcript; output name is `<stem>_subtitled.mp4`.
4. `test_04_requires_transcript`: `caption_preset="pop"` and no `transcript_path`: `invalid_input`.
5. `test_05_bad_preset`: `caption_preset="neon"`: `invalid_input` naming the valid presets.
6. `test_06_missing_transcript`: a transcript path that does not exist: `status == "error"` and
   `error_type == "missing_file"`.
7. `test_07_segment_only_transcript`: a transcript without word timings: `invalid_input` mentioning word timings.
8. `test_08_signature_order`: `inspect.signature(subtitles_burn_in)` (unwrap the tool first) ends with
   `caption_preset`, `transcript_path` and the earlier five parameter names are unchanged and in order.

## Acceptance

- Every numbered test exists and passes; `Verify:` passes (this includes the existing
  `tests/integration/test_subtitle_attach.py`, which really runs ffmpeg).
- Report says: the real-ffmpeg word-caption burn is proven by spec 04's `media_captions` tests, not
  by this spec's mocked tests; the look is unjudged.
