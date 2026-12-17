# Sync25 Windows: N1 review candidate

`M7_Sync25_Win64_N1_Review.zip` is the complete Windows release, including the
offline `win_libs` wheelhouse. Extract it to a new writable directory and run
`00_Run.cmd`. The adjacent source files are provided for review; they omit the
Windows dependency wheelhouse. The existing `Code for EEG + Music` Mac project
is unchanged.

This release adds an optional Boundary4 W/REM-to-N1 *review candidate* after
calibration. Two consecutive, quality-accepted epochs with the same original
W or REM stage must meet the N1-support thresholds documented in
`START_HERE.txt`. The candidate is recorded in `m7_stage`,
`m7_n1_candidate`, and related audit fields. Original `stage`, `stable_stage`,
and music control are not changed.

This is a new heuristic for the four-channel classifier, **not** a port of the
older YASA-feature N1 model or a clinically validated stage correction. Run
`python test_n1_review25.py` inside this source directory for hardware-free regression
checks. The bundled Windows self-check runs with `00_Run.cmd`; Windows/Max/EEG
hardware integration still requires an on-device acceptance test.
