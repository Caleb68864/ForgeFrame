# ForgeFrame Luna spec queue (2026-12-04)

Written by Claude for unattended Luna runs (`codex-luna/run_specs.py`). Worktree:
`/home/caleb/Projects/ForgeFrame-luna`, branch `luna/2026-12-04`, cut from `main`
(`84691eb`, equal to `origin/main` at writing). The main checkout has uncommitted work
of its own (trim/replay/subtitle code, tests, docs) and must never be touched.

```
python3 /home/caleb/Projects/codex-luna/run_specs.py --repo /home/caleb/Projects/ForgeFrame-luna --dry-run
python3 /home/caleb/Projects/codex-luna/run_specs.py --repo /home/caleb/Projects/ForgeFrame-luna --jobs 3
```

## Where this comes from

`docs/ROADMAP.md` section 1 and `OWNER-REVIEW.md` section 7 list one open defect that
needs no owner input ("Reframe/social: an explicit `source` is required; focus is
static") and one unfinished idea (prompt 23: "a beat-synced montage built from a list of
sources"). Everything else in the roadmap is Done, **Blocked on you** (Kdenlive GUI pass,
`--verify-file`, frame-rate default), **Check by hand** (GUI, live yt-dlp) or **Skip For
Now**, so it is not queued. Both candidates were re-checked against the code: the
reframe tool still has `focus_x`/`focus_y` only and `media_render_social_clips` still
raises "source" as required; `grep -rn "montage"` finds no beat montage.

## Test tooling (verified on this machine)

- Interpreter: the main checkout's `.venv` (Python 3.12.15), read-only. The package is
  installed there in editable mode pointing at the **main** checkout, so `runner.json`
  sets `PYTHONPATH` to the worktree's `workshop-video-brain/src` and repo root. Proof:
  `import workshop_video_brain, tests` prints paths under `ForgeFrame-luna/`.
  (`pyproject.toml` also has `pythonpath = ["workshop-video-brain/src"]`, relative to the
  pytest root, which is the worktree because the runner runs with `cwd` = the worktree.)
- Test command: `python -m pytest -q --tb=short -p no:cacheprovider -o testpaths=tests/unit`.
  With no paths this is the "complete suite" = `tests/unit` only; the runner appends a
  spec's `Verify:` paths, and explicit paths override `testpaths`, so integration files
  run only when a spec names them. `tests/integration/external/` (melt, display) is not run.
- ffmpeg and ffprobe are installed, so the real-ffmpeg integration tests named in the
  specs run for real. The baseline test count is recorded in the hand-over notes, not here
  (it goes stale).

## Queue

| Spec | Task | Depends | Locks | Outcome |
|---|---|---|---|---|
| `01-reframe-focus-keyframes` | F01 | none | reframe | Pure module: parse/validate focus keyframes, interpolate, build the ffmpeg `crop` filter |
| `02-reframe-keyframes-wiring` | F02 | 01 | reframe | `media_reframe(focus_keyframes=...)`: a focus that moves over time, real-ffmpeg proof |
| `03-social-source-inference` | F03 | none | reframe | `media_render_social_clips`: `source` inferred when unambiguous, `workspace_path` accepted |
| `04-beat-montage` | F04 | none | montage | New `media_beat_montage`: cut several sources to the beat of a music file |
| `09-fold-reports-and-docs` | F09 | 01-04, `After: all` | | Fold reports into ROADMAP, decisions, capabilities, skill and guide |

Spec 03 shares the `reframe` lock with 01 and 02 because its verify run includes the
existing `test_media_reframe.py`, which exercises code spec 02 edits.

## File ownership (one owner per file)

