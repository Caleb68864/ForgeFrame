# ForgeFrame Luna spec queue (2026-12-07): filler/retake cutter and word-by-word captions

Written by Claude for unattended Luna runs (`codex-luna/run_specs.py`). Worktree:
`/home/caleb/Projects/ForgeFrame-luna`, branch `luna/2026-12-07-features`, cut from `origin/main`
(`e4f0f8c`, "Merge pull request #24"). The main checkout has uncommitted work of its own and must never be touched.

```
python3 /home/caleb/Projects/codex-luna/run_specs.py --repo /home/caleb/Projects/ForgeFrame-luna --dry-run
python3 /home/caleb/Projects/codex-luna/run_specs.py --repo /home/caleb/Projects/ForgeFrame-luna --jobs 3
```

(The author of this queue did not start the runner.) The previous queue's reports and specs were deleted from this branch so stale reports cannot satisfy a spec. `state/` and `logs/` here are gitignored (`.gitignore` lines 36-37).

## The two owner-approved features

1. **Filler-word and retake cutter.** From word timestamps, find fillers (um, uh, ... and an isolated "like") and
   repeated/false-start takes (keep the last), plan cuts that leave a fixed pause, list them (dry run) or render the
   tightened file like `media_remove_silence` does.
2. **Animated word-by-word captions** (Shorts/Reels style): ASS karaoke from word timestamps, three presets, burned into
   social clips and workspace videos or written as a `.ass` file. **The look is unverified by a human.**

## Queue

| Spec | Task | Depends | Outcome |
|---|---|---|---|
| `01-filler-cut-core` | G01 | none | Pure `plan_cuts` / `keep_ranges` with word-timestamp fixtures |
| `02-filler-cut-tool` | G02 | 01 | `media_cut_fillers` (dry run + real cut); real-ffmpeg proof |
| `03-caption-ass-core` | G03 | none | Pure presets and `words_to_ass`; golden ASS text |
| `04-caption-burn-tool` | G04 | 03 | `media_captions`: burn or write `.ass`; real ffmpeg burn, right duration |
| `05-burn-in-word-captions` | G05 | 04 | `subtitles_burn_in(caption_preset=, transcript_path=)` |
| `06-social-package-captions` | G06 | 03 | `social_generate_package(caption_preset=)` writes per-clip `.ass` + manifest `caption_file` |
| `07-social-render-captions` | G07 | 04, 06 | `media_render_social_clips(caption_preset=)` burns captions into each clip |
| `08-cli-wiring` | G08 | 02, 04 | `wvb filler-cut`, `wvb captions` |
| `09-fold-reports-and-docs` | G09 | 01-08, `After: all` | Fold reports into ROADMAP, decisions, capabilities |

Waves: 01 and 03 first; then 02, 04, 06; then 05, 07, 08; then 09. No `Locks:` are needed: every file has one owner.

## File ownership (one owner per file)

| Path (under `workshop-video-brain/src/workshop_video_brain/` or `tests/`) | Owner |
|---|---|
| `edit_mcp/pipelines/filler_cut.py`, `tests/unit/test_filler_cut.py` | 01 |
| `edit_mcp/pipelines/filler_cut_apply.py`, `edit_mcp/server/bundles/media_cut_fillers.py`, `tests/unit/test_media_cut_fillers.py`, `tests/integration/test_media_cut_fillers.py` | 02 |
| `edit_mcp/pipelines/caption_ass.py`, `tests/unit/test_caption_ass.py` | 03 |
| `edit_mcp/pipelines/caption_burn.py`, `edit_mcp/server/bundles/media_captions.py`, `tests/unit/test_caption_burn.py`, `tests/integration/test_media_captions.py` | 04 |
| `edit_mcp/server/bundles/subtitle_track.py` (`subtitles_burn_in` only), `tests/unit/test_subtitles_burn_in_captions.py` | 05 |
| `edit_mcp/pipelines/social_captions.py`, `edit_mcp/server/tools/social_publish.py` (`social_generate_package` only), `tests/unit/test_social_captions.py` | 06 |
| `edit_mcp/server/bundles/social_render.py`, `tests/unit/test_social_render_captions.py`, `tests/integration/test_social_render_captions.py` | 07 |
| `app/edit_cli.py`, `app/cli.py` (two added lines), `tests/unit/test_edit_cli.py` | 08 |
| `docs/ROADMAP.md`, `docs/decisions.md`, `docs/capabilities.md` | 09 |
| `project/specs/reports/NN.md` | spec NN |

Nobody edits `pipelines/text_edit.py`, `silence_cut.py`, `jump_cut.py`, `social_clips.py`, `pipelines/subtitle_track.py`,
`subtitle_pipeline.py`, `media_files.py`, `reframe.py` or `tests/unit/test_faults_adapter.py` (read only).

## Binding names

