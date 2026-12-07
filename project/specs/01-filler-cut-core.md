# Spec 01 — Filler-word and retake cut list (pure function)

Task: G01
Depends: none
Verify: tests/unit/test_filler_cut.py
Requires: workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut.py tests/unit/test_filler_cut.py

## Goal

Given word timestamps, decide which words to cut (filler words, and false starts or
repeated takes where the **last** take is kept) and return a cut list plus the keep ranges.
Pure: standard library only, no I/O, no ffmpeg. Spec 02 wraps it in a tool.

## Read

- `edit_mcp/pipelines/text_edit.py` (the existing `FILLERS` set, `Word`, `keep_ranges`): this
  module does **not** import it and does not change it; it is the model for the style.
  All paths under `workshop-video-brain/src/workshop_video_brain/`.
- `tests/unit/test_text_edit.py` for test style.

## Allowed files

- `workshop-video-brain/src/workshop_video_brain/edit_mcp/pipelines/filler_cut.py` (new)
- `tests/unit/test_filler_cut.py` (new)
- `project/specs/reports/01.md`

Must not change: `text_edit.py`, `silence_cut.py`, anything else.

## Binding names (also in README.md)

```python
DEFAULT_FILLERS: frozenset[str] = frozenset({"um", "umm", "uh", "uhh", "uhm", "er", "erm", "ah", "hmm", "mm", "mmm"})
@dataclass(frozen=True, slots=True)
class TimedWord: text: str; start: float; end: float
@dataclass(frozen=True, slots=True)
class Cut: start: float; end: float; reason: str; word_indices: tuple[int, ...]; text: str
def plan_cuts(words: list[TimedWord], duration: float, *, fillers: bool = True, retakes: bool = True,
              extra_fillers: tuple[str, ...] = (), pause_seconds: float = 0.2, min_retake_words: int = 3,
              retake_window_seconds: float = 20.0, min_retake_gap: float = 0.3, like_gap: float = 0.2) -> list[Cut]
def keep_ranges(cuts: list[Cut], duration: float, min_keep: float = 0.1) -> list[tuple[float, float]]
```

## Behaviour

Validation (`ValueError` naming the value): `duration` must be finite and > 0; `pause_seconds`
in `[0, 2]`; `min_retake_words` in `[2, 10]`; `retake_window_seconds`, `min_retake_gap`,
`like_gap` finite and >= 0; no `bool` or NaN numbers. Words must be sorted by `start`, each with
finite `0 <= start < end`; otherwise `ValueError`. Empty `words` returns `[]`. Normalise a word
for matching with `text.strip(string.punctuation + "…— ").lower()`; a word that
normalises to `""` is never deleted and never matches.

Step 1, fillers (only when `fillers=True`). Word index `i` is deleted as a filler when its
normalised text is in `DEFAULT_FILLERS` or in `extra_fillers` (normalised the same way), **or** it
is `"like"` and is isolated: the pause before it (`start - previous.end`) is `>= like_gap` and
the pause after it (`next.start - end`) is `>= like_gap`; a missing neighbour (first or last
word) counts as a pause. `"like"` inside running speech ("I like the zipper") is kept.

Step 2, retakes (only when `retakes=True`). Work on the words **not** deleted in step 1 (call them
the survivors, in order, keeping their original indices). Scan survivors left to right with
position `p`. For each `p`, find the smallest later survivor position `q > p` such that all of:
the longest common prefix of the normalised texts from `p` and from `q` is
`>= min_retake_words`; the pause before `q` (`survivor[q].start - survivor[q-1].end`) is
`>= min_retake_gap`; and `survivor[q].start - survivor[p].start <= retake_window_seconds`.
If found, delete survivors `p .. q-1` (the earlier take, including any extra words after the
matching prefix) and continue the scan at `q`, so with three takes only the last survives.
If none is found, move to `p + 1`.

Step 3, cuts. Group deleted indices into runs of consecutive original indices. Each run becomes
one `Cut`: `word_indices` = the run, `text` = the run's words joined by one space, `reason` =
`"filler"` if every word in the run was deleted by step 1, `"retake"` if every one by step 2, else
`"filler+retake"`. Let `A` be the word before the run and `B` the word after it (either may be
missing). The cut interval is `start = A.end + pause_seconds / 2` (or `0.0` with no `A`) and
`end = B.start - pause_seconds / 2` (or `duration` with no `B`). Round both to 3 decimals. Drop
the cut if `end - start < 0.05` (the gap is already no longer than the pause). Clamp to
`[0, duration]`. Result sorted by start, no overlaps (merge any that touch).
So the pause that remains where a cut sits between two kept words is exactly `pause_seconds`.

