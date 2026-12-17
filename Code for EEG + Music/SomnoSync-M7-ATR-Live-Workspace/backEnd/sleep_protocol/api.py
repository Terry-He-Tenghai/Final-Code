from pathlib import Path
import json
import time
from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import Field, model_validator
from .config import ProtocolConfig, Packet, StrictModel, INPUT_PROFILES, SOFTWARE_RELEASE, OnlineOptions
from .service import ProtocolService
from .audio import render_preview
from .adapters import lsl_stream, brainflow_eeg
from .replay import run_demo
from .research import crossover_schedule, independent_endpoints, paired_analysis, mixed_effects
from .timing import DEFAULT_DELTA_PLAYOUT_S, ONLINE_CONTROL_INTERVAL_S, ACQUISITION_POLL_S, LSL_PULL_TIMEOUT_S
from .m7_player import M7Player
from .m7_player import DEFAULT_PYTHON as M7_DEFAULT_PYTHON
import os
import sys

router = APIRouter(prefix='/api/sleep-protocol', tags=['multimodal-sleep-protocol'])
service = ProtocolService(Path(__file__).resolve().parents[1] / 'protocol_data')
m7_player = M7Player(service, project=os.environ.get('EEG_M7_PLAYER_PROJECT', None) or
                     Path(__file__).resolve().parents[3] / 'SomnoSync_M7_Live_ATR' / 'M6_music_project',
                     python=os.environ.get('EEG_M7_PLAYER_PYTHON', None) or
                     M7_DEFAULT_PYTHON)
legacy_running = lambda: False


