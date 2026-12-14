# Spec 04 - Social captions must use the rendered source's transcript only (H3)

Task: H3
Depends: none
Verify: tests/unit/test_social_captions_source.py
Requires: tests/unit/test_social_captions_source.py

## Problem
`workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_captions.py` `workspace_words` (~L21) merges words from every `transcripts/*_transcript.json`; `workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/social_render.py` (~L72) passes that merged list to every clip, so a workspace with two recordings mixes their words into one clip's captions. Read both files and tests/unit/test_social_captions.py, test_social_render_captions.py first.

## Change
Add an optional `source: Path | None = None` parameter (at the end) to `workspace_words`. When given, keep only transcripts that belong to that source: a transcript whose `asset_id` matches the workspace asset for the source if the code can find one cheaply, else whose filename stem starts with the source file stem. If the workspace has several transcripts and none can be matched to the source, raise `ValueError` saying which transcripts exist and that captions need one matching transcript. When there is exactly one transcript, use it as before (no behaviour change). Wire social_render to pass the clip's source. Record the matching rule you chose in the report.

## Tests (new file; pure, no ffmpeg; Transcript recipe is in the preamble)
1. test_01_only_matching_transcript_used: two transcripts named a_transcript.json and b_transcript.json with overlapping times, words "ALPHA"/"OTHER_RECORDING"; `workspace_words(ws, source=ws/"media/raw/a.mp4")` contains ALPHA and not OTHER_RECORDING. Fails on old code (TypeError or mixed words).
2. test_02_single_transcript_unchanged.
3. test_03_ambiguous_raises_value_error.

## Allowed files
- workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_captions.py
- workshop-video-brain/src/workshop_video_brain/edit_mcp/server/bundles/social_render.py
- tests/unit/test_social_captions_source.py (new)
- project/specs-1214/reports/04.md
Must not edit existing tests; if one breaks, fix your change.
