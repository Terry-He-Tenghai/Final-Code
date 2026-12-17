"""Causal music controls. Raw heartbeats and epoch results use separate timeouts.
Reference-label replay is explicit and is never a substitute classifier.
"""
from __future__ import annotations
from collections import deque
from typing import Any
import math
from .m7_config import M7Config

VALID_STAGES = {"W", "N1", "N2", "N3", "REM", "UNKNOWN"}
SILENT_STAGES = {"N2", "N3", "REM"}


def _number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


class M7Controller:
    def __init__(self, config: M7Config, *, reference_replay: bool = False, fixed_w: bool = False):
        if not isinstance(reference_replay, bool):
            raise ValueError("reference_replay must be an explicit boolean")
        if not isinstance(fixed_w, bool):
            raise ValueError("fixed_w must be an explicit boolean")
        self.config, self.control, self.bounds = config, config.raw["control"], config.raw["music_bounds"]
        self.reference_replay = reference_replay
        self.fixed_w = fixed_w
        self.current_stage = "UNKNOWN"
        self.last_reliable_stage = None
        self.pending_stage = self.pending_since_s = None
        self.last_frame_time_s = self.last_heartbeat_s = self.unknown_since_s = None
        self.arousal_samples = deque()
        self._last_smoothed_arousal = self._arousal_source_time_s = None
        self.input_source, self.confidence = "none", None
        self._safe_reason = "NO_CONFIRMED_STAGE"
        self._veto = self._signal_valid = False
        self._last_now_s = -1.0
        self.preset_since=None

    def _clock(self, now_s):
        now = _number(now_s, "time")
        if now < 0 or now < self._last_now_s:
            raise ValueError("controller clock must be nonnegative and monotonic")
        self._last_now_s = now
        return now

    def heartbeat(self, now_s):
        """Call for actual raw-stream liveness, never repeated old predictions."""
        now = self._clock(now_s)
        if self.last_heartbeat_s is not None:
            expired_at = self.last_heartbeat_s + float(self.control["stale_timeout_s"])
            if now > expired_at:
                # A returning heartbeat must not erase an unobserved stream gap.
                self._safe("STALE_EEG_GAP", expired_at)
        self.last_heartbeat_s = now

    def _clear_pending_stage(self):
        self.pending_stage = self.pending_since_s = None

    def _safe(self, reason, now):
        self._clear_pending_stage()
        if self.unknown_since_s is None or now < self.unknown_since_s:
            self.unknown_since_s = now
        self._safe_reason, self._signal_valid = reason, False
        self.arousal_samples.clear()
        self._last_smoothed_arousal = self._arousal_source_time_s = None

    def _smooth_arousal(self, now):
        cutoff = now - float(self.control["arousal_smoothing_window_s"])
        while self.arousal_samples and self.arousal_samples[0][0] < cutoff:
            self.arousal_samples.popleft()
        if self.arousal_samples:
            self._last_smoothed_arousal = sum(v for _, v in self.arousal_samples)/len(self.arousal_samples)
            self._arousal_source_time_s = self.arousal_samples[-1][0]
        # A valid sparse estimate outlives its averaging window, but never its
        # existing EEG/prediction freshness checks. Reading it is no observation.
        return self._last_smoothed_arousal

    def _update_stage(self, stage, timestamp):
        if stage == self.current_stage:
            self._clear_pending_stage()
            return
        if stage != self.pending_stage:
            self.pending_stage, self.pending_since_s = stage, timestamp
        if timestamp-self.pending_since_s >= float(self.control["stage_dwell_s"]):
            self.current_stage = self.last_reliable_stage = stage
            self._clear_pending_stage()

    def _interpolate_parameters(self, arousal, stage):
        lo, hi = self.control["arousal_interp_window"]
        u = (1.0 if stage == "W" else 0.0) if arousal is None else max(0.0, min(1.0, (arousal-lo)/(hi-lo)))
        result = {key: float(self.bounds[key]["N1"] + (self.bounds[key]["W"]-self.bounds[key]["N1"])*u)
                  for key in ("melody_density", "duration_scale", "chord_density", "cutoff_hz")}
        result["velocity_scale"] = 1.0
        result["interpolation_u"] = u
        return result

    def _decision(self, now):
        smoothed = self._smooth_arousal(now)
        if self._safe_reason in {"BOUNDED_PRESET","BOUNDED_BED"} and self.preset_since is not None and now-self.preset_since<30:
            if self._safe_reason=="BOUNDED_BED":
                mode,reason,parameters="BED_HOLD","LOW_CONFIDENCE_BED",None
            else:
                mode,reason,parameters="PRESET","LOW_CONFIDENCE_N1_PRESET",self._interpolate_parameters(None,"N1")
        elif self._safe_reason:
            mode, reason, parameters = "SAFE", self._safe_reason, None
        elif self.fixed_w and self.current_stage != "UNKNOWN":
            mode, reason = "DYNAMIC", "FIXED_W_CONTROL_GROUP"
            parameters = self._interpolate_parameters(None, "W")
        elif self.current_stage in SILENT_STAGES:
            mode, reason, parameters = "STOP_MELODY", f"{self.current_stage}_NO_NEW_MELODY", None
        elif self.current_stage in {"W", "N1"}:
            mode, reason = "DYNAMIC", "DYNAMIC_PHRASE_READY"
            parameters = self._interpolate_parameters(smoothed, self.current_stage)
        else:
            mode, reason, parameters = "SAFE", "NO_CONFIRMED_STAGE", None
        playback_stage = "W" if self.fixed_w and mode == "DYNAMIC" else self.current_stage
        if mode in ("PRESET","BED_HOLD"):playback_stage="UNKNOWN"
        return {"mode": mode, "confirmed_stage": playback_stage,
                "observed_stage": self.current_stage,
                "arousal_smoothed": smoothed, "parameters": parameters,
                "commit_at_boundary": True, "reason": reason,
                "signal_valid": self._signal_valid, "veto": self._veto,
                "input_source": self.input_source, "confidence": self.confidence,
                "parameter_source": "bed_only" if mode=="BED_HOLD" else "preset_n1" if mode=="PRESET" else "fixed_w_endpoint" if self.fixed_w else (("smoothed_arousal" if self.arousal_samples else "held_arousal") if smoothed is not None else "stage_endpoint"),
                "arousal_source_time_s": self._arousal_source_time_s,
                "last_observation_s": self.last_frame_time_s,
                "raw_heartbeat_available": self.last_heartbeat_s is not None,
                "reference_replay": self.reference_replay, "fixed_w": self.fixed_w}

    def update(self, frame, *, now_s=None):
        timestamp = _number(frame.get("timestamp"), "timestamp")
        now = _number(timestamp if now_s is None else now_s, "time")
        if now < 0 or now < self._last_now_s:
            raise ValueError("controller clock must be nonnegative and monotonic")
        if timestamp > now or timestamp < 0:
            raise ValueError("observation timestamp must not be future-dated")
        if self.last_frame_time_s is not None and timestamp <= self.last_frame_time_s:
            raise ValueError("EEG observation timestamps must be strictly increasing")
        source = str(frame.get("input_source", "classifier_prediction"))
        if source == "reference_annotation" and not self.reference_replay:
            raise ValueError("reference annotations require explicit reference_replay=True")
        if self.reference_replay and source != "reference_annotation":
            raise ValueError("reference replay accepts only labeled reference observations")
        if source == "reference_annotation" and (frame.get("confidence") is not None or frame.get("arousal") is not None):
            raise ValueError("reference annotation must not invent model confidence or arousal")
        # Reject malformed reference/future/repeated observations before changing
        # the clock or stored observation; callers may correct and retry them.
        self._clock(now)
        previous = self.last_frame_time_s
        self.last_frame_time_s, self.input_source = timestamp, source
        prediction_timeout = float(self.control["prediction_timeout_s"])
        gap_limit = prediction_timeout if self.reference_replay or self.last_heartbeat_s is not None else float(self.control["stale_timeout_s"])
        self.confidence = None
        if source != "reference_annotation":
            try:
                self.confidence = _number(frame.get("confidence"), "confidence")
            except ValueError:
                pass
        self._veto = frame.get("veto") is True
        self._signal_valid = frame.get("signal_valid") is True
        if previous is not None and timestamp-previous > gap_limit:
            self._safe("STALE_EEG_GAP", previous + gap_limit)
            return self._decision(now)
        if now-timestamp > prediction_timeout:
            self._safe("STALE_PREDICTION", timestamp + prediction_timeout)
            return self._decision(now)
        if self.last_heartbeat_s is not None and now-self.last_heartbeat_s > float(self.control["stale_timeout_s"]):
            self._safe("STALE_EEG", self.last_heartbeat_s + float(self.control["stale_timeout_s"]))
            return self._decision(now)
        if not self._signal_valid or self._veto:
            self._safe("VETO_ACTIVE" if self._veto else "SIGNAL_INVALID", now)
            return self._decision(now)
        if source != "reference_annotation" and (self.confidence is None or self.confidence < float(self.control["confidence_threshold"])):
            eligible=(not self.fixed_w and source=="phase_o_alpha_theta" and frame.get("preset_candidate") is True
                      and frame.get("confidence_source")=="fusion_oof29_v25" and frame.get("stage")=="N1"
                      and self.confidence is not None and .50<=self.confidence<.70 and self.last_reliable_stage in {"W","N1","N2"})
            if eligible and self.preset_since is None:self.preset_since=now
            if eligible and now-self.preset_since<30:
                bed=self.last_reliable_stage=="N2" and frame.get("allow_return_preset") is not True
                self._safe("BOUNDED_BED" if bed else "BOUNDED_PRESET",now)
                self._signal_valid=True
                self.unknown_since_s=None
            else:
                self._safe("LOW_CONFIDENCE_OR_UNKNOWN_STAGE", now)
            return self._decision(now)
        stage = str(frame.get("stage", "UNKNOWN")).upper()
        if stage not in VALID_STAGES:
            stage = "UNKNOWN"
        if stage == "UNKNOWN":
            self._safe("LOW_CONFIDENCE_OR_UNKNOWN_STAGE", now)
            return self._decision(now)
        arousal = frame.get("arousal")
        if arousal is not None:
            try:
                arousal = _number(arousal, "arousal")
                if not 0 <= arousal <= 1:
                    raise ValueError("arousal must be in [0,1]")
            except ValueError:
                self._safe("INVALID_AROUSAL", now)
                return self._decision(now)
            self.arousal_samples.append((timestamp, arousal))
        else:
            # Explicitly absent arousal on a new valid result requests the stage
            # endpoint. In particular, reference labels never acquire a held A.
            self.arousal_samples.clear()
            self._last_smoothed_arousal = self._arousal_source_time_s = None
        self._safe_reason = ""
        self.preset_since=None
        self._update_stage(stage, timestamp)
        if self.current_stage == "UNKNOWN":
            self._safe_reason = "NO_CONFIRMED_STAGE"
            if self.unknown_since_s is None:
                self.unknown_since_s = now
        else:
            self.unknown_since_s = None
        return self._decision(now)

    def decision_at(self, now_s):
        """Sample controls without claiming a new classifier observation."""
        now = self._clock(now_s)
        if self._safe_reason in {"BOUNDED_PRESET","BOUNDED_BED"} and now-self.preset_since>=30:
            self._safe("PRESET_EXPIRED",now)
        if self.last_frame_time_s is None:
            self._safe("NO_EEG_FRAME", now)
        elif self.last_heartbeat_s is not None and now-self.last_heartbeat_s > float(self.control["stale_timeout_s"]):
            self._safe("STALE_EEG", self.last_heartbeat_s + float(self.control["stale_timeout_s"]))
        else:
            epoch_results = self.reference_replay or self.last_heartbeat_s is not None
            timeout = float(self.control["prediction_timeout_s"]) if epoch_results else float(self.control["stale_timeout_s"])
            if now-self.last_frame_time_s > timeout:
                self._safe("STALE_PREDICTION" if epoch_results else "STALE_EEG", self.last_frame_time_s + timeout)
        return self._decision(now)

    def check_stale(self, now_s):
        result = self.decision_at(now_s)
        if result["mode"] == "DYNAMIC":
            result.update(mode="HOLD", parameters=None, commit_at_boundary=False, reason="EEG_FRESH_NO_NEW_FRAME")
        return result

    def unknown_duration(self, now_s):
        now = _number(now_s, "time")
        if now < 0:
            raise ValueError("time must be nonnegative")
        return 0.0 if self.unknown_since_s is None else max(0.0, now-self.unknown_since_s)
