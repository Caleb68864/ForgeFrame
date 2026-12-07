# Spec 09 — Fold the reports into the roadmap, decisions and capabilities

Task: G09
Depends: 01, 02, 03, 04, 05, 06, 07, 08
After: all
Requires: project/specs/reports/09.md

## Goal

Documents only. Read the reports of specs 01 to 08 and bring the shared documents in line with what was
actually built. You run alone, after everything else, even if some specs failed or reported `partial`: say so in
the documents instead of claiming completion. No `.py` or test file changes.

## Read

- `project/specs/reports/01.md` to `08.md` (and any `reports/integration-*.md`). A missing report means that spec
  did not run: record it as not done. Reports can contain errors: confirm each claim you copy against the files
  (`grep -rn "media_cut_fillers" workshop-video-brain/src`, and so on).
- `project/specs/README.md`, section "Decisions made when the queue was written": copy each into
  `docs/decisions.md` (once).
- `docs/ROADMAP.md` (find where filler-word cutting, captions and `media_remove_silence` are mentioned with
  `grep -n -i "filler\|caption\|subtitle" docs/ROADMAP.md`; the rows are very long lines, so use targeted
  exact-string replacements and never rewrite a whole line), and the last three entries of `docs/decisions.md`
  for the style.

## Allowed files

- `docs/ROADMAP.md`, `docs/decisions.md`
- `docs/capabilities.md` (regenerate, do not hand edit; see step 3)
- `project/specs/reports/09.md`

Must not change: any `.py` file, `CLAUDE.md`, `AGENTS.md`, `pyproject.toml`, `docs/prompts/*`, skills.

## Steps

1. **`docs/ROADMAP.md`**: add the two features as done where the evidence supports it (date 2026-12-07, branch
   `luna/2026-12-07-features`): the filler-word and retake cutter (`media_cut_fillers`, `wvb filler-cut`; core
   `pipelines/filler_cut.py`; real-ffmpeg proof test named in the report) and animated word-by-word captions
   (`media_captions`, `wvb captions`, `subtitles_burn_in` with `caption_preset`, `social_generate_package` and
   `media_render_social_clips` with `caption_preset`; three presets). Under each, state what is **not** done or
   **not verified**: the captions' look has not been judged by a human; no Whisper transcript was used (hand-written word
   timings); no listening test of the cuts; no Kdenlive timeline output for the filler cutter; "like" and retake
   rules are heuristics. Only mark things done that the reports and the files prove; for a spec that failed or was
   `partial`, say what was attempted and what is missing. If a **Blocked on you** or **Check by hand** list exists,
   add "judge the caption presets by eye" there.
2. **`docs/decisions.md`**: append, in the existing style (`## 2026-12-07 — <title>` then Decision / Rejected / Watch
   lines, each a short sentence), one entry for the filler/retake cutter and one for the word captions. Use the README's
   decision list and each report's "Decided by agent (owner may revisit)" items, including their "Reverse by"
   text. Do not edit earlier entries.
3. **`docs/capabilities.md`**: regenerate with this exact command and nothing else, from the worktree:
   `cd /home/caleb/Projects/ForgeFrame-luna && PYTHONPATH=/home/caleb/Projects/ForgeFrame-luna/workshop-video-brain/src /home/caleb/Projects/ForgeFrame/.venv/bin/python -m workshop_video_brain.app.cli capabilities --markdown > project/specs/capabilities.new.md`
   (if `python -m workshop_video_brain.app.cli` does nothing, use
   `-c "from workshop_video_brain.app.cli import main; main()" capabilities --markdown`).
   Check the new file is non-empty, starts with `# ForgeFrame capabilities`, and contains `media_cut_fillers` and
   `media_captions` when specs 02 and 04 completed; then copy it over `docs/capabilities.md` and **delete
   `project/specs/capabilities.new.md`**. If the command fails, leave `docs/capabilities.md` alone and say so.
4. Write `project/specs/reports/09.md` with the standard headings. Under "Result" list per spec 01 to 08
   `done`, `partial` or `missing report` and what you did for each. Under "Not verified" repeat the caption-look
   statement and the list from step 1.

## Acceptance

- `docs/decisions.md` has the new entries; earlier entries are byte-identical (`git diff docs/decisions.md` shows only additions).
- `docs/capabilities.md` mentions `media_cut_fillers` and `media_captions` (when those specs completed).
- No `.py` file is changed by this spec; `project/specs/capabilities.new.md` does not exist.
- No statement in any document claims a human looked at the captions, a Kdenlive GUI check, or a live Whisper run.