@router.get('/capabilities')
def capabilities():
    from importlib.util import find_spec
    try:
        cut=float(json.loads((m7_player.project/'config/m7_adaptive_bounds.json').read_text(encoding='utf-8'))['control']['confidence_threshold'])
    except (OSError,ValueError,KeyError,TypeError):
        cut=None
    return {'software_release': SOFTWARE_RELEASE,
            'somnosync': {'enabled': True, 'conditions': ['fixed','sham','realtime'],
                'feature_interval_s': 2, 'calibration_s': 180, 'raw_epoch_s': 30,
                'osc_address': '/somno/control', 'osc_fields': 16, 'max_patch': 'max/somnosync_music.maxpat',
                'endpoint': 'first start of four consecutive raw N2 epochs after lights out',
                'manual_lights_out': True, 'clinical_staging': False, 'hardware_validation': False},
            'input_profiles': {name: list(modalities) for name, modalities in INPUT_PROFILES.items()},
            'm6_layer2': {'available': True, 'optional': True, 'default_enabled': False,
                'stages_with_profiles': ['W', 'N1', 'N2', 'N3', 'REM'],
                'profile_route': 'observe_queue_only', 'max_osc_send': False,
                'asymmetric_w_recovery': {'confidence': 0.85, 'dwell_s': 90},
                'phrase_boundary_required': True},
            'boundary4': {'monitor_version':25,'map_id':'baseline80_floor225','music_threshold':cut,'legacy_installed':find_spec('yasa') is not None,'channels':['Fp1','Fp2','C3','C4'], 'sample_rate_hz':250, 'epoch_s':30,
                          'engine':'boundary4', 'rule':'consensus', 'hardware_validated':False},
            'm7_atr_input': {'optional': True, 'default_enabled': False, 'calibration_s': 180,
                'status_field': 'm7_atr_input', 'player': 'local M7 playback API',
                'renderer':'original-max-osc','osc_target':'127.0.0.1:9000'},
            'm7_layer2': {'available': True, 'optional': True, 'default_enabled': False,
                'mode': 'shadow_only', 'audio_authorized': False,
                'required_condition': 'baseline', 'legacy_audio_blocked': True,
                'incompatible_options': ['m6_profile_routing_enabled', 'osc_enabled', 'somno.enabled'],
                'input': 'Phase-O stable five-stage epoch records plus raw EEG stream freshness',
                'arousal': 'not supplied by current Phase-O classifier; stage endpoints only',
                'max_osc_send': False, 'phrase_window_s': 9.0,
                'boundary_endpoint': '/api/sleep-protocol/m7/phrase-boundary'},
            'online_classifier': {'engine': 'yasa_rolling', 'stages': ['W', 'N1', 'N2', 'N3', 'REM'],
                'minimum_context_s': 60, 'recommended_context_s': 300, 'epoch_s': 30, 'history_s': 600,
                'provisional': True, 'audio_control': True, 'audio_control_optional': True, 'eeg_only_supported': True,
                'sound_mapping': {'W':15000,'N1':2000,'N2':800,'N3':400,'REM':800},
                'sound_class_source': 'stable_class_with_fresh_model_prediction',
                'sound_controls': ['stage_delta', 'stage'], 'default_sound_control': 'stage_delta',
                'delta_control': {'band_hz':[.5,4], 'causal':True, 'warmup_s':10, 'playout_delay_s':DEFAULT_DELTA_PLAYOUT_S,
                    'playout_range_s':[0,.5], 'playout_presets_s':[.1,.2,.5],
                    'control_interval_s':ONLINE_CONTROL_INTERVAL_S, 'board_poll_s':ACQUISITION_POLL_S,
                    'lsl_pull_timeout_s':LSL_PULL_TIMEOUT_S, 'max_envelope_ramp_ms':10,
                    'timing_scope':'source host timestamp to control; not measured ADC-to-ear delay',
                    'selection':'past interpolation; bounded latest received past sample when buffer unavailable; no waveform prediction',
                    'default_scale_uv':50, 'osc_fields':9, 'signal_wav':True, 'phase_locked':False,
                    'modulation_stages':['N2','N3'],
                    'stage_gate':'fresh raw and stable classes both in N2/N3; W/N1/REM retain envelope 1',
                    'availability_gates':'Delta availability gates sound only when N2/N3 modulation is eligible'},
                'sound_protocols': {'experiment_1':'stage-filtered constant digital gain; envelope 1',
                    'n2n3_am_bench':'N2/N3 live Delta amplitude feedback; not phase-locked experiment 3',
                    'experiment_3':'not implemented; blocked as formal condition pending phase control and acoustic validation',
                    'W_REM':'full-band bypass; REM is an explicit engineering convention pending protocol clarification',
                    'N1_N2_cutoff_hz':2000,'N3_cutoff_hz':400},
                'default_temporal_context':'causal_session','feature_history_max_epochs':360,
                'timeline':'elapsed acquisition time / predeclared session duration; approximation, not future samples',
                'online_options': OnlineOptions().model_dump(), 'raw_and_stable_classes_separate': True},
            'eeg_eog': {'wrist_required': False, 'wrist_motion_veto': False,
                        'protocol_version': 'eeg-eog-pink-v3', 'default_mains_notch_hz': 50,
                        'analysis_bands_hz': {'eeg': [.5, 35], 'eog_quality': [.1, 15], 'slow_eog': [.1, .5]},
                        'raw_ptp_is_filtered_limit': False,
                        'stages': ['UNKNOWN', 'W', 'N1', 'N2', 'N3'], 'clinical_staging': False,
                        'personal_n3_live_active_required': True}}


