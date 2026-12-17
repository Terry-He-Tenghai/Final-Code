"""Engineering hypotheses, not validated clinical settings."""
from dataclasses import dataclass


@dataclass(frozen=True)
class AcousticTarget:
    interval_s: float
    velocity: float
    pad: float
    gain: float
    allow_new_phrases: bool


TARGETS = {
    "W": AcousticTarget(2.0, .48, .25, .045, True),
    "N1": AcousticTarget(5.0, .24, .18, .03, False),
    "N2": AcousticTarget(8.0, 0., 0., 0., False),
    "N3": AcousticTarget(8.0, 0., 0., 0., False),
    "REM": AcousticTarget(8.0, 0., 0., 0., False),
}


def target(stage, config):
    result = TARGETS[stage]
    if stage == "N2" and config.pad_in_n2:
        result = AcousticTarget(result.interval_s, 0., .08, .015, False)
    return AcousticTarget(min(result.interval_s, config.max_note_interval_s), result.velocity,
                          result.pad, min(result.gain, config.gain_cap), result.allow_new_phrases)
