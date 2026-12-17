from typing import Literal
from pydantic import StrictInt, BaseModel, ConfigDict, Field, model_validator
from .timing import DEFAULT_DELTA_PLAYOUT_S
from .somno_config import SomnoOptions

INPUT_PROFILES = {'multimodal': ('eeg', 'eog', 'imu', 'emg'), 'eeg_eog': ('eeg', 'eog'), 'eeg_only': ('eeg',)}
SOFTWARE_RELEASE = 'somnosync-music-20261120'


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)


class Thresholds(StrictModel):
    """Engineering starting points; must be calibrated and independently validated."""
    imu_enmo_g: float = Field(.08, gt=0, le=2)
    emg_rms_uv: float = Field(30, gt=0, le=1000)
    eeg_peak_to_peak_uv: float = Field(500, gt=75, le=5000)
    eog_peak_to_peak_uv: float = Field(1000, gt=10, le=5000)
    sem_rms_uv: float = Field(5, gt=0, le=500)
    sem_correlation: float = Field(-.3, ge=-1, le=0)
    alpha_fraction: float = Field(.3, gt=0, lt=1)
    theta_fraction: float = Field(.25, gt=0, lt=1)
    spindle_ratio: float = Field(3, gt=1, le=20)
    slow_wave_fraction: float = Field(.2, gt=0, le=1)
    slow_wave_ptp_uv: float = Field(75, gt=0, le=500)


class OnlineOptions(StrictModel):
    """Explicit engineering settings; independent of the legacy rule thresholds."""
    eeg_peak_to_peak_uv: float = Field(1000, ge=250, le=5000)
    eog_peak_to_peak_uv: float = Field(1500, ge=250, le=5000)
    amplitude_gate: bool = False
    temporal_context: Literal['causal_session', 'legacy_window'] = 'causal_session'
    transient_exceedance_s: float = Field(1, ge=0, le=3)
    switch_epochs: int = Field(2, ge=1, le=3)
    fast_switch_probability: float = Field(.85, ge=.6, le=1)
    m7_n1_assist: bool = True
    m7_transition: bool = True
    m7_peer_column: int | Literal['auto'] | None = 'auto'
    n1_hold_next_w_epoch: bool = True
    n1_entry_assist: bool = True
    hold_s: float = Field(60, ge=0, le=90)


