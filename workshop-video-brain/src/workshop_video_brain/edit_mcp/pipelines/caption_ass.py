"""Generate pure ASS documents for word-timed social captions."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Iterable

from workshop_video_brain.edit_mcp.pipelines.subtitle_track import ass_timestamp, hex_to_ass_color


@dataclass(frozen=True, slots=True)
class CaptionWord:
    """A word and its start/end time in seconds."""

    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class CaptionPreset:
    """Visual and timing settings for a caption style."""

    name: str
    mode: str
    size_frac: float
    base_hex: str
    highlight_hex: str
    outline: int
    upper: bool
    margin_v_frac: float
    max_words: int


PRESETS: dict[str, CaptionPreset] = {
    "classic": CaptionPreset("Classic", "fill", 0.045, "#FFFFFF", "#FFD60A", 4, False, 0.22, 4),
    "sweep": CaptionPreset("Sweep", "sweep", 0.045, "#FFFFFF", "#00E5FF", 4, False, 0.22, 3),
    "pop": CaptionPreset("Pop", "pop", 0.06, "#FFFFFF", "#FFD60A", 6, True, 0.30, 3),
}
DEFAULT_PRESET = "pop"

_STYLE_FORMAT = (
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
    "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
    "MarginR, MarginV, Encoding"
)
_EVENT_FORMAT = "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"


def get_preset(name: str) -> CaptionPreset:
    """Return a preset by its case-insensitive key or display name."""
    key = str(name).replace(" ", "").lower()
    if key in PRESETS:
        return PRESETS[key]
    raise ValueError(f"unknown caption preset {name!r}; use one of classic, pop, sweep")


def _finite(value: object, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} must be finite")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be finite") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite")
    return result


def shift_words(words: Iterable[object], start: float, end: float = 0.0) -> list[CaptionWord]:
    """Clip overlapping words to a window and move its origin to zero."""
    start = _finite(start, "start")
    end = _finite(end, "end")
    if start < 0 or end < 0 or (end != 0 and end <= start):
        raise ValueError("start and end must be non-negative, with end greater than start")
    result = []
    for word in words:
        ws, we = _finite(word.start, "word start"), _finite(word.end, "word end")
        if ws >= (end if end else math.inf) or we <= start:
            continue
        left, right = max(ws, start), min(we, end) if end else we
        if right > left:
            result.append(CaptionWord(str(word.text), round(left - start, 10), round(right - start, 10)))
    return result


def group_words(words: Iterable[object], max_words: int, max_gap: float = 0.8) -> list[list[object]]:
    """Split words at size limits, long pauses, and sentence endings."""
    if isinstance(max_words, bool) or max_words < 1:
        raise ValueError("max_words must be at least 1")
    gap_limit = _finite(max_gap, "max_gap")
    if gap_limit < 0:
        raise ValueError("max_gap must be non-negative")
    groups: list[list[object]] = []
    current: list[object] = []
    for word in words:
        if current and (len(current) >= max_words or word.start - current[-1].end > gap_limit
                        or str(current[-1].text).rstrip().endswith((".", "?", "!"))):
            groups.append(current)
            current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


def _clean_text(text: object, upper: bool) -> str:
    cleaned = re.sub(r"\s+", " ", str(text).replace("{", "").replace("}", "").replace("\\", "")).strip()
    return cleaned.upper() if upper else cleaned


def _dialogue(start: float, end: float, style: str, text: str) -> str:
    return f"Dialogue: 0,{ass_timestamp(start)},{ass_timestamp(end)},{style},,0,0,0,,{text}"


def words_to_ass(words: Iterable[object], preset: str = DEFAULT_PRESET, width: int = 1080, height: int = 1920) -> str:
    """Render word timings to a complete ASS subtitle document."""
    selected = get_preset(preset)
    if isinstance(width, bool) or isinstance(height, bool) or width < 1 or height < 1:
        raise ValueError("width and height must be at least 1")
    cleaned: list[CaptionWord] = []
    for word in words:
        text = _clean_text(word.text, selected.upper)
        if not text:
            continue
        start, end = _finite(word.start, "word start"), _finite(word.end, "word end")
        if end <= start:
            raise ValueError("word end must be greater than word start")
        cleaned.append(CaptionWord(text, start, end))
    primary = hex_to_ass_color(selected.highlight_hex if selected.mode != "pop" else selected.base_hex)
    secondary = hex_to_ass_color(selected.base_hex)
    style = (
        f"Style: {selected.name},DejaVu Sans,{round(selected.size_frac * height)},{primary},{secondary},"
        f"&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{selected.outline},0,2,60,60,"
        f"{round(selected.margin_v_frac * height)},1"
    )
    lines = ["[Script Info]", "; Generated by ForgeFrame word captions", "ScriptType: v4.00+", "WrapStyle: 0",
             "ScaledBorderAndShadow: yes", f"PlayResX: {width}", f"PlayResY: {height}", "", "[V4+ Styles]",
             _STYLE_FORMAT, style, "", "[Events]", _EVENT_FORMAT]
    for group in group_words(cleaned, selected.max_words):
        if selected.mode in ("fill", "sweep"):
            tag = r"\k" if selected.mode == "fill" else r"\kf"
            chunks = []
            for index, word in enumerate(group):
                next_start = group[index + 1].start if index + 1 < len(group) else word.end
                chunks.append("{" + tag + str(round((next_start - word.start) * 100)) + "}" + word.text)
            text = " ".join(chunks)
            lines.append(_dialogue(group[0].start, group[-1].end, selected.name, text))
        else:
            plain = [word.text for word in group]
            for index, word in enumerate(group):
                stop = group[index + 1].start if index + 1 < len(group) else word.end
                if round(stop * 100) <= round(word.start * 100):
                    continue
                highlight = "{\\1c&H" + hex_to_ass_color(selected.highlight_hex)[-6:] + "&\\fscx115\\fscy115}" + word.text + r"{\r}"
                rendered = " ".join(highlight if i == index else value for i, value in enumerate(plain))
                lines.append(_dialogue(word.start, stop, selected.name, rendered))
    return "\n".join(lines) + "\n"