class Start(ProtocolConfig):
    record_mix: bool = True
    allow_return_preset: bool = False
    source: Literal['external', 'lsl', 'brainflow'] = 'lsl'
    lsl_streams: dict[Literal['eeg', 'eog', 'imu', 'emg'], str] = Field(default_factory=lambda data: {
        m: {'eeg': 'SleepEEG', 'eog': 'SleepEOG', 'imu': 'SleepIMU', 'emg': 'SleepEMG'}[m]
        for m in INPUT_PROFILES[data.get('input_profile', 'multimodal')]})
    lsl_source_ids: dict[Literal['eeg', 'eog', 'imu', 'emg'], str] = Field(default_factory=dict)
    board_ip: str = Field('192.168.4.1', max_length=253)
    board_port: int = Field(12345, ge=1024, le=65535)
    board_channels: Literal[8, 16] = 16
    eog_indices: list[int] = Field(default_factory=lambda data: [] if data.get('input_profile') == 'eeg_only' else [6, 7], max_length=2)
    emg_indices: list[int] = Field(default_factory=list, max_length=4)
    wiring_verified: bool = False

    @model_validator(mode='after')
    def sources(self):
        if self.somno.enabled and self.source == 'brainflow' and any(c >= len(self.eeg_indices) for c in self.somno.frontal_columns):
            raise ValueError('Frontal artifact columns must exist in the acquired EEG input list')
        if self.input_profile != 'multimodal' and self.emg_indices:
            raise ValueError('EEG/EOG profile does not use EMG board channels')
        if self.input_profile == 'eeg_only' and self.eog_indices:
            raise ValueError('EEG-only must not configure EOG channels')
        if self.input_profile != 'multimodal' and self.source == 'brainflow':
            # The supported board adapter explicitly configures gain 24 and a 4.5V reference.
            self.raw_full_scale_uv = 187500
        if self.mode == 'replay':
            self.source = 'external'
            self.lsl_streams = {}
            self.lsl_source_ids = {}
        indices = self.eeg_indices + self.eog_indices + self.emg_indices
        if len(indices) != len(set(indices)) or any(i < 0 or i >= self.board_channels for i in indices):
            raise ValueError(f'Board channels must be distinct zero-based indices 0–{self.board_channels - 1}')
        if self.eog_indices and len(self.eog_indices) != 2:
            raise ValueError('EOG requires exactly two board channels')
        if self.classification_engine == 'yasa_rolling' and self.source == 'brainflow' and self.online_eeg_column >= len(self.eeg_indices):
            raise ValueError('Online EEG column must exist in the configured EEG input list')
        if self.mode == 'live' and not self.wiring_verified:
            raise ValueError('Verify electrode positions, units, reference and thresholds before live use')
        if self.mode == 'live' and self.source == 'external':
            raise ValueError('Live multimodal synchronization requires LSL; HTTP packets are replay-only')
        if self.mode == 'live' and set(self.lsl_streams) != set(self.required_modalities):
            raise ValueError('Configure names for EEG only' if self.input_profile == 'eeg_only' else
                             'Configure names for EEG and EOG only' if self.input_profile == 'eeg_eog' else
                             'Configure names for all four LSL streams')
        if self.mode == 'live' and self.input_profile == 'eeg_eog' and not self.eog_reference.strip():
            raise ValueError('Record the verified EOG reference electrode position')
        if any(not 1 <= len(name) <= 128 for name in self.lsl_streams.values()):
            raise ValueError('LSL stream names must have 1–128 characters')
        if len(set(self.lsl_streams.values())) != len(self.lsl_streams):
            raise ValueError('Each modality requires a distinct LSL stream name')
        if any(not value.strip() or len(value) > 512 for value in self.lsl_source_ids.values()):
            raise ValueError('Source IDs must be nonempty and at most 512 characters')
        if len(set(self.lsl_source_ids.values())) != len(self.lsl_source_ids):
            raise ValueError('Each modality requires a distinct LSL source ID')
        if not set(self.lsl_source_ids).issubset(self.lsl_streams):
            raise ValueError('Source IDs must refer to configured modalities')
        return self


class M6PhraseBoundaryRequest(StrictModel):
    boundary_time_s: float = Field(ge=0, le=10800)


class M7PhraseBoundaryRequest(StrictModel):
    boundary_time_s: float = Field(ge=0, le=10800)


class M7PlayerStart(StrictModel):
    fixed_w: bool = False