class ProtocolConfig(StrictModel):
    somno: SomnoOptions = Field(default_factory=SomnoOptions)
    participant: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    condition: Literal['baseline', 'sham', 'active'] = 'active'
    mode: Literal['live', 'replay'] = 'replay'
    input_profile: Literal['multimodal', 'eeg_eog', 'eeg_only'] = 'multimodal'
    classification_engine: Literal['rules', 'yasa_rolling', 'boundary4', 'channel_test'] = 'rules'
    eeg_indices: list[StrictInt] = Field(default_factory=lambda d:[0,1,2,3] if d.get('classification_engine')=='boundary4' else [0,2], min_length=1,max_length=16)
    online_eeg_column: int = Field(0, ge=0, le=15)
    online_eog_column: int = Field(0, ge=0, le=1)
    online_options: OnlineOptions = Field(default_factory=OnlineOptions)
    m6_profile_routing_enabled: bool = False
    m7_shadow_routing_enabled: bool = False
    m7_atr_input_enabled: bool = False
    eeg_position: str = Field('unknown', min_length=1, max_length=100)
    eeg_reference: str = Field('unknown', min_length=1, max_length=100)
    protocol_version: str = Field('multimodal-pink-v1', min_length=1, max_length=100)
    period: int = Field(1, ge=1, le=3)
    sequence: str = Field('', max_length=100)
    sound_pressure_dba: float | None = Field(None, ge=0, le=100)
    duration_s: int = Field(2700, ge=60, le=10800)
    window_s: float = Field(30, ge=30, le=60)
    step_s: float = Field(1, ge=.5, le=6)
    vote_s: float = Field(30, ge=5, le=60)
    minimum_votes: int = Field(3, ge=1, le=60)
    vote_fraction: float = Field(.7, ge=.5, le=1)
    stale_s: float = Field(2, ge=.5, le=5)
    raw_full_scale_uv: float = Field(187500, gt=0, le=10000000)
    mains_notch_hz: Literal[0, 50, 60] = 50
    invalid_fade_s: float = Field(2, ge=.1, le=30)
    ramp_s: float = Field(30, ge=5, le=120)
    master_gain: float = Field(.03, ge=0, le=.1)
    sound_control: Literal['stage_delta', 'stage'] = 'stage_delta'
    sound_protocol: Literal['custom', 'experiment_1', 'n2n3_am_bench', 'experiment_3'] = 'custom'
    delta_scale_uv: float = Field(50, ge=5, le=1000)
    delta_playout_s: float = Field(DEFAULT_DELTA_PLAYOUT_S, ge=0, le=.5)
    cutoff_w_hz: float = Field(15000, ge=1000, le=18000)
    cutoff_n1_hz: float = Field(2000, ge=200, le=10000)
    cutoff_n2_hz: float = Field(800, ge=100, le=5000)
    cutoff_n3_hz: float = Field(400, ge=100, le=2000)
    cutoff_rem_hz: float = Field(800, ge=100, le=5000)
    sham_decay_s: float = Field(600, ge=30, le=3600)
    template_id: str | None = Field(None, pattern=r'^[a-f0-9]{32}$')
    osc_enabled: bool = False
    osc_host: str = Field('127.0.0.1', min_length=1, max_length=253)
    osc_port: int = Field(9000, ge=1024, le=65535)
    eog_montage: str = Field('Bilateral periocular skin below outer canthi; separate channels with shared reference', min_length=1, max_length=300)
    eog_reference: str = Field('', max_length=200)
    eog_correlation_mode: Literal['either', 'opposed', 'same'] = 'either'
    thresholds: Thresholds = Field(default_factory=Thresholds)

    @model_validator(mode='after')
    def ordered(self):
        if len(set(self.eeg_indices))!=len(self.eeg_indices) or any(i<0 or i>=16 for i in self.eeg_indices):
            raise ValueError('请选互不重复的有效 EEG 通道')
        if self.classification_engine=='boundary4' and len(self.eeg_indices)!=4:
            raise ValueError('四导分期需 4 个不同输入。只测信号请选择自由通道测试')
        if self.classification_engine=='channel_test':
            if (self.input_profile!='eeg_only' or self.condition!='baseline' or self.osc_enabled or
                self.m7_atr_input_enabled or self.somno.enabled or self.m6_profile_routing_enabled or
                self.m7_shadow_routing_enabled or self.template_id or self.sound_protocol!='custom'):
                raise ValueError('自由通道测试仅记录 EEG，不进行分期或音乐控制')
            self.protocol_version='eeg-channel-test-v1'
        if self.classification_engine == 'boundary4':
            if (not self.m7_atr_input_enabled or self.input_profile != 'eeg_only'
                or self.online_eeg_column != 0 or self.window_s != 30 or self.duration_s > 3600
                or self.eeg_position.lower().replace(' ','') != 'fp1,fp2,c3,c4'
                or self.eeg_reference.upper().replace(' ','') not in ('REF','SRB2','REF(SRB2)')
                or self.raw_full_scale_uv != 187500 or self.sound_protocol!='custom'):
                raise ValueError('四导模式需 M7、Fp1,Fp2,C3,C4、REF (SRB2)、30 秒窗、时长不超过 3600 秒')
        if self.m7_atr_input_enabled and (
            self.classification_engine not in ('yasa_rolling','boundary4') or self.condition != 'baseline'
            or self.osc_enabled or self.somno.enabled or self.m6_profile_routing_enabled
            or self.m7_shadow_routing_enabled or self.duration_s <= 180
        ):
            raise ValueError('M7 ATR input requires online classification, more than 180 s, baseline, and all other audio routes disabled')
        if self.m7_shadow_routing_enabled:
            if self.m6_profile_routing_enabled:
                raise ValueError('M7 shadow routing and M6 profile routing are mutually exclusive')
            if self.condition != 'baseline' or self.osc_enabled:
                raise ValueError('M7 shadow routing requires baseline condition and OSC disabled')
            if self.somno.enabled:
                raise ValueError('M7 shadow routing cannot run the legacy Somno music controller')
        if self.m6_profile_routing_enabled and self.classification_engine != 'yasa_rolling':
            raise ValueError('M6 profile routing requires the five-stage yasa_rolling classifier')
        if self.m7_shadow_routing_enabled and self.classification_engine != 'yasa_rolling':
            raise ValueError('M7 shadow routing requires the five-stage yasa_rolling classifier')
        if self.m6_profile_routing_enabled and self.mode == 'live' and not self.online_audio_enabled:
            raise ValueError('M6 live profile routing requires an active online classification session')
        if self.somno.enabled:
            if self.classification_engine != 'yasa_rolling' or self.input_profile not in ('eeg_only', 'eeg_eog'):
                raise ValueError('SomnoSync uses the unchanged online EEG or EEG/EOG classifier')
            if self.online_eeg_column in self.somno.frontal_columns:
                raise ValueError('A frontal artifact-only column cannot also be the main staging EEG column')
            if self.somno.require_full_gates and (self.input_profile != 'eeg_eog' or len(self.somno.frontal_columns) != 2):
                raise ValueError('Full gates require real bilateral EOG and two separate frontal EEG columns')
            self.sound_protocol = 'custom'
            self.cutoff_w_hz, self.cutoff_n1_hz, self.cutoff_n2_hz, self.cutoff_n3_hz = 2500., 1200., 600., 400.
            self.cutoff_rem_hz = 400.
        if self.sound_protocol == 'experiment_3':
            raise ValueError('Phase-synchronized experiment 3 is not implemented or acoustically validated; use n2n3_am_bench only for engineering capture')
        if self.sound_protocol != 'custom':
            if not self.online_audio_enabled:
                raise ValueError('Research sound experiments require online classification, active condition and OSC enabled')
            self.sound_control = 'stage' if self.sound_protocol == 'experiment_1' else 'stage_delta'
            self.cutoff_n1_hz = self.cutoff_n2_hz = 2000.
            self.cutoff_n3_hz = 400.
        if self.input_profile == 'eeg_only' and self.classification_engine not in ('yasa_rolling','boundary4','channel_test'):
            raise ValueError('EEG-only requires the online five-stage classifier')
        if self.classification_engine in ('yasa_rolling','boundary4'):
            if self.input_profile == 'multimodal':
                raise ValueError('Online five-stage classifier supports EEG-only or EEG/EOG')
            if self.condition not in ('baseline', 'active') or self.osc_enabled != (self.condition == 'active'):
                raise ValueError('Online sound requires active condition and OSC enabled; baseline requires OSC disabled')
            if self.template_id:
                raise ValueError('Online five-stage sound uses stage-adaptive pink noise without a personal N3 template')
            if self.duration_s < 90:
                raise ValueError('Online five-stage sessions need at least 90 seconds; 600 seconds or longer is recommended')
            self.protocol_version = 'online-five-stage-osc-v2' if self.online_audio_enabled else 'online-five-stage-v1'
            if self.online_audio_enabled and self.sound_control == 'stage_delta':
                self.protocol_version = 'online-five-stage-delta-osc-v3'
            if self.sound_protocol != 'custom':
                self.protocol_version = ('online-exp1-constant-v1' if self.sound_protocol == 'experiment_1'
                                         else 'online-N2N3-AM-bench-v1')
        if self.input_profile == 'eeg_eog' and self.protocol_version in ('multimodal-pink-v1', 'eeg-eog-pink-v2'):
            self.protocol_version = 'eeg-eog-pink-v3'
        if not self.cutoff_w_hz >= self.cutoff_n1_hz >= self.cutoff_n2_hz >= self.cutoff_n3_hz:
            raise ValueError('Cutoff frequencies must decrease from W to N3')
        if self.minimum_votes * self.step_s > self.vote_s:
            raise ValueError('minimum_votes exceeds vote history')
        if self.somno.enabled:
            self.protocol_version = 'somnosync-music-v1'
        if self.classification_engine == 'boundary4':
            self.protocol_version = 'm7-boundary4-v1'
        return self

    @property
    def required_modalities(self):
        return INPUT_PROFILES[self.input_profile]

    @property
    def online_audio_enabled(self):
        return (not self.m7_shadow_routing_enabled and self.classification_engine == 'yasa_rolling'
                and self.condition == 'active' and self.osc_enabled)


