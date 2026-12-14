# Spec 01 - Filler cut must keep short spoken words (H1)

Task: H1
Depends: none
Verify: tests/unit/test_filler_cut_apply_keep.py
Requires: tests/unit/test_filler_cut_apply_keep.py

## Problem
`workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut_apply.py` line ~36 calls `filler_cut.keep_ranges(cuts, duration)`, whose default `min_keep=0.1` drops any kept island shorter than 0.1 s. Words a(0-0.05), um(0.2-0.4), b(0.6-0.65), uh(0.8-1.0), c(1.2-1.5) with `retakes=False, pause_seconds=0` plan cuts (0.05,0.6) and (0.65,1.2); the kept words a and b are lost.

## Change
Pass `min_keep=0.0` in that call. Nothing else.

## Tests (new file tests/unit/test_filler_cut_apply_keep.py; no ffmpeg; monkeypatch `filler_cut_apply.probe_media` to return an object with `duration_seconds=1.5` and `filler_cut_apply.load_timed_words` to return the words above)
1. test_01_short_islands_kept: `cut_file(src, tr, None, dry_run=True, retakes=False, pause_seconds=0)["keep_ranges"] == [[0.0,0.05],[0.6,0.65],[1.2,1.5]]`. Must fail on the old code.

## Allowed files
- workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut_apply.py
- tests/unit/test_filler_cut_apply_keep.py (new)
- project/specs-1214/reports/01.md
