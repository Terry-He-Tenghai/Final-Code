"""Minimal typed configuration loader for SomnoSync M7 Lite.

Uses only the Python standard library. MIDI generation dependency (mido) is
loaded separately by m7_generator.py.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
import math


@dataclass(frozen=True)
class M7Config:
    project_root: Path
    raw: dict[str, Any]

    @property
    def source_w(self) -> Path:
        return self._path(self.raw["source_w"])

    @property
    def skeleton(self) -> Path:
        return self._path(self.raw["skeleton"])

    @property
    def role_map(self) -> Path:
        return self._path(self.raw["role_map"])

    def fallback_path(self, stage: str) -> Path:
        return self._path(self.raw["fallback"][stage])

    def _path(self, relative: str) -> Path:
        return (self.project_root / relative).resolve()

    @property
    def window_bars(self) -> int:
        return int(self.raw["generation"]["window_bars"])

    @property
    def seconds_per_bar(self) -> float:
        numerator, denominator = self.raw["generation"]["time_signature"]
        bpm = float(self.raw["generation"]["tempo_bpm"])
        quarter_beats_per_bar = numerator * 4.0 / denominator
        return quarter_beats_per_bar * 60.0 / bpm

    @property
    def phrase_seconds(self) -> float:
        return self.window_bars * self.seconds_per_bar


def _require_number(value: Any, name: str, minimum: float, maximum: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    if not minimum <= float(value) <= maximum:
        raise ValueError(f"{name} must be in [{minimum}, {maximum}], got {value}")


def _require_fields(value: Any, name: str, fields: set[str]) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{name} must be an object")
    missing = fields - value.keys()
    if missing:
        raise ValueError(f"{name} is missing fields: {sorted(missing)}")


def load_m7_config(config_path: str | Path, *, check_assets: bool = True) -> M7Config:
    path = Path(config_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"M7 config not found: {path}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    required = {
        "version", "source_w", "skeleton", "role_map", "fallback",
        "generation", "music_bounds", "anchor_policy", "control",
        "stage_policy", "fallback_policy"
    }
    _require_fields(raw, "M7 config", required)
    for name in ("version", "source_w", "skeleton", "role_map"):
        if not isinstance(raw[name], str) or not raw[name].strip():
            raise ValueError(f"{name} must be a nonempty string")
    _require_fields(raw["fallback"], "fallback", {"W", "N1"})
    for stage in ("W", "N1"):
        if not isinstance(raw["fallback"][stage], str) or not raw["fallback"][stage].strip():
            raise ValueError(f"fallback.{stage} must be a nonempty path string")

    project_root = path.parent.parent
    cfg = M7Config(project_root=project_root, raw=raw)

    gen = raw["generation"]
    _require_fields(gen, "generation", {"window_bars", "time_signature", "tempo_bpm", "double_buffer", "commit_at_phrase_boundary"})
    if type(gen["window_bars"]) is not int or gen["window_bars"] != 4:
        raise ValueError("M7 Lite v0.1 currently requires window_bars=4")
    if gen["time_signature"] != [3, 4] or any(type(v) is not int for v in gen["time_signature"]):
        raise ValueError("M7 Lite v0.1 currently expects 3/4")
    _require_number(gen["tempo_bpm"], "tempo_bpm", 0.0, math.inf)
    if gen["tempo_bpm"] <= 0:
        raise ValueError("tempo_bpm must be positive")
    if gen["double_buffer"] is not True or gen["commit_at_phrase_boundary"] is not True:
        raise ValueError("M7 Lite requires double buffering and phrase-boundary commits")

    bounds = raw["music_bounds"]
    _require_fields(bounds, "music_bounds", {"melody_density", "velocity_scale", "duration_scale", "chord_density", "anchor_retention", "cutoff_hz"})
    for key in ("melody_density", "velocity_scale", "duration_scale",
                "chord_density", "anchor_retention"):
        _require_fields(bounds[key], f"music_bounds.{key}", {"W", "N1"})
        maximum = 1.0 if key in {"melody_density", "chord_density", "anchor_retention"} else 2.0
        _require_number(bounds[key]["W"], f"{key}.W", 0.0, maximum)
        _require_number(bounds[key]["N1"], f"{key}.N1", 0.0, maximum)

    for key in ("melody_density", "chord_density", "anchor_retention"):
        if bounds[key]["N1"] > bounds[key]["W"]:
            raise ValueError(f"{key}.N1 cannot exceed {key}.W")
    if bounds["anchor_retention"]["W"] != 1.0 or bounds["anchor_retention"]["N1"] != 1.0:
        raise ValueError("anchor_retention is locked at 1.0 for W and N1")

    for key in ("velocity_scale", "duration_scale"):
        if bounds[key]["N1"] <= 0 or bounds[key]["W"] <= 0:
            raise ValueError(f"{key} values must be positive")

    _require_fields(bounds["cutoff_hz"], "music_bounds.cutoff_hz", {"W", "N1"})
    _require_number(bounds["cutoff_hz"]["W"], "cutoff_hz.W", 20.0, 20000.0)
    _require_number(bounds["cutoff_hz"]["N1"], "cutoff_hz.N1", 20.0, 20000.0)
    for key in ("velocity_scale", "cutoff_hz"):
        if bounds[key]["N1"] > bounds[key]["W"]:
            raise ValueError(f"{key}.N1 cannot exceed {key}.W")

    anchors = raw["anchor_policy"]
    _require_fields(anchors, "anchor_policy", {"core_score_event_ids", "keep_coda_all", "keep_octave_absolute_times_s", "deletion_priority_order"})
    ids = anchors["core_score_event_ids"]
    if (not isinstance(ids, list) or len(ids) != 28
            or any(type(value) is not int or value < 0 for value in ids)
            or len(set(ids)) != 28):
        raise ValueError("M7 Lite scheme A requires exactly 28 distinct nonnegative integer core score-event IDs")
    if anchors["keep_coda_all"] is not True:
        raise ValueError("M7 Lite requires complete coda protection")
    octave_times = anchors["keep_octave_absolute_times_s"]
    if not isinstance(octave_times, list) or len(octave_times) != 4:
        raise ValueError("M7 Lite scheme A requires exactly four selected octave reinforcement events")
    for value in octave_times:
        _require_number(value, "keep_octave_absolute_times_s", 0.0, math.inf)
    if len(set(octave_times)) != 4:
        raise ValueError("Octave reinforcement event times must be distinct")
    order = anchors["deletion_priority_order"]
    if (not isinstance(order, list) or len(order) != 3 or any(not isinstance(v, str) for v in order)
            or set(order) != {"ornament", "passing", "secondary"}):
        raise ValueError("Deletion priority must contain ornament, passing and secondary once each")

    control = raw["control"]
    _require_fields(control, "control", {"confidence_threshold", "stage_dwell_s", "arousal_smoothing_window_s", "arousal_interp_window", "stale_timeout_s", "prediction_timeout_s"})
    _require_number(control["confidence_threshold"], "confidence_threshold", 0.0, 1.0)
    _require_number(control["stage_dwell_s"], "stage_dwell_s", 0.0, 3600.0)
    _require_number(control["arousal_smoothing_window_s"], "arousal_smoothing_window_s", 1.0, 120.0)
    window = control["arousal_interp_window"]
    if not isinstance(window, list) or len(window) != 2:
        raise ValueError("arousal_interp_window must contain two numeric bounds")
    lo, hi = window
    _require_number(lo, "arousal_interp_window.lower", 0.0, 1.0)
    _require_number(hi, "arousal_interp_window.upper", 0.0, 1.0)
    if lo >= hi:
        raise ValueError("arousal_interp_window must be ascending")
    for name in ("stale_timeout_s", "prediction_timeout_s"):
        _require_number(control[name], name, 0.0, 3600.0)
        if control[name] <= 0:
            raise ValueError(f"{name} must be positive")
    if control["prediction_timeout_s"] < control["stale_timeout_s"]:
        raise ValueError("prediction_timeout_s cannot be shorter than raw-stream stale_timeout_s")

    _require_fields(raw["stage_policy"], "stage_policy", {"W", "N1", "N2", "N3", "REM", "UNKNOWN"})
    if set(raw["stage_policy"]) != {"W", "N1", "N2", "N3", "REM", "UNKNOWN"}:
        raise ValueError("stage_policy must explicitly define W/N1/N2/N3/REM/UNKNOWN")
    for stage in ("W", "N1"):
        if raw["stage_policy"][stage] != "adaptive_melody":
            raise ValueError(f"{stage} must use adaptive_melody policy")
    for stage in ("N2", "N3", "REM"):
        if raw["stage_policy"][stage] != "no_new_melody":
            raise ValueError(f"{stage} must use no_new_melody policy")
    if raw["stage_policy"]["UNKNOWN"] != "safe_hold_then_fade":
        raise ValueError("UNKNOWN must use safe_hold_then_fade")

    fallback_policy = raw["fallback_policy"]
    _require_fields(fallback_policy, "fallback_policy", {"never_jump_to_W_from_unknown", "hold_seconds", "fade_seconds"})
    if fallback_policy["never_jump_to_W_from_unknown"] is not True:
        raise ValueError("Fallback must prohibit UNKNOWN -> W jump")
    _require_number(fallback_policy["hold_seconds"], "fallback_policy.hold_seconds", 0.0, 3600.0)
    _require_number(fallback_policy["fade_seconds"], "fallback_policy.fade_seconds", 0.0, 3600.0)
    if fallback_policy["fade_seconds"] <= 0:
        raise ValueError("fallback_policy.fade_seconds must be positive")

    if check_assets:
        for asset_name, asset_path in (
            ("W master", cfg.source_w),
            ("phrase skeleton", cfg.skeleton),
            ("role map", cfg.role_map),
            ("W fallback", cfg.fallback_path("W")),
            ("N1 fallback", cfg.fallback_path("N1")),
        ):
            if not asset_path.is_file():
                raise FileNotFoundError(f"{asset_name} asset missing: {asset_path}")

    return cfg