class LslEvidence(StrictModel):
    source_id: str = Field(min_length=1, max_length=512)
    stream_name: str = Field(min_length=1, max_length=128)
    stream_uid: str = Field(min_length=1, max_length=512)
    sender_timestamps_s: list[float] = Field(min_length=1, max_length=5000)
    correction_s: float
    received_lsl_s: float
    receiver_origin_s: float
    postprocessing: Literal['manual_clock_correction_once']


class Packet(StrictModel):
    modality: Literal['eeg', 'eog', 'imu', 'emg']
    unit: Literal['uV', 'g']
    sample_rate_hz: float = Field(ge=10, le=2000)
    timestamps_s: list[float] = Field(min_length=1, max_length=5000)
    samples: list[list[float]] = Field(min_length=1, max_length=5000)
    clock_domain: Literal['session'] = 'session'
    lsl_evidence: LslEvidence | None = None

    @model_validator(mode='after')
    def shape(self):
        counts = {'eeg': (1, 16), 'eog': (2, 2), 'imu': (3, 3), 'emg': (1, 4)}
        lo, hi = counts[self.modality]
        if len(self.samples) != len(self.timestamps_s) or any(not lo <= len(r) <= hi for r in self.samples):
            raise ValueError('Expected samples × channels, EOG=2 and IMU=3 axes')
        if len({len(r) for r in self.samples}) != 1:
            raise ValueError('Channel count must be constant')
        if any(b <= a for a, b in zip(self.timestamps_s, self.timestamps_s[1:])) or self.timestamps_s[0] < 0:
            raise ValueError('Session timestamps must be nonnegative and strictly increasing')
        if self.unit != ('g' if self.modality == 'imu' else 'uV'):
            raise ValueError('IMU requires gravity units g; EEG/EOG/EMG require microvolts')
        if self.modality in ('eeg', 'emg') and self.sample_rate_hz < 100:
            raise ValueError('EEG/EMG require at least 100 Hz')
        if self.modality == 'eog' and self.sample_rate_hz < 25:
            raise ValueError('EOG requires at least 25 Hz')
        if self.lsl_evidence and len(self.lsl_evidence.sender_timestamps_s) != len(self.samples):
            raise ValueError('LSL raw timestamp count must match samples')
        return self