class TemplateRequest(StrictModel):
    participant: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    source: str = Field(min_length=1, max_length=500)
    sample_rate_hz: int = Field(ge=100, le=1000)
    values_uv: list[float] = Field(min_length=1000, max_length=120000)
    verified_n3: bool


def invoke(action):
    try:
        return action()
    except (ValueError, FileNotFoundError, ImportError) as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post('/start')
def start(request: Start):
    if legacy_running():
        raise HTTPException(409, 'Stop the existing EEG/music acquisition before starting this protocol')
    config = ProtocolConfig.model_validate(request.model_dump(include=set(ProtocolConfig.model_fields)))
    with m7_player.lock:
        if m7_player.status()['running']:
            raise HTTPException(409,'请先停止 Max 联调或当前播放器，再开始采集')
        result = invoke(lambda: service.start(config,record_mix=request.record_mix))
        if config.classification_engine in ('boundary4','channel_test'):
            from .selected import mapping
            with service.lock:
                service.state['allow_return_preset']=bool(request.allow_return_preset and config.classification_engine=='boundary4')
                service.state['channel_map']=mapping(config.eeg_indices,request.source,config.classification_engine=='boundary4')
                service.state['channel_settings']=dict(source=request.source,board_channels=request.board_channels,
                    board_ip=request.board_ip,stream=request.lsl_streams.get('eeg','SleepEEG'))
                service._save()
    source_ids = dict(request.lsl_source_ids)
    if request.source == 'brainflow':
        for modality, indices in [('eeg', request.eeg_indices), ('eog', request.eog_indices), ('emg', request.emg_indices)]:
            if indices:
                source_ids[modality] = 'sleep-protocol-' + result['id'] + '-' + modality
        brainflow_eeg(service, request.board_ip, request.board_port, request.eeg_indices,
                      request.eog_indices, request.emg_indices, request.lsl_streams, source_ids,
                      board_channels=request.board_channels)
    for modality, name in request.lsl_streams.items():
        lsl_stream(service, modality, name, source_ids.get(modality),from_board=request.source=='brainflow')
    with service.lock:
        service.state['lsl_inputs'] = {'names': request.lsl_streams, 'source_ids': source_ids,
                                       'board_publishes_to_lsl': request.source == 'brainflow'}
        if request.source == 'brainflow':
            service.state['lsl_inputs']['board'] = {'channels': request.board_channels,
                'eeg_indices': request.eeg_indices, 'eog_indices': request.eog_indices,
                'emg_indices': request.emg_indices, 'index_base': 0, 'sample_rate_hz': 250,
                'gain': 24, 'reference_mode': 'shared_SRB2', 'board_ip': request.board_ip}
        service._save()
    return service.status()


@router.post('/m6/phrase-boundary')
def m6_phrase_boundary(request: M6PhraseBoundaryRequest):
    return invoke(lambda: service.m6_phrase_boundary(request.boundary_time_s))


@router.post('/m7/phrase-boundary')
def m7_phrase_boundary(request: M7PhraseBoundaryRequest):
    return invoke(lambda: service.m7_phrase_boundary(request.boundary_time_s))


@router.post('/stop')
def stop():
    with m7_player.lock:
        m7_player.stop()
        return service.stop()


@router.get('/m7/player')
def m7_player_status():
    return m7_player.status()


class MaxCheck(StrictModel):
    source: Literal['synthetic']


@router.get('/m7/test-mix')
def test_mix():
    t=m7_player.test_capture
    if not t or t.job.is_alive() or not (t.path/'max_mix.wav').is_file():
        raise HTTPException(404,'本次联调没有已关闭的录音')
    return FileResponse(t.path/'max_mix.wav',filename='MaxTest_'+t.sid[:8]+'.wav',media_type='audio/wav')

@router.post('/m7/player/test')
def test_m7_player(request: MaxCheck):
    return invoke(m7_player.test)


