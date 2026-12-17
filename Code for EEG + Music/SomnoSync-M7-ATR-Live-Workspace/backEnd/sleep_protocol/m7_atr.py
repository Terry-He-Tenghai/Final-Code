"""Session-local alpha/theta input for the M7 engineering playback route."""

import json
import math

import numpy as np

from .somno import features
from .monitor import Monitor, mapped


class M7ATRInput:
    def __init__(self, config, log_path):
        self.monitor = Monitor(log_path.parent) if config.classification_engine=='boundary4' else None
        self.config = config
        self.log_path = log_path
        self.next_feature = 10.0
        self.latest = {}
        self.closed_eye_windows = []
        self.calibration = {"status": "collecting"}

    def _calibrate(self):
        covered_until = 60.0
        coverage = 0.0
        for row in self.closed_eye_windows:
            start, end = row["window_start_s"], row["window_end_s"]
            coverage += max(0.0, end - max(start, covered_until))
            covered_until = max(covered_until, end)
        atr = np.asarray([row["atr"] for row in self.closed_eye_windows])
        median = float(np.median(atr)) if atr.size else 0.0
        mad = float(np.median(abs(atr - median))) if atr.size else 0.0
        self.calibration = {
            "status": "ready" if coverage >= 84 and atr.size >= 30 and mad >= 1e-6 else "insufficient_clean_baseline",
            "coverage_s": coverage, "windows": int(atr.size), "median_log_ratio": median,
            "robust_scale": max(1.4826 * mad, 0.15),
        }
        self.closed_eye_windows.clear()

    def step(self, buffer, elapsed, online, stream_fresh):
        changed = elapsed >= self.next_feature
        if changed:
            self.next_feature = elapsed + 2.0
            self.latest = features(buffer, self.config, elapsed) if stream_fresh else {
                "clean": False, "reasons": ["stale_stream"]
            }
            if self.latest.get("clean") and not math.isfinite(self.latest["atr"]):
                self.latest = {"clean": False, "reasons": ["nonfinite_atr"]}
            if (60 <= elapsed <= 180 and self.latest.get("clean")
                    and self.latest["window_start_s"] >= 60):
                self.closed_eye_windows.append(self.latest)
            if elapsed >= 180 and self.calibration["status"] == "collecting":
                self._calibrate()
            diagnostic = {k: self.latest[k] for k in (
                "atr", "alpha_power_uv2", "theta_power_uv2", "window_end_s", "clean", "reasons"
            ) if k in self.latest}
            with self.log_path.open("a", encoding="utf8") as log:
                log.write(json.dumps({"session_s": elapsed, "calibration": self.calibration,
                                      **diagnostic}, allow_nan=False) + "\n")

        result = online.get("last_result") or {}
        quality = result.get("quality") or {}
        stage = online.get("stage", "UNKNOWN")
        end = self.latest.get("window_end_s")
        ratio = self.latest.get("atr")
        stage_valid = bool(online.get("valid") and not online.get("holding")
                           and online.get("raw_stage") == stage
                           and stage in {"W", "N1", "N2", "N3", "REM"}
                           and quality.get("passed") is True
                           and quality.get("accepted_for_model") is True
                           and quality.get("blocking") != "hard" and not result.get("veto"))
        ready = self.calibration["status"] == "ready"
        clean = bool(stream_fresh and self.latest.get("clean") and end is not None
                     and 0 <= elapsed - end <= 2.5 + self.config.stale_s)
        arousal = z = None
        if ready and clean:
            z = (ratio - self.calibration["median_log_ratio"]) / self.calibration["robust_scale"]
            z = max(-60.0, min(60.0, z))
            arousal = mapped(z) if self.monitor is not None else 1 / (1 + math.exp(-z))
        frame = {
            "z":z,"mapping":"baseline80_floor225" if self.monitor is not None else "legacy",
            "stage_engine": self.config.classification_engine, "stage_model": result.get("model_version"),
            "elapsed_s": elapsed, "stage": stage, "epoch_end_s": result.get("end_s"),
            "confidence": (result.get("confidence") if stage_valid else None) if self.monitor is not None else (result.get("probabilities") or {}).get(stage),
            "confidence_source":result.get("confidence_source"),"stage5_support":result.get("stage5_support"),
            "preset_candidate":bool(self.monitor is not None and ready and clean and stage_valid and stage=='N1'
                and result.get("confidence_source")=="fusion_oof29_v25" and result.get("confidence",0)>=.50),
            "signal_valid": ready and stage_valid and clean, "arousal": arousal,
            "feature_end_s": end, "log_alpha_theta": ratio,
            "calibration": self.calibration, "quality_reasons": self.latest.get("reasons", []),
        }
        if self.monitor is not None:
            try:
                self.monitor.update(buffer,elapsed,online,stream_fresh,changed,frame,self.config.raw_full_scale_uv)
            except Exception as exc:
                # A plot or auxiliary log failure must not replace the EEG result or interrupt the player.
                self.monitor.error=f'{type(exc).__name__}: {exc}'
        return frame

    def reset_monitor(self):
        if self.monitor is not None:
            self.monitor.invalidate()
            self.latest = {"clean":False,"reasons":["interrupted_stream"]}
