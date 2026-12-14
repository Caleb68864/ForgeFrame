# Standing rules for every Luna spec run

You are implementing exactly one spec (below the divider) in the ForgeFrame repository,
checked out as a git worktree at `/home/caleb/Projects/ForgeFrame-wt-1214` (branch
`work/hardening-1214`). You run unattended: nobody can answer questions. When something
is ambiguous, choose the smaller, safer, easier-to-reverse reading, write the choice
down in your report file, and continue. Do not stop to ask.

ForgeFrame is a Python MCP server that edits video for Kdenlive (package
`workshop-video-brain/src/workshop_video_brain/`). Python is **3.12.15** (the project
virtualenv); write code that runs on 3.12.

## Read first (briefly)

1. `AGENTS.md` and `CLAUDE.md` (binding project rules; the parts that matter for you
   are copied below, but skim them).
2. `project/specs/README.md`: the queue overview, the file-ownership table and the
   shared binding names. Names written there are binding for every spec.
3. The files listed under "Read" in your spec. Read existing code before editing it.

## Hard limits

- **Other Luna agents are working in this same directory right now**, each on a
  different spec that owns different files. Edit and create only the paths listed
  under "Allowed files" in your spec, plus your own report file. Never edit, format,
  move or "fix" any other file, even if it looks wrong or half-written: it is probably
  mid-edit by its owner. If another file must change for your spec to work, do not
  change it; describe the change in your report under "Needs from others".
- The main checkout `/home/caleb/Projects/ForgeFrame` and its `.venv` are **read-only**:
  never write, install, run a formatter, or create files there. Work only inside
  `/home/caleb/Projects/ForgeFrame-wt-1214`. Do not use `uv`.
- Do not edit `docs/ROADMAP.md`, `docs/decisions.md`, `docs/capabilities.md`,
  `docs/prompts/*`, `CLAUDE.md`, `AGENTS.md`, skills, or `pyproject.toml` unless your
  spec lists them. Shared documents are folded together by the last spec from the
  per-spec reports.
- No network access, no package installation, no new dependencies, no git commands
  that write (no add, commit, checkout, stash, reset, branch). Reading git is fine.
- Never read `.env` files, token files or credentials. Never put a real path of the
  owner's machine, hostname or token in code, tests or docs; tests use `tmp_path`.
- Do not start work that belongs to a later spec, even if it looks easy.
- Do not weaken, skip, xfail, or delete an existing test to make the suite pass. If an
  existing test fails because of your change, fix your change. The one exception is a
  skip mark that the project already uses (`requires_ffmpeg_ffprobe`) on a test you
  wrote yourself.
- On any conflict between spec text and "Allowed files" / these hard limits, the
  Allowed files and hard limits win: do the nearest allowed thing and say so in the report.

## Project rules that apply to every spec here (from CLAUDE.md)

- **New tool = new file, never an edit to a shared registry.** Both tool packages are
  auto-discovered; do not touch any `__init__.py`. Logic lives in
  `edit_mcp/pipelines/`; the module under `edit_mcp/server/bundles/` is a thin shell
  (validate, call the pipeline, return an envelope). `_`-prefixed modules are skipped
  by discovery.
- **Tool decorators**: `@mcp.tool()` on the outside and `@tool_guard` directly under
  it (`from workshop_video_brain.edit_mcp.server.errors import tool_guard`). Return
  `_ok({...})` from `workshop_video_brain.edit_mcp.server.tools_helpers` for success
  (`{"status": "success", "data": {...}}`) and the error constructors in
  `edit_mcp/server/errors.py` (`invalid_input(message, suggestion)`, `missing_file`,
  `media_unreadable`, `operation_failed`, ...) for failure (`{"status": "error",
  "message": ..., "error_type": ...}`). Import only the constructors you use. Never
  return a silent fake success.
- **New tools use `clip_index`, not `clip`** for a clip position, and
  `workspace_path` as the first parameter of workspace tools. (Plain-file media tools
  lead with `source`.)
- **Layering** (checked by `tests/unit/test_module_boundaries.py`): `core <
  edit_mcp.adapters < edit_mcp.pipelines < production_brain < edit_mcp.server < app`.
  A pipeline module must not import from `edit_mcp.server`.
- **Every `subprocess` call passes `timeout=`** (`tests/unit/test_subprocess_timeouts.py`
  fails otherwise). Prefer `run_ffmpeg` from `edit_mcp/adapters/ffmpeg/runner.py`
  (default ceiling 1 hour; pass `timeout=` for short jobs). Tests that shell out to
  `ffmpeg`/`ffprobe` call `subprocess.run(..., timeout=60)`.