@router.post('/m7/player/start')
def start_m7_player(request: M7PlayerStart):
    return invoke(lambda: m7_player.start('http://127.0.0.1:8012', fixed_w=request.fixed_w))


@router.post('/m7/player/stop')
def stop_m7_player():
    return m7_player.stop()


@router.post('/somno/lights-out')
def lights_out():
    return invoke(service.lights_out)


@router.post('/somno/emergency-stop')
def emergency_stop():
    return invoke(service.emergency_stop)


@router.get('/status')
def status():
    result = service.status()
    if service.running and service.config.mode == 'live':
        result['receiver_lsl_session_time_s'] = service.session_time()
    return result


@router.get('/lsl/streams')
def discover_lsl(include_diagnostics: bool = False):
    def discover():
        import pylsl
        return [{'name': info.name(), 'source_id': info.source_id(), 'type': info.type(),
                 'channels': info.channel_count(), 'sample_rate_hz': info.nominal_srate(),
                 'hostname': info.hostname()} for info in pylsl.resolve_streams(wait_time=1)
                if include_diagnostics or info.type().upper() in ('EEG', 'EOG', 'IMU', 'EMG')]
    return invoke(discover)


@router.post('/packets')
def packets(packet: Packet, session_id: str = Query(pattern=r'^[a-f0-9]{32}$')):
    if service.running and service.config.mode == 'live':
        raise HTTPException(409, 'Live packets must arrive through LSL inlets')
    return invoke(lambda: service.ingest(packet, session_id=session_id))


@router.post('/tick')
def tick():
    if not service.running or service.config.mode != 'replay':
        raise HTTPException(409, 'Manual clock advancement is replay-only')
    return service.tick()


@router.post('/demo')
def demo():
    if not service.running or service.config.mode != 'replay':
        raise HTTPException(409, 'Start a replay session first')
    return invoke(lambda: run_demo(service))


@router.post('/templates')
def template(request: TemplateRequest):
    return invoke(lambda: service.templates.create(request.values_uv, request.sample_rate_hz,
        request.participant, request.source, verified_n3=request.verified_n3).metadata)


@router.get('/templates')
def templates():
    result = []
    for path in sorted(service.templates.root.glob('*.json')):
        payload = json.loads(path.read_text(encoding='utf8'))
        payload.pop('envelope', None)
        result.append(payload)
    return result


class ScoredTemplateRequest(StrictModel):
    session_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    start_s: float = Field(ge=0)
    end_s: float = Field(gt=0)
    channel: int = Field(0, ge=0, le=15)


@router.post('/templates/from-session')
def scored_template(request: ScoredTemplateRequest):
    return invoke(lambda: service.templates.from_scored_session(service.root / 'sessions' / request.session_id,
        request.start_s, request.end_s, request.channel).metadata)


@router.get('/events')
def events(limit: int = Query(1200, ge=1, le=1200)):
    with service.lock:
        return list(getattr(service, 'history', []))[-limit:]


@router.get('/m7/visualization')
def m7_visualization():
    """Bounded in-memory EEG preview and one row per completed model epoch."""
    with service.lock:
        buffer = getattr(service, 'buffer', None)
        eeg = buffer.streams.get('eeg') if buffer is not None else None
        wave = None
        if eeg is not None and eeg.times.size:
            start = eeg.times.searchsorted(eeg.times[-1] - 8)
            wave = {'timestamps_s': eeg.times[start:].tolist(),
                    'samples_uv': eeg.values[start:].tolist(), 'sample_rate_hz': eeg.rate}
        session=service.state.get('id')
        monitor=getattr(getattr(service,'m7_atr',None),'monitor',None)
        now=service.state.get('elapsed_s',0.) or 0.
        current = monitor.snapshot(now) if monitor is not None else None
        selected=service.state.get('channel_map',[])
        signals=None
        if session and service.config.classification_engine=='channel_test':
            from .selected import preview
            labels=[r['port'] for r in selected]
            signals=preview(eeg,labels,service.config.raw_full_scale_uv,now,service.config.stale_s)
        data={'session_id':session,'running':service.running,'wave':wave,'elapsed_s':now,
              'channel_map':selected,'test_signals':signals,
              'aux_rows':list(getattr(service,'aux_rows',[])), 'aux_error':getattr(service,'aux_error',None),
              'epochs':list(getattr(service,'visual_epochs',[])),'monitor':current}
    if current is not None and session:
        from .monitor import player_tail
        current['player']=player_tail(m7_player.output_root/session/'controller_live.jsonl')
    return data


