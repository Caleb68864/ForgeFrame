"""Write clip-relative ASS caption files for social packages."""
from __future__ import annotations

import json
import re
from pathlib import Path

from workshop_video_brain.core.models.transcript import Transcript
from workshop_video_brain.edit_mcp.pipelines.caption_ass import (
    CaptionWord,
    get_preset,
    shift_words,
    words_to_ass,
)
from workshop_video_brain.core.utils.paths import safe_filename
from workshop_video_brain.edit_mcp.pipelines.social_source import infer_source
from workshop_video_brain.workspace.safe_write import atomic_write_text


def workspace_words(workspace_root: Path, source: Path | None = None) -> list[CaptionWord]:
    """Collect valid word timings, optionally limited to a source recording."""
    words: list[CaptionWord] = []
    transcript_paths = sorted((Path(workspace_root) / "transcripts").glob("*_transcript.json"))
    if source is not None and len(transcript_paths) > 1:
        stem = Path(source).stem
        wanted = {f"{stem}_transcript.json", f"{safe_filename(stem)}_transcript.json"}
        matching_paths = [path for path in transcript_paths if path.name in wanted]
        if not matching_paths:
            names = ", ".join(path.name for path in transcript_paths)
            raise ValueError(f"transcripts exist ({names}), but captions need one matching transcript for {Path(source).name}")
        transcript_paths = matching_paths
    for path in transcript_paths:
        try:
            transcript = Transcript.from_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for segment in transcript.segments:
            for word in segment.words:
                if word.end > word.start:
                    words.append(CaptionWord(word.word, word.start, word.end))
    return words


def _readable(path: Path) -> bool:
    try:
        Transcript.from_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return True


def safe_clip_id(value: object, index: int) -> str:
    """Return a filename-safe clip id with a stable fallback."""
    candidate = str(value) if value is not None else ""
    safe = re.sub(r"[^A-Za-z0-9_-]", "", candidate)
    return safe or f"clip_{index}"


def write_clip_captions(
    workspace_root: Path,
    clips: list[dict],
    preset: str,
    width: int = 1080,
    height: int = 1920,
    source: Path | None = None,
) -> list[dict]:
    """Write ASS files containing words shifted to each clip's zero time.

    Clip times are positions in one recording, so *source* names the recording
    whose transcript is used. With several transcripts and no *source* the
    words of different recordings would overlap on one timeline; that raises
    ``ValueError`` instead of merging them.
    """
    get_preset(preset)
    root = Path(workspace_root)
    if source is None:
        found = sorted(path.name for path in (root / "transcripts").glob("*_transcript.json")
                       if _readable(path))
        if len(found) > 1:
            raise ValueError(
                f"transcripts exist ({', '.join(found)}), but captions need to know which recording the clips "
                "come from; set source_video on the clips to one video file, or keep a single video in media/raw/"
            )
    words = workspace_words(root, source=source)
    output_dir = root / "reports" / "social"
    records: list[dict] = []
    for index, clip in enumerate(clips, start=1):
        clip_id = safe_clip_id(clip.get("clip_id"), index)
        start = clip["start_seconds"]
        end = clip["end_seconds"]
        shifted = shift_words(words, start, end)
        if not shifted:
            continue
        clip_width, clip_height = width, height
        if clip.get("aspect_ratio") == "16:9":
            clip_width, clip_height = 1920, 1080
        elif clip.get("aspect_ratio") == "1:1":
            clip_width = clip_height = 1080
        output_path = output_dir / f"{clip_id}.ass"
        atomic_write_text(output_path, words_to_ass(shifted, preset, clip_width, clip_height))
        records.append({
            "index": index - 1,
            "clip_id": clip.get("clip_id") or clip_id,
            "caption_file": output_path.relative_to(root).as_posix(),
            "word_count": len(shifted),
        })
    return records


def add_caption_files(workspace_root: Path, preset: str) -> dict:
    """Add generated caption paths to the social clips manifest."""
    get_preset(preset)
    root = Path(workspace_root)
    manifest_path = root / "reports" / "social" / "clips_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError("clips manifest is missing") from exc
    if not isinstance(manifest, list):
        raise ValueError("clips manifest must be a list")
    if any(not isinstance(clip, dict) for clip in manifest):
        raise ValueError("clips manifest entries must be objects")

    try:
        source = infer_source(manifest_path, manifest)
    except ValueError:
        source = None  # several candidates: write_clip_captions refuses only if transcripts are ambiguous too
    try:
        records = write_clip_captions(root, manifest, preset, source=source)
        warning = None
    except ValueError as exc:
        # The package's clip times come from every transcript, so with several
        # recordings no single one fits: write no captions rather than wrong ones.
        records, warning = [], str(exc)
    records_by_index = {record["index"]: record for record in records}
    for index, clip in enumerate(manifest):
        clip.pop("caption_file", None)
        if record := records_by_index.get(index):
            clip["caption_file"] = record["caption_file"]
    atomic_write_text(manifest_path, json.dumps(manifest, indent=2))
    return {
        "caption_preset": preset,
        **({"caption_warning": warning} if warning else {}),
        "caption_files": records,
        "clips_without_words": [
            clip.get("clip_id") or f"clip_{index + 1}"
            for index, clip in enumerate(manifest)
            if index not in records_by_index
        ],
    }