- **A path interpolated into an ffmpeg filter graph** must go through
  `pipelines/_common.escape_filter_path`. (Your specs avoid this: they never put a path
  into a filter graph; inputs are passed with `-i`.)
- **Never write into `media/raw/` or `projects/source/`.** Output goes through
  `pipelines/media_files.resolve_output`, which refuses protected folders.
- Tests that need ffmpeg or ffprobe carry `pytestmark = requires_ffmpeg_ffprobe`
  (from `tests/_testkit.py`). Both binaries are installed on this machine, so the
  tests really run.
- Unit tests under `tests/unit/` must not shell out to ffmpeg/ffprobe/melt (the CI
  `unit` job has none). Tests that do belong in `tests/integration/`.
- Keep functions small, typed, with a short docstring. Match neighbouring style
  (`from __future__ import annotations`, double quotes, 120-column lines).

## Running tests

Always use exactly this form (it imports the code in the worktree, not the main
checkout; a proof is below):

```
cd /home/caleb/Projects/ForgeFrame-wt-1214 && PYTHONPATH=/home/caleb/Projects/ForgeFrame-wt-1214/workshop-video-brain/src:/home/caleb/Projects/ForgeFrame-wt-1214 PYTHONDONTWRITEBYTECODE=1 /home/caleb/Projects/ForgeFrame/.venv/bin/python -m pytest <paths> -q --tb=short -p no:cacheprovider
```

- Run your focused test files while developing; they must pass before you finish.
- **Complete suite** = the same command with `-o testpaths=tests/unit` and no paths,
  i.e. the whole `tests/unit` tree. It takes several minutes: run it once before you
  start (your baseline) and once before you finish, and record both summary lines.
  Do **not** run `tests/integration/external/` (it needs a display and takes very long)
  and do not run all of `tests/integration`; run only the integration files your spec
  names.
- A failure in a file your spec does not own (for example an import error in a module
  another running spec is writing) is **not** yours: wait a minute, re-run once, and if
  it persists record the exact failing test ids in your report under "Needs from
  others" and finish. Do not touch the other spec's files.
- The first run of the suite may show a few tests skipped (no GPU, no whisper model,
  and so on). That is normal. Compare only against your own baseline run.
- Proof that the interpreter imports the worktree and not the main checkout (the main
  `.venv` has the main checkout installed in editable mode, so this matters):

  ```
  cd /home/caleb/Projects/ForgeFrame-wt-1214 && PYTHONPATH=/home/caleb/Projects/ForgeFrame-wt-1214/workshop-video-brain/src:/home/caleb/Projects/ForgeFrame-wt-1214 /home/caleb/Projects/ForgeFrame/.venv/bin/python -c "import workshop_video_brain, tests; print(workshop_video_brain.__file__, tests.__file__)"
  ```

  Both printed paths must start with `/home/caleb/Projects/ForgeFrame-wt-1214/`. If one
  does not, stop and write `blocked` in your report.

## When the spec does not say

Use these defaults and list each use under "Decisions" in your report:

- A missing or malformed *input value* that a tool receives is an **error**
  (`invalid_input` from a tool, `ValueError` from a pipeline function). A missing value
  that is only displayed or reported gets a harmless default (`""`, `0`, `()`).
- A pipeline function raises `ValueError` with a message that names the offending
  value; the tool shell turns it into `invalid_input`. Messages never contain a
  traceback.
- A number that must be finite and in a range is rejected when it is `NaN`, infinite,
  or a `bool` (JSON `true` is not a number here).
- JSON given as a string parameter is parsed with `json.loads`; a parse failure is
  `invalid_input` (use `bad_json_param(param, example, given)` from
  `server/errors.py` when the spec says so, else `invalid_input`).
- Adding a parameter to an existing tool: add it **at the end** of the signature with
  a default, so existing positional callers keep working. Never rename or remove an
  existing parameter, and never change a default.
- When two instructions conflict, "Allowed files" and the hard limits win.
- Source anchors (file and function names) in a spec were checked when it was written.
  If a name is not where the spec says, search for it (`grep -rn "name" workshop-video-brain/src`)
  and record the real location.
- A numbered test in a spec may become several collected cases through
  parametrization. Never drop a numbered test; if one truly cannot be written as
  described, write the closest meaningful version and explain in the report.
