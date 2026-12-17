"""Read supplied 30-second feature/annotation tables for OFFLINE label replay.

These tables are not raw EEG and are not classifier predictions.  In particular,
neither a sampling rate, classifier confidence, nor physiological arousal is
invented here.  A row becomes available at its epoch END to avoid looking ahead.
The caller must explicitly opt into a reference-annotation replay mode.
"""
from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import statistics
from collections import Counter
from typing import Any


STAGES = ("W", "N1", "N2", "N3", "REM")
CHANNELS = ("fpzcz", "pzoz")
BANDS = ("delta", "theta", "alpha", "sigma", "beta")
TIMING_COLUMNS = (
    "epoch_index_window", "epoch_index_recording", "onset_recording_s",
    "onset_window_s", "duration_s",
)
IDENTITY_COLUMNS = (
    "recording_id", "subject_id", "source_night", "recording_clock_time",
    "sleep_stage", "sleep_stage_original",
)
FEATURE_SUFFIXES = (
    *(f"{band}_power_uV2" for band in BANDS), "total_power_uV2",
    "delta_relative", "rms_uV", "clipped_samples", "flat_signal",
)
FEATURE_COLUMNS = tuple(f"{ch}_{suffix}" for ch in CHANNELS for suffix in FEATURE_SUFFIXES)
REQUIRED_COLUMNS = (*IDENTITY_COLUMNS, *TIMING_COLUMNS, *FEATURE_COLUMNS)


@dataclass
class EpochDataset:
    """JSON-serializable records plus source metadata and an auditable summary."""

    rows: list[dict[str, Any]]
    metadata: dict[str, Any]
    audit: dict[str, Any]

    def to_dict(self, *, include_rows: bool = False) -> dict[str, Any]:
        result = {"metadata": self.metadata, "audit": self.audit}
        if include_rows:
            result["rows"] = self.rows
        return result


def _finite_number(text: str | None) -> float | None:
    try:
        value = float(text) if text is not None and text.strip() else math.nan
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def _summary(values: list[float]) -> dict[str, float | None]:
    if not values:
        return {"min": None, "median": None, "max": None}
    return {"min": min(values), "median": statistics.median(values), "max": max(values)}


def _clock_seconds(text: str) -> int | None:
    try:
        hour, minute, second = map(int, text.strip().split(":"))
    except (ValueError, AttributeError):
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return hour * 3600 + minute * 60 + second