`keep_ranges(cuts, duration, min_keep)` returns the complement of the cuts over `[0, duration]`,
as `(start, end)` pairs rounded to 3 decimals, dropping ranges shorter than `min_keep`.

## Worked examples (checked by hand; use as test fixtures)

Fixture A, filler `um` (duration 3.5, defaults):

| i | text | start | end |
|---|---|---|---|
| 0 | so | 0.00 | 0.30 |
| 1 | um | 0.50 | 0.80 |
| 2 | today | 1.40 | 1.80 |
| 3 | I | 1.85 | 1.95 |
| 4 | like | 2.00 | 2.30 |
| 5 | the | 2.35 | 2.50 |
| 6 | zipper | 2.55 | 3.00 |

`plan_cuts` returns exactly one cut: `Cut(start=0.4, end=1.3, reason="filler", word_indices=(1,),
text="um")`. `like` (index 4) is kept: pauses before and after are 0.05. `keep_ranges(cuts, 3.5)` is
`[(0.0, 0.4), (1.3, 3.5)]`.

Fixture B, isolated `like` (duration 3.0): `so` 0.0-0.3, `like` 0.9-1.1, `the` 1.7-1.9,
`zipper` 1.95-2.4. Result: one cut `(0.4, 1.6)`, reason `"filler"`, indices `(1,)`.

Fixture C, retake (duration 4.0): `so` 0.0-0.2, `today` 0.25-0.6, `I` 0.65-0.75, `want` 0.8-1.0,
`so` 2.0-2.2, `today` 2.25-2.6, `I` 2.65-2.75, `want` 2.8-3.0, `to` 3.05-3.2, `show` 3.25-3.6.
Result: one cut `(0.0, 1.9)`, reason `"retake"`, indices `(0, 1, 2, 3)`, text `"so today I want"`.
`keep_ranges` is `[(1.9, 4.0)]`.

## Tests (`tests/unit/test_filler_cut.py`; name each `test_NN_...`)

1. `test_01_filler_um_fixture_a`: Fixture A gives the single cut above and keep ranges above.
2. `test_02_like_in_speech_kept_isolated_like_cut`: Fixture A keeps `like`; Fixture B cuts it.
3. `test_03_retake_fixture_c`: Fixture C result and keep ranges above.
4. `test_04_three_takes_keep_last`: the Fixture C phrase (`so today I want`, same word spacing inside a
   take, take length 1.0 s) spoken three times, takes starting at 0.0, 2.0 and 4.0 (1.0 s pause
   between takes; the third take continues `to show`), duration 6.0. Result: exactly one merged cut
   (the two earlier takes touch) `(0.0, 3.9)` with word indices `(0, 1, 2, 3, 4, 5, 6, 7)`; no word of the third
   take is in it.
5. `test_05_filler_inside_false_start`: `so um today I want` / pause / `so today I want to show`:
   the retake still matches (the filler is skipped for matching) and one merged cut with reason
   `"filler+retake"` covers the whole first take.
6. `test_06_short_repeat_not_a_retake`: `go left then go left again` with 0.05 s gaps: no cuts
   (shared prefix is 2 < 3 and there is no pause). Same words with a 0.5 s pause before the second
   `go` and `min_retake_words=2`: the first `go left then` is cut.
7. `test_07_gap_already_short`: `a um b` where `um` sits in a 0.15 s total gap between `a` and `b`
   (the interval would be under 0.05 s): no cut.
8. `test_08_edges`: a filler as the first word cuts from `0.0`; one as the last word cuts to
   `duration`; `keep_ranges` drops a kept range shorter than `min_keep`.
9. `test_09_extra_fillers_and_switches`: `extra_fillers=("basically",)` cuts it;
   `fillers=False` leaves `um` alone; `retakes=False` leaves Fixture C alone (empty list);
   punctuation and case (`"Um,"`, `"UH."`) still match.
10. `test_10_validation`: unsorted words, `end <= start`, NaN/inf/negative/bool numbers,
    `min_retake_words=1`, `pause_seconds=3` each raise `ValueError`; empty words return `[]`.
11. `test_11_pause_is_exact`: for Fixture A, the gap between `so` (ends 0.3) and `today` (starts 1.4)
    after applying the cut is `(0.4 - 0.3) + (1.4 - 1.3) = 0.2 == pause_seconds`; compute it from the
    cut and the keep ranges in the test, and repeat with `pause_seconds=0.5` (cut `(0.55, 1.15)`).

## Acceptance

- Every numbered test exists and passes; `Verify:` passes; the complete suite has no new failures.
- No other file changed. The module imports only the standard library.
- Report lists any rule you had to interpret (for instance the merge of touching cuts).
