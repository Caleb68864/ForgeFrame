from __future__ import annotations

import json
import shutil
from pathlib import Path

from tests._testkit import call_tool, requires_ffmpeg_ffprobe
from workshop_video_brain.edit_mcp.server.bundles.social_render import media_render_social_clips

import pytest

pytestmark = requires_ffmpeg_ffprobe
ROOT = Path(__file__).resolve().parents[1]
CLIP = ROOT / "fixtures" / "media_generated" / "test_clip_1080p2997_5s.mp4"


def _setup(tmp_path: Path, *, ambiguous: bool = False) -> tuple[Path, Path, Path]:
    ws = tmp_path / "ws"
    raw = ws / "media" / "raw"
    raw.mkdir(parents=True)
    source = raw / "clip.mp4"
    shutil.copy(CLIP, source)
    if ambiguous:
        shutil.copy(CLIP, raw / "other.mp4")
    manifest = ws / "reports" / "social" / "clips_manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps([{
        "clip_id": "a", "start_seconds": 0.0, "end_seconds": 2.0, "aspect_ratio": "9:16",
        "title": "A", "source_video": str(raw),
    }]))
    return ws, raw, manifest


def test_09_source_inferred_from_workspace(tmp_path):
    ws, _, _ = _setup(tmp_path)
    result = call_tool(media_render_social_clips, workspace_path=str(ws), mode="pad", output_dir=str(tmp_path / "out"))
    assert result["status"] == "success", result
    data = result["data"]
    assert len(data["rendered"]) == 1
    assert (data["rendered"][0]["width"], data["rendered"][0]["height"]) == (1080, 1920)
    assert data["source_inferred"] is True
    assert data["source"].endswith("clip.mp4")


def test_10_ambiguous_gives_a_clear_error(tmp_path):
    ws, _, _ = _setup(tmp_path, ambiguous=True)
    result = call_tool(media_render_social_clips, workspace_path=str(ws), mode="pad", output_dir=str(tmp_path / "out"))
    assert result["status"] == "error"
    assert result["error_type"] == "invalid_input"
    assert "other.mp4" in result["message"]


def test_11_explicit_source_still_works_when_ambiguous(tmp_path):
    _, raw, manifest = _setup(tmp_path, ambiguous=True)
    result = call_tool(media_render_social_clips, source=str(raw / "clip.mp4"), manifest_path=str(manifest),
                       mode="pad", output_dir=str(tmp_path / "out"))
    assert result["status"] == "success", result
    assert result["data"]["source_inferred"] is False
