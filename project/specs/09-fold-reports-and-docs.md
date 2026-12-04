# Spec 09 — Fold the reports into the roadmap, decisions, capabilities and guides

Task: F09
Depends: 01, 02, 03, 04
After: all
Requires: project/specs/reports/09.md

## Goal

Documents only. Read the reports of specs 01 to 04 and bring the project's shared
documents in line with what was actually built. You run alone, after everything else,
even if some specs failed or reported `partial`: say so in the documents instead of
claiming completion. No production code or test file changes.

## Read

- `project/specs/reports/01.md`, `02.md`, `03.md`, `04.md` (and any `reports/integration-*.md`).
  A missing report means that spec did not run: record it as not done.
  Reports can contain errors: confirm each claim you copy against the files
  (`grep -rn "focus_keyframes" workshop-video-brain/src`, and so on).
- `docs/ROADMAP.md` (rows 8 and 9 of section 1, and the "Fixed ..." paragraphs after the
  table for the style), `docs/decisions.md` (last three entries for the style).
- `vault/wiki/ffmpeg-filtergraph-path-escaping.md` for the note style (front matter, if any,
  is copied from that file).

## Allowed files

- `docs/ROADMAP.md`, `docs/decisions.md`
- `docs/capabilities.md` (regenerate, do not hand edit; see below)
- `workshop-video-brain/skills/ff-social-clips/SKILL.md`
- `docs/video-editing-guide/16-social-media-repurposing.md`
- `docs/plans/2026-10-13-media-mcp-expansion.md` (only the "Known gaps" sentence about
  `media_render_social_clips`, around line 120)
- `vault/wiki/reframe-keyframes-and-beat-montage.md` (new; one page, under 60 lines)
- `project/specs/reports/09.md`

Must not change: any `.py` file, `CLAUDE.md`, `AGENTS.md`, `pyproject.toml`, `docs/prompts/*`.

## Steps

1. **`docs/ROADMAP.md`** (find the text with grep; the rows are single very long lines,
   so use targeted exact-string replacements, never rewrite the line):
   - In the Prompt 33 sentence ending "Known gaps: manifest `source_video` is a folder
     (explicit `source` required); static focus only, no tracking." replace that sentence
     with what is now true, with today's date 2026-12-04 and the branch `luna/2026-12-04`:
     `source` is inferred by `media_render_social_clips` when exactly one video is in
     `media/raw` or the manifest names one file (spec 03; proof test files from the
     report), and `media_reframe` has `focus_keyframes` (spec 02) for a manually keyed
     moving focus. State what remains: automatic tracking over time, keyframes in
     `media_render_social_clips`, and any spec that reported `partial`.
   - In the Prompt 23 sentence "Not done (harvest idea): a beat-synced montage built
     from a list of sources." replace it with a done note for `media_beat_montage`
     (spec 04: pure planner, real-ffmpeg proof test, rendered file not a timeline, sources'
     audio dropped, beats given or detected) and what is still not done.
   - Only mark things done that the reports and the files prove. If a spec failed,
     leave its sentence as it was and add one line saying what was attempted.
   - Add each "Decided by agent (owner may revisit)" item from the reports, once, in
     the same sentences.
2. **`docs/decisions.md`**: append one entry per decision group, in the existing style
   (`## 2026-12-04 — <title>` then Decision / Rejected / Watch lines, each a short
   sentence): focus keyframes are manual and `smart` with keyframes becomes `crop`;
   social source inference is only the two rules (ambiguity stays an error); the beat
   montage is a rendered file with rotating sources. Copy "Reverse by" text from the
   reports. Do not edit earlier entries.
3. **`docs/capabilities.md`**: regenerate with this exact command and nothing else:
   `cd /home/caleb/Projects/ForgeFrame-luna && PYTHONPATH=/home/caleb/Projects/ForgeFrame-luna/workshop-video-brain/src /home/caleb/Projects/ForgeFrame/.venv/bin/python -m workshop_video_brain.app.cli capabilities --markdown > /tmp/capabilities.new.md`
   then check `/tmp/capabilities.new.md` is non-empty, starts with `# ForgeFrame capabilities`,
   contains `media_beat_montage` when spec 04 completed, and only then copy it over
   `docs/capabilities.md`. (If the command fails, leave the file alone and say so.)
4. **`skills/ff-social-clips/SKILL.md`**: in the "Then render them" block, show the call
   with `workspace_path` and no `source`, say `source` is optional and when it is inferred
   (exactly one video in `media/raw`), and that with several videos `source` is still
   required; mention `focus_keyframes` under one-off reframes in one sentence. Keep the
   `ff-` naming and the rest of the file unchanged.
5. **`docs/video-editing-guide/16-social-media-repurposing.md`**: update the line at ~160
   the same way (source optional when unambiguous; `media_reframe` can follow a moving
   subject with `focus_keyframes`; `media_beat_montage` for a music-driven cut of several
   clips). Small edits only.
6. **`docs/plans/2026-10-13-media-mcp-expansion.md`**: fix the "Known gaps" sentence at
   ~line 120 to say source inference and keyed focus now exist and automatic tracking does not.
7. **`vault/wiki/reframe-keyframes-and-beat-montage.md`**: one page for each new behaviour:
   the keyframe format (`t` seconds from the window start, `x`/`y` 0-1), the verified
   ffmpeg facts (crop `x`/`y` expressions are per frame, `t` starts at 0 at the `-ss`
   seek, commas escaped `\,`), the inference rules, and the montage planner rules.
8. Write `project/specs/reports/09.md` with the standard headings. Under "Result" list
   per spec 01 to 04 `done`, `partial` or `missing report`, and what you did for each.

## Acceptance

- `grep -c "static focus only" docs/ROADMAP.md` is 0 unless spec 02 did not complete.
- `docs/decisions.md` has the new entries; earlier entries are byte-identical
  (`git diff docs/decisions.md` shows only additions).
- `docs/capabilities.md` mentions every tool the specs added.
- No `.py` file is changed (`git status --short` shows only the allowed paths plus the
  files other specs already changed).
- No statement in any document claims a GUI check, a live network run or a Kdenlive
  release feature.