- Name every numbered test `test_NN_<short_name>` (NN = the number in the spec's test
  list) so coverage can be counted by name. Write **every** numbered test; "partial"
  is the right word if you could not.

## Recipes that save trial and error (each was run on this machine)

- **Shell**: quote every glob and pattern. The shell is zsh and fails on an unmatched
  unquoted glob. Search with `grep -rn --include='*.py' "x" workshop-video-brain/src`.
- **Calling a tool in a test**: `from tests._testkit import call_tool, requires_ffmpeg_ffprobe, assert_registered`;
  `call_tool(media_reframe, str(path), aspect="9:16", ...)` returns the envelope dict.
  Import the tool object from its bundle module, for example
  `from workshop_video_brain.edit_mcp.server.bundles.media_reframe import media_reframe`.
  A success result is `result["status"] == "success"` with the payload under
  `result["data"]`; an error has `result["status"] == "error"`, a `message` and
  `error_type`.
- **Existing examples to copy** for real-ffmpeg tool tests: `tests/integration/test_media_reframe.py`
  and `tests/integration/test_media_beat_montage.py` (helper `_ok`, generated clips, frame grabs with
  Pillow). Pure-function tests: `tests/unit/test_beat_montage.py`.
- **A word-timed transcript in a test** (the shape `transcribe_file` writes and `text_edit.load_transcript`
  reads; `tests/unit/test_text_edit.py` builds the same thing):

  ```python
  from uuid import uuid4
  from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
  words = [WordTiming(word="so", start=0.0, end=0.3), WordTiming(word="um", start=0.5, end=0.8)]
  tr = Transcript(asset_id=uuid4(), segments=[TranscriptSegment(
      start_seconds=0.0, end_seconds=0.8, text="so um", words=words)])
  path.write_text(tr.to_json(), encoding="utf-8")
  ```

  `text_edit.units_of(transcript)` returns `(units, "word")` when any segment has word timings (units
  with `end <= start` are dropped) and `(units, "segment")` otherwise.
- **Generate a small clip with ffmpeg in a test** (`tests/_testkit.make_test_clip(path,
  kind="color", color="red", size=(320, 240), fps=30, duration=3.0, with_audio=False)`).
  `kind="tone"` writes a sine tone: `make_test_clip(tmp_path / "m.mp3", kind="tone", duration=6.0)`.
- **Probe a rendered file in a test**: `from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media`;
  `asset = probe_media(path)` has `.width`, `.height`, `.fps`, `.duration_seconds`,
  `.channels`, `.audio_codec`. Tool results from the `media_*` tools already include
  `width`, `height`, `duration_seconds`, `has_audio` and `output_path` (see
  `output_summary` in `pipelines/media_files.py`).
- Tests use `tmp_path` for every file they write. Never write under `tests/fixtures/`.

## Known flaky test (do not touch)

`tests/unit/test_faults_adapter.py::test_large_project_parse_serialize_scales_linearly` is a timing
benchmark. It flaked under parallel load in the previous queue, when several agents ran suites at the
same time. If it is the only failure in a complete-suite run, re-run that one test alone once
(`... pytest tests/unit/test_faults_adapter.py -q -p no:cacheprovider`); if it then passes, it was load, not
you. Never edit, skip or loosen it; mention it in your report under "Verified facts" if it happened.

## Closing steps (every spec)

1. Focused tests pass. Complete suite run once; record both exact summary lines.
2. Write your report to `project/specs/reports/NN.md` (NN = your spec number; create
   the file, nobody else writes it) with these headings:
   - `## Result`: `complete` only if every "Acceptance" line is true, else `partial`
     and exactly what is missing.
   - `## Files`: every file created or changed.
   - `## Tests`: the exact commands and their final summary lines, and the baseline.
   - `## Decisions`: ambiguities you resolved and how. Phrase each as
     `Decided by agent (owner may revisit): <choice>. Reverse by: <how>.`
   - `## Verified facts`: anything you confirmed by running it (library behaviour,
     measured values) that a later reader should rely on, or "none".
   - `## Needs from others`: changes required in files you do not own, or "none".
   - `## Not verified`: what stays unchecked (nothing was opened in the Kdenlive GUI;
     tests used synthetic clips; no live network or yt-dlp), or "none".
3. Final message: the same content in brief. Be literal. "Not done" is an acceptable
   and required answer when true.

An independent runner re-runs your spec's `Verify:` paths after you exit and the
complete suite once the queue is quiet. Your work is accepted only if they pass.
