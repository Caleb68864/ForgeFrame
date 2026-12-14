# Spec 02 - Pop captions: no zero-length events (H4)

Task: H4
Depends: none
Verify: tests/unit/test_caption_ass_samestart.py
Requires: tests/unit/test_caption_ass_samestart.py

## Problem
`workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/caption_ass.py` `words_to_ass`, pop branch: `stop = group[index+1].start`. Two words with equal start give a Dialogue with start == end, so the first word is never highlighted.

## Change
In the pop branch, when `stop <= word.start`, skip that word's event (the next word's event shows both). Do not change other modes or output for inputs with distinct starts.

## Tests (new file; pure)
1. test_01_pop_same_start_no_empty_event: `words_to_ass([CaptionWord("one",0,.5), CaptionWord("two",0,.5)], preset="pop")`: parse every Dialogue line's start and end text; assert start < end for each and at least one Dialogue exists. Fails on old code.
2. test_02_pop_distinct_starts_unchanged: three words with distinct starts give three Dialogue lines.

## Allowed files
- workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/caption_ass.py
- tests/unit/test_caption_ass_samestart.py (new)
- project/specs-1214/reports/02.md
