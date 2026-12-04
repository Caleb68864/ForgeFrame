## Result

partial — the supplied full-suite failure did not reproduce in the focused rerun or final unit suite. The suspected quadratic twin-chain validation path is in `adapters/kdenlive/validator.py`, which is outside the integration-gate allowed-file list, so no source change was made.

## Files

- `project/specs/reports/integration-gate3-0.md` — created.

## Tests

- Baseline provided in the task: `4605 passed, 2 skipped, 1 failed, 27 warnings in 349.91s`; failure: `tests/unit/test_faults_adapter.py::test_large_project_parse_serialize_scales_linearly` (10k/2.5k ratio 7.7).
- Focused rerun: `PYTHONPATH=/home/caleb/Projects/ForgeFrame-luna/workshop-video-brain/src:/home/caleb/Projects/ForgeFrame-luna PYTHONDONTWRITEBYTECODE=1 /home/caleb/Projects/ForgeFrame/.venv/bin/python -m pytest tests/unit/test_faults_adapter.py::test_large_project_parse_serialize_scales_linearly -q --tb=short -p no:cacheprovider` — `1 passed in 10.42s`.
- Final complete unit suite: `PYTHONPATH=/home/caleb/Projects/ForgeFrame-luna/workshop-video-brain/src:/home/caleb/Projects/ForgeFrame-luna PYTHONDONTWRITEBYTECODE=1 /home/caleb/Projects/ForgeFrame/.venv/bin/python -m pytest -q --tb=short -p no:cacheprovider -o testpaths=tests/unit` — `4606 passed, 2 skipped, 27 warnings in 455.01s (0:07:35)`.

## Decisions

- Decided by agent (owner may revisit): Treat the benchmark failure as non-reproduced timing variance after the focused rerun and complete suite passed; do not edit the benchmark or unrelated serializer/validator files. Reverse by: rerun the failing test under comparable load and authorize an edit to the responsible validator file if the failure persists.

## Verified facts

- In `validator.py::validate_serialized_xml`, when `twin_shape` is true, each eligible timeline entry computes `registered` with an `any(...)` scan over all `bin_refs`. For a large twin-chain project, this can make matching quadratic in the number of entries and bin references.
- The full final unit suite passed, including the scaling benchmark.

## Needs from others

- If the benchmark failure recurs, optimize the twin-chain registration lookup in `workshop-video-brain/src/workshop_video_brain/edit_mcp/adapters/kdenlive/validator.py` by indexing bin references by clip id and control UUID once, then doing constant-time membership checks per timeline entry. This path is outside this task's allowed files.

## Not verified

- No Kdenlive GUI load check was performed.
