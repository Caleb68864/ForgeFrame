from __future__ import annotations

from types import SimpleNamespace

from workshop_video_brain.edit_mcp.server.bundles.media_reframe import media_reframe
from tests._testkit import call_tool


def test_01_bad_keyframes_json_is_invalid_input(tmp_path):
    source = tmp_path / "in.mp4"
    source.write_bytes(b"x")

    result = call_tool(media_reframe, str(source), focus_keyframes="not json", output_dir=str(tmp_path))

    assert result["status"] == "error"
    assert result["error_type"] == "invalid_input"
    assert list(tmp_path.glob("*_9x16.mp4")) == []


def test_02_keyframes_with_pad_mode_rejected(tmp_path):
    source = tmp_path / "in.mp4"
    source.write_bytes(b"x")

    result = call_tool(media_reframe, str(source), mode="pad", focus_keyframes='[{"t": 0, "x": 0.5}]',
                       output_dir=str(tmp_path))

    assert result["status"] == "error"
    assert "focus_keyframes" in result["message"]


def test_03_empty_keyframes_means_unchanged(tmp_path, monkeypatch):
    from workshop_video_brain.edit_mcp.pipelines import media_files, reframe

    source = tmp_path / "in.mp4"
    source.write_bytes(b"x")
    received = {}

    def fake_reframe_file(*args):
        received["focus_keyframes"] = args[-1]
        return {"result": SimpleNamespace(success=True), "mode": "smart", "focus_x": 0.5, "focus_y": 0.5,
                "crop": None, "focus_keyframes": 0}

    monkeypatch.setattr(reframe, "reframe_file", fake_reframe_file)
    monkeypatch.setattr(media_files, "output_summary", lambda _path: {})

    result = call_tool(media_reframe, str(source), focus_keyframes="", output_dir=str(tmp_path))

    assert result["status"] == "success"
    assert received["focus_keyframes"] is None
