# Spec 05 - Beat montage must not drift off the beats (H2)

Task: H2
Depends: none
Verify: tests/integration/test_beat_montage_drift.py
Requires: tests/integration/test_beat_montage_drift.py

## Problem
`workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/beat_montage.py` lines ~67-73: each segment is trimmed then run through `fps=`, rounding every segment to whole output frames independently; error accumulates. A 30 fps source, fps=25, cut_times=[.25,.5,.75,1.0], total=1.0 renders 26 frames (1.04 s) against 1.00 s of audio. Read the file and tests/integration/test_media_beat_montage.py first.

## Change
Compute segment frame counts from cumulative boundaries (`round(boundary*fps)` differences) so the sum equals round(total*fps), e.g. by `trim=...` on frames or applying `fps` once after concat, then also cap the output to the total duration. Choose the smallest change that makes the test pass without altering behaviour for already-aligned inputs.

## Tests (new file, needs ffmpeg: `pytestmark = requires_ffmpeg_ffprobe`)
1. test_01_duration_matches_music: render the case above (source and music generated with make_test_clip) through the same entry point the existing integration test uses; assert `probe_media(out).duration_seconds == pytest.approx(1.0, abs=0.02)`. Fails on old code (1.04).
2. test_02_aligned_case_unchanged: a 30 fps source at fps=30 still gives total duration within 0.02 s.

## Allowed files
- workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/beat_montage.py
- tests/integration/test_beat_montage_drift.py (new)
- project/specs-1214/reports/05.md
