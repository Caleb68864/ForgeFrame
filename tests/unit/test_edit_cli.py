"""CLI coverage for filler-cut and captions commands."""
from __future__ import annotations

import json

import click
from click.testing import CliRunner

from workshop_video_brain.app.edit_cli import register_commands


def _group() -> click.Group:
    group = click.Group()
    register_commands(group)
    return group


def test_01_commands_listed():
    runner = CliRunner()
    group = _group()
    help_result = runner.invoke(group, ["--help"])
    assert "filler-cut" in help_result.output
    assert "captions" in help_result.output
    filler_help = runner.invoke(group, ["filler-cut", "--help"])
    for option in (
        "--dry-run", "--output", "--output-dir", "--overwrite", "--keep-fillers", "--keep-retakes",
        "--pause", "--min-retake-words", "--extra-filler", "--json",
    ):
        assert option in filler_help.output
    caption_help = runner.invoke(group, ["captions", "--help"])
    for option in ("--preset", "--ass-only", "--start", "--end", "--output", "--output-dir", "--overwrite", "--json"):
        assert option in caption_help.output


def test_02_filler_cut_dry_run_passes_arguments(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_cut_fillers as bundle

    seen = {}

    def fake(source, transcript, **kwargs):
        seen.update(kwargs)
        return {"status": "success", "data": {"dry_run": True, "cuts": [], "cut_count": 0}}

    monkeypatch.setattr(bundle, "media_cut_fillers", fake)
    result = CliRunner().invoke(
        _group(),
        ["filler-cut", "source.mp4", "words.json", "--dry-run", "--pause", "0.3",
         "--extra-filler", "basically", "--extra-filler", "actually"],
    )
    assert result.exit_code == 0, result.output
    assert seen["dry_run"] is True
    assert seen["pause_seconds"] == 0.3
    assert seen["extra_fillers"] == '["basically", "actually"]'


def test_03_filler_cut_dry_run_output(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_cut_fillers as bundle

    response = {
        "status": "success",
        "data": {
            "cuts": [
                {"start": 1.0, "end": 1.4, "reason": "filler", "text": "um"},
                {"start": 4.25, "end": 5.0, "reason": "retake", "text": "try again"},
            ],
            "cut_count": 2,
            "removed_seconds": 1.15,
            "source_duration": 10.0,
        },
    }
    monkeypatch.setattr(bundle, "media_cut_fillers", lambda *args, **kwargs: response)
    result = CliRunner().invoke(_group(), ["filler-cut", "s.mp4", "t.json", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert "Planned 2 cuts, removing 1.15s of 10.00s" in result.output
    assert '1.00-1.40  filler  "um"' in result.output
    assert '4.25-5.00  retake  "try again"' in result.output


def test_04_filler_cut_json(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_cut_fillers as bundle

    response = {"status": "success", "data": {"dry_run": True, "cut_count": 0, "cuts": []}}
    monkeypatch.setattr(bundle, "media_cut_fillers", lambda *args, **kwargs: response)
    result = CliRunner().invoke(_group(), ["filler-cut", "s.mp4", "t.json", "--dry-run", "--json"])
    assert result.exit_code == 0
    assert json.loads(result.output) == response


def test_05_filler_cut_error_exit(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_cut_fillers as bundle

    monkeypatch.setattr(
        bundle,
        "media_cut_fillers",
        lambda *args, **kwargs: {"status": "error", "message": "bad transcript", "error_type": "invalid_input"},
    )
    result = CliRunner().invoke(_group(), ["filler-cut", "s.mp4", "t.json"])
    assert result.exit_code == 1
    assert "Error: bad transcript" in result.stderr


def test_06_captions_arguments(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_captions as bundle

    seen = {}

    def fake(source, transcript, **kwargs):
        seen.update(kwargs)
        return {"status": "success", "data": {"ass_path": "out.ass", "word_count": 3}}

    monkeypatch.setattr(bundle, "media_captions", fake)
    result = CliRunner().invoke(
        _group(), ["captions", "s.mp4", "t.json", "--preset", "classic", "--ass-only", "--start", "1", "--end", "3"],
    )
    assert result.exit_code == 0, result.output
    assert seen["preset"] == "classic"
    assert seen["output"] == "file"
    assert seen["start_seconds"] == 1.0
    assert seen["end_seconds"] == 3.0


def test_07_captions_summary_and_bad_preset(monkeypatch):
    from workshop_video_brain.edit_mcp.server.bundles import media_captions as bundle

    monkeypatch.setattr(
        bundle,
        "media_captions",
        lambda *args, **kwargs: {
            "status": "success", "data": {"output_path": "render.mp4", "word_count": 3, "preset": "classic"}
        },
    )
    runner = CliRunner()
    result = runner.invoke(_group(), ["captions", "s.mp4", "t.json", "--preset", "classic"])
    assert result.exit_code == 0, result.output
    assert "Wrote render.mp4" in result.output
    assert "3 words" in result.output
    bad = runner.invoke(_group(), ["captions", "s.mp4", "t.json", "--preset", "neon"])
    assert bad.exit_code == 2


def test_08_wvb_main_still_imports():
    from workshop_video_brain.app.cli import main

    result = CliRunner().invoke(main, ["capabilities", "--markdown"])
    assert result.exit_code == 0, result.output
