# Spec 03 - Manifest source_video resolves against the workspace (H5)

Task: H5
Depends: none
Verify: tests/unit/test_social_source_relative.py
Requires: tests/unit/test_social_source_relative.py

## Problem
`workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_source.py` lines ~24-26 check `Path(value).expanduser().is_file()` with no anchor, so a workspace-relative `source_video` such as `media/raw/a.mp4` is looked up against the process cwd. Read the file and its existing test (tests/unit/test_social_source.py) first.

## Change
For a non-absolute candidate, first try `workspace_for_manifest(manifest) / candidate` (use whatever helper the module already has to find the workspace; record the real name), then fall back to the cwd-relative path. Absolute paths behave as before.

## Tests (new file; tmp_path only)
1. test_01_relative_source_video_uses_workspace: build the workspace layout the existing test uses with media/raw/a.mp4 and b.mp4 (empty files are fine if the existing tests use them), manifest `source_video="media/raw/a.mp4"`, `monkeypatch.chdir` to another tmp dir; assert inference returns the resolved a.mp4. Fails on old code.
2. test_02_absolute_unchanged.

## Allowed files
- workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/social_source.py
- tests/unit/test_social_source_relative.py (new)
- project/specs-1214/reports/03.md
