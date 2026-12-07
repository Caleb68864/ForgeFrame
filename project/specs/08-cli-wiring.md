# Spec 08 — `wvb filler-cut` and `wvb captions` commands

Task: G08
Depends: 02, 04
Verify: tests/unit/test_edit_cli.py tests/unit/test_discovery_commands.py
Requires: workshop-video-brain/src/workshop_video_brain/app/edit_cli.py tests/unit/test_edit_cli.py

## Goal

Give the two new tools a command line, `wvb filler-cut` and `wvb captions`, in the same way other app
commands are added: a small module that registers commands on `main`.

## Read

- `app/discovery_cli.py` and `app/jobs_cli.py` (the `register_commands(main)` pattern),
  the end of `app/cli.py` (lines that import and call `_register_jobs(main)` and the others), and
  `clip_remove_cmd` in `app/cli.py` (a command that calls a tool function directly and prints the envelope).
  Paths under `workshop-video-brain/src/workshop_video_brain/`.
- `edit_mcp/server/bundles/media_cut_fillers.py` and `media_captions.py` (specs 02 and 04, done).
- `tests/unit/test_discovery_commands.py` and `tests/unit/test_cli.py` for CliRunner style.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/app/edit_cli.py` (new)
- `workshop-video-brain/src/workshop_video_brain/app/cli.py` (edit: add exactly two lines at the end, next to the other
  `_register_*` lines: `from workshop_video_brain.app.edit_cli import register_commands as _register_edit` and
  `_register_edit(main)`)
- `tests/unit/test_edit_cli.py` (new)
- `project/specs/reports/08.md`

Must not change: anything else in `cli.py`, the bundles, any existing test.

## Behaviour

`app/edit_cli.py` defines `register_commands(main: click.Group) -> None` and, inside it, two commands.
Import the tools lazily inside each command function (the app CLI must not load the MCP server at import time;
the tool module imports are the same as `clip_remove_cmd` uses; for bundles import
`from workshop_video_brain.edit_mcp.server.bundles.media_cut_fillers import media_cut_fillers`).
Call the tool function directly (it stays a plain callable), print JSON with `json.dumps(result, indent=2, default=str)`
when `--json` is given, else a short human summary; exit status 1 and `Error: <message>` on stderr when
`result["status"] == "error"`.

- `wvb filler-cut SOURCE TRANSCRIPT [--dry-run] [--output PATH] [--output-dir DIR] [--overwrite]
  [--keep-fillers] [--keep-retakes] [--pause SECONDS (default 0.2)] [--min-retake-words N (default 3)]
  [--extra-filler WORD (repeatable)] [--json]`. `--keep-fillers` maps to `remove_fillers=False`, `--keep-retakes` to
  `remove_retakes=False`; `--extra-filler` values are passed as a JSON list string. Human summary: one line
  `Planned N cuts, removing X.XXs of Y.YYs` followed by one line per cut `  start-end  reason  "text"` for a dry run, or
  `Wrote <output_path>` after a real run (`No cuts needed` when none).
- `wvb captions SOURCE TRANSCRIPT [--preset pop|classic|sweep (default pop)] [--ass-only] [--start SECONDS]
  [--end SECONDS] [--output PATH] [--output-dir DIR] [--overwrite] [--json]`. `--ass-only` maps to `output="file"`.
  Human summary: `Wrote <path>` (burn) or `Wrote <ass_path>` (ass-only), then the preset name and word count.
  `--preset` is a `click.Choice` built from `caption_ass.PRESETS` (import it lazily at registration time is fine: it is a
  pure module).

## Tests (`tests/unit/test_edit_cli.py`; `CliRunner`; monkeypatch the tool functions on their bundle modules
so nothing shells out)

1. `test_01_commands_listed`: `wvb --help` output lists `filler-cut` and `captions`; each `--help` lists its options.
2. `test_02_filler_cut_dry_run_passes_arguments`: the fake `media_cut_fillers` records its kwargs; with `--dry-run --pause 0.3
   --extra-filler basically --extra-filler actually` they are `dry_run=True`, `pause_seconds=0.3`, `extra_fillers='["basically", "actually"]'`.
3. `test_03_filler_cut_dry_run_output`: fake returns two cuts: stdout has `Planned 2 cuts` and both cut lines; exit code 0.
4. `test_04_filler_cut_json`: `--json` prints parseable JSON equal to the fake's result.
5. `test_05_filler_cut_error_exit`: fake returns an error envelope: exit code 1, `Error:` and the message on stderr.
6. `test_06_captions_arguments`: `--preset classic --ass-only --start 1 --end 3` give `preset="classic"`, `output="file"`,
   `start_seconds=1.0`, `end_seconds=3.0`.
7. `test_07_captions_summary_and_bad_preset`: success prints the path and `3 words`; `--preset neon` is a click usage error (exit code 2).
8. `test_08_wvb_main_still_imports`: `from workshop_video_brain.app.cli import main` works and `capabilities --markdown` exits 0
   (the existing discovery tests also run).

## Acceptance

- Every numbered test exists and passes; `Verify:` passes; `git diff` of `cli.py` is exactly the two added lines.
- Report: say the commands were exercised with fakes only (the tools themselves are proven by specs 02 and 04); run
  `wvb filler-cut --help` and `wvb captions --help` through the worktree interpreter
  (`python -m workshop_video_brain.app.cli ...` if that works, else the CliRunner) and paste the first lines.
