from __future__ import annotations

from pathlib import Path

from workshop_video_brain.edit_mcp.pipelines.social_source import infer_source


def _workspace(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "workspace"
    raw = root / "media" / "raw"
    raw.mkdir(parents=True)
    manifest = root / "reports" / "social" / "clips_manifest.json"
    manifest.parent.mkdir(parents=True)
    return root, manifest


def test_01_relative_source_video_uses_workspace(tmp_path, monkeypatch):
    root, manifest = _workspace(tmp_path)
    source = root / "media" / "raw" / "a.mp4"
    source.touch()
    (root / "media" / "raw" / "b.mp4").touch()
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    assert infer_source(manifest, [{"source_video": "media/raw/a.mp4"}]) == source.resolve()


def test_02_absolute_source_video_unchanged(tmp_path, monkeypatch):
    root, manifest = _workspace(tmp_path)
    source = root / "media" / "raw" / "a.mp4"
    source.touch()
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    assert infer_source(manifest, [{"source_video": str(source)}]) == source.resolve()
