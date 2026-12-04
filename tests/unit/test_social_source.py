from __future__ import annotations

from pathlib import Path

import pytest

from workshop_video_brain.edit_mcp.pipelines.social_source import infer_source, workspace_for_manifest


def _workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
    root = tmp_path / "ws"
    raw = root / "media" / "raw"
    raw.mkdir(parents=True)
    manifest = root / "reports" / "social" / "clips_manifest.json"
    manifest.parent.mkdir(parents=True)
    return root, raw, manifest


def test_01_workspace_for_manifest(tmp_path):
    root, _, manifest = _workspace(tmp_path)
    assert workspace_for_manifest(manifest) == root
    assert workspace_for_manifest(root / "other" / "clips_manifest.json") is None


def test_02_single_raw_video_is_inferred(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    video = raw / "a.MP4"
    video.touch()
    assert infer_source(manifest, [{"source_video": str(raw)}]) == video.resolve()


def test_03_manifest_file_source_wins(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    named = raw / "named.mp4"
    named.touch()
    (raw / "other.mov").touch()
    assert infer_source(manifest, [{"source_video": str(named)}]) == named.resolve()


def test_04_two_videos_is_ambiguous(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    (raw / "a.mp4").touch()
    (raw / "b.mov").touch()
    with pytest.raises(ValueError) as exc:
        infer_source(manifest, [{"source_video": str(raw)}])
    assert "a.mp4" in str(exc.value) and "b.mov" in str(exc.value) and "Pass source=" in str(exc.value)


def test_05_no_video_found(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    with pytest.raises(ValueError, match="No video"):
        infer_source(manifest, [{"source_video": str(raw)}])


def test_06_no_workspace_root(tmp_path):
    with pytest.raises(ValueError, match="Cannot tell where"):
        infer_source(tmp_path / "m.json", [{"source_video": str(tmp_path)}])


def test_07_ignores_hidden_and_non_video_and_subfolders(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    (raw / ".hid.mp4").touch()
    (raw / "notes.txt").touch()
    (raw / "sub").mkdir()
    (raw / "sub" / "b.mp4").touch()
    video = raw / "a.mov"
    video.touch()
    assert infer_source(manifest, [{"source_video": str(raw)}]) == video.resolve()


def test_08_conflicting_file_sources(tmp_path):
    _, raw, manifest = _workspace(tmp_path)
    a, b = raw / "a.mp4", raw / "b.mp4"
    a.touch()
    b.touch()
    with pytest.raises(ValueError, match="more than one source"):
        infer_source(manifest, [{"source_video": str(a)}, {"source_video": str(b)}])
