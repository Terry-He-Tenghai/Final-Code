"""Explicit units and bounded, immutable contracts for the music engine."""
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EEGSummary:
    time_s: float
    stage: str
    confidence: float = 1.0
    signal_good: bool = True
    fresh: bool = True

    def __post_init__(self):
        if not math.isfinite(self.time_s) or self.time_s < 0 or self.stage not in {"W", "N1", "N2", "N3", "REM", "UNKNOWN"}:
            raise ValueError("Invalid time or stage")
        if not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("Confidence must be in [0, 1]")


@dataclass(frozen=True)
class MusicEvent:
    time_s: float
    kind: str
    values: tuple[float, ...] = ()

    def __post_init__(self):
        if self.kind not in {"note", "gain", "pad", "stop"} or not math.isfinite(self.time_s) or not all(math.isfinite(v) for v in self.values):
            raise ValueError("Invalid music event")


@dataclass(frozen=True)
class MusicConfig:
    seed: int = 42
    min_confidence: float = .65
    confirm_epochs: int = 2
    stale_s: float = 35.
    max_note_interval_s: float = 8.
    phrase_notes: int = 6
    transition_s: float = 20.
    gain_cap: float = .06
    pad_in_n2: bool = False

    def __post_init__(self):
        if not 0 <= self.min_confidence <= 1 or self.confirm_epochs < 1 or self.stale_s <= 0 or self.max_note_interval_s <= 0 or not 3 <= self.phrase_notes <= 12 or self.transition_s <= 0 or not 0 <= self.gain_cap <= .1:
            raise ValueError("Invalid music configuration")