def load_epoch_csv(path: str | Path) -> EpochDataset:
    """Validate one ordered recording and expose each row at ``end_s``.

    Missing/invalid timing or mixed recordings raise ValueError.  Bad feature
    values and the supplied clipped/flat flags retain the row but make it
    ineligible.  This conservative two-channel feature gate is ONLY a replay
    input check; it does not establish that the underlying EEG is artifact-free.
    MOVEMENT and unknown labels become UNKNOWN without altering the source label.
    """
    path = Path(path)
    data = path.read_bytes()
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames or []
        if len(fieldnames) != len(set(fieldnames)):
            raise ValueError("Duplicate CSV columns are not supported")
        missing = sorted(set(REQUIRED_COLUMNS) - set(fieldnames))
        if missing:
            raise ValueError("Missing CSV columns: " + ", ".join(missing))
        raw_rows = list(reader)
    if not raw_rows:
        raise ValueError("Epoch CSV contains no rows")
    if any(None in row for row in raw_rows):
        raise ValueError("CSV row contains more cells than the header")
    for field in ("recording_id", "subject_id", "source_night"):
        values = {str(row.get(field, "")).strip() for row in raw_rows}
        if len(values) != 1 or not next(iter(values)):
            raise ValueError(f"Expected one non-empty {field}, received {sorted(values)}")

    missing_counts = {key: sum(not (row.get(key) or "").strip() for row in raw_rows)
                      for key in fieldnames}
    numeric_invalid = Counter()
    feature_negative = Counter()
    quality_counts = Counter()
    transitions = Counter()
    first_occurrences: dict[str, float] = {}
    rows: list[dict[str, Any]] = []
    durations: set[float] = set()
    original_stage_counts = Counter()
    clock_errors: list[int] = []
    recording_offsets: set[float] = set()
    ratio_errors = {ch: [] for ch in CHANNELS}
    sum_ratios = {ch: [] for ch in CHANNELS}
    clipped_totals = {ch: 0 for ch in CHANNELS}
    quality_rows = {ch: {"clipped_epoch_indices": [], "flat_epoch_indices": []} for ch in CHANNELS}

    for index, raw in enumerate(raw_rows):
        timing: dict[str, float] = {}
        for key in TIMING_COLUMNS:
            value = _finite_number(raw.get(key))
            if value is None:
                raise ValueError(f"Row {index + 2}: {key} must be finite numeric data")
            timing[key] = value
        onset, duration = timing["onset_window_s"], timing["duration_s"]
        if onset < 0 or duration <= 0 or timing["onset_recording_s"] < 0:
            raise ValueError(f"Row {index + 2}: invalid onset/duration")
        if duration != 30.0:
            raise ValueError(f"Row {index + 2}: this adapter requires 30-second epochs")
        for key in ("epoch_index_window", "epoch_index_recording"):
            if timing[key] < 0 or not timing[key].is_integer():
                raise ValueError(f"Row {index + 2}: {key} must be a non-negative integer")
        if rows:
            previous = rows[-1]
            if abs(onset - previous["end_s"]) > 1e-6:
                raise ValueError(f"Row {index + 2}: epoch gap, overlap or out-of-order time")
            if timing["epoch_index_window"] != previous["epoch_index_window"] + 1:
                raise ValueError(f"Row {index + 2}: non-consecutive window epoch index")
            if timing["epoch_index_recording"] != previous["epoch_index_recording"] + 1:
                raise ValueError(f"Row {index + 2}: non-consecutive recording epoch index")
        recording_offsets.add(timing["onset_recording_s"] - onset)
        durations.add(duration)

        stage_raw = str(raw["sleep_stage"]).strip()
        stage = stage_raw if stage_raw in STAGES else "UNKNOWN"
        original_stage_counts[str(raw["sleep_stage_original"])] += 1
        first_occurrences.setdefault(stage_raw, onset)
        if rows and stage_raw != rows[-1]["source_stage"]:
            transitions[f"{rows[-1]['source_stage']}->{stage_raw}"] += 1
        reasons = [] if stage in STAGES else [f"label_not_routable:{stage_raw or 'EMPTY'}"]
        features: dict[str, float | None] = {}
        for key in FEATURE_COLUMNS:
            value = _finite_number(raw.get(key))
            features[key] = value
            if value is None:
                numeric_invalid[key] += 1
                reasons.append(f"invalid_feature:{key}")
            elif value < 0:
                feature_negative[key] += 1
                reasons.append(f"negative_feature:{key}")

        for ch in CHANNELS:
            clipped = features[f"{ch}_clipped_samples"]
            flat = features[f"{ch}_flat_signal"]
            if clipped is not None and (clipped < 0 or not clipped.is_integer()):
                reasons.append(f"invalid_quality_flag:{ch}_clipped_samples")
            elif clipped is not None:
                clipped_totals[ch] += int(clipped)
                if clipped > 0:
                    reasons.append(f"clipped_samples:{ch}")
                    quality_rows[ch]["clipped_epoch_indices"].append(int(timing["epoch_index_window"]))
            if flat is not None and flat not in (0.0, 1.0):
                reasons.append(f"invalid_quality_flag:{ch}_flat_signal")
            elif flat == 1.0:
                reasons.append(f"flat_signal:{ch}")
                quality_rows[ch]["flat_epoch_indices"].append(int(timing["epoch_index_window"]))
            total = features[f"{ch}_total_power_uV2"]
            delta = features[f"{ch}_delta_power_uV2"]
            relative = features[f"{ch}_delta_relative"]
            if total is not None and total <= 0:
                reasons.append(f"nonpositive_total_power:{ch}")
            if relative is not None and not 0 <= relative <= 1:
                reasons.append(f"relative_power_out_of_range:{ch}")
            if total is not None and total > 0 and delta is not None and relative is not None:
                error = abs(delta / total - relative)
                ratio_errors[ch].append(error)
                if error > 1e-6:
                    reasons.append(f"inconsistent_delta_relative:{ch}")
            bands = [features[f"{ch}_{band}_power_uV2"] for band in BANDS]
            if total is not None and total > 0 and all(value is not None for value in bands):
                sum_ratios[ch].append(sum(bands) / total)

        clock = _clock_seconds(str(raw["recording_clock_time"]))
        if clock is None:
            clock_errors.append(index)
        elif rows:
            prior_clock = _clock_seconds(rows[-1]["recording_clock_time"])
            if prior_clock is not None and (clock - prior_clock) % 86400 != int(rows[-1]["duration_s"]):
                clock_errors.append(index)
        reasons = sorted(set(reasons))
        quality_counts.update(reasons)
        rows.append({
            "epoch_index_window": int(timing["epoch_index_window"]),
            "epoch_index_recording": int(timing["epoch_index_recording"]),
            "recording_id": raw["recording_id"],
            "onset_s": onset, "end_s": onset + duration,
            "available_at_s": onset + duration,
            "duration_s": duration,
            "onset_recording_s": timing["onset_recording_s"],
            "recording_clock_time": raw["recording_clock_time"],
            "stage": stage, "source_stage": stage_raw,
            "sleep_stage_original": raw["sleep_stage_original"],
            "confidence": None, "arousal": None,
            "input_source": "reference_annotation", "eligible": not reasons,
            "quality_reasons": reasons, "features": features,
        })
    if len(recording_offsets) != 1:
        raise ValueError("Recording time and window time do not have a fixed offset")

    stage_counts = Counter(row["source_stage"] for row in rows)
    total_duration = sum(row["duration_s"] for row in rows)
    metadata = {
        "filename": path.name, "sha256": hashlib.sha256(data).hexdigest(),
        "size_bytes": len(data), "recording_id": raw_rows[0]["recording_id"],
        "subject_id": raw_rows[0]["subject_id"], "source_night": raw_rows[0]["source_night"],
        "row_count": len(rows), "column_count": len(fieldnames), "columns": fieldnames,
        "data_kind": "epoch_features_and_supplied_reference_labels",
        "channel_prefixes_from_header": list(CHANNELS),
        "raw_sampling_rate_hz": None, "known_epoch_duration_s": 30.0,
        "first_onset_s": rows[0]["onset_s"], "last_epoch_end_s": rows[-1]["end_s"],
        "total_duration_s": total_duration,
        "recording_offset_s": next(iter(recording_offsets)),
        "label_origin": "provided sleep_stage column; annotation provenance not supplied",
        "has_classifier_probabilities": False, "has_classifier_confidence": False,
        "has_calibrated_arousal": False, "has_raw_samples": False,
        "availability_policy": "row available only at epoch end_s",
        "replay_mode": "offline_reference_labels_only",
    }
    audit = {
        "chronology_valid": True, "epoch_durations_s": sorted(durations),
        "total_duration_hours": total_duration / 3600,
        "missing_values_by_column": {k: v for k, v in missing_counts.items() if v},
        "invalid_or_nonfinite_numeric_by_column": dict(numeric_invalid),
        "negative_features_by_column": dict(feature_negative),
        "clock_mismatch_row_indices": clock_errors,
        "source_stage_counts": dict(stage_counts),
        "source_stage_duration_s": {stage: count * 30 for stage, count in stage_counts.items()},
        "source_original_stage_counts": dict(original_stage_counts),
        "routed_stage_counts": dict(Counter(row["stage"] for row in rows)),
        "stage_transition_counts": dict(transitions),
        "stage_transition_total": sum(transitions.values()),
        "first_occurrence_window_s": first_occurrences,
        "eligible_rows": sum(row["eligible"] for row in rows),
        "ineligible_rows": sum(not row["eligible"] for row in rows),
        "ineligible_epoch_indices": [row["epoch_index_window"] for row in rows if not row["eligible"]],
        "quality_reason_counts": dict(quality_counts),
        "quality_flags": {
            ch: {**quality_rows[ch], "clipped_samples_total": clipped_totals[ch],
                 "clipped_rows": len(quality_rows[ch]["clipped_epoch_indices"]),
                 "flat_rows": len(quality_rows[ch]["flat_epoch_indices"])}
            for ch in CHANNELS
        },
        "power_consistency": {
            ch: {"delta_relative_max_abs_error": max(ratio_errors[ch], default=None),
                 "sum_of_five_bands_div_total": _summary(sum_ratios[ch])}
            for ch in CHANNELS
        },
        "feature_summary": {
            key: _summary([row["features"][key] for row in rows if row["features"][key] is not None])
            for key in FEATURE_COLUMNS
        },
        "limitations": [
            "Epoch duration is 30 s; it is not the raw EEG sample period.",
            "The channel prefixes label features; electrode setup and reference cannot be verified from raw samples here.",
            "Feature quality flags do not establish full EEG quality, nor permit replay of a sub-second veto detector.",
            "Frequency-band definitions, preprocessing and total-power bandwidth were not supplied; band sums need not equal total power.",
            "No calibrated continuous arousal or model confidence is present. They remain null.",
            "Labels drive only an explicitly enabled offline reference replay; this is not a YASA rerun or validation of classification accuracy.",
            "The first occurrence of a sleep stage is measured within the supplied window, not clinical sleep-onset latency.",
        ],
    }
    return EpochDataset(rows=rows, metadata=metadata, audit=audit)


def inspect_csvs(paths: list[str | Path]) -> dict[str, Any]:
    datasets = [load_epoch_csv(path) for path in paths]
    return {
        "schema_version": "m7_epoch_audit_v1",
        "scope": "provided epoch feature tables; reference-label replay suitability only",
        "files": [dataset.to_dict() for dataset in datasets],
        "combined": {
            "file_count": len(datasets),
            "rows": sum(len(dataset.rows) for dataset in datasets),
            "total_duration_s": sum(dataset.metadata["total_duration_s"] for dataset in datasets),
            "eligible_rows": sum(dataset.audit["eligible_rows"] for dataset in datasets),
            "ineligible_rows": sum(dataset.audit["ineligible_rows"] for dataset in datasets),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_files", nargs="+", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    report = inspect_csvs(args.csv_files)
    result = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result + "\n", encoding="utf-8")
    else:
        print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