```python
# pipelines/filler_cut.py (spec 01; used by 02)
DEFAULT_FILLERS; TimedWord(text, start, end); Cut(start, end, reason, word_indices, text)
plan_cuts(words, duration, *, fillers=True, retakes=True, extra_fillers=(), pause_seconds=0.2, min_retake_words=3,
          retake_window_seconds=20.0, min_retake_gap=0.3, like_gap=0.2) -> list[Cut]
keep_ranges(cuts, duration, min_keep=0.1) -> list[tuple[float, float]]
# pipelines/filler_cut_apply.py (02): load_timed_words(path); cut_file(source, transcript, output, *, dry_run, **plan_options) -> dict
# media_cut_fillers(source, transcript_path, output_path="", output_dir="", overwrite=False, dry_run=False,
#                   remove_fillers=True, remove_retakes=True, pause_seconds=0.2, min_retake_words=3, extra_fillers="")

# pipelines/caption_ass.py (spec 03; used by 04-07)
CaptionWord(text, start, end); CaptionPreset; PRESETS = {"classic", "sweep", "pop"}; DEFAULT_PRESET = "pop"
get_preset(name); shift_words(words, start, end=0.0); group_words(words, max_words, max_gap=0.8)
words_to_ass(words, preset="pop", width=1080, height=1920) -> str
# pipelines/caption_burn.py (04; used by 05, 07)
load_caption_words(path); captions_ass_for_clip(words, preset, width, height, start=0.0, end=0.0) -> str
burn_captions(source, ass_path, output, start=0.0, duration=0.0) -> FFmpegResult; caption_file(...)
# media_captions(source, transcript_path, preset="pop", output="burn", start_seconds=0.0, end_seconds=0.0,
#                output_path="", output_dir="", overwrite=False)
# pipelines/social_captions.py (06; used by 07): workspace_words(ws); write_clip_captions(...); add_caption_files(ws, preset)
# New trailing parameters: subtitles_burn_in(..., caption_preset="", transcript_path=""),
#   social_generate_package(..., caption_preset=""), media_render_social_clips(..., caption_preset="")
```

## Decisions made when the queue was written (Decided by agent, owner may revisit)

Spec 09 copies these into `docs/decisions.md`; each spec also records its own.

- Fillers: um, umm, uh, uhh, uhm, er, erm, ah, hmm, mm, mmm; "like" only when pauses of 0.2 s or more sit on both sides
  of it; "you know" and other phrases are off (opt in single words with `extra_fillers`). Reverse by editing `DEFAULT_FILLERS` / `like_gap`.
- Retake: three or more words repeated after a pause of 0.3 s or more, within 20 s; the earlier take (including its
  extra words) is cut, the **last** take kept. Short repeats ("go left ... go left") are left alone. Reverse by changing
  `min_retake_words`, `min_retake_gap`.
- Pause: 0.2 s is left at every cut (0.1 s each side of the cut). Cuts at the very start or end of the file have no pad.
  The cutter re-encodes (like `media_remove_silence`) and can only be dry-run or written as a file; a Kdenlive
  timeline output (via `jump_cut.build_jump_cut`) is not built.
- A transcript without word timings is an error for both features (no guessing word times from segments).
- Captions: three presets, `pop` is the default (uppercase, current word yellow and 15 percent bigger, 3 words at a time),
  `classic` (`\k`, words stay lit), `sweep` (`\kf`). Font "DejaVu Sans" bold, PlayRes = the real pixel size, positioned
  lower-middle. All of it is a guess at taste; no human has seen the render.
- Captions are a second ffmpeg pass (re-encode) over each reframed social clip. `social_generate_package` only writes
  `.ass` files and manifest entries; `media_render_social_clips` is where they are burned.
- `-c:a copy` for burns; the output file names are `<stem>_clean.<ext>`, `<stem>_captioned.<ext>`, `<stem>_captions.ass`.

## Test tooling (verified on this machine)

- Interpreter: the main checkout's `.venv` (Python 3.12.15), read-only; `runner.json` sets `PYTHONPATH` to the
  worktree. The runner's complete suite is `tests/unit` only; each spec's `Verify:` adds integration files by name.
- ffmpeg and ffprobe are installed and have the `ass` and `subtitles` filters (libass), so the real-ffmpeg tests run.
- Baseline: about 4,600 unit tests (agents record their own baseline; do not trust this number).
- `tests/unit/test_faults_adapter.py::test_large_project_parse_serialize_scales_linearly` is a timing benchmark that flaked
  under parallel load in the last queue. It may flake again; nobody edits it (see the preamble).
- The reference numbers in specs 01 and 03 were computed by hand and, for the ASS text, by a throwaway script run
  against `subtitle_track.ass_timestamp` / `hex_to_ass_color`; `plan_cuts` examples were hand-checked only.

## After the run

Review the diff in the worktree, run the complete suite and the named integration files yourself, **look at one burned frame of each
preset yourself** (nothing in the queue can judge the look), then open a PR from `luna/2026-12-07-features`.