@router.get('/sessions')
def sessions():
    return [json.loads(p.read_text(encoding='utf8')) for p in sorted((service.root / 'sessions').glob('*/session.json'))]


@router.get('/sessions/{identifier}/{kind}')
def evidence(identifier: str, kind: Literal['raw', 'events', 'session']):
    if len(identifier) != 32 or any(c not in '0123456789abcdef' for c in identifier):
        raise HTTPException(404)
    path = service.root / 'sessions' / identifier / (kind + ('.json' if kind == 'session' else '.jsonl'))
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, filename=path.name)


@router.get('/sessions/{identifier}/download/{kind}')
def export_session(identifier: str, kind: Literal['eeg.csv', 'eog.csv', 'classifications.csv', 'controls.csv', 'session.zip',
    'features-2s.csv','staging-30s.csv','baseline.json','endpoints.json','events-audit.jsonl',
    'delta.png','delta.csv','delta-epochs.csv','delta-report.html','delta-report.zip',
    'delta.wav','delta-envelope.wav','delta-wav.csv','delta-wav.json'],
    column: int | None=Query(None,ge=0,le=15), start: float | None=Query(None,ge=0,le=10800)):
    from .exports import export_recording
    from starlette.background import BackgroundTask
    if len(identifier) != 32 or any(c not in '0123456789abcdef' for c in identifier):
        raise HTTPException(404)
    directory = service.root / 'sessions' / identifier
    if not (directory / 'session.json').is_file():
        raise HTTPException(404)
    if json.loads((directory / 'session.json').read_text(encoding='utf8')).get('running'):
        raise HTTPException(409, 'Stop and save this session before exporting')
    path = invoke(lambda: export_recording(directory, kind,column=column,start=start))
    media = ('application/zip' if kind.endswith('.zip') else 'image/png' if kind.endswith('.png')
             else 'audio/wav' if kind.endswith('.wav') else 'application/json' if kind.endswith('.json')
             else 'text/html; charset=utf-8' if kind.endswith('.html') else 'text/csv; charset=utf-8')
    return FileResponse(path, filename=f'{identifier}-{kind}',
                        media_type=media,
                        background=BackgroundTask(path.unlink, missing_ok=True))


@router.get('/sessions/{identifier}/analysis/delta')
def delta_summary(identifier: str,column: int | None=Query(None,ge=0,le=15)):
    if len(identifier)!=32 or any(c not in '0123456789abcdef' for c in identifier):raise HTTPException(404)
    directory=service.root/'sessions'/identifier
    if not (directory/'session.json').is_file():raise HTTPException(404)
    if json.loads((directory/'session.json').read_text(encoding='utf8')).get('running'):
        raise HTTPException(409,'Stop and save this session before generating Delta report')
    from .delta import ensure_report
    _,summary=invoke(lambda:ensure_report(directory,column))
    return summary


@router.get('/preview.wav')
def preview(seconds: int = Query(10, ge=1, le=30)):
    path = service.root / 'previews'
    path.mkdir(parents=True, exist_ok=True)
    output = path / f'pink-{seconds}.wav'
    render_preview(output, seconds=seconds)
    return FileResponse(output, media_type='audio/wav')


