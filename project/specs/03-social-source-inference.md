# Spec 03 — `media_render_social_clips`: find the source video when it is unambiguous

Task: F03
Depends: none
Locks: reframe
Verify: tests/unit/test_social_source.py tests/integration/test_social_source_inference.py tests/integration/test_media_reframe.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_source.py tests/unit/test_social_source.py tests/integration/test_social_source_inference.py

## Goal

`media_render_social_clips(source, manifest_path, ...)` needs an explicit `source`
because the manifest's `source_video` is the `media/raw` **folder**, not a file. Make
`source` optional: infer it when exactly one video can be meant, otherwise fail with a
message that lists the candidates. Also accept `workspace_path` instead of
`manifest_path`. Record as "Decided by agent (owner may revisit)": the inference is
only the two rules below; with several videos in `media/raw` the answer stays "ask for
`source`", because the manifest times mix every transcript and are ambiguous. Reverse
by: making `source` required again.

## Read

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/social_render.py`
  (whole file), and `server/bundles/_media_shell.py` (`source_path`).
- `pipelines/social_clips.py` around `source_video = str(workspace_root / "media" / "raw")`
  (the manifest layout: `<workspace>/reports/social/clips_manifest.json`, a JSON list of
  clips with `start_seconds`, `end_seconds`, `clip_id`, `aspect_ratio`, `source_video`).
- `tests/integration/test_media_reframe.py::test_render_manifest` (existing behaviour to keep).

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_source.py` (new)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/social_render.py` (edit)
- `tests/unit/test_social_source.py` (new)
- `tests/integration/test_social_source_inference.py` (new)
- `project/specs/reports/03.md`

Must not change: `pipelines/social_clips.py`, `pipelines/reframe.py`,
`server/bundles/media_reframe.py`, `tests/integration/test_media_reframe.py`.

## Behaviour

New `pipelines/social_source.py` (pure; filesystem reads only, no ffmpeg):

- `VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mts", ".m2ts")`
- `workspace_for_manifest(manifest: Path) -> Path | None`: the workspace root when
  `manifest` is `<root>/reports/social/<file>` (parent named `social`, grandparent
  named `reports`), else `None`.
- `infer_source(manifest: Path, clips: list) -> Path`: returns the video, or raises
  `ValueError` whose message ends with "Pass source=<video file>.". Rules, in order:
  1. Collect every clip's `source_video` string (clips that are not dicts or lack the
     key are ignored). Those that name an existing **file** are resolved; if there is at
     least one and they all resolve to the same file, return it. (A value that is a
     folder, or missing, is not a candidate.)
  2. Otherwise, with a workspace root from `workspace_for_manifest`, list the files
     directly in `<root>/media/raw` (not recursive; skip names starting with `.`; match
     the extension case-insensitively). Exactly one: return its resolved path.
  3. Otherwise raise `ValueError`. Zero videos: "No video found in <root>/media/raw".
     Two or more: "<n> videos in <root>/media/raw (<up to 5 sorted names, then ', ...'>);
     the manifest times cannot say which". No workspace root: "Cannot tell where the manifest's workspace is".
     If the file list in rules 1 conflicts (two different existing files), message
     "The manifest names more than one source file".

`media_render_social_clips` changes (signature keeps existing parameters in order; two
defaults are added and one new parameter is appended):
`source: str = "", manifest_path: str = "", ..., overwrite: bool = False, workspace_path: str = ""`.
- If `manifest_path` is empty: when `workspace_path` is given, use
  `<workspace_path>/reports/social/clips_manifest.json`; else return `invalid_input`
  ("manifest_path or workspace_path is required", suggestion names both).
- Read the manifest as today (missing file and bad JSON handled as today), then if
  `source` is empty call `infer_source`; a `ValueError` becomes `invalid_input` with the
  message and the suggestion "Pass source=<the video the transcript came from>.". If
  `source` is given it is used exactly as today (no inference, even when ambiguous).
- Success payload gains `"source": str(src)` and `"source_inferred": bool`. Existing
  keys unchanged.
- Update the docstring: `source` optional, how it is inferred (the two rules), and
  `workspace_path`.

## Tests

Unit, `tests/unit/test_social_source.py` (build files under `tmp_path`; empty files are
fine because nothing is probed):

1. `test_01_workspace_for_manifest`: `<root>/reports/social/clips_manifest.json` gives
   `<root>`; `<root>/other/clips_manifest.json` gives `None`.
2. `test_02_single_raw_video_is_inferred`: `media/raw/a.MP4` only; manifest whose clips
   have `source_video` = the raw folder path; result is that file.
3. `test_03_manifest_file_source_wins`: a clip `source_video` naming an existing file
   (two videos exist in `media/raw`) returns that file.
4. `test_04_two_videos_is_ambiguous`: two videos in `media/raw`, folder-valued
   `source_video`: `ValueError`; the message contains both names and "Pass source=".
5. `test_05_no_video_found`: empty `media/raw`: `ValueError` mentioning "No video".
6. `test_06_no_workspace_root`: manifest at `tmp_path / "m.json"`, folder-valued
   `source_video`: `ValueError`.
7. `test_07_ignores_hidden_and_non_video_and_subfolders`: `media/raw` holds `.hid.mp4`,
   `notes.txt`, `sub/b.mp4` and one `a.mov`: result is `a.mov`.
8. `test_08_conflicting_file_sources`: two clips naming two different existing files:
   `ValueError` mentioning "more than one source".

Integration, `tests/integration/test_social_source_inference.py`
(`pytestmark = requires_ffmpeg_ffprobe`; copy `tests/fixtures/media_generated/test_clip_1080p2997_5s.mp4`
into `tmp_path/ws/media/raw/clip.mp4`; write the manifest to
`tmp_path/ws/reports/social/clips_manifest.json` with one clip
`{"clip_id": "a", "start_seconds": 0.0, "end_seconds": 2.0, "aspect_ratio": "9:16", "title": "A", "source_video": str(raw folder)}`;
call with `mode="pad"`, `output_dir=str(tmp_path / "out")`; the output goes outside
`media/raw`):

9. `test_09_source_inferred_from_workspace`: `call_tool(media_render_social_clips, workspace_path=str(ws), mode="pad", output_dir=...)`
   (no `source`, no `manifest_path`) succeeds: one rendered clip, 1080 by 1920,
   `data["source_inferred"] is True`, `data["source"]` ends with `clip.mp4`.
10. `test_10_ambiguous_gives_a_clear_error`: copy the clip a second time as
    `media/raw/other.mp4`; the same call returns `status == "error"`,
    `error_type == "invalid_input"`, and the message contains `other.mp4`.
11. `test_11_explicit_source_still_works_when_ambiguous`: same two videos, pass
    `source=str(<raw/clip.mp4>)` and `manifest_path=...`: succeeds with
    `data["source_inferred"] is False`.

## Acceptance

- Every numbered test exists and passes; the three verify paths pass (the existing
  `test_media_reframe.py` unchanged and green, including `test_render_manifest`).
- A call with `source` and `manifest_path` as before behaves as before.

## Not in this spec

Changing the manifest writer; moving or keyframed focus in this tool; documentation
(spec 09 updates the skill and guide).
