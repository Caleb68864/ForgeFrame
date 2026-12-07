from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests._testkit import call_tool, make_test_clip, requires_ffmpeg_ffprobe
from workshop_video_brain.core.models.transcript import Transcript, TranscriptSegment, WordTiming
from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
from workshop_video_brain.edit_mcp.server.bundles.social_render import media_render_social_clips

pytestmark = requires_ffmpeg_ffprobe


def _workspace(tmp_path: Path) -> tuple[Path, Path, list[dict]]:
    ws = tmp_path / "ws"
    raw = ws / "media" / "raw"
    raw.mkdir(parents=True)
    source = make_test_clip(raw / "in.mp4", kind="color", color="green", size=(640, 360), duration=6.0,
                            with_audio=True)
    transcript_dir = ws / "transcripts"
    transcript_dir.mkdir()
    timings = [WordTiming(word=text, start=start, end=end) for text, start, end in [
        ("so", 1.0, 1.4), ("we", 1.5, 1.9), ("build", 2.0, 2.4), ("a", 4.1, 4.5), ("bag", 4.6, 5.0),
    ]]
    tr = Transcript(asset_id=__import__("uuid").uuid4(), segments=[TranscriptSegment(
        start_seconds=1.0, end_seconds=5.0, text="so we build a bag", words=timings)])
    (transcript_dir / "in_transcript.json").write_text(tr.to_json(), encoding="utf-8")
    clips = [
        {"clip_id": "c1", "start_seconds": 0.5, "end_seconds": 3.0, "aspect_ratio": "9:16"},
        {"clip_id": "c2", "start_seconds": 4.0, "end_seconds": 5.5, "aspect_ratio": "9:16"},
    ]
    manifest = ws / "reports" / "social" / "clips_manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps(clips), encoding="utf-8")
    return ws, source, clips


def _render(source: Path, ws: Path, output: Path, preset: str = ""):
    return call_tool(media_render_social_clips, str(source), str(ws / "reports/social/clips_manifest.json"),
                     str(output), mode="pad", caption_preset=preset)


def test_08_captioned_clips_have_the_right_length(tmp_path):
    ws, source, _ = _workspace(tmp_path)
    result = _render(source, ws, tmp_path / "out", "pop")
    assert result["status"] == "success", result
    rendered = result["data"]["rendered"]
    assert len(rendered) == 2 and all(item["captions"] for item in rendered)
    assert [probe_media(item["output_path"]).duration_seconds for item in rendered] == pytest.approx([2.5, 1.5], abs=0.3)
    assert all(item["height"] > item["width"] for item in rendered)


def test_09_captions_are_in_the_picture(tmp_path):
    PIL = pytest.importorskip("PIL.Image")
    import subprocess

    ws, source, _ = _workspace(tmp_path)
    plain = _render(source, ws, tmp_path / "plain")["data"]["rendered"][0]["output_path"]
    captioned = _render(source, ws, tmp_path / "captioned", "pop")["data"]["rendered"][0]["output_path"]
    frames = []
    for index, path in enumerate((plain, captioned)):
        frame = tmp_path / f"frame{index}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.6", "-i", path, "-frames:v", "1", str(frame)],
                       check=True, capture_output=True, timeout=60)
        with PIL.open(frame) as image:
            frames.append(image.convert("L").copy())
    from PIL import ImageChops, ImageStat

    difference = ImageChops.difference(frames[0], frames[1])
    assert ImageStat.Stat(difference).mean[0] > 0.5


def test_10_plain_render_still_works(tmp_path):
    ws, source, _ = _workspace(tmp_path)
    result = _render(source, ws, tmp_path / "out")
    assert result["status"] == "success", result
    assert len(result["data"]["rendered"]) == 2
    assert "caption_preset" not in result["data"]
