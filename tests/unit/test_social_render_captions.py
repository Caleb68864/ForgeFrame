from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from tests._testkit import call_tool
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.server.bundles.social_render import media_render_social_clips


def _setup(tmp_path: Path, monkeypatch, clips=None, *, with_words=True):
    ws = tmp_path / "ws"
    (ws / "transcripts").mkdir(parents=True)
    manifest = ws / "reports" / "social" / "clips_manifest.json"
    manifest.parent.mkdir(parents=True)
    clips = clips or [
        {"clip_id": "a", "start_seconds": 0, "end_seconds": 3},
        {"clip_id": "b", "start_seconds": 10, "end_seconds": 14},
    ]
    manifest.write_text(json.dumps(clips), encoding="utf-8")
    if with_words:
        timings = [WordTiming(word="so", start=1.0, end=1.3), WordTiming(word="we", start=11.0, end=11.3)]
        tr = Transcript(asset_id=__import__("uuid").uuid4(), segments=[TranscriptSegment(
            start_seconds=1, end_seconds=11.3, text="so we", words=timings)])
        (ws / "transcripts" / "in_transcript.json").write_text(tr.to_json(), encoding="utf-8")

    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    from workshop_video_brain.edit_mcp.adapters.ffmpeg import probe
    from workshop_video_brain.edit_mcp.pipelines import reframe

    def fake_probe(path):
        return SimpleNamespace(duration_seconds=30.0, width=360, height=640, fps=30.0, has_audio=True,
                               audio_codec="aac", sample_rate=48000, channels=2)

    def fake_reframe(src, out, *args, **kwargs):
        Path(out).write_bytes(b"plain")
        return {"result": SimpleNamespace(success=True, stderr_tail=""), "focus_x": 0.5}

    monkeypatch.setattr(probe, "probe_media", fake_probe)
    monkeypatch.setattr(reframe, "reframe_file", fake_reframe)
    calls = []
    from workshop_video_brain.edit_mcp.pipelines import caption_burn

    def fake_burn(src, ass_path, out):
        calls.append((Path(src), Path(ass_path).read_text(encoding="utf-8"), Path(out)))
        Path(out).write_bytes(b"captioned")
        return SimpleNamespace(success=True, stderr_tail="")

    monkeypatch.setattr(caption_burn, "burn_captions", fake_burn)
    return ws, manifest, source, calls


def _render(source, manifest, output, **kwargs):
    return call_tool(media_render_social_clips, str(source), str(manifest), str(output), mode="pad", **kwargs)


def test_01_default_is_unchanged(tmp_path, monkeypatch):
    _, manifest, source, calls = _setup(tmp_path, monkeypatch)
    data = _render(source, manifest, tmp_path / "out")["data"]
    assert "caption_preset" not in data and not calls


def test_02_burn_called_per_clip_with_clip_relative_words(tmp_path, monkeypatch):
    _, manifest, source, calls = _setup(tmp_path, monkeypatch)
    data = _render(source, manifest, tmp_path / "out", caption_preset="pop")["data"]
    assert len(calls) == 2
    assert "Dialogue: 0,0:00:01.00" in calls[1][1]
    assert all(item["captions"] for item in data["rendered"])


def test_03_clip_without_words_not_burned(tmp_path, monkeypatch):
    _, manifest, source, calls = _setup(tmp_path, monkeypatch, clips=[
        {"clip_id": "a", "start_seconds": 0, "end_seconds": 3},
        {"clip_id": "b", "start_seconds": 5, "end_seconds": 8},
    ])
    data = _render(source, manifest, tmp_path / "out", caption_preset="pop")["data"]
    assert len(calls) == 1 and [item["captions"] for item in data["rendered"]] == [True, False]


def test_04_bad_preset_before_rendering(tmp_path, monkeypatch):
    _, manifest, source, _ = _setup(tmp_path, monkeypatch)
    from workshop_video_brain.edit_mcp.pipelines import reframe
    called = []
    monkeypatch.setattr(reframe, "reframe_file", lambda *a, **k: called.append(True))
    result = _render(source, manifest, tmp_path / "out", caption_preset="neon")
    assert result["error_type"] == "invalid_input" and "classic" in result["message"] and not called


def test_05_no_words_is_an_error(tmp_path, monkeypatch):
    _, manifest, source, _ = _setup(tmp_path, monkeypatch, with_words=False)
    result = _render(source, manifest, tmp_path / "out", caption_preset="pop")
    assert result["error_type"] == "invalid_input" and "transcripts" in result["message"]
    assert not (tmp_path / "out").exists()


def test_06_burn_failure_keeps_the_clip(tmp_path, monkeypatch):
    _, manifest, source, _ = _setup(tmp_path, monkeypatch)
    from workshop_video_brain.edit_mcp.pipelines import caption_burn

    def fail(src, ass_path, out):
        Path(out).write_bytes(b"partial")
        return SimpleNamespace(success=False, stderr_tail="x" * 300)

    monkeypatch.setattr(caption_burn, "burn_captions", fail)
    data = _render(source, manifest, tmp_path / "out", caption_preset="pop")["data"]
    rendered = data["rendered"][0]
    assert rendered["caption_error"] == "x" * 200
    assert Path(rendered["output_path"]).read_bytes() == b"plain"
    assert not list((tmp_path / "out").glob("*.tmp*"))


def test_07_workspace_found_from_manifest(tmp_path, monkeypatch):
    _, manifest, source, calls = _setup(tmp_path, monkeypatch)
    result = call_tool(media_render_social_clips, str(source), str(manifest), str(tmp_path / "out"),
                       mode="pad", caption_preset="pop", workspace_path="")
    assert result["status"] == "success" and calls
