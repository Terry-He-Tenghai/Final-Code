"""One bounded session, raw JSONL evidence, watchdog, independent scoring clock."""
import copy
import json
from pathlib import Path
import threading
import time
import uuid
from collections import deque
from .config import Packet, ProtocolConfig, SOFTWARE_RELEASE
from .fusion import FusionBuffer
from .features import extract, candidate, check_raw_quality
from .decision import StageGate
from .audio import TemplateStore
from .control import Controller, OscOutput
from .input_checks import stream_health
from .preprocessing import raw_metrics
from .delta_control import DeltaControl
from .timing import ONLINE_CONTROL_INTERVAL_S


class ProtocolService:
    def __init__(self, root):
        self.root = Path(root)
        self.templates = TemplateStore(self.root / 'templates')
        self.lock = threading.RLock()
        self.running = False
        self.state = {'running': False, 'stage': 'UNKNOWN', 'scope': 'experimental_research_protocol'}
        self.stop_event = threading.Event()
        self.thread = None
        self.adapters = []
        self.m6_router = None
        self.m7_router = None

    def start(self, config: ProtocolConfig, *, record_mix=False):
        with self.lock:
            if self.running:
                raise ValueError('A protocol session is already running')
            # Revalidate before creating any output, including callers that
            # used model_construct/model_copy. Own a snapshot so later changes
            # to the caller's config cannot change the running session's route.
            config = type(config).model_validate(config.model_dump())
            self.adapters = [t for t in self.adapters if t.is_alive()]
            if self.adapters or (self.thread is not None and self.thread.is_alive()):
                raise ValueError('Previous session workers are stopping; retry after they release the device')
            if getattr(self, 'online', None) and self.online.busy:
                raise ValueError('Previous classifier job is stopping; retry in a few seconds')
            four = None
            if config.classification_engine == 'boundary4':
                from .online import OnlineClassifier
                from .boundary4.live import Scorer, Models
                try:
                    four = Scorer(Models(), config.raw_full_scale_uv)
                except Exception as exc:
                    raise ValueError(f'无法载入四导模型，已取消启动。{exc}') from exc
            if config.classification_engine == 'yasa_rolling':
                from .online import OnlineClassifier, check_online_environment
                check_online_environment()
            template = self.templates.load(config.template_id) if config.template_id else None
            if template and template.metadata['participant'] != config.participant:
                raise ValueError('Personal N3 template belongs to a different participant')
            if config.mode == 'live' and template and template.metadata.get('synthetic'):
                raise ValueError('Synthetic templates cannot be used as personal live N3 data')
            if config.mode == 'live' and config.condition == 'active' and template is None and not config.online_audio_enabled:
                raise ValueError('Active live protocol requires a verified personal N3 template')
            output = OscOutput(config)
            self.config, self.buffer, self.gate = config, FusionBuffer(
                keep_s=660 if config.classification_engine == 'yasa_rolling' or (config.m7_atr_input_enabled and config.online_options.m7_n1_assist) else 90,
                modalities=config.required_modalities), StageGate(config)
            self.controller, self.output = Controller(config, template), output
            self.delta_control = DeltaControl(config.raw_full_scale_uv, config.delta_scale_uv, config.delta_playout_s)
            self.control_interval_s = ONLINE_CONTROL_INTERVAL_S if config.online_audio_enabled else .05
            self.last_control_elapsed = None
            self.next_online_state_save_s = 1.
            self.identifier = uuid.uuid4().hex
            self.path = self.root / 'sessions' / self.identifier
            self.path.mkdir(parents=True)
            self.somno = None
            if config.somno.enabled:
                from .somno import SomnoRuntime
                try:
                    self.somno = SomnoRuntime(config, self.path, self.root / 'sessions')
                except Exception:
                    output.stop()
                    raise
                self.control_interval_s = .05
            self.raw = (self.path / 'raw.jsonl').open('w', encoding='utf8')
            self.events = (self.path / 'events.jsonl').open('w', encoding='utf8')
            self.online = OnlineClassifier(config, self.identifier, four=four) if config.classification_engine in ('yasa_rolling','boundary4') else None
            self.m6_router = None
            self.m7_router = None
            self.m7_atr = None
            if config.m7_atr_input_enabled:
                from .m7_atr import M7ATRInput
                self.m7_atr = M7ATRInput(config, self.path / 'm7_atr_features.jsonl')
            if config.m6_profile_routing_enabled:
                from .m6_music import M6ProfileRouter
                self.m6_router = M6ProfileRouter(
                    self.path / 'm6_music_events.jsonl',
                    self.root.parent / 'sleep_protocol' / 'm6_control' / 'm6_control_config.json',
                )
                self.state['m6_music'] = {
                    'enabled': True, 'mode': 'observe_queue_only',
                    'current_profile_stage': self.m6_router.runtime.scheduler.current_stage,
                    'pending_profile': None,
                    'max_osc_send': False,
                }
            elif config.m7_shadow_routing_enabled:
                from .m7_phaseO import M7PhaseORouter
                self.m7_router = M7PhaseORouter(
                    self.path / 'm7_shadow_events.jsonl',
                    self.root.parent.parent / 'M6_music_project',
                )
            self.classification_file = ((self.path / 'classifications.jsonl').open('w', encoding='utf8')
                                        if self.online else None)
            self.started = time.monotonic()
            self.lsl_origin_s = None
            if config.mode == 'live':
                import pylsl
                self.lsl_origin_s = pylsl.local_clock()
            self.last_scored = float('-inf')
            self.valid_until = float('-inf')
            self.veto_until = float('-inf')
            self.quality_until = float('-inf')
            self.quality_reason = None
            self.replay_time = 0.
            self.last_received = {}
            self.stopped_receive_elapsed = None
            self.seq = 0
            self.history = deque(maxlen=1200)
            from .aux_online import OnlineClassifier as Auxiliary
            self.aux_rows = deque(maxlen=360)
            self.aux_error = None
            self.aux = (Auxiliary(config,self.identifier) if self.online and config.m7_atr_input_enabled
                        and config.online_options.m7_n1_assist else None)
            self.visual_epochs = deque(maxlen=360)
            self.running = True
            self.write_error = None
            self.stop_event = threading.Event()
            self.state = {'running': True, 'id': self.identifier, 'stage': 'UNKNOWN', 'confirmed': False,
                          'reason': 'collecting_multimodal_window', 'config': config.model_dump(),
                          'template': template.metadata if template else None, 'features': None,
                          'scope': 'experimental_rules_not_clinical_staging', 'raw_complete': False}
            if self.m6_router is not None:
                self.state['m6_music'] = {
                    'enabled': True, 'mode': 'observe_queue_only',
                    'current_profile_stage': self.m6_router.runtime.scheduler.current_stage,
                    'pending_profile': None, 'max_osc_send': False,
                }
            if self.m7_router is not None:
                self.state['m7_music'] = {
                    'enabled': True, 'mode': 'shadow_only', 'audio_authorized': False,
                    'confirmed_stage': 'UNKNOWN', 'note': 'Phase-O to M7 adapter is observing only; no OSC audio output.'
                }
            self.state['audio_routing'] = {
                'owner': ('legacy_somno_osc' if config.somno.enabled else 'legacy_sleep_osc')
                         if config.osc_enabled else 'none',
                'osc_enabled': config.osc_enabled,
                'm7_shadow_only': config.m7_shadow_routing_enabled,
                'legacy_audio_blocked': config.m7_shadow_routing_enabled,
            }
            self.state['required_modalities'] = list(config.required_modalities)
            self.state['software_release'] = SOFTWARE_RELEASE
            if config.classification_engine in ('boundary4','channel_test'):
                from .selected import mapping
                self.state['channel_map']=mapping(config.eeg_indices,'external',config.classification_engine=='boundary4')
            if config.classification_engine=='channel_test':
                self.state.update(scope='signal_test_only',reason='channel_test',monitor_release='EEG4_v2.5_Max',
                                  classification={'status':'disabled','valid':False})
            if self.online:
                self.state['scope'] = 'rolling_online_unvalidated'
                if four is not None:
                    from .boundary4.live import VERSION
                    self.state.update(scope='boundary4_online_experimental', stage_model=VERSION,monitor_release='EEG4_v2.5_Max',music_renderer='original-max-osc',music_mapping='baseline80_floor225')
            self.state['quality'] = None
            self.state['capabilities'] = {'wrist_motion_veto': config.input_profile == 'multimodal',
                'motion_evidence': 'imu_emg' if config.input_profile == 'multimodal' else 'not_available',
                'raw_rail_check': config.input_profile in ('eeg_eog', 'eeg_only'),
                'amplitude_domain': 'filtered_analysis_band' if config.input_profile in ('eeg_eog', 'eeg_only') else 'legacy',
                'clinical_staging': False}
            self.state['clock'] = {'domain': 'receiver_lsl' if config.mode == 'live' else 'recorded_session',
                                   'lsl_origin_s': self.lsl_origin_s,
                                   'correction': 'sender_timestamp + inlet.time_correction() - lsl_origin_s',
                                   'resampling_after_clock_correction': True}
            self.mix=None
            if config.mode=='live' and four is not None and record_mix:
                from .record25 import Capture
                import pylsl
                self.mix=Capture(self.path,lambda origin=self.lsl_origin_s:pylsl.local_clock()-origin)
                self.state['mix']=self.mix.status
            self._save()
            if config.mode == 'live':
                self.thread = threading.Thread(target=self._worker, args=(self.stop_event, self.identifier), daemon=True, name='sleep-protocol')
                self.thread.start()
            return self.status()

    def _save(self):
        if self.config.mode == 'live':
            self.state['stream_health'] = self._health()
        target = self.path / 'session.json'
        temporary = target.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.state, ensure_ascii=False, allow_nan=False, indent=2), encoding='utf8')
        temporary.replace(target)

    def status(self):
        with self.lock:
            state = copy.deepcopy(self.state)
            if getattr(self,'mix',None):state['mix']=self.mix.status.copy()
            if hasattr(self, 'config') and self.config.mode == 'live':
                state['stream_health'] = self._health()
            return state

    def _health(self):
        receive_now = (time.monotonic() - self.started if self.running
                       else self.stopped_receive_elapsed)
        sample_now = self.session_time() if self.running else self.state.get('elapsed_s', 0.)
        return stream_health(self.state.get('streams', {}), self.last_received,
                             receive_now, sample_now, self.config.stale_s, self.config.required_modalities)

    def session_time(self):
        if self.config.mode == 'live':
            import pylsl
            return pylsl.local_clock() - self.lsl_origin_s
        return self.replay_time

    def ingest(self, packet: Packet, session_id=None):
        with self.lock:
            if not self.running:
                raise ValueError('No active protocol session')
            if session_id is not None and session_id != self.identifier:
                raise ValueError('Packet belongs to a previous session')
            now = time.monotonic() - self.started
            if self.config.mode == 'live' and (not packet.lsl_evidence or
                    packet.lsl_evidence.receiver_origin_s != self.lsl_origin_s):
                raise ValueError('Live data must pass through the session LSL inlet')
            if self.config.mode == 'live' and packet.timestamps_s[-1] > self.session_time() + .25:
                raise ValueError('Future timestamps: producer clock has not been aligned')
            if self.config.classification_engine=='channel_test' and (
                    packet.modality!='eeg' or len(packet.samples[0])!=len(self.config.eeg_indices) or packet.sample_rate_hz!=250):
                raise ValueError('测试信号列数需与所选输入一致，采样率需为 250 Hz')
            if self.config.classification_engine == 'boundary4' and (
                    packet.modality != 'eeg' or len(packet.samples[0]) != 4 or packet.sample_rate_hz != 250):
                if getattr(self,"aux",None): self.aux.invalidate('four_requires_4ch_250Hz', packet.timestamps_s[-1])
                self.online.invalidate('four_requires_4ch_250Hz', packet.timestamps_s[-1])
                if self.m7_atr is not None:self.m7_atr.reset_monitor()
                self.state.update(stage='UNKNOWN', reason='four_requires_4ch_250Hz',classification=self.online.last_status)
                if self.state.get('m7_atr_input'):
                    self.state['m7_atr_input'].update(signal_valid=False, stage='UNKNOWN')
                raise ValueError('四导分期需要 Fp1 Fp2 C3 C4 共四列、250 Hz、微伏')
            if packet.timestamps_s[-1] > self.config.duration_s + 1:
                raise ValueError('Packet outside session duration')
            if self.m6_router is not None and packet.modality == 'eeg':
                self.m6_router.heartbeat(packet.timestamps_s[-1])
            if self.m7_router is not None and packet.modality == 'eeg':
                packet_session_time = self.session_time() if self.config.mode == 'live' else packet.timestamps_s[-1]
                self.m7_router.note_eeg_packet_received(packet_session_time)
            gap = self.buffer.add(packet)
            try:
                self.raw.write(json.dumps(packet.model_dump(), allow_nan=False) + '\n')
                self.raw.flush()
            except OSError as exc:
                self.write_error = str(exc)
                self.stop('raw_write_error')
                raise
            self.last_received[packet.modality] = now
            if packet.modality == 'eeg' and self.online:
                column = self.config.online_eeg_column
                if column < len(packet.samples[0]):
                    self.delta_control.feed(packet.timestamps_s, [r[column] for r in packet.samples], packet.sample_rate_hz)
            self.state.setdefault('streams', {})[packet.modality] = {
                'last_sample_s': packet.timestamps_s[-1], 'sample_rate_hz': packet.sample_rate_hz,
                'channels': len(packet.samples[0]),
                'clock_correction_s': packet.lsl_evidence.correction_s if packet.lsl_evidence else None,
                'source_id': packet.lsl_evidence.source_id if packet.lsl_evidence else 'file_replay'}
            if gap:
                if self.online:
                    if getattr(self,"aux",None): self.aux.invalidate('stream_gap_recollect', packet.timestamps_s[-1]+1/packet.sample_rate_hz)
                    self.online.invalidate('stream_gap_recollect', packet.timestamps_s[-1]+1/packet.sample_rate_hz)
                    if self.m7_atr is not None:self.m7_atr.reset_monitor()
                self.gate.invalidate(packet.timestamps_s[-1])
                self.valid_until = float('-inf')
                self.state.update(stage='UNKNOWN', confirmed=False, reason='stream_gap_recollect')
                if self.config.classification_engine=='boundary4':
                    self.state['classification']=self.online.last_status
                    if self.state.get('m7_atr_input'):
                        self.state['m7_atr_input'].update(signal_valid=False,stage='UNKNOWN')
            if self.config.input_profile in ('eeg_eog', 'eeg_only'):
                try:
                    values = packet.samples
                    if self.online and self.config.classification_engine != 'boundary4':
                        column = self.config.online_eeg_column if packet.modality == 'eeg' else self.config.online_eog_column
                        if column < len(packet.samples[0]):
                            values = [[r[column]] for r in packet.samples]
                    check_raw_quality(packet.modality, values, self.config.raw_full_scale_uv)
                except ValueError as exc:
                    end = packet.timestamps_s[-1]
                    if 'saturation' in str(exc):
                        self.state['rail_alert']={'end_s':end,'count':self.state.get('rail_alert',{}).get('count',0)+1}
                        with (self.path/'saturation.jsonl').open('a',encoding='utf-8') as h:
                            h.write(json.dumps(self.state['rail_alert'])+'\n')
                    self.gate.invalidate(end)
                    self.valid_until = float('-inf')
                    self.quality_until, self.quality_reason = end + self.config.window_s, str(exc)
                    self.state.update(stage='UNKNOWN', confirmed=False, features=None, reason=str(exc))
                    self.state['quality'] = {'scope': 'packet', 'passed': False, 'window_end_s': end,
                        'raw_preserved': True, 'raw_full_scale_uv': self.config.raw_full_scale_uv,
                        'streams': {packet.modality: raw_metrics(packet.samples, self.config.raw_full_scale_uv)}}
                    if self.online:
                        if getattr(self,"aux",None): self.aux.invalidate(str(exc), end+1/packet.sample_rate_hz)
                        self.online.invalidate(str(exc), end+1/packet.sample_rate_hz)
                        if self.m7_atr is not None:self.m7_atr.reset_monitor()
                        if self.config.classification_engine=='boundary4':
                            self.state['classification']=self.online.last_status
                            if self.state.get('m7_atr_input'):
                                self.state['m7_atr_input'].update(signal_valid=False,stage='UNKNOWN')
            self.replay_time = max(self.replay_time, packet.timestamps_s[-1])
            reasons, motion_values = self.buffer.motion(self.config, (packet.modality,)) if packet.modality in ('imu', 'emg') else ([], {})
            if reasons:
                end = packet.timestamps_s[-1]
                self.gate.invalidate(end, motion=True)
                self.veto_until = end + self.config.window_s
                self.valid_until = float('-inf')
                self.state.update(stage='UNKNOWN', confirmed=False, reason='motion_veto:' + ','.join(reasons),
                                  motion_values=motion_values)
            if self.config.mode == 'replay':
                # Caller advances the clock after submitting all modalities in a batch.
                return self.status()
            return {'accepted_samples': len(packet.samples), 'gap': gap}

    def tick(self, elapsed_s=None):
        with self.lock:
            if not self.running:
                return self.status()
            elapsed = self.session_time() if elapsed_s is None else elapsed_s
            if elapsed >= self.config.duration_s:
                self.stop('duration_complete')
                return self.status()
            if self.config.classification_engine=='channel_test':
                self.state.update(elapsed_s=elapsed,stage='UNKNOWN',confirmed=False,reason='channel_test')
                if elapsed>=self.next_online_state_save_s:
                    self._save()
                    self.next_online_state_save_s=elapsed+1
                return self.status()
            if self.online:
                return self._tick_online(elapsed)
            snapshot, reason = self.buffer.snapshot(elapsed, self.config.window_s, self.config.stale_s,
                                                   context_s=15 if self.config.input_profile == 'eeg_eog' else 0)
            fresh = self.config.mode != 'live' or (all(m in self.last_received for m in self.config.required_modalities) and
                    all(time.monotonic() - self.started - self.last_received[m] <= self.config.stale_s for m in self.config.required_modalities))
            if not fresh:
                reason, snapshot = 'missing_or_stale_stream', None
            elif elapsed < self.quality_until:
                reason, snapshot = self.quality_reason, None
            health = self._health() if self.config.mode == 'live' else {}
            veto = elapsed < self.veto_until and fresh and snapshot is not None
            if snapshot and snapshot[0] - self.last_scored >= self.config.step_s - 1e-6 and not veto:
                end, window = snapshot
                self.last_scored = end
                try:
                    features = extract(window, self.config.thresholds, self.config.eog_correlation_mode,
                                       self.config.input_profile, self.config.raw_full_scale_uv,
                                       self.config.mains_notch_hz)
                    if self.config.input_profile == 'eeg_eog':
                        self.state['quality'] = {**features['quality'], 'window_end_s': end}
                    # Window-wide movement also vetoes even if the latest 250ms is quiet.
                    if self.config.input_profile == 'multimodal' and (features['imu_enmo_g'] > self.config.thresholds.imu_enmo_g or features['emg_rms_uv'] > self.config.thresholds.emg_rms_uv):
                        raise ValueError('motion_contaminated_window')
                    proposed = candidate(features, self.config.thresholds)
                    stage, confirmed = self.gate.update(end, proposed)
                    self.state.update(stage=stage if confirmed else 'UNKNOWN', confirmed=confirmed,
                                      candidate=proposed, features=features,
                                      reason='confirmed_research_estimate' if confirmed else
                                      ('rules_no_matching_stage' if proposed == 'UNKNOWN' else 'confirming_state'))
                    self.valid_until = elapsed + self.config.stale_s if confirmed else float('-inf')
                except ValueError as exc:
                    self.gate.invalidate(end)
                    self.valid_until = float('-inf')
                    self.state.update(stage='UNKNOWN', confirmed=False, features=None, reason=str(exc))
                    if getattr(exc, 'quality', None) is not None:
                        self.state['quality'] = {**exc.quality, 'window_end_s': end}
            elif reason and not veto:
                self.valid_until = float('-inf')
                self.state.update(stage='UNKNOWN', confirmed=False, features=None, reason=reason)
            valid = self.state.get('confirmed', False) and elapsed <= self.valid_until and snapshot is not None and not veto
            control = self.controller.step(elapsed, self.state['stage'], valid, veto)
            self.output.send(control)
            self.seq += 1
            event = {'sequence': self.seq, 'elapsed_s': elapsed, 'window_end_s': snapshot[0] if snapshot else None,
                     'stage': self.state['stage'], 'confirmed': bool(valid), 'reason': self.state['reason'],
                     'features': self.state.get('features'), 'control': control}
            event['input_profile'] = self.config.input_profile
            event['quality'] = self.state.get('quality')
            event['motion_evidence'] = self.state['capabilities']['motion_evidence']
            if reason == 'missing_or_stale_stream':
                event['missing_modalities'] = [m for m, v in health.items() if v['state'] == 'missing']
                event['stale_modalities'] = [m for m, v in health.items() if v['state'] == 'stale']
            self.events.write(json.dumps(event, allow_nan=False) + '\n')
            self.events.flush()
            self.history.append(event)
            self.state.update(elapsed_s=elapsed, control=control, confirmed=bool(valid), sequence=self.seq)
            if self.seq % 20 == 0:
                self._save()
            return self.status()

    def _tick_online(self, elapsed):
        health = self._health() if self.config.mode == 'live' else {}
        fresh = all(m in self.buffer.streams and
                    elapsed-self.buffer.streams[m].times[-1] <= self.config.stale_s
                    for m in self.config.required_modalities)
        if self.config.mode == 'live':
            fresh = fresh and all(m in self.last_received and
                time.monotonic()-self.started-self.last_received[m] <= self.config.stale_s
                for m in self.config.required_modalities)
        online = self.online.advance(self.buffer, elapsed, fresh)
        if self.aux is not None:
            try:
                self.aux.advance(self.buffer, elapsed, fresh)
                for item in self.aux.new_records:
                    import csv
                    from .m7_transition import FIELDS
                    keys = ('start_s','end_s','stage','stable_stage','m7_stage','m7_reason','m7_n1_score',
                            'm7_model','m7_context_epochs','reason','error',*FIELDS)
                    row = {k:item.get(k) for k in keys}
                    path = self.path/'m7_n1.csv'
                    with path.open('a',encoding='utf8',newline='') as out:
                        writer = csv.DictWriter(out,fieldnames=keys)
                        if out.tell()==0: writer.writeheader()
                        writer.writerow(row)
                    self.aux_rows.append(row)
                    self.aux_error = item.get('error')
                self.aux.new_records.clear()
            except Exception as exc:
                self.aux_error = str(exc)
                self.aux.close()
                self.aux = None
        for row in self.online.new_records:
            row['available_s']=elapsed
        if self.m7_atr is not None:
            self.state['m7_atr_input'] = self.m7_atr.step(self.buffer, elapsed, online, fresh)
            self.state['m7_atr_input']['allow_return_preset']=self.state.get('allow_return_preset',False)
        self.state.update(classification=online, stage=online.get('stage', 'UNKNOWN'),
                          confirmed=False, reason=online.get('status'), features=None)
        # Use the debounced class only while a fresh, genuine model result exists.
        # A displayed historical hold never keeps the sound active.
        audio_valid = bool(self.config.online_audio_enabled and online.get('valid') and
                           not online.get('holding') and online.get('stage') in ('W','N1','N2','N3','REM'))
        delta = self.delta_control.status(elapsed, self.config.stale_s)
        self.state['delta_control'] = delta
        if self.somno is not None:
            control = self.somno.step(elapsed, online, self.buffer, delta, fresh)
            self.state['somno'] = self.somno.status
            self._publish_online(elapsed, online, control, stream_fresh=fresh)
            return self.status()
        use_delta = self.config.sound_control == 'stage_delta'
        raw_stage = online.get('raw_stage') or (online.get('last_result') or {}).get('stage') or online.get('stage')
        # Enter modulation only with a fresh agreeing NREM class. A latest raw
        # W/N1/REM result disables it immediately, even during display debounce.
        modulation_eligible = bool(use_delta and audio_valid and online.get('stage') in ('N2','N3')
                                   and raw_stage in ('N2','N3'))
        modulation_active = bool(modulation_eligible and delta['valid'])
        signal_valid = audio_valid and (delta['valid'] or not modulation_eligible)
        control = self.controller.step(elapsed, online['stage'] if audio_valid else 'UNKNOWN',
                                       audio_valid, audible=signal_valid)
        if modulation_eligible:
            control['envelope'] = delta['envelope'] if delta['valid'] else .2
        else:
            # Outside N2/N3 retain the constant base noise, not silence.
            control['envelope'] = 1.
        control.update(audio_control_enabled=self.config.online_audio_enabled,
                       audio_classification_valid=audio_valid,
                       audio_signal_valid=signal_valid, sound_control=self.config.sound_control,
                       sound_protocol=self.config.sound_protocol,
                       modulation_eligible=modulation_eligible, modulation_active=modulation_active,
                       modulation_stages=['N2','N3'], modulation_raw_stage=raw_stage,
                       filter_bypass=bool(audio_valid and self.config.sound_protocol != 'custom'
                                          and online.get('stage') in ('W','REM')),
                       cutoff_control_valid=audio_valid,
                       delta_uv=delta['delta_uv'], delta_valid=delta['valid'],
                       delta_source_time_s=delta['source_time_s'], delta_envelope=delta['envelope'],
                       delta_configured_playout_s=delta['playout_delay_s'],
                       delta_effective_delay_s=delta['effective_delay_s'],
                       delta_latest_sample_age_s=delta['sample_age_s'],
                       delta_sampling_mode=delta['sampling_mode'], delta_buffer_limited=delta['buffer_limited'],
                       control_interval_s=self.control_interval_s,
                       control_tick_dt_s=None if self.last_control_elapsed is None else max(0.,elapsed-self.last_control_elapsed),
                       classification_epoch_end_s=(online.get('last_result') or {}).get('end_s'),
                       stable_source_end_s=online.get('stable_source_end_s'),
                       control_source=('online_stage_and_delta' if modulation_active else 'online_stable_class') if signal_valid
                           else 'online_stage_waiting_delta' if modulation_eligible
                           else 'online_waiting' if self.config.online_audio_enabled else 'baseline')
        self._publish_online(elapsed, online, control, stream_fresh=fresh)
        return self.status()

    def _publish_online(self, elapsed, online, control, *, stream_fresh=True):
        self.output.send(control)
        self.last_control_elapsed = elapsed
        for record in self.online.new_records:
            self.visual_epochs.append({key: record.get(key) for key in
                ('start_s', 'end_s', 'stage', 'stable_stage', 'stable_is_held', 'probabilities', 'confidence',
                 'preview_only','confidence_source','stage5_support','engine','model_version','n1_score','n1_cut','channel_qc','reason','before_boundary')})
            self.classification_file.write(json.dumps(record, allow_nan=False) + '\n')
            self.classification_file.flush()
            if self.m6_router is not None:
                try:
                    m6_result = self.m6_router.ingest_epoch(record)
                    self.state['m6_music'] = {
                        'enabled': True, 'mode': 'observe_queue_only',
                        'current_profile_stage': self.m6_router.runtime.scheduler.current_stage,
                        'pending_profile': self.m6_router.runtime.scheduler.pending_stage,
                        'last_result': m6_result,
                        'max_osc_send': False,
                    }
                except Exception as exc:
                    self.state['m6_music'] = {
                        'enabled': True, 'mode': 'error',
                        'error': {'type': type(exc).__name__, 'message': str(exc)},
                    }
            if self.m7_router is not None:
                try:
                    m7_result = self.m7_router.ingest_epoch(record, now_s=elapsed)
                    self.state['m7_music'] = {
                        'enabled': True, 'mode': 'shadow_only', 'audio_authorized': False,
                        'confirmed_stage': (m7_result.get('decision') or {}).get('confirmed_stage', 'UNKNOWN'),
                        'last_result': m7_result,
                    }
                except Exception as exc:
                    self.state['m7_music'] = {
                        'enabled': True, 'mode': 'error', 'audio_authorized': False,
                        'error': {'type': type(exc).__name__, 'message': str(exc)},
                    }
        self.online.new_records.clear()
        if self.m7_router is not None:
            try:
                self.state['m7_music_control'] = self.m7_router.snapshot(elapsed, stream_fresh=stream_fresh)
            except Exception as exc:
                self.state['m7_music_control'] = {
                    'mode': 'SAFE', 'audio_authorized': False,
                    'error': {'type': type(exc).__name__, 'message': str(exc)}
                }
        if self.m6_router is not None:
            try:
                self.state['m6_music_control'] = self.m6_router.snapshot(elapsed)
            except Exception as exc:
                self.state['m6_music_control'] = {
                    'error': {'type': type(exc).__name__, 'message': str(exc)}
                }
        result = online.get('last_result') or {}
        quality = result.get('quality')
        if self.config.classification_engine == 'boundary4':
            self.state['quality'] = {'scope':'boundary4_epoch', 'passed':bool(quality and quality['passed']),
                'window_end_s':result.get('end_s'),'streams':(quality or {}).get('streams',{}),
                'raw_preserved':True,'analysis_band_hz':[.5,30]}
        elif quality:
            streams = {}
            for m, metrics in quality['streams'].items():
                streams[m] = {**{k: [v] for k, v in metrics.items()},
                    'source_column': self.config.online_eeg_column if m == 'eeg' else self.config.online_eog_column,
                    'amplitude_limit_uv': getattr(self.config.online_options, m+'_peak_to_peak_uv'),
                    'near_rail_fraction': [0.]}
            self.state['quality'] = {'scope': 'online_epoch', 'passed': quality['passed'],
                'window_end_s': result['end_s'], 'streams': streams,
                'raw_preserved': True, 'analysis_band_hz': [.4, 30]}
        self.seq += 1
        event = {'sequence': self.seq, 'elapsed_s': elapsed, 'stage': self.state['stage'],
                 'confirmed': False, 'reason': self.state['reason'],
                 'classification_valid': online.get('valid', False),
                 'classification_epoch_end_s': result.get('end_s'),
                 'classification_engine': self.config.classification_engine, 'control': control}
        self.events.write(json.dumps(event, allow_nan=False)+'\n')
        self.events.flush()
        self.history.append(event)
        self.state.update(elapsed_s=elapsed, control=control, sequence=self.seq)
        if elapsed >= self.next_online_state_save_s:
            self._save()
            self.next_online_state_save_s = elapsed+1.
        return self.status()

    def _worker(self, stop_event, identifier):
        try:
            while not stop_event.wait(self.control_interval_s):
                with self.lock:
                    if identifier != self.identifier:
                        return
                    self.tick()
        except Exception as exc:
            with self.lock:
                if identifier == self.identifier:
                    self.state['runtime_error'] = {'type': type(exc).__name__, 'message': str(exc)}
                    self.stop('runtime_error:' + type(exc).__name__)

    def stop(self, reason='manual_stop'):
        with self.lock:
            if self.running:
                self.stopped_receive_elapsed = time.monotonic() - self.started
                self.state['elapsed_s'] = self.session_time()
                self.running = False
                self.stop_event.set()
                if self.online:
                    self.online.close()
                    if getattr(self,'aux',None): self.aux.close()
                    self.state['classification'] = self.online.last_status
                    self.state.update(stage='UNKNOWN', confirmed=False, reason='online_stopped')
                if self.m7_router is not None:
                    self.m7_router.close()
                errors = [self.write_error] if self.write_error else []
                if getattr(self, 'somno', None) is not None:
                    try:
                        self.somno.close(self.state['elapsed_s'])
                    except OSError as exc:
                        errors.append(str(exc))
                try:
                    self.output.stop()
                except OSError as exc:
                    errors.append(str(exc))
                self.state['audio_routing'].update(owner='none', osc_enabled=False)
                for handle in (self.raw, self.events, self.classification_file):
                    if handle is None:
                        continue
                    try:
                        handle.close()
                    except OSError as exc:
                        errors.append(str(exc))
                ended_at=time.time()
                if getattr(self,'mix',None):self.state['mix']=self.mix.finish()
                self.state.update(running=False, ended_at_s=ended_at, end_reason=reason,
                                  raw_complete=not errors, close_errors=errors)
                if self.online:
                    self.state.get('control', {}).update(audio_signal_valid=False, audio_classification_valid=False,
                                                        modulation_active=False, modulation_eligible=False,
                                                        target_master_gain=0.)
                    self.state.get('delta_control', {}).update(valid=False, reason='delta_stopped')
                self._save()
            return self.status()

    def m7_phrase_boundary(self, boundary_time_s):
        with self.lock:
            if not self.running or self.m7_router is None:
                raise ValueError('M7 shadow routing is not enabled for this session')
            result = self.m7_router.on_phrase_boundary(boundary_time_s)
            self.state['m7_music_control'] = {
                **result.get('result', {}),
                'mode': 'shadow_only', 'audio_authorized': False,
                'note': 'This endpoint prepares a control plan only; it does not invoke the generator or send Max OSC.'
            }
            self._save()
            return result

    def m6_phrase_boundary(self, boundary_time_s):
        with self.lock:
            if not self.running or self.m6_router is None:
                raise ValueError('M6 profile routing is not enabled for this session')
            result = self.m6_router.on_phrase_boundary(boundary_time_s)
            self.state['m6_music'] = {
                'enabled': True, 'mode': 'observe_queue_only',
                'current_profile_stage': self.m6_router.runtime.scheduler.current_stage,
                'pending_profile': self.m6_router.runtime.scheduler.pending_stage,
                'last_boundary_result': result,
                'note': 'M6 profile is prepared at a phrase boundary; Max OSC application is not connected.',
                'max_osc_send': False,
            }
            self._save()
            return result

    def lights_out(self):
        with self.lock:
            if not self.running or not getattr(self, 'somno', None):
                raise ValueError('Start a SomnoSync session first')
            self.somno.lights_out(self.session_time())
            self._save()
            return self.status()

    def emergency_stop(self):
        with self.lock:
            if self.running:
                if getattr(self, 'somno', None): self.somno.panic(self.session_time())
                self.output.emergency_stop()
                return self.stop('emergency_stop')
            return self.status()
