"""Explicit engineering choices for the revised music protocol."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class SomnoOptions(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    enabled: bool = False
    condition: Literal['fixed', 'sham', 'realtime'] = 'realtime'
    fixed_scope: Literal['pad_only', 'all_music'] = 'pad_only'
    post_n2: Literal['fixed', 'delta'] = 'fixed'
    frontal_columns: list[int] = Field(default_factory=list, max_length=2)
    require_full_gates: bool = False
    enter_epochs: int = Field(2, ge=1, le=5)
    exit_epochs: int = Field(3, ge=1, le=5)
    endpoint_epochs: int = Field(4, ge=1, le=10)
    melody_octave: Literal[4, 5] = 4
    melody_level: float = Field(.18, ge=0, le=1)
    pad_level: float = Field(.70, ge=0, le=1)
    noise_level: float = Field(.12, ge=0, le=1)
    bass_level: float = Field(0, ge=0, le=1)
    lfo_hz: float = Field(.12, ge=.08, le=.2)
    up_tau_s: float = Field(30, ge=2, le=120)
    down_tau_s: float = Field(6, ge=2, le=60)
    max_slew_per_s: float = Field(.05, gt=0, le=.25)
    eog_ptp_uv: float = Field(150, ge=50, le=1500)
    frontal_rms_uv: float = Field(30, ge=3, le=500)
    eeg_ptp_uv: float = Field(500, ge=100, le=5000)
    flat_variance_uv2: float = Field(.5, gt=0, le=10)
    safe_gain_fraction: float = Field(.25, ge=0, le=.5)
    sham_source_session: str | None = Field(None, pattern=r'^[a-f0-9]{32}$')
    sound_pressure_dba: float | None = Field(None, ge=0, le=100)
    kss: int | None = Field(None, ge=1, le=9)
    previous_sleep_hours: float | None = Field(None, ge=0, le=24)

    @model_validator(mode='after')
    def valid(self):
        if len(set(self.frontal_columns)) != len(self.frontal_columns) or any(not 0 <= c <= 15 for c in self.frontal_columns):
            raise ValueError('Frontal columns must be distinct acquired EEG column indices')
        if self.condition == 'sham' and not self.sham_source_session:
            raise ValueError('Sham requires an independent saved SomnoSync feature sequence')
        return self
