"""Safe fallback routing for SomnoSync M7 Lite.

This module returns playback instructions. The actual audio crossfade/Pad/noise
execution belongs to Max/MSP, not Python.
"""
from __future__ import annotations

from typing import Any
import math

try:
    from .m7_config import M7Config
except ImportError:  # direct script execution
    from m7_config import M7Config


def decide_fallback(
    config: M7Config,
    *,
    current_stage: str,
    last_reliable_stage: str | None,
    error_type: str,
    unknown_duration_s: float = 0.0,
    generator_failed: bool = False,
) -> dict[str, Any]:
    """Return a deterministic fallback command; never promotes UNKNOWN to W.

    Only an explicit GENERATION_*/GENERATOR_* failure with a still-valid W/N1
    stage may use that stage's preset MIDI. Unknown/stale/veto conditions never
    start either preset. The caller passes the controller's SAFE reason through
    unchanged; an unknown error is treated conservatively, not as valid EEG.
    """
    stage = (current_stage or "UNKNOWN").upper()
    last = (last_reliable_stage or "").upper()
    error = (error_type or "UNKNOWN_ERROR").upper()
    if (isinstance(unknown_duration_s, bool) or not isinstance(unknown_duration_s, (int, float))
            or not math.isfinite(unknown_duration_s) or unknown_duration_s < 0):
        raise ValueError("unknown_duration_s must be a finite nonnegative number")
    hold_seconds = float(config.raw["fallback_policy"]["hold_seconds"])
    fade_seconds = float(config.raw["fallback_policy"]["fade_seconds"])
    remaining_hold = max(0.0, hold_seconds - unknown_duration_s)
    generation_error = error.startswith(("GENERATION_", "GENERATOR_"))

    # Confirmed deep/REM stages must never fall back to a melodic MIDI.
    if stage in {"N2", "N3", "REM"} or last in {"N2", "N3", "REM"}:
        if unknown_duration_s >= hold_seconds:
            return {
                "action": "FADE_TO_SAFE_SILENCE",
                "source": None,
                "fade_out_after_s": 0.0,
                "fade_duration_s": fade_seconds,
                "reason": f"{error}_AFTER_{stage if stage in {'N2','N3','REM'} else last}",
                "allow_new_melody": False,
                "audio_execution_owner": "Max/MSP",
            }
        healthy_stop = error in {"N2_NO_NEW_MELODY", "N3_NO_NEW_MELODY", "REM_NO_NEW_MELODY", "NO_FALLBACK_ACTION_REQUIRED"}
        return {
            "action": "KEEP_PAD_AND_PINK_NOISE",
            "source": None,
            "fade_out_after_s": None if healthy_stop else remaining_hold,
            "fade_duration_s": None if healthy_stop else fade_seconds,
            "reason": f"NO_MELODY_POLICY_{stage if stage in {'N2','N3','REM'} else last}",
            "allow_new_melody": False,
            "audio_execution_owner": "Max/MSP",
        }

    # Fail closed for every controller SAFE reason, even when a simultaneous
    # generation failure is reported. A known old N1 state must not route to W.
    can_use_preset = (generator_failed and generation_error and stage in {"W", "N1"}
                      and not (stage == "W" and last == "N1"))
    if not can_use_preset:
        if unknown_duration_s >= hold_seconds:
            return {
                "action": "FADE_TO_SAFE_SILENCE",
                "source": None,
                "fade_out_after_s": 0.0,
                "fade_duration_s": fade_seconds,
                "reason": f"{error}_SAFE_TIMEOUT",
                "allow_new_melody": False,
                "audio_execution_owner": "Max/MSP",
            }
        return {
            "action": "HOLD_CURRENT_SOFT_PROFILE",
            "source": None,
            "fade_out_after_s": remaining_hold,
            "fade_duration_s": fade_seconds,
            "reason": f"{error}_HOLD_SOFT_NO_W_JUMP",
            "allow_new_melody": False,
            "audio_execution_owner": "Max/MSP",
        }

    # Only a confirmed and currently valid W/N1 stage may use a melodic preset.
    source_stage = stage
    source = config.fallback_path(source_stage)
    if not source.is_file():
        return {
            "action": "FADE_TO_SAFE_SILENCE",
            "source": None,
            "fade_out_after_s": 0.0,
            "fade_duration_s": fade_seconds,
            "reason": f"MISSING_{source_stage}_FALLBACK",
            "allow_new_melody": False,
            "audio_execution_owner": "Max/MSP",
        }
    return {
        "action": f"PLAY_{source_stage}_FALLBACK",
        "source": str(source),
        "fade_in": True,
        "commit_at_phrase_boundary": True,
        "reason": f"GENERATION_FAILED_{error}",
        "allow_new_melody": True,
        "audio_execution_owner": "Max/MSP",
    }

