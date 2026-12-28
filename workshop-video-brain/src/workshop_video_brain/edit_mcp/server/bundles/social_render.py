"""``media_render_social_clips``: turn a social_generate_package manifest into reframed video files."""
from __future__ import annotations

import json
from pathlib import Path

from workshop_video_brain.server import mcp
from workshop_video_brain.edit_mcp.server.bundles._media_shell import source_path
from workshop_video_brain.edit_mcp.server.errors import (
    bad_json_param,
    err,
    invalid_index,
    invalid_input,
    missing_file,
    tool_guard,
)
from workshop_video_brain.edit_mcp.server.tools_helpers import _ok
from workshop_video_brain.edit_mcp.pipelines.social_source import infer_source
from workshop_video_brain.edit_mcp.pipelines.social_captions import safe_clip_id


@mcp.tool()
@tool_guard
def media_render_social_clips(source: str = "", manifest_path: str = "", output_dir: str = "", aspect: str = "",
                              mode: str = "smart", clip_indices: str = "", height: int = 0,
                              overwrite: bool = False, workspace_path: str = "", caption_preset: str = "") -> dict:
    """Cut and reframe every clip in ``reports/social/clips_manifest.json``.

    ``source`` is optional. When omitted, an existing file named by manifest clips
    is used if all such files agree; otherwise the sole video directly in
    ``<workspace>/media/raw`` is used. ``workspace_path`` supplies the workspace
    when ``manifest_path`` is omitted. ``aspect`` "" uses each
    clip's ``aspect_ratio``; ``mode`` as in ``media_reframe``; ``clip_indices``
    an optional JSON list. Clips starting past the end are ``skipped``; a clip
    that fails is listed under ``failed`` and the rest still render.
    ``caption_preset`` optionally burns word captions from workspace transcripts.
    """
    from workshop_video_brain.edit_mcp.adapters.ffmpeg.probe import probe_media
    import os
    import tempfile
    from workshop_video_brain.edit_mcp.pipelines import caption_ass, caption_burn, social_captions
    from workshop_video_brain.edit_mcp.pipelines.media_files import output_summary, resolve_output
    from workshop_video_brain.edit_mcp.pipelines.reframe import reframe_file
    from workshop_video_brain.edit_mcp.server.bundles._pipeline_errors import cleanup_partial_output

    if not manifest_path:
        if workspace_path:
            manifest_path = str(Path(workspace_path) / "reports" / "social" / "clips_manifest.json")
        else:
            return invalid_input("manifest_path or workspace_path is required",
                                 "Pass manifest_path or workspace_path.")
    manifest = Path(manifest_path)
    if not manifest.is_file():
        return missing_file(str(manifest), "manifest")
    try:
        clips = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return bad_json_param("manifest_path", "a clips_manifest.json list", str(manifest))
    if not isinstance(clips, list):
        return invalid_input("The manifest must be a JSON list of clips", "Point at reports/social/clips_manifest.json.")
    source_inferred = not bool(source)
    if source_inferred:
        try:
            src = infer_source(manifest, clips)
        except ValueError as exc:
            return invalid_input(str(exc), "Pass source=<the video the transcript came from>.")
    else:
        src = source_path(source)
        if isinstance(src, dict):
            return src
    words = None
    caption_workspace = None
    if caption_preset:
        try:
            caption_ass.get_preset(caption_preset)
        except ValueError as exc:
            return invalid_input(str(exc), "Use one of the available caption presets.")
        from workshop_video_brain.edit_mcp.pipelines.social_source import workspace_for_manifest
        caption_workspace = Path(workspace_path) if workspace_path else workspace_for_manifest(manifest)
        if caption_workspace is None:
            return invalid_input("captions need a workspace with transcripts; pass workspace_path",
                                 "Pass workspace_path or use a manifest under reports/social/.")
        try:
            words = social_captions.workspace_words(caption_workspace, source=src)
        except ValueError as exc:
            return invalid_input(str(exc), "Add a transcript matching the rendered source file.")
        if not words:
            return invalid_input(f"no word-timed transcript found under {caption_workspace}/transcripts",
                                 "Add a word-timed transcript to the workspace transcripts folder.")
    indices = list(range(len(clips)))
    if clip_indices:
        try:
            indices = json.loads(clip_indices)
        except json.JSONDecodeError:
            return bad_json_param("clip_indices", "[0, 2]", clip_indices)
        bad = [i for i in indices if not isinstance(i, int) or not 0 <= i < len(clips)]
        if bad:
            return invalid_index("clip", bad[0], f"0-{len(clips) - 1}" if clips else "none")
    total = probe_media(src).duration_seconds or 0.0
    folder = output_dir or str(manifest.parent)
    rendered, skipped, failed = [], [], []
    for i in indices:
        clip = clips[i]
        start, end = float(clip.get("start_seconds", 0)), float(clip.get("end_seconds", 0))
        clip_id = str(clip.get("clip_id") or f"clip_{i + 1}")
        if total and start >= total:
            skipped.append({"index": i, "clip_id": clip_id, "reason": f"starts at {start:.2f}s, past the end ({total:.2f}s)"})
            continue
        if end <= start:
            skipped.append({"index": i, "clip_id": clip_id, "reason": "end is not after start"})
            continue
        out = None
        try:
            out = resolve_output(src, str(Path(folder) / f"{safe_clip_id(clip_id, i + 1)}_{src.stem}.mp4"), overwrite=overwrite)
            done = reframe_file(src, out, aspect or clip.get("aspect_ratio") or "9:16", mode,
                                height=height, start=start, duration=end - start)
            if not done["result"].success:
                raise RuntimeError(done["result"].stderr_tail or "ffmpeg failed")
            record = {**output_summary(out), "index": i, "clip_id": clip_id, "title": clip.get("title", ""),
                      "focus_x": done["focus_x"]}
            if caption_preset:
                asset = probe_media(out)
                ass_text = caption_burn.captions_ass_for_clip(words, caption_preset, asset.width, asset.height,
                                                              start, end)
                if any(line.startswith("Dialogue:") for line in ass_text.splitlines()):
                    with tempfile.TemporaryDirectory(prefix="wvb-social-captions-") as temp_dir:
                        ass_path = Path(temp_dir) / "captions.ass"
                        ass_path.write_text(ass_text, encoding="utf-8")
                        tmp_out = out.with_name(f"{out.stem}.captioned.tmp{out.suffix}")
                        try:
                            burn_result = caption_burn.burn_captions(out, ass_path, tmp_out)
                            if burn_result.success:
                                os.replace(tmp_out, out)
                                record.update(output_summary(out))
                                record["captions"] = True
                            else:
                                error = burn_result.stderr_tail or "caption burn failed"
                                tmp_out.unlink(missing_ok=True)
                                record["captions"] = False
                                record["caption_error"] = error[:200]
                        except Exception as exc:
                            tmp_out.unlink(missing_ok=True)
                            record["captions"] = False
                            record["caption_error"] = str(exc)[:200]
                else:
                    record["captions"] = False
            rendered.append(record)
        except (ValueError, RuntimeError) as exc:
            cleanup_partial_output(out)
            failed.append({"index": i, "clip_id": clip_id, "error": str(exc)[:300]})
    if failed and not rendered and not skipped:
        return err(f"Every clip failed to render ({len(failed)})", suggestion="See 'failed' for each clip's reason.",
                   error_type="operation_failed", failed=failed)
    result = {"rendered": rendered, "skipped": skipped, "failed": failed,
              "source": str(src), "source_inferred": source_inferred}
    if caption_preset:
        result["caption_preset"] = caption_preset
    return _ok(result)
