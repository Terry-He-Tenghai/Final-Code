"""Past-only ATR music control. Engineering state index, not a clinical anxiety score."""
import bisect
import json
import math
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfilt, welch

STAGES = {'UNKNOWN': -1, 'W': 0, 'N1': 1, 'N2': 2, 'N3': 3, 'REM': 4}
CUTOFFS = {'W': 2500., 'N1': 1200., 'N2': 600., 'N3': 400., 'REM': 400.}


def bandpower(x, fs, low, high):
    f, p = welch(x, fs=fs, window='hann', nperseg=len(x), noverlap=0, detrend='constant')
    keep = (f >= low) & (f <= high)
    return float(np.trapezoid(p[keep], f[keep]))


def features(buffer, config, now):
    """Four-second window with at least six seconds causal filter settling history."""
    o = config.somno
    eeg = buffer.streams.get('eeg')
    if eeg is None:
        return {'clean': False, 'reasons': ['missing_eeg']}
    fs = eeg.rate
    end = now
    left = np.searchsorted(eeg.times, end-10, side='left')
    right = np.searchsorted(eeg.times, end, side='right')
    t = eeg.times[left:right]
    x = eeg.values[left:right]
    n = int(round(4*fs))
    if len(t) < int(round(9.9*fs)) or now-t[-1] > config.stale_s:
        return {'clean': False, 'reasons': ['collecting_or_stale_10s_context']}
    if np.any(np.diff(t) > 1.5/fs):
        return {'clean': False, 'reasons': ['sample_gap']}
    col = config.online_eeg_column
    if col >= x.shape[1]:
        return {'clean': False, 'reasons': ['main_eeg_column_missing']}
    raw = x[:, col]
    reasons = []
    if not np.isfinite(raw).all() or np.max(np.abs(raw)) >= .98*config.raw_full_scale_uv:
        return {'clean': False, 'reasons': ['saturation_or_nonfinite']}
    sig = sosfilt(butter(4, [.5, 35], fs=fs, btype='bandpass', output='sos'), raw)[-n:]
    if np.var(sig) < o.flat_variance_uv2:
        reasons.append('flat_eeg')
    if np.ptp(sig) > o.eeg_ptp_uv:
        reasons.append('eeg_amplitude')
    frontal_rms = []
    for c in o.frontal_columns:
        if c >= x.shape[1]:
            reasons.append('frontal_column_missing')
            continue
        if np.ptp(x[-int(2*fs):, c]) < 1e-6: reasons.append('flat_frontal')
        if np.max(abs(x[:, c])) >= .98*config.raw_full_scale_uv: reasons.append('saturated_frontal')
        hf = sosfilt(butter(4, [16, 30], fs=fs, btype='bandpass', output='sos'), x[:, c])[-int(2*fs):]
        rms = float(np.std(hf)); frontal_rms.append(rms)
        if rms > o.frontal_rms_uv:
            reasons.append('frontal_high_frequency')
    eog_ptp = []
    if config.input_profile == 'eeg_eog':
        eog = buffer.streams.get('eog')
        if eog is None or now-eog.times[-1] > config.stale_s:
            reasons.append('missing_or_stale_eog')
        else:
            a = np.searchsorted(eog.times, end-10); b = np.searchsorted(eog.times, end, side='right')
            et = eog.times[a:b]; ex = eog.values[a:b]
            if len(et) < 9.9*eog.rate or ex.shape[1] != 2 or np.any(np.diff(et) > 1.5/eog.rate):
                reasons.append('eog_window_incomplete')
            else:
                for c in range(2):
                    if np.ptp(ex[-int(2*eog.rate):, c]) < 1e-6: reasons.append('flat_eog')
                    if np.max(abs(ex[:, c])) >= .98*config.raw_full_scale_uv: reasons.append('saturated_eog')
                    centered = ex[:, c]-np.median(ex[:, c])
                    ev = sosfilt(butter(4, [.1, min(15, .4*eog.rate)], fs=eog.rate, btype='bandpass', output='sos'), centered)[-int(2*eog.rate):]
                    ptp = float(np.ptp(ev)); eog_ptp.append(ptp)
                    if ptp > o.eog_ptp_uv: reasons.append('eog_motion')
    delta = sosfilt(butter(4, [.5, 4], fs=fs, btype='bandpass', output='sos'), raw)[-n:]
    pa, pt = bandpower(sig, fs, 8, 13), bandpower(sig, fs, 4, 8)
    return {'clean': not reasons, 'reasons': sorted(set(reasons)), 'atr': float(np.log((pa+1e-6)/(pt+1e-6))),
            'alpha_power_uv2': pa, 'theta_power_uv2': pt, 'eeg_ptp_uv': float(np.ptp(sig)),
            'frontal_rms_uv': frontal_rms, 'eog_ptp_uv': eog_ptp,
            'delta_mad_uv': float(np.median(abs(delta-np.median(delta)))),
            'window_start_s': float(t[-n]), 'window_end_s': float(t[-1])}


