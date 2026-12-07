# Spec 07 — `media_render_social_clips` burns the word captions

Task: G07
Depends: 04, 06
Verify: tests/unit/test_social_render_captions.py tests/integration/test_social_render_captions.py tests/integration/test_social_source_inference.py tests/integration/test_media_reframe.py
Requires: tests/unit/test_social_render_captions.py tests/integration/test_social_render_captions.py

## Goal

`media_render_social_clips` cuts and reframes every clip of the manifest. Add an optional
`caption_preset`: each rendered clip gets the word-by-word captions burned in, using the transcript words of
the workspace. Reframing stays exactly as it is; the burn is a second pass over each rendered clip.

## Read

- `edit_mcp/server/bundles/social_render.py` (the whole file), `edit_mcp/pipelines/social_captions.py`
  (spec 06: `workspace_words`, `write_clip_captions`), `edit_mcp/pipelines/caption_burn.py` (spec 04:
  `burn_captions`, `captions_ass_for_clip`), `edit_mcp/pipelines/caption_ass.py` (spec 03),
  `edit_mcp/pipelines/social_source.py` (`workspace_for_manifest`). Paths under
  `workshop-video-brain/src/workshop_video_brain/`.
- `tests/integration/test_social_source_inference.py` and `tests/integration/test_media_reframe.py` (existing; must
  keep passing) for how a workspace + manifest + real clip are built.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/social_render.py` (edit)
- `tests/unit/test_social_render_captions.py` (new)
- `tests/integration/test_social_render_captions.py` (new)
- `project/specs/reports/07.md`

Must not change: `reframe.py`, `social_source.py`, `social_captions.py`, `caption_*.py`, existing tests.

## Behaviour

Add `caption_preset: str = ""` **at the end** of `media_render_social_clips` and document it. Default `""`:
nothing changes (no new keys in the result, same calls). When set:

- Validate with `get_preset` before any rendering (`ValueError` -> `invalid_input` naming the presets).
- The workspace comes from the `workspace_path` argument when given, else `workspace_for_manifest(manifest)`; if neither is
  found, `invalid_input("captions need a workspace with transcripts; pass workspace_path")`.
- Words: `social_captions.workspace_words(workspace)`. No words at all: `invalid_input("no word-timed transcript found
  under <workspace>/transcripts")` before rendering.
- After a clip is reframed successfully into `out`, probe `out` for its width and height, build
  `captions_ass_for_clip(words, caption_preset, w, h, start, end)` (the clip's own `start`/`end`, so the words are
  clip-relative), and if it has any `Dialogue:` line burn it: write the ASS to a `tempfile.TemporaryDirectory`, run
  `caption_burn.burn_captions(out, ass_path, tmp_out)` where `tmp_out` is a sibling temp file in the same folder
  (name `<stem>.captioned.tmp<suffix>`), then `os.replace(tmp_out, out)`. On burn failure delete the temp file, keep the
  un-captioned clip and add `"caption_error": <first 200 chars of stderr tail>` to that clip's record (the clip counts as rendered).
  A clip with no words in its window is rendered as before with `"captions": False`; a burned clip has `"captions": True`.
- The result gains `"caption_preset"` at the top level. Existing keys and the failure handling are unchanged.
- Import `caption_burn`, `caption_ass`, `social_captions` inside the function (as the file imports its other
  pipelines) so a unit test can monkeypatch `workshop_video_brain.edit_mcp.pipelines.caption_burn.burn_captions`.

## Tests

Unit, `tests/unit/test_social_render_captions.py` (monkeypatch `reframe_file` to write a dummy output file and
return `{"result": <object with success=True>, "focus_x": 0.5}`, `probe_media` for the source and the clip, and
`caption_burn.burn_captions` to record its call and write the target file):

1. `test_01_default_is_unchanged`: no `caption_preset`: result has no `caption_preset` key, `burn_captions` not called.
2. `test_02_burn_called_per_clip_with_clip_relative_words`: two clips (0-3 s and 10-14 s) with words in both: two burns; the ASS
   given for the second clip starts at `0:00:01.00` for a word at 11.0 s (the fake records the ASS text read from `ass_path`).
3. `test_03_clip_without_words_not_burned`: one clip has no words: `captions` is False for it and only one burn happened.
4. `test_04_bad_preset_before_rendering`: `caption_preset="neon"` is `invalid_input` and `reframe_file` was never called.
5. `test_05_no_words_is_an_error`: a workspace without transcripts: `invalid_input` mentioning `transcripts`, nothing rendered.
6. `test_06_burn_failure_keeps_the_clip`: the fake burn returns `success=False`: the clip is still in `rendered`, has `caption_error`,
   its file is the un-captioned one and no `*.tmp*` file remains.
7. `test_07_workspace_found_from_manifest`: with `workspace_path=""` and a manifest under `<ws>/reports/social/`, the
   workspace is inferred (the burn happens).

Integration, `tests/integration/test_social_render_captions.py` (`pytestmark = requires_ffmpeg_ffprobe`; build a workspace:
`media/raw/in.mp4` (`make_test_clip(..., kind="color", color="green", size=(640, 360), duration=6.0, with_audio=True)`),
`transcripts/in_transcript.json` with words from the preamble recipe at 1.0-1.4 `so`, 1.5-1.9 `we`, 2.0-2.4 `build`, 4.1-4.5 `a`,
4.6-5.0 `bag`, and `reports/social/clips_manifest.json` with two clips `{"clip_id": "c1", "start_seconds": 0.5, "end_seconds": 3.0,
"aspect_ratio": "9:16"}` and `{"clip_id": "c2", "start_seconds": 4.0, "end_seconds": 5.5, "aspect_ratio": "9:16"}`):

8. `test_08_captioned_clips_have_the_right_length`: `caption_preset="pop"`: success; two rendered clips; each probed duration is
   its window length (2.5 s and 1.5 s) within 0.3 s; both `captions` true; the output is 9:16 (height > width).
9. `test_09_captions_are_in_the_picture`: for clip `c1`, render once without `caption_preset` and once with (different
   `output_dir`); a frame at 0.6 s differs between the two (mean absolute grayscale difference > 0.5; Pillow, `importorskip`).
10. `test_10_plain_render_still_works`: the same call without `caption_preset` renders both clips as before (result has no `caption_preset`).

## Acceptance

- Every numbered test exists and passes; `Verify:` passes (the two existing integration files too).
- Report: say the look is unjudged; that `social_generate_package` (spec 06) only writes caption files while this tool burns them;
  and whether the burn re-encodes video twice per clip (yes, reframe then burn) as a known cost.