class Allocation(StrictModel):
    participants: list[str] = Field(min_length=3, max_length=300)
    seed: int = Field(42, ge=0)


@router.post('/schedule')
def schedule(request: Allocation):
    if any(not p or not all(ch.isalnum() or ch in '_-' for ch in p) for p in request.participants):
        raise HTTPException(422, 'Use nonidentifying participant IDs')
    return invoke(lambda: crossover_schedule(request.participants, request.seed))


class Epoch(StrictModel):
    start_s: float = Field(ge=0)
    duration_s: Literal[30] = 30
    stage: Literal['W', 'N1', 'N2', 'N3', 'REM', 'UNKNOWN']


class Annotation(StrictModel):
    scorer: str = Field(min_length=1, max_length=100)
    reference_source: str = Field(min_length=1, max_length=500)
    verified_reference: Literal[True]
    condition_verified: Literal[True]
    definition: Literal['first_sleep', 'sustained_sleep_60s', 'first_n2'] = 'first_sleep'
    lights_off_s: float = Field(ge=0)
    recording_end_s: float = Field(gt=0, le=10800)
    epochs: list[Epoch] = Field(min_length=1, max_length=1000)


@router.put('/sessions/{identifier}/annotation')
def annotate(identifier: str, request: Annotation):
    if len(identifier) != 32 or any(c not in '0123456789abcdef' for c in identifier):
        raise HTTPException(404)
    path = service.root / 'sessions' / identifier
    if not (path / 'session.json').is_file():
        raise HTTPException(404)
    session = json.loads((path / 'session.json').read_text(encoding='utf8'))
    if session['running'] or session['config']['mode'] != 'live' or not session.get('raw_complete'):
        raise HTTPException(409, 'Only ended live sessions with complete raw writes accept clinical endpoint annotations')
    if request.recording_end_s > session.get('elapsed_s', 0) + 1:
        raise HTTPException(422, 'Annotation extends beyond recorded session')
    endpoints = invoke(lambda: independent_endpoints([e.model_dump() for e in request.epochs],
        request.lights_off_s, request.recording_end_s, request.scorer, request.definition))
    payload = {**request.model_dump(), 'endpoints': endpoints}
    temporary = path / 'annotation.tmp'
    temporary.write_text(json.dumps(payload, allow_nan=False, ensure_ascii=False, indent=2), encoding='utf8')
    temporary.replace(path / 'annotation.json')
    return payload


@router.get('/analysis')
def analysis(include_mixed_model: bool = False,
             definition: Literal['first_sleep', 'sustained_sleep_60s', 'first_n2'] = 'first_sleep',
             input_profile: Literal['multimodal', 'eeg_eog'] | None = None,
             protocol_version: str | None = Query(None, min_length=1, max_length=100)):
    rows = []
    for path in sorted((service.root / 'sessions').glob('*/annotation.json')):
        annotation = json.loads(path.read_text(encoding='utf8'))
        if annotation['definition'] != definition:
            continue
        session = json.loads((path.parent / 'session.json').read_text(encoding='utf8'))
        if session['running'] or not session.get('raw_complete') or session['config']['mode'] != 'live':
            continue
        profile = session['config'].get('input_profile', 'multimodal')
        if input_profile is not None and profile != input_profile:
            continue
        if protocol_version is not None and session['config'].get('protocol_version') != protocol_version:
            continue
        rows.append({**session['config'], 'input_profile': profile, **annotation['endpoints']})
    result = {'definition': definition, 'input_profile': input_profile, 'protocol_version': protocol_version, 'rows': rows,
              'paired': invoke(lambda: paired_analysis(rows))}
    if include_mixed_model:
        try:
            result['mixed_model'] = mixed_effects(rows)
        except (ValueError, ImportError, RuntimeError) as exc:
            result['mixed_model'] = {'unavailable': str(exc)}
    return result
