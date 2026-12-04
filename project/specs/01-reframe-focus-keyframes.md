# Spec 01 — Reframe focus keyframes: the pure maths

Task: F01
Depends: none
Locks: reframe
Verify: tests/unit/test_reframe_keyframes.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/reframe_keyframes.py

## Goal

`media_reframe` crops around one static focus point. Spec 02 lets the focus move over
time. This spec writes only the pure part: parse and validate keyframes, interpolate
them, and build the ffmpeg `crop` filter string whose x and y follow the keyframes. No
ffmpeg is run here and nothing existing is edited.

## Read

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/reframe.py`
  (`crop_box`, `filter_for`, `ASPECTS`), and `tests/unit/test_reframe_pure.py` for style.
- `project/specs/README.md`, section "Binding names".

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/reframe_keyframes.py` (new)
- `tests/unit/test_reframe_keyframes.py` (new)
- `project/specs/reports/01.md`

Must not change: `pipelines/reframe.py` (spec 02 owns it), any bundle, any other test.

## Behaviour (names are binding; see README)

In `reframe_keyframes.py`:

- `MAX_FOCUS_KEYFRAMES = 64`
- `@dataclass(frozen=True, slots=True) class FocusKey: t: float; x: float; y: float`
  (`t` seconds from the START OF THE RENDERED WINDOW, not of the source file; `x`, `y`
  fractions 0-1 of the source width and height).
- `parse_focus_keyframes(raw: str | list) -> tuple[FocusKey, ...]`
  - `raw` is a JSON string or an already-decoded list. Each item is an object with
    `t` (required), `x` (optional, default 0.5), `y` (optional, default 0.5).
  - Result is sorted by `t`.
  - `ValueError` (message names the item index and the problem) for: invalid JSON; not a
    list; empty list; more than 64 items; an item that is not an object; missing `t`;
    `t` or `x` or `y` not a number (a `bool` is not a number), `NaN` or infinite; `t < 0`;
    `x` or `y` outside 0-1; two items with the same `t`.
- `focus_at(keys: tuple[FocusKey, ...], t: float) -> tuple[float, float]`: linear
  interpolation of x and y between the two surrounding keys; before the first key
  returns the first key's focus, after the last key the last key's focus.
- `focus_expression(points: list[tuple[float, float]]) -> str`: an ffmpeg expression in
  `t` that gives the same value as linear interpolation of the sorted `(t, value)`
  points (hold before the first, hold after the last), with every comma written `\,`.
  Build it exactly like this (verified with ffmpeg): start with the last value
  formatted `f"{v:.6f}"`; for each consecutive pair from the LAST pair back to the first,
  wrap `if(lt(t,{t1:.6f}),{v0:.6f}+({v1 - v0:.6f})*(t-{t0:.6f})/{t1 - t0:.6f},{inner})`;
  finally wrap `if(lt(t,{t_first:.6f}),{v_first:.6f},{inner})`; then replace every `,`
  with `\,`. A single point returns just its value formatted `.6f` (no `t`).
- `crop_filter_keyframed(src_w: int, src_h: int, out_w: int, out_h: int, keys: tuple[FocusKey, ...]) -> str`:
  uses `crop_box(src_w, src_h, out_w, out_h)` from `reframe.py` for the fixed crop width
  `w` and height `h`, then returns
  `crop={w}:{h}:'clip(({X})*{src_w}-{w}/2\,0\,{src_w - w})':'clip(({Y})*{src_h}-{h}/2\,0\,{src_h - h})',scale={out_w}:{out_h},setsar=1`
  where `X` is `focus_expression([(k.t, k.x) ...])` and `Y` the same for y. (`w`, `h`,
  `src_w - w` and `src_h - h` are plain integers.) Example for 1920x1080 to 1080x1920
  with one key at x=0.5, y=0.5:
  `crop=606:1080:'clip((0.500000)*1920-606/2\,0\,1314)':'clip((0.500000)*1080-1080/2\,0\,0)',scale=1080:1920,setsar=1`.

## Tests (`tests/unit/test_reframe_keyframes.py`, no ffmpeg)

1. `test_01_parse_json_string_sorted`: a JSON string with items out of order returns keys
   sorted by `t`; a list input gives the same result.
2. `test_02_parse_defaults`: an item `{"t": 1}` gives `x == 0.5` and `y == 0.5`.
3. `test_03_parse_rejects_bad_input`: each of these raises `ValueError`: `"not json"`,
   `"{}"`, `"[]"`, `[1]`, `[{"x": 0.1}]`, `[{"t": -1}]`, `[{"t": 0, "x": 1.5}]`,
   `[{"t": 0, "y": -0.1}]`, `[{"t": True}]`, `[{"t": float("nan")}]`,
   `[{"t": 0}, {"t": 0}]`, and a list of 65 distinct `t` values.
4. `test_04_parse_accepts_64`: 64 distinct keys parse.
5. `test_05_focus_at_interpolates`: keys `(0, 0.2, 0.4)` and `(2, 0.6, 0.8)`: at `t=1`
   the result is `(0.4, 0.6)` (use `pytest.approx`).
6. `test_06_focus_at_holds_outside`: with the same keys, `t=-5` gives `(0.2, 0.4)` and
   `t=99` gives `(0.6, 0.8)`.
7. `test_07_single_key_constant`: one key `(3, 0.7, 0.1)`: any `t` gives `(0.7, 0.1)`.
8. `test_08_expression_exact`: `focus_expression([(0.0, 0.25), (2.0, 0.75)])` equals
   `r"if(lt(t\,0.000000)\,0.250000\,if(lt(t\,2.000000)\,0.250000+(0.500000)*(t-0.000000)/2.000000\,0.750000))"`.
9. `test_09_expression_single_point`: `focus_expression([(0.0, 0.5)]) == "0.500000"`.
10. `test_10_expression_matches_focus_at`: for keys `(0, .1)`, `(1, .5)`, `(3, .9)` write a
    tiny evaluator in the test that evaluates the expression string for t in
    `0, 0.5, 1, 2, 3, 4` (replace `\,` with `,`; translate `if(lt(a,b),c,d)` by a small
    recursive parser, or by `eval` after defining Python functions `lt` and `if_`
    and renaming `if(` to `if_(`; `clip` is not needed because the bare expression has
    none) and compare with `focus_at` to 6 decimals.
11. `test_11_crop_filter_exact`: `crop_filter_keyframed(1920, 1080, 1080, 1920, (FocusKey(0, .5, .5),))`
    equals the example string in the Behaviour section.
12. `test_12_crop_filter_commas_escaped`: for two keys, after removing every `\,` from the
    result of `crop_filter_keyframed`, the part between `crop=` and `,scale=` contains no
    `,`, and the result contains `scale=1080:1920,setsar=1`.

## Acceptance

- Every numbered test exists and passes.
- `reframe_keyframes.py` imports nothing from `edit_mcp.server` and runs no subprocess.
- Complete suite shows no new failure.

## Not in this spec

Wiring into `reframe_file` or `media_reframe` (spec 02). Keyframes for `smart` mode.