| Path (under `workshop-video-brain/src/workshop_video_brain/edit_mcp/` or `tests/`) | Owner |
|---|---|
| `pipelines/reframe_keyframes.py`, `tests/unit/test_reframe_keyframes.py` | 01 |
| `pipelines/reframe.py`, `server/bundles/media_reframe.py`, `tests/unit/test_reframe_keyframes_wiring.py`, `tests/integration/test_reframe_keyframes_render.py` | 02 |
| `pipelines/social_source.py`, `server/bundles/social_render.py`, `tests/unit/test_social_source.py`, `tests/integration/test_social_source_inference.py` | 03 |
| `pipelines/beat_montage.py`, `server/bundles/media_beat_montage.py`, `tests/unit/test_beat_montage.py`, `tests/integration/test_media_beat_montage.py` | 04 |
| `docs/ROADMAP.md`, `docs/decisions.md`, `docs/capabilities.md`, `skills/ff-social-clips/SKILL.md`, `docs/video-editing-guide/16-social-media-repurposing.md`, `docs/plans/2026-10-13-media-mcp-expansion.md`, `vault/wiki/reframe-keyframes-and-beat-montage.md` | 09 |
| `project/specs/reports/NN.md` | spec NN |

Nobody edits `tests/integration/test_media_reframe.py`, `tests/unit/test_reframe_pure.py`,
`pipelines/social_clips.py`, `pipelines/beat_sync.py`, `pipelines/beat_grid.py` or
`pipelines/media_files.py` (read only).

## Binding names

```python
# pipelines/reframe_keyframes.py (spec 01; used by 02)
MAX_FOCUS_KEYFRAMES = 64
@dataclass(frozen=True, slots=True)
class FocusKey: t: float; x: float; y: float          # t = seconds from the start of the rendered window
parse_focus_keyframes(raw: str | list) -> tuple[FocusKey, ...]       # ValueError on bad input
focus_at(keys, t) -> tuple[float, float]
focus_expression(points: list[tuple[float, float]]) -> str           # ffmpeg expression in t, commas as \,
crop_filter_keyframed(src_w, src_h, out_w, out_h, keys) -> str

# pipelines/reframe.py (spec 02)
reframe_file(..., pad_color="black", focus_keyframes: tuple[FocusKey, ...] | None = None) -> dict   # adds "focus_keyframes": int
# media_reframe(..., overwrite=False, focus_keyframes: str = "")     JSON: [{"t": 0, "x": 0.3, "y": 0.5}, ...]

# pipelines/social_source.py (spec 03)
VIDEO_EXTENSIONS; workspace_for_manifest(manifest: Path) -> Path | None; infer_source(manifest: Path, clips: list) -> Path
# media_render_social_clips(source="", manifest_path="", output_dir="", aspect="", mode="smart",
#                           clip_indices="", height=0, overwrite=False, workspace_path="")
#   payload adds "source" and "source_inferred"

# pipelines/beat_montage.py (spec 04)
MAX_SEGMENTS = 60; MIN_SEGMENT_SECONDS = 0.25
Segment(source_index, in_seconds, duration); plan_montage(cut_times, durations, total=None)
build_montage_graph(segments, width, height, fps, total) -> str; render_montage(...) -> dict
# media_beat_montage(sources: str, music: str, intensity="medium", every_n=0, beats="", sensitivity=0.5,
#                    max_seconds=0.0, width=0, height=0, fps=0.0, output_path="", output_dir="", overwrite=False)
```

## Verified library facts (run on this machine, ffmpeg n9.1)

- `crop` evaluates `x` and `y` per frame; `t` is seconds since the start of the rendered
  window when the input is seeked with `-ss` before `-i` (what `reframe_file` does). A
  piecewise-linear `if(lt(t,..),..)` expression with `\,` for commas followed a moving box
  across a 2 s window.
- A filter graph can use each input pad once, so a source used for several segments is passed
  as several `-i` inputs; the concat graph in spec 04 produced a 3.0 s 320x240 file with audio.
- `drawbox` does not animate; use `overlay=x='40+130*t'` to build a moving-box test clip.
- Adding a bundle module needs no registry edit; `wvb capabilities --markdown` regenerates
  `docs/capabilities.md` byte-identically from the registry today.

## After the run

Review the diff in the worktree, run the complete suite and the named integration files
yourself, then open a PR from `luna/2026-12-04`. `docs/ROADMAP.md` is also modified in the
main checkout's working tree (not committed), so expect a merge to touch it twice.
