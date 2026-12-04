# Spec 02 — `media_reframe`: a focus that moves over time

Task: F02
Depends: 01
Locks: reframe
Verify: tests/unit/test_reframe_keyframes_wiring.py tests/integration/test_reframe_keyframes_render.py tests/integration/test_media_reframe.py tests/unit/test_reframe_pure.py
Requires: tests/unit/test_reframe_keyframes_wiring.py tests/integration/test_reframe_keyframes_render.py

## Goal

`media_reframe` crops around a static `focus_x`/`focus_y`. Add an optional
`focus_keyframes` parameter (JSON) so the crop window follows a focus that moves over
time (a speaker walking across the frame). Decision already made, record it in your
report as "Decided by agent (owner may revisit)": keyframes are **manual** (the caller
gives them) and linearly interpolated; automatic tracking is not attempted. They apply
to `crop` mode, and `smart` mode with keyframes is treated as `crop` because keyframes
replace the automatic focus. Reverse by: removing the parameter.

## Read

- `pipelines/reframe.py` (`reframe_file`, `filter_for`, `crop_box`) and
  `server/bundles/media_reframe.py` (both under
  `workshop-video-brain/src/workshop_video_brain/edit_mcp/`).
- Spec 01's module `pipelines/reframe_keyframes.py` (`parse_focus_keyframes`,
  `crop_filter_keyframed`, `FocusKey`, `focus_at`). Names are binding (README).
- `tests/integration/test_media_reframe.py` (existing real-ffmpeg tests: they must keep passing).

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/reframe.py` (edit)
- `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/media_reframe.py` (edit)
- `tests/unit/test_reframe_keyframes_wiring.py` (new)
- `tests/integration/test_reframe_keyframes_render.py` (new)
- `project/specs/reports/02.md`

Must not change: `pipelines/reframe_keyframes.py` (spec 01), `server/bundles/social_render.py`
(spec 03), the existing tests `tests/integration/test_media_reframe.py` and
`tests/unit/test_reframe_pure.py`.

## Behaviour

1. `reframe_file(...)` in `reframe.py` gains a last parameter
   `focus_keyframes: tuple[FocusKey, ...] | None = None` (import `FocusKey` under
   `TYPE_CHECKING` or directly; a pipeline may import another pipeline).
   - `None` (default): behaviour is exactly as today.
   - Given with `mode` in `("crop", "smart")`: the mode becomes `"crop"`, no automatic
     analysis runs, and the video filter is
     `crop_filter_keyframed(asset.width, asset.height, out_w, out_h, focus_keyframes)`.
     The `-ss` seek before `-i` is already there, so keyframe `t` is seconds from
     `start`. Keyframes after the rendered window are harmless.
   - Given with `mode` `"pad"` or `"blur"`: raise `ValueError("focus_keyframes only work with mode crop (or smart)")`.
   - The returned dict gains `"focus_keyframes": len(focus_keyframes)` (0 when `None`);
     `focus_x`/`focus_y` are the first key's focus, and `crop` is
     `crop_box(...)` at the first key's focus.
2. `media_reframe(...)` gains a last parameter `focus_keyframes: str = ""` (after
   `overwrite`). Document it in the docstring in two sentences with this example:
   `[{"t": 0, "x": 0.3}, {"t": 4, "x": 0.7}]` (`t` seconds from the start of the rendered
   window, `x`/`y` 0-1; linear between keys; implies crop mode).
   - Empty string: unchanged behaviour.
   - Otherwise call `parse_focus_keyframes` **before** `resolve_output`, inside the
     existing `try`, so a bad value returns `invalid_input` (the existing handler already
     maps `ValueError`) and nothing is written.
   - Success payload gains `"focus_keyframes": <count>`.

## Tests

Unit, `tests/unit/test_reframe_keyframes_wiring.py` (no ffmpeg; create a dummy
`tmp_path / "in.mp4"` containing `b"x"` so `source_path` accepts it; validation fails
before any probe):

1. `test_01_bad_keyframes_json_is_invalid_input`: `focus_keyframes="not json"` returns
   `status == "error"` and `error_type == "invalid_input"`, and no output file exists in `tmp_path`.
2. `test_02_keyframes_with_pad_mode_rejected`: `mode="pad"` with valid keyframes returns
   an error whose message mentions `focus_keyframes`. (This `ValueError` is raised inside
   `reframe_file` after a probe, which would fail on the dummy file. So make the tool
   check it first: in `media_reframe`, after parsing, if keyframes are given and `mode`
   is `pad` or `blur`, raise the same `ValueError` message before calling `reframe_file`.)
3. `test_03_empty_keyframes_means_unchanged`: monkeypatch
   `workshop_video_brain.edit_mcp.pipelines.reframe.reframe_file` with a fake that
   records its kwargs/args and returns a success-shaped dict
   (`{"result": <object with success=True>, "mode": "smart", "focus_x": 0.5, "focus_y": 0.5, "crop": None, "focus_keyframes": 0}`),
   and monkeypatch `workshop_video_brain.edit_mcp.pipelines.media_files.output_summary`
   to return `{}` and `ffmpeg_ok_or_error` is bypassed because `success=True`. Assert
   the fake received `focus_keyframes` equal to `None`. (The tool imports these names
   inside the function from those modules, so patching the module attributes works.)

Integration, `tests/integration/test_reframe_keyframes_render.py`
(`pytestmark = requires_ffmpeg_ffprobe`; use the moving-box recipe from the preamble to
write a 640x360 source in `tmp_path`; window `start_seconds=1.0`, `duration_seconds=2.0`,
`aspect="9:16"`, `height=320`; `output_dir=str(tmp_path / "out")`). The box centre at
window time `s` is `190 + 130*s` px, so keys `[{"t": 0, "x": 0.297}, {"t": 2, "x": 0.703}]`
follow it:

4. `test_04_keyframed_crop_follows_the_box`: with those keyframes and `mode="crop"`,
   `white_columns` (preamble recipe) finds the box at output times 0.0, 1.0 and 1.9, and
   its centre column is within 20 px of the middle of the output width at each.
5. `test_05_static_crop_misses_the_box_at_start`: the same call without keyframes and
   `focus_x=0.5` finds **no** box at output time 0.0 (the box is at source x 170-210,
   the static crop covers 219-421). This proves the keyframes did the work.
6. `test_06_smart_with_keyframes_reports_crop`: `mode="smart"` (the default) with the
   same keyframes succeeds, `data["mode"] == "crop"` and `data["focus_keyframes"] == 2`.
7. `test_07_output_size_and_duration`: for the test-04 result `data["height"] == 320`,
   `data["width"] == 180`, and `data["duration_seconds"]` is 2.0 within 0.15.
8. `test_08_pad_with_keyframes_is_rejected_by_the_tool`: `mode="pad"` with keyframes on
   the real source returns an error and writes no file in `tmp_path / "out"`.

## Acceptance

- Every numbered test exists and passes; the four verify paths pass (the two existing
  files unchanged and green).
- `media_reframe` called without `focus_keyframes` behaves as before (existing tests).
- Report states the decision above and lists what stays unverified: smart-mode motion
  tracking over time is not implemented.

## Not in this spec

Keyframes in `media_render_social_clips` (it keeps its own static focus; spec 03 only
changes how its `source` is found). Automatic moving focus.
