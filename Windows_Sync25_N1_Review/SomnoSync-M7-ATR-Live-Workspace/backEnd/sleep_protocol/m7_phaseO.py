"""Phase-O to M7 shadow adapter.

This adapter deliberately does not authorize audio output. It maps completed,
quality-accepted Phase-O epoch records into the M7 controller so the two
pipelines share a tested input contract before any live Max control is enabled.
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from typing import Any


class M7PhaseORouter:
    def __init__(self, event_path: str | Path, project_root: str | Path):
        self.project_root = Path(project_root).resolve()
        if not self.project_root.is_dir():
            raise FileNotFoundError(f"M7 project directory not found: {self.project_root}")
        project_text = str(self.project_root)
        if project_text not in sys.path:
            sys.path.insert(0, project_text)

        from m7.m7_config import M7Config, load_m7_config
        from m7.m7_controller import M7Controller

        self.config = load_m7_config(self.project_root / "config" / "m7_adaptive_bounds.json")
        # Phase O already stabilizes its classifier output. Avoid stacking a
        # second 30 s dwell on top of that upstream stabilizer.
        shadow_raw = copy.deepcopy(self.config.raw)
        shadow_raw["control"]["stage_dwell_s"] = 0.0
        self.shadow_config = M7Config(self.config.project_root, shadow_raw)
        self.controller = M7Controller(self.shadow_config)
        self.path = Path(event_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.last_record: dict[str, Any] | None = None
        self.last_decision: dict[str, Any] | None = None
        self.last_signature = None
        self.audio_authorized = False  # Phase-O classifier remains provisional.
        self.epoch_count = 0

    def _write(self, event: str, **payload):
        row = {"event": event, **payload}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False, default=str) + "\n")
        return row

    def note_eeg_packet_received(self, session_time_s: float) -> None:
        """Raw EEG packet liveness only; this is not a physiological heartbeat."""
        self.controller.heartbeat(float(session_time_s))

    def ingest_epoch(self, record: dict[str, Any], *, now_s: float) -> dict[str, Any]:
        record = dict(record or {})
        stage = str(record.get("stable_stage", "UNKNOWN")).upper()
        probabilities = record.get("probabilities") or {}
        quality = record.get("quality") or {}
        quality_ok = (
            quality.get("passed") is True
            and quality.get("accepted_for_model") is True
            and quality.get("blocking") != "hard"
        )
        stable_ok = stage in {"W", "N1", "N2", "N3", "REM"} and not record.get("stable_is_held", False)
        confidence = probabilities.get(stage) if stable_ok else None
        end_s = record.get("end_s")
        if end_s is None:
            result = {"mode": "SAFE", "reason": "MISSING_EPOCH_END", "parameters": None}
            self.last_decision = result
            return self._write("m7_phaseO_epoch", decision=result, audio_authorized=False)

        frame = {
            "timestamp": float(end_s),
            "stage": stage if stable_ok else "UNKNOWN",
            "confidence": confidence,
            "arousal": None,  # Phase O does not currently provide calibrated Arousal.
            "signal_valid": bool(quality_ok and stable_ok),
            "veto": bool(record.get("veto", False)),
            "input_source": "classifier_prediction",
        }
        decision = self.controller.update(frame, now_s=max(float(now_s), float(end_s)))
        self.epoch_count += 1
        self.last_record = {
            "end_s": float(end_s),
            "raw_stage": record.get("raw_stage", record.get("stage")),
            "stable_stage": stage,
            "stable_is_held": bool(record.get("stable_is_held", False)),
            "confidence": confidence,
            "quality_ok": quality_ok,
            "provisional": bool(record.get("provisional", False)),
            "audio_control": bool(record.get("audio_control", False)),
        }
        # The Phase-O online scorer is explicitly provisional. Even if a caller
        # enables its legacy audio flag, this adapter remains shadow-only.
        self.audio_authorized = False
        shadow = {
            **decision,
            "mode": "SHADOW_ONLY" if decision.get("mode") in {"DYNAMIC", "STOP_MELODY", "HOLD"} else "SAFE",
            "decision_mode": decision.get("mode"),
            "audio_authorized": False,
            "reason": decision.get("reason"),
            "arousal_source": "not_available_from_phaseO_record",
            "phaseO_provisional": bool(record.get("provisional", False)),
            "phaseO_audio_control": bool(record.get("audio_control", False)),
            "upstream_stabilizer": "PhaseO StageStabilizer",
        }
        self.last_decision = shadow
        return self._write("m7_phaseO_epoch", decision=shadow, record_summary=self.last_record)

    def snapshot(self, now_s: float, *, stream_fresh: bool) -> dict[str, Any]:
        decision = self.controller.decision_at(float(now_s))
        if not stream_fresh and decision.get("mode") not in {"SAFE", "STOP_MELODY"}:
            decision = {**decision, "mode": "SAFE", "parameters": None, "reason": "PHASEO_STREAM_NOT_FRESH"}
        shadow = {
            **decision,
            "mode": "SHADOW_ONLY" if decision.get("mode") in {"DYNAMIC", "STOP_MELODY", "HOLD"} else "SAFE",
            "decision_mode": decision.get("mode"),
            "audio_authorized": False,
            "arousal_source": "not_available_from_phaseO_record",
            "epoch_count": self.epoch_count,
            "stream_fresh": bool(stream_fresh),
            "note": "Shadow integration only; no Max/OSC audio is sent by this adapter.",
        }
        signature = (shadow.get("decision_mode"), shadow.get("confirmed_stage"), shadow.get("reason"),
                     tuple(sorted((shadow.get("parameters") or {}).items())))
        if signature != self.last_signature:
            self._write("m7_phaseO_state", decision=shadow)
            self.last_signature = signature
        self.last_decision = shadow
        return shadow

    def on_phrase_boundary(self, boundary_time_s: float) -> dict[str, Any]:
        boundary = float(boundary_time_s)
        phrase_seconds = float(self.config.phrase_seconds)
        phrase_number = round(boundary / phrase_seconds)
        expected = phrase_number * phrase_seconds
        if phrase_number < 0 or abs(boundary - expected) > 0.05:
            return self._write("m7_phrase_boundary", result={
                "status": "INVALID_BOUNDARY", "boundary_time_s": boundary,
                "expected_interval_s": phrase_seconds, "audio_authorized": False,
            })
        decision = self.controller.decision_at(boundary)
        mode = decision.get("mode")
        if mode == "DYNAMIC":
            status = "SHADOW_PHRASE_PLAN_READY"
        elif mode == "STOP_MELODY":
            status = "SHADOW_STOP_MELODY"
        else:
            status = "SHADOW_HOLD_SAFE"
        result = {
            "status": status,
            "phrase_index": int(phrase_number),
            "boundary_time_s": boundary,
            "confirmed_stage": decision.get("confirmed_stage", "UNKNOWN"),
            "parameters": decision.get("parameters") if mode == "DYNAMIC" else None,
            "decision_mode": mode,
            "audio_authorized": False,
            "generator_invoked": False,
            "max_osc_sent": False,
        }
        return self._write("m7_phrase_boundary", result=result)

    def close(self):
        return None
