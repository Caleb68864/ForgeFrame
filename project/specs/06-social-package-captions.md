# Spec 06 — `social_generate_package` writes a word-caption file per clip

Task: G06
Depends: 03
Verify: tests/unit/test_social_captions.py tests/unit/test_social_clips.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_captions.py tests/unit/test_social_captions.py

## Goal

`social_generate_package` writes `reports/social/clips_manifest.json`. Add an optional
`caption_preset`: when set and the workspace transcripts have word timings, also write one
clip-relative `.ass` file per clip next to the manifest and record it in the manifest as
`caption_file`. Spec 07 then burns it when rendering the clips.

## Read

- `edit_mcp/pipelines/social_clips.py` (`generate_social_package`: where the manifest is written and what a
  manifest entry holds, `start_seconds`, `end_seconds`, `clip_id`), `edit_mcp/server/tools/social_publish.py`
  (`social_generate_package`), `edit_mcp/pipelines/caption_ass.py` (spec 03, done),
  `core/models/transcript.py` and `tests/unit/test_social_clips.py`. Paths under
  `workshop-video-brain/src/workshop_video_brain/`.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_captions.py` (new)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/tools/social_publish.py` (edit: `social_generate_package` only)
- `tests/unit/test_social_captions.py` (new)
- `project/specs/reports/06.md`

Must not change: `social_clips.py`, `social_render.py`, `caption_ass.py`, any other function in `social_publish.py`,
`tests/unit/test_social_clips.py`.

## Behaviour

`pipelines/social_captions.py`:

- `workspace_words(workspace_root: Path) -> list[CaptionWord]`: read every `transcripts/*_transcript.json` (sorted by name)
  with `Transcript.from_json`; collect `seg.words` as `CaptionWord(w.word, w.start, w.end)`; skip unreadable files
  (`OSError`, `ValueError`) quietly; skip words with `end <= start`. No transcripts: `[]`.
- `write_clip_captions(workspace_root: Path, clips: list[dict], preset: str, width: int = 1080, height: int = 1920) -> list[dict]`:
  validate the preset with `get_preset` (`ValueError` propagates). For each clip (a manifest entry dict with
  `start_seconds`, `end_seconds`, `clip_id`), `shift_words(words, start, end)`; skip a clip whose shifted list is
  empty; else write `reports/social/<clip_id>.ass` (`clip_id` or `clip_<n>` with n 1-based when missing; reduce the
  id to `[A-Za-z0-9_-]` characters so a hostile id cannot leave the folder) and return one record per written file:
  `{"index", "clip_id", "caption_file": <path relative to the workspace root, forward slashes>, "word_count"}`.
  Width and height default to 9:16; a clip's `aspect_ratio` of `"16:9"` uses 1920x1080, `"1:1"` 1080x1080.
- `add_caption_files(workspace_root: Path, preset: str) -> dict`: load `reports/social/clips_manifest.json` (a missing or
  non-list manifest is a `ValueError`), call `write_clip_captions`, set `caption_file` on each manifest entry that got
  one (all other keys untouched, same order), rewrite the manifest with `atomic_write_text` from
  `workshop_video_brain.workspace.safe_write` as JSON with `indent=2`, and return
  `{"caption_preset": preset, "caption_files": [records], "clips_without_words": [clip_id, ...]}`.

`social_generate_package(workspace_path, max_clips=5, aspect_ratio="9:16", caption_preset="")` gets `caption_preset` **at the
end**, documented in the docstring. Default `""` leaves the tool exactly as it is. When set: validate the preset first
(`get_preset`; `ValueError` -> `invalid_input` naming the presets) **before** doing any work; after the package is
generated call `add_caption_files` and merge its result into the returned data under the keys `caption_preset`,
`caption_files`, `clips_without_words`. A transcript without word timings is not an error: every clip is listed
under `clips_without_words`.

## Tests (`tests/unit/test_social_captions.py`; `tmp_path` workspaces, no ffmpeg)

1. `test_01_workspace_words`: two transcript files give their words in file-name order; an unreadable
   (`b"not json"`) file is skipped.
2. `test_02_clip_file_is_clip_relative`: a clip at `start_seconds=10, end_seconds=14` and words at 11.0-11.4 and
   12.0-12.5: the written `.ass` has its first `Dialogue` starting at `0:00:01.00` and contains both words.
3. `test_03_clip_without_words_skipped`: a clip over a stretch with no words is listed under
   `clips_without_words` and no file is written for it.
4. `test_04_manifest_gets_caption_file`: after `add_caption_files` the manifest entry has `caption_file ==
   "reports/social/<clip_id>.ass"`, and its other keys and the entry order are unchanged.
5. `test_05_clip_id_cannot_escape`: `clip_id="../evil"` writes inside `reports/social/` only (assert every
   written file's parent), name reduced to `evil`.
6. `test_06_aspect_sizes`: `"16:9"` gives `PlayResX: 1920`, `"1:1"` gives `PlayResY: 1080`, default `1080`x`1920`.
7. `test_07_tool_default_unchanged`: `call_tool(social_generate_package, str(ws))` on a workspace with a
   segment-only transcript succeeds and the result has none of the three caption keys.
8. `test_08_tool_with_preset`: a workspace whose transcript has word timings and enough text to produce
   at least one clip (copy the way `tests/unit/test_social_clips.py` builds a workspace; if no candidate comes
   out, monkeypatch `find_highlight_segments` as that file does): `caption_preset="pop"` adds the three keys and
   a `.ass` file exists.
9. `test_09_bad_preset_does_nothing`: `caption_preset="neon"` is `invalid_input` and no file under
   `reports/social/` was created.
10. `test_10_manifest_missing`: `add_caption_files` on a workspace with no manifest raises `ValueError`.

## Acceptance

- Every numbered test exists and passes; `Verify:` passes (existing `test_social_clips.py` too).
- Report: say which tool does the burning (spec 07's `media_render_social_clips`), that the caption files
  are clip-relative, and that the look is unjudged.
