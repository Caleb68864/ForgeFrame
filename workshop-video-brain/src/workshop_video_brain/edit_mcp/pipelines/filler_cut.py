"""Plan filler and repeated-take cuts from word timestamps."""
from __future__ import annotations

import math
import string
from dataclasses import dataclass

DEFAULT_FILLERS: frozenset[str] = frozenset({"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "hmm", "mm", "mmm"})


@dataclass(frozen=True, slots=True)
class TimedWord:
    text: str
    start: float
    end: float


@dataclass(frozen=True, slots=True)
class Cut:
    start: float
    end: float
    reason: str
    word_indices: tuple[int, ...]
    text: str


def _normalise(text: str) -> str:
    return text.strip(string.punctuation + "…— ").lower()


def _finite_number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def plan_cuts(
    words: list[TimedWord], duration: float, *, fillers: bool = True, retakes: bool = True,
    extra_fillers: tuple[str, ...] = (), pause_seconds: float = 0.2, min_retake_words: int = 3,
    retake_window_seconds: float = 20.0, min_retake_gap: float = 0.3, like_gap: float = 0.2,
) -> list[Cut]:
    """Return cut intervals for filler words and earlier takes."""
    duration = _finite_number(duration, "duration")
    pause_seconds = _finite_number(pause_seconds, "pause_seconds")
    retake_window_seconds = _finite_number(retake_window_seconds, "retake_window_seconds")
    min_retake_gap = _finite_number(min_retake_gap, "min_retake_gap")
    like_gap = _finite_number(like_gap, "like_gap")
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if not 0 <= pause_seconds <= 2:
        raise ValueError("pause_seconds must be in [0, 2]")
    if isinstance(min_retake_words, bool) or not isinstance(min_retake_words, int) or not 2 <= min_retake_words <= 10:
        raise ValueError("min_retake_words must be in [2, 10]")
    for value, name in (
        (retake_window_seconds, "retake_window_seconds"),
        (min_retake_gap, "min_retake_gap"),
        (like_gap, "like_gap"),
    ):
        if value < 0:
            raise ValueError(f"{name} must be >= 0")
    if not isinstance(words, list):
        raise ValueError("words must be a list")
    previous_start = -math.inf
    for word in words:
        if not isinstance(word, TimedWord) or not isinstance(word.text, str):
            raise ValueError("words must contain TimedWord values with text")
        start = _finite_number(word.start, "word.start")
        end = _finite_number(word.end, "word.end")
        if start < 0 or start >= end or start < previous_start:
            raise ValueError("words must be sorted by start with 0 <= start < end")
        previous_start = start
    if not words:
        return []

    norms = [_normalise(word.text) for word in words]
    deleted: dict[int, str] = {}
    extra = {_normalise(word) for word in extra_fillers}
    if fillers:
        for i, norm in enumerate(norms):
            if norm and (norm in DEFAULT_FILLERS or norm in extra):
                deleted[i] = "filler"
            elif norm == "like":
                before = i == 0 or words[i].start - words[i - 1].end >= like_gap
                after = i == len(words) - 1 or words[i + 1].start - words[i].end >= like_gap
                if before and after:
                    deleted[i] = "filler"

    if retakes:
        survivors = [i for i in range(len(words)) if i not in deleted]
        p = 0
        while p < len(survivors):
            found = None
            for q in range(p + 1, len(survivors)):
                left, right = p, q
                common = 0
                while (
                    right < len(survivors)
                    and norms[survivors[left]] == norms[survivors[right]]
                    and norms[survivors[left]]
                ):
                    common += 1
                    left += 1
                    right += 1
                qi = survivors[q]
                gap = words[qi].start - words[survivors[q - 1]].end
                within_window = words[qi].start - words[survivors[p]].start <= retake_window_seconds
                if common >= min_retake_words and gap >= min_retake_gap and within_window:
                    found = q
                    break
            if found is None:
                p += 1
            else:
                for pos in range(p, found):
                    deleted[survivors[pos]] = "retake"
                p = found

    cuts: list[Cut] = []
    indices = sorted(deleted)
    pos = 0
    while pos < len(indices):
        end_pos = pos
        while end_pos + 1 < len(indices) and indices[end_pos + 1] == indices[end_pos] + 1:
            end_pos += 1
        run = tuple(indices[pos:end_pos + 1])
        before_i, after_i = run[0] - 1, run[-1] + 1
        start = words[before_i].end + pause_seconds / 2 if before_i >= 0 else 0.0
        end = words[after_i].start - pause_seconds / 2 if after_i < len(words) else duration
        start, end = round(start, 3), round(end, 3)
        if end - start >= 0.05:
            start = max(0.0, min(duration, start))
            end = max(0.0, min(duration, end))
            kinds = {deleted[i] for i in run}
            reason = next(iter(kinds)) if len(kinds) == 1 else "filler+retake"
            cuts.append(Cut(start, end, reason, run, " ".join(words[i].text for i in run)))
        pos = end_pos + 1
    return _merge_cuts(cuts)


def _merge_cuts(cuts: list[Cut]) -> list[Cut]:
    """Merge touching intervals while retaining their deletion metadata."""
    merged: list[Cut] = []
    for cut in sorted(cuts, key=lambda item: item.start):
        if merged and cut.start <= merged[-1].end:
            prior = merged[-1]
            idx = tuple(sorted(set(prior.word_indices + cut.word_indices)))
            reason = prior.reason if prior.reason == cut.reason else "filler+retake"
            merged[-1] = Cut(prior.start, max(prior.end, cut.end), reason, idx, f"{prior.text} {cut.text}".strip())
        else:
            merged.append(cut)
    return merged


def keep_ranges(cuts: list[Cut], duration: float, min_keep: float = 0.1) -> list[tuple[float, float]]:
    """Return the complement of cut intervals over the media duration."""
    duration = _finite_number(duration, "duration")
    min_keep = _finite_number(min_keep, "min_keep")
    if duration <= 0:
        raise ValueError("duration must be > 0")
    if min_keep < 0:
        raise ValueError("min_keep must be >= 0")
    ranges: list[tuple[float, float]] = []
    cursor = 0.0
    for cut in sorted(cuts, key=lambda item: item.start):
        start = max(0.0, min(duration, _finite_number(cut.start, "cut.start")))
        end = max(0.0, min(duration, _finite_number(cut.end, "cut.end")))
        if end <= cursor:
            continue
        if start > cursor and start - cursor >= min_keep and round(start, 3) > round(cursor, 3):
            ranges.append((round(cursor, 3), round(start, 3)))
        cursor = max(cursor, end)
    if duration - cursor >= min_keep and round(duration, 3) > round(cursor, 3):
        ranges.append((round(cursor, 3), round(duration, 3)))
    return ranges