class AcousticState:
    def __init__(self, options):
        self.o = options; self.stage = 'W'; self.pending = None; self.count = 0
        self.last_end = None; self.exit_count = 0

    def update(self, raw, end, clean, veto):
        if self.last_end is not None and end <= self.last_end: return
        if self.last_end is not None and abs(end-self.last_end-30) > 1e-4:
            self.pending = None; self.count = self.exit_count = 0
        self.last_end = end
        if raw not in STAGES or raw == 'UNKNOWN' or not clean or veto:
            self.pending = None; self.count = self.exit_count = 0
            return
        if raw == self.stage:
            self.pending = None; self.count = self.exit_count = 0
            return
        if raw == 'W' and self.stage != 'W':
            self.exit_count += 1
            if self.exit_count >= self.o.exit_epochs:
                self.stage = 'W'; self.exit_count = 0; self.pending = None; self.count = 0
        else:
            self.exit_count = 0
            self.count = self.count+1 if raw == self.pending else 1
            self.pending = raw
            if self.count >= self.o.enter_epochs:
                self.stage = raw; self.pending = None; self.count = 0


class SomnoRuntime:
    def __init__(self, config, directory, session_root):
        self.config = config; self.o = config.somno; self.path = Path(directory)
        self.baseline = []; self.clean_intervals = []; self.base_finalized = False
        self.calibration = {'status': 'calibrating', 'duration_s': 180, 'structure': '60s_open_120s_closed'}
        self.last_feature = None; self.next_feature_s = 10.; self.last_record_end = None
        self.a_audio = .425; self.a_eeg = .5; self.at_target = .425; self.applied_a = 0.
        self.state = AcousticState(self.o); self.t0 = None; self.endpoint = None
        self.first_n2 = None; self.n2_starts = []; self.raw_last_end = None
        self.bad_since = None; self.epoch_artifacts = []; self.last_tick = None
        self.cutoff = CUTOFFS['W']; self.gain = 0.; self.melody = 0.; self.rem_gain = 1.
        self.emergency = False; self.sham = []; self.last_good_feature_s = None
        self.gate_capabilities = {'bilateral_eog': config.input_profile == 'eeg_eog',
                                  'frontal_high_frequency': len(self.o.frontal_columns) == 2}
        if self.o.condition == 'sham':
            source = Path(session_root)/self.o.sham_source_session
            meta = json.loads((source/'session.json').read_text(encoding='utf8'))
            if meta['config']['participant'] == config.participant:
                raise ValueError('Sham source must be an independent participant, not this participant')
            for line in (source/'features_2s.jsonl').read_text(encoding='utf8').splitlines():
                row = json.loads(line)
                if row.get('lights_out_elapsed_s') is not None and row.get('clean') and row.get('a_audio') is not None:
                    self.sham.append((float(row['lights_out_elapsed_s']), float(row['a_audio'])))
            if len(self.sham) < 30: raise ValueError('Sham source needs at least 30 valid post-lights-out feature rows')
            if any(b[0] <= a[0] for a, b in zip(self.sham, self.sham[1:])): raise ValueError('Sham source times must increase')
        self.features_file = (self.path/'features_2s.jsonl').open('w', encoding='utf8')
        self.stages_file = (self.path/'staging_30s.jsonl').open('w', encoding='utf8')
        self.audit_file = (self.path/'events_audit.jsonl').open('w', encoding='utf8')
        if self.sham: self.audit('sham_source_locked', 0, source_session=self.o.sham_source_session, rows=len(self.sham))

    def audit(self, event, now, **kw):
        self.audit_file.write(json.dumps({'event': event, 'session_s': now, **kw}, allow_nan=False)+'\n'); self.audit_file.flush()

    def lights_out(self, now):
        if self.t0 is not None: raise ValueError('Lights out was already marked')
        if not self.base_finalized: raise ValueError('Finish the full 180-second calibration before lights out')
        if self.emergency: raise ValueError('Emergency stop is latched; start a new session')
        self.t0 = float(now); self.audit('lights_out', now, calibration=self.calibration)

    def panic(self, now):
        self.emergency = True; self.gain = 0.; self.audit('emergency_stop', now)

    def finalize_baseline(self, now):
        if self.base_finalized or now < 180: return
        self.base_finalized = True
        # Union of accepted 4s windows restricted to the prescribed closed-eye interval.
        coverage = np.zeros(1200, bool)
        for a, b in self.clean_intervals:
            lo, hi = max(a, 60.), min(b, 180.)
            if hi > lo: coverage[max(0, int((lo-60)*10)):min(1200, int((hi-60)*10))] = True
        valid_s = float(coverage.sum()/10)
        vals = np.asarray([v['atr'] for v in self.baseline], dtype=float)
        median = float(np.median(vals)) if len(vals) else 0.
        mad = float(np.median(abs(vals-median))) if len(vals) else 0.
        passed = valid_s >= 84 and len(vals) >= 30 and mad >= 1e-6
        delta_mad = float(np.median([r['delta_mad_uv'] for r in self.baseline])) if self.baseline else 0.
        self.calibration = {'status': 'personalized' if passed else 'fixed_safe_fallback',
            'median_atr': median, 'mad_atr': mad, 'robust_scale': max(1.4826*mad, .15),
            'valid_closed_eye_seconds': valid_s, 'valid_fraction': valid_s/120., 'minimum_fraction': .7,
            'delta_scale_uv': float(np.clip(2.5*1.4826*delta_mad, 15, 100)) if passed else 50.,
            'reason': None if passed else 'Under 70% clean closed-eye coverage, too few windows or near-zero MAD',
            'structure': '60s_open_120s_closed', 'frozen_after_calibration': True}
        self.audit('calibration_locked', now, **self.calibration)
        (self.path/'baseline.json').write_text(json.dumps(self.calibration, indent=2), encoding='utf8')

    def observe_epoch(self, record):
        end = float(record['end_s'])
        if self.last_record_end is not None and end <= self.last_record_end: return
        self.last_record_end = end
        raw = record.get('raw_stage', record.get('stage', 'UNKNOWN'))
        start = float(record.get('start_s', end-30))
        quality = record.get('quality') or {}
        epoch_artifacts = [r for t, r in self.epoch_artifacts if start <= t < end]
        self.epoch_artifacts = [(t, r) for t, r in self.epoch_artifacts if t >= start-30]
        clean = bool(record.get('model_input_accepted', raw != 'UNKNOWN')) and not epoch_artifacts
        veto = any('frontal_high_frequency' in r for r in epoch_artifacts)
        # Endpoint uses raw model classes, never sound-state edits. An unavailable/gap epoch breaks consecutiveness.
        if self.t0 is not None and start >= self.t0:
            if raw == 'N2' and record.get('model_input_accepted', True):
                if self.raw_last_end is not None and abs(start-self.raw_last_end) > 1e-4: self.n2_starts = []
                self.n2_starts.append(start)
                if self.first_n2 is None: self.first_n2 = start-self.t0
                if self.endpoint is None and len(self.n2_starts) >= self.o.endpoint_epochs:
                    self.endpoint = self.n2_starts[-self.o.endpoint_epochs]-self.t0
                    self.audit('stable_n2_endpoint', end, latency_s=self.endpoint, start_session_s=self.t0+self.endpoint)
            else: self.n2_starts = []
            self.raw_last_end = end
            self.state.update(raw, end, clean, veto)
        row = {'start_s': start, 'end_s': end, 'raw_stage_unbiased': raw,
               'acoustic_stage': self.state.stage, 'clean_for_acoustics': clean, 'frontal_veto': veto,
               'probabilities': record.get('probabilities'), 'endpoint_latency_s': self.endpoint}
        self.stages_file.write(json.dumps(row, allow_nan=False)+'\n'); self.stages_file.flush()

    def step(self, now, online, buffer, delta, fresh):
        dt = 0. if self.last_tick is None else max(0., min(now-self.last_tick, 1.))
        self.last_tick = now
        if now >= self.next_feature_s:
            self.next_feature_s = now+2.
            result = features(buffer, self.config, now)
            self.last_feature = result
            if result['clean']:
                self.last_good_feature_s = now
                if self.bad_since is not None: self.audit('artifact_recovered', now)
                self.bad_since = None
                if 64 <= now <= 180 and not self.base_finalized:
                    self.baseline.append(result)
                    self.clean_intervals.append((result.get('window_start_s', now-4), result.get('window_end_s', now)))
                if self.base_finalized and self.calibration['status'] == 'personalized':
                    z = (result['atr']-self.calibration['median_atr'])/self.calibration['robust_scale']
                    self.a_eeg = 1/(1+math.exp(-float(np.clip(z, -60, 60))))
                    target = .85*self.a_eeg; self.at_target = target
                    tau = self.o.down_tau_s if target < self.a_audio else self.o.up_tau_s
                    change = (2./tau)*(target-self.a_audio)
                    self.a_audio = float(np.clip(self.a_audio+np.clip(change, -2*self.o.max_slew_per_s, 2*self.o.max_slew_per_s), 0, .85))
            else:
                if self.bad_since is None: self.bad_since = now; self.audit('artifact_started', now, reasons=result['reasons'])
                self.epoch_artifacts.append((max(0., now-2), result['reasons']))
            self.finalize_baseline(now)
            row = {'session_s': now, 'lights_out_elapsed_s': None if self.t0 is None else now-self.t0,
                   **result, 'a_eeg': self.a_eeg, 'a_target': self.at_target, 'a_audio': self.a_audio,
                   'calibration_status': self.calibration['status'], 'condition': self.o.condition}
            self.features_file.write(json.dumps(row, allow_nan=False)+'\n'); self.features_file.flush()
        self.finalize_baseline(now)
        last = online.get('last_result')
        if last: self.observe_epoch(last)
        degraded = (not fresh or not online.get('valid') or
                    self.last_good_feature_s is None or now-self.last_good_feature_s >= 10 or
                    self.calibration['status'] == 'fixed_safe_fallback')
        short_artifact = self.bad_since is not None and now-self.bad_since < 10
        age = None if self.t0 is None else max(0., now-self.t0)
        a = self.a_audio
        if self.o.condition == 'fixed': a = 0.
        elif self.o.condition == 'sham' and age is not None:
            if age > self.sham[-1][0]+2:
                degraded = True
            else:
                ix = max(0, bisect.bisect_right([v[0] for v in self.sham], age)-1); a = self.sham[ix][1]
                if age-self.sham[ix][0] > 10: degraded = True
        stage = self.state.stage
        if self.o.condition == 'fixed' and self.o.fixed_scope == 'all_music': stage = 'W'
        target_cutoff = CUTOFFS[stage]
        self.cutoff = math.exp(math.log(self.cutoff)+(1-math.exp(-dt/30))*(math.log(target_cutoff)-math.log(self.cutoff)))
        if self.state.stage == 'REM': self.rem_gain = max(0., self.rem_gain-dt/30)
        else: self.rem_gain = min(1., self.rem_gain+dt/60)
        phase = 'calibrating' if not self.base_finalized else 'ready' if self.t0 is None else 'degraded' if degraded else 'running'
        if degraded or short_artifact or stage not in ('W','N1'): a = 0.
        self.applied_a += (1-math.exp(-dt/6))*(a-self.applied_a)
        a = self.applied_a
        melody_level = self.o.melody_level if stage in ('W','N1') and not degraded else 0.
        self.melody += (1-math.exp(-dt/5))*(melody_level-self.melody)
        raw = online.get('raw_stage') or (last or {}).get('stage') or 'UNKNOWN'
        post = self.o.post_n2 == 'delta' and self.endpoint is not None and stage in ('N2','N3') and raw in ('N2','N3') and delta.get('valid') and not degraded and not short_artifact
        pad_env = .75+.15*math.tanh(delta.get('delta_uv', 0)/self.calibration.get('delta_scale_uv', 50)) if post else .75
        target_gain = self.config.master_gain*(self.o.safe_gain_fraction if degraded else 1.) if self.t0 is not None else 0.
        if not self.config.online_audio_enabled: target_gain = 0.
        if self.emergency: target_gain = 0.; self.gain = 0.; phase = 'emergency_stopped'
        self.gain += (1-math.exp(-dt/(2 if degraded else 5)))*(target_gain-self.gain)
        control = {'stage': stage, 'stage_code': STAGES[stage], 'cutoff_hz': self.cutoff,
            'master_gain': self.gain*self.rem_gain, 'target_master_gain': target_gain*self.rem_gain, 'target_cutoff_hz': target_cutoff,
            'envelope': 1., 'filter_bypass': False, 'veto': short_artifact,
            'control_source': 'somnosync_'+self.o.condition, 'phase_locked': False,
            'delta_uv': delta.get('delta_uv', 0), 'delta_valid': bool(delta.get('valid')), 'modulation_active': bool(post),
            'music': {'a_audio': a, 'pad_mode': int(bool(post)), 'pad_envelope': pad_env,
                      'melody_level': self.melody, 'pad_level': self.o.pad_level, 'noise_level': self.o.noise_level,
                      'bass_level': self.o.bass_level if stage in ('W','N1') and not degraded else 0.,
                      'elapsed_s': age or 0., 'condition_code': ['fixed','sham','realtime'].index(self.o.condition),
                      'phase_code': ['calibrating','ready','running','degraded','emergency_stopped'].index(phase),
                      'lfo_hz': self.o.lfo_hz, 'melody_octave': self.o.melody_octave}}
        self.status = {'phase': phase, 'calibration': self.calibration, 'lights_out_session_s': self.t0,
            'elapsed_from_lights_out_s': age, 'a_eeg': self.a_eeg, 'a_audio': self.a_audio,
            'applied_a_audio': a, 'last_feature': self.last_feature, 'acoustic_stage': self.state.stage,
            'gate_capabilities': self.gate_capabilities, 'exit_count': self.state.exit_count,
            'first_raw_n2_latency_s': self.first_n2, 'stable_n2_latency_s': self.endpoint,
            'endpoint_epochs': self.o.endpoint_epochs, 'condition': self.o.condition, 'emergency_latched': self.emergency}
        return control

    def close(self, now):
        endpoint = {'lights_out_session_s': self.t0, 'stable_n2_latency_s': self.endpoint,
                    'first_raw_n2_latency_s': self.first_n2, 'endpoint_epochs': self.o.endpoint_epochs,
                    'visit_evaluable': self.t0 is not None,
                    'right_censored': None if self.t0 is None else self.endpoint is None,
                    'observed_after_lights_out_s': None if self.t0 is None else max(0., now-self.t0),
                    'source': 'raw_stage_unbiased_not_acoustic_state', 'provisional_model_endpoint': True}
        (self.path/'endpoints.json').write_text(json.dumps(endpoint, indent=2), encoding='utf8')
        for f in (self.features_file, self.stages_file, self.audit_file): f.close()
