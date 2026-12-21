"""output_name must stay a bare file name inside the tool's output folder."""
from __future__ import annotations

from pathlib import Path

import pytest

from workshop_video_brain.core.utils.paths import plain_filename
from workshop_video_brain.edit_mcp.pipelines.ai_mask import derived_mask_path
from workshop_video_brain.edit_mcp.pipelines.denoise_video import denoised_output_path
from workshop_video_brain.edit_mcp.pipelines.loudnorm_two_pass import normalized_output_path
from workshop_video_brain.edit_mcp.pipelines.stabilize import stabilized_output_path

BAD = ["../escape.mp4", "/tmp/escape.mp4", "sub/dir.mp4", "..\\escape.mp4", ".."]
HELPERS = [denoised_output_path, normalized_output_path, stabilized_output_path, derived_mask_path]


@pytest.mark.parametrize("name", BAD)
@pytest.mark.parametrize("helper", HELPERS)
def test_output_helpers_reject_folders(helper, name):
    with pytest.raises(ValueError, match="plain file name"):
        helper(Path("/ws/media/raw/a.mp4"), Path("/ws/media/processed"), name)


@pytest.mark.parametrize("helper", HELPERS)
def test_output_helpers_keep_plain_names(helper):
    out = helper(Path("/ws/media/raw/a.mp4"), Path("/ws/media/processed"), "mine.mp4")
    assert out == Path("/ws/media/processed/mine.mp4")


def test_plain_filename_rejects_empty():
    with pytest.raises(ValueError):
        plain_filename("  ")


def test_thumbnail_rejects_traversing_output_name(tmp_path):
    from workshop_video_brain.edit_mcp.pipelines.review_loop import thumbnail_generate

    result = thumbnail_generate(tmp_path, "x.mp4", 1.0, output_name="../../x.png")
    assert result["success"] is False and result["error_type"] == "invalid_input"


def test_concat_list_refuses_line_breaks_in_names():
    from workshop_video_brain.edit_mcp.pipelines.media_edit import concat_list_text

    assert concat_list_text([Path("/a/b.mp4")]) == "file '/a/b.mp4'\n"
    with pytest.raises(ValueError, match="line break"):
        concat_list_text([Path("/a/b.mp4\nfile '/etc/passwd")])
