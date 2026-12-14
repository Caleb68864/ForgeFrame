"""Infer a social clip manifest's source video when its files identify one."""
from __future__ import annotations

from pathlib import Path

VIDEO_EXTENSIONS = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mts", ".m2ts")


def workspace_for_manifest(manifest: Path) -> Path | None:
    """Return the workspace root for a reports/social manifest path."""
    if manifest.parent.name == "social" and manifest.parent.parent.name == "reports":
        return manifest.parent.parent.parent
    return None


def infer_source(manifest: Path, clips: list) -> Path:
    """Find a uniquely named source file or the sole video in the workspace raw folder."""
    named: set[Path] = set()
    for clip in clips:
        if not isinstance(clip, dict):
            continue
        value = clip.get("source_video")
        if isinstance(value, str) and value:
            candidate = Path(value).expanduser()
            if not candidate.is_absolute():
                workspace = workspace_for_manifest(manifest)
                workspace_candidate = workspace / candidate if workspace is not None else None
                if workspace_candidate is not None and workspace_candidate.is_file():
                    candidate = workspace_candidate
            if candidate.is_file():
                named.add(candidate.resolve())
    if len(named) == 1:
        return next(iter(named))
    if len(named) > 1:
        raise _inference_error("The manifest names more than one source file")

    workspace = workspace_for_manifest(manifest)
    if workspace is None:
        raise _inference_error("Cannot tell where the manifest's workspace is")
    raw = workspace / "media" / "raw"
    candidates = sorted(
        (path for path in raw.iterdir() if path.is_file() and not path.name.startswith(".")
         and path.suffix.lower() in VIDEO_EXTENSIONS),
        key=lambda path: path.name.lower(),
    ) if raw.is_dir() else []
    if len(candidates) == 1:
        return candidates[0].resolve()
    if not candidates:
        raise _inference_error(f"No video found in {raw}")
    names = ", ".join(path.name for path in candidates[:5])
    if len(candidates) > 5:
        names += ", ..."
    raise _inference_error(f"{len(candidates)} videos in {raw} ({names}); the manifest times cannot say which")


def _inference_error(message: str) -> ValueError:
    return ValueError(f"{message}. Pass source=<video file>.")
