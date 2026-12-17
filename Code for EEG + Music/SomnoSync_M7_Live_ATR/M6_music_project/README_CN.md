> **当前 M7 入口：** [Phase 4 中文说明](README_M7_LITE_PHASE4_CN.md)。下面保留 M6 母版维护说明。

# SomnoSync M6 Music Project — Clean Baseline

## Frozen production assets
- W source: `source/M6_W_reference.mid`
- N1 selected production: `outputs/production/M6_N1_selected_v6.mid` (102 melody events)
- N1 v10: `source/M6_N1_v10_regression_only.mid` (regression reference only; never used to select events)

## Retained engineering references
- `reference/M6_Unified_Phrase_Skeleton_v0_4.json`
- `reference/M6_Theme_Anchor_Mapping.csv`
- `reference/M6_Score_to_MIDI_Pitch_Alignment.csv`
- `source/m6_musical_roles.csv`
- `config/m6_n1_profile.json`
- `m6_engine/generator.py`

## Candidate generation
```bash
python -m pip install -r requirements.txt
python run.py generate-n1
```
The generator writes to `outputs/candidate/M6_N1_candidate.mid`; it never overwrites the frozen production N1 v6. The latest candidate audit is written to `reports/M6_N1_latest_candidate_report.json`.

## Version policy
Only the selected production W and N1 v6 are shipped as active baselines. Old candidate MIDI versions and superseded phrase-skeleton JSON versions were removed from this clean package. Historical versions should be kept in a separate archive, not in the runtime package.
