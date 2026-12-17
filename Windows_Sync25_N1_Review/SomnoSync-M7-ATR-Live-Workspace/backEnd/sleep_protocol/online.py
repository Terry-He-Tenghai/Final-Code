"""Asynchronous Boundary60 (four EEG channels) and legacy rolling YASA. Acquisition never runs inference.

Only completed 30 s epochs and samples already received are used. YASA's
whole-night/centered feature model is not validated as a causal online model:
these edge-of-record estimates remain provisional. Optional stage-based sound
mapping is configured explicitly; it is not a validated sleep intervention.
"""
from concurrent.futures import ThreadPoolExecutor
import copy
from pathlib import Path
import sys
import time

import numpy as np
from .config import OnlineOptions

# Also works when uvicorn is launched from maincode/backEnd.
PROJECT = str(Path(__file__).resolve().parents[2])
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

STAGES = ('W', 'N1', 'N2', 'N3', 'REM')
MIN_CONTEXT_S = 60
RECOMMENDED_CONTEXT_S = 300
HISTORY_S = 600
MAX_RESULT_AGE_S = 35


def check_online_environment():
    from offline_sleep.pipeline import check_environment
    return check_environment()


def analyze(signals, start, end, full_scale, position, reference, predictor=None,
            *, policy=None, quality_cache=None, feature_history=None,
            recording_origin_s=None, planned_duration_s=None):
    """Own immutable input copy; no service handles, clocks or locks in this job."""
    from offline_sleep.pipeline import _raw_epoch, _filtered_copy, predict_yasa
    started = time.monotonic()
    options = OnlineOptions(**(policy or {}))
    quality_cache = quality_cache or {}
    epochs = round((end - start) / 30)
    arrays, quality, raw_good = [], [], []
    for e in range(epochs):
        parts, metrics, errors = [], {}, []
        for s in signals:
            data, measurement, error = _raw_epoch(s, start + e * 30, full_scale)
            parts.append(data)
            metrics[s.kind] = measurement
            if error:
                errors.append(s.kind + ':' + error)
        arrays.append(parts)
        raw_good.append(not errors)
        quality.append({'passed': not errors, 'accepted_for_model': not errors,
                        'streams': metrics, 'reason': ';'.join(errors),
                        'blocking': 'hard' if errors else None, 'warnings': []})
    # Each contiguous raw-valid run gets its own QC filter. No filling holes.
    from offline_sleep.pipeline import _runs
    rates, kinds = [s.rate for s in signals], [s.kind for s in signals]
    for a, b in _runs(raw_good):
        data = [np.concatenate([arrays[e][c] for e in range(a, b)]) for c in range(len(signals))]
        filtered = _filtered_copy(data, rates, kinds)
        if filtered.shape != (len(signals), (b-a)*3000):
            raise ValueError('Online QC resampling length mismatch')
        for e in range(a, b):
            key = round(start+e*30, 6)
            if key in quality_cache:
                # Freeze a completed epoch's first decision: later filter context
                # must not retroactively change the continuity of earlier epochs.
                quality[e] = copy.deepcopy(quality_cache[key])
                continue
            for c, kind in enumerate(kinds):
                x = filtered[c, (e-a)*3000:(e-a+1)*3000]
                ptp, rms = float(np.ptp(x)), float(np.std(x))
                limit = getattr(options, kind+'_peak_to_peak_uv')
                q01, median, q99 = np.quantile(x, [.01, .5, .99])
                exceedance_s = float(np.count_nonzero(np.abs(x-median) > limit/2)/100)
                transient = (ptp > limit and ptp <= 3*limit and q99-q01 <= limit
                             and exceedance_s <= options.transient_exceedance_s)
                quality[e]['streams'][kind].update(filtered_ptp_uv=ptp, filtered_rms_uv=rms,
                    amplitude_limit_uv=limit, robust_98_ptp_uv=float(q99-q01), exceedance_s=exceedance_s)
                if rms < .1:
                    quality[e].update(passed=False, accepted_for_model=False,
                                      reason=kind+':flat_analysis_band', blocking='hard')
                elif ptp > limit:
                    if transient:
                        quality[e]['warnings'].append(kind+':transient_amplitude')
                    elif quality[e]['blocking'] != 'hard':
                        if options.amplitude_gate:
                            quality[e].update(passed=False, accepted_for_model=False,
                                reason=kind+':high_filtered_amplitude', blocking='amplitude')
                        else:
                            # Keep the exceeded measurement visible in evidence, but
                            # do not reject or modify the model's actual input.
                            quality[e]['passed'] = False
                            quality[e]['warnings'].append(kind+':amplitude_exceeded_logged_only')
    a = epochs
    while a and quality[a-1].get('accepted_for_model', quality[a-1]['passed']):
        a -= 1
    context_s = (epochs-a)*30
    record = {'start_s': end-30, 'end_s': end, 'context_start_s': end-context_s,
              'context_s': context_s, 'stage': 'UNKNOWN', 'probabilities': None,
              'confidence': None, 'quality': quality[-1], 'review_required': True,
              'review_reasons': ['rolling_online_unvalidated'], 'provisional': True,
              'past_samples_only': True, 'audio_control': False,
              'amplitude_gate_enabled': options.amplitude_gate,
              'model_input_accepted': quality[-1].get('accepted_for_model', quality[-1]['passed']),
              'selected_signals': [{'name': s.name, 'modality': s.kind, 'rate_hz': s.rate} for s in signals],
              'eeg_position': position, 'eeg_reference': reference,
              'reason': 'online_warming', 'warmup_remaining_s': max(0, MIN_CONTEXT_S-context_s)}
    record['_quality_history'] = {round(start+i*30, 6): q for i, q in enumerate(quality)}
    record['_feature_history'] = {}
    if not record['model_input_accepted']:
        record['reason'] = quality[-1]['reason']
    elif context_s >= MIN_CONTEXT_S:
        data = [np.concatenate([arrays[e][c] for e in range(a, epochs)]) for c in range(len(signals))]
        if predictor is None and options.temporal_context == 'causal_session' and planned_duration_s is not None:
            from .online_features import predict_session_yasa
            probs,model,history,detail=predict_session_yasa(data,rates,len(signals)==2,
                start_s=start+a*30,origin_s=start if recording_origin_s is None else recording_origin_s,
                planned_duration_s=planned_duration_s,history=feature_history if a==0 else None)
            record.update(detail)
            record['_feature_history']=history
            record['review_reasons'].append('planned_timeline_approximation')
        else:
            probs, _, model = (predictor or predict_yasa)(data, rates, len(signals) == 2)
            record['inference_method']='legacy_window' if predictor is None else 'injected_predictor'
        probs = np.asarray(probs, dtype=float)
        if (probs.shape != (epochs-a, 5) or not np.isfinite(probs).all()
                or np.any(probs < 0) or np.any(probs > 1)
                or not np.allclose(probs.sum(axis=1), 1, atol=1e-5)):
            raise ValueError('Invalid online class probabilities')
        p = probs[-1]
        record.update(stage=STAGES[int(np.argmax(p))], confidence=float(p.max()),
                      probabilities=dict(zip(STAGES, map(float, p))), model=model,
                      reason='online_prediction', warmup_remaining_s=0)
        if p.max() < .6:
            record['review_reasons'].append('low_confidence')
        if context_s < RECOMMENDED_CONTEXT_S:
            record['review_reasons'].append('short_context')
        warning_epochs = sum(bool(q.get('warnings')) for q in quality[a:])
        if warning_epochs:
            record['context_warning_epochs'] = warning_epochs
            reasons = {warning for q in quality[a:] for warning in q.get('warnings', [])}
            if any('transient_amplitude' in reason for reason in reasons):
                record['review_reasons'].append('transient_amplitude_in_context')
            if any('amplitude_exceeded_logged_only' in reason for reason in reasons):
                record['review_reasons'].append('amplitude_exceeded_logged_only')
    if (position.upper(), reference.upper()) not in (('C3', 'M2'), ('C4', 'M1'), ('C3', 'FPZ'), ('C4', 'FPZ')):
        record['review_reasons'].append('montage_domain_shift')
    record['processing_s'] = time.monotonic()-started
    return record


class StageStabilizer:
    """Causal display debounce. Never changes a model probability or raw class."""
    def __init__(self, options):
        self.options = options
        self.reset()

    def reset(self):
        self.stage = 'UNKNOWN'
        self.support_end_s = None
        self.last_prediction_end_s = None
        self.pending = None
        self.count = 0
        self.last_epoch = None
        self.recent = []

    def update(self, result):
        if result.get('engine')=='boundary4':
            from .fusion25 import vote
            return vote(self,result)
        end = result['end_s']
        if self.last_epoch is not None and end <= self.last_epoch:
            return  # A UI poll is never a second vote.
        if self.last_epoch is not None and abs(end-self.last_epoch-30) > 1e-5:
            self.pending, self.count = None, 0
        self.last_epoch = end
        proposed = result['stage']
        if proposed not in STAGES:
            self.pending, self.count = None, 0
            if (result.get('quality') or {}).get('blocking') == 'hard' or result['reason'] == 'online_model_error':
                self.reset()
            elif self.support_end_s is not None and end-self.support_end_s > self.options.hold_s:
                self.reset()
            result.update(raw_stage=proposed, stable_stage=self.stage, stability_reason='no_new_model_class',
                          stable_source_end_s=self.support_end_s, stable_is_held=self.stage in STAGES)
            return
        self.last_prediction_end_s = end
        probabilities = result.get('probabilities') or {}
        confidence = result.get('confidence')
        if confidence is None:
            confidence = probabilities.get(proposed, 0)
        if proposed == self.stage:
            self.pending, self.count = None, 0
            self.support_end_s = end
            reason = 'same_stage'
        else:
            self.count = self.count+1 if self.pending == proposed else 1
            self.pending = proposed
            old_probability = probabilities.get(self.stage, 0)
            fast = confidence >= self.options.fast_switch_probability and confidence-old_probability >= .2
            quality = result.get('quality') or {}
            n1_entry = (
                self.options.n1_entry_assist and self.stage == 'W' and proposed == 'N1'
                and quality.get('passed') is True and quality.get('accepted_for_model') is True
                and quality.get('blocking') != 'hard'
                and probabilities.get('N1', 0) >= .45
                and probabilities.get('N1', 0) - old_probability >= .10
            )
            # Valid new predictions have their own bounded debounce window.
            # Setting interruption hold=0 must not silently disable switch voting.
            expired = self.support_end_s is not None and end-self.support_end_s >= 30*self.options.switch_epochs
            if self.stage == 'UNKNOWN' or fast or n1_entry or self.count >= self.options.switch_epochs or expired:
                reason = ('initial_model_class' if self.stage == 'UNKNOWN' else
                          'high_confidence_switch' if fast else 'clean_w_to_n1' if n1_entry else 'consecutive_epochs'
                          if self.count >= self.options.switch_epochs else 'bounded_state_carry')
                self.stage, self.support_end_s = proposed, end
                self.pending, self.count = None, 0
            else:
                reason = 'pending_switch'
        result.update(raw_stage=proposed, stable_stage=self.stage, stability_reason=reason,
                      stable_source_end_s=self.support_end_s, pending_stage=self.pending, pending_epochs=self.count,
                      stable_is_held=False)


class OnlineClassifier:
    def __init__(self, config, identifier, analyzer=analyze, *, four=None):
        self.four = four
        self.config, self.identifier, self.analyzer = config, identifier, analyzer
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='sleep-five-stage')
        self.future = None
        self.closed = False
        self.generation = 0
        self.origin = None
        self.not_before = 0.
        self.submitted_end = None
        self.result = None
        self.new_records = []
        self.unavailable = False
        self.last_status = {}
        self.quality_cache = {}
        self.feature_history = {}
        self.recording_origin_s = None
        self.stabilizer = StageStabilizer(config.online_options)
        if four is not None:
            from .n1_review25 import N1Review
            self.n1_review = N1Review(config.online_options.m7_n1_review)
        else:
            self.n1_review = None
        self.prediction_count = 0
        self.class_counts = {s:0 for s in STAGES}

    @property
    def busy(self):
        return self.future is not None and not self.future.done()

    def invalidate(self, reason, after_s=None):
        # Replace history instead of mutating a worker that may still be finishing.
        if self.four is not None:
            self.four = type(self.four)(self.four.models, self.four.rail)
        self.generation += 1
        self.origin = self.submitted_end = self.result = None
        self.quality_cache.clear()
        self.feature_history.clear()
        self.stabilizer.reset()
        if self.n1_review is not None:
            self.n1_review.reset()
        if after_s is not None:
            self.not_before = max(self.not_before, after_s)
        self.last_status = {'status': reason, 'stage': 'UNKNOWN', 'valid': False,
                            'warmup_remaining_s': MIN_CONTEXT_S}

    def advance(self, buffer, now, fresh):
        """Called under service lock; only polling, bounded copies, scheduling."""
        if self.closed:
            return self.last_status
        names = self.config.required_modalities
        if not fresh or any(m not in buffer.streams for m in names):
            if not self.unavailable:
                self.invalidate('missing_or_stale_stream', now if self.origin is not None else None)
            self.unavailable = True
            return self.last_status
        self.unavailable = False
        streams = [buffer.streams[m] for m in names]
        if self.four is not None and (len(streams)!=1 or streams[0].values.ndim!=2
               or streams[0].values.shape[1]!=4 or streams[0].rate!=250):
            self.invalidate('four_requires_4ch_250Hz', now)
            return self.last_status
        columns = [self.config.online_eeg_column] + ([self.config.online_eog_column] if 'eog' in names else [])
        if any(c >= s.values.shape[1] for s, c in zip(streams, columns)):
            self.last_status = {'status': 'online_channel_missing', 'stage': 'UNKNOWN', 'valid': False}
            return self.last_status
        if self.origin is None:
            self.origin = max(self.not_before, max(s.times[0] for s in streams))
            if self.recording_origin_s is None:self.recording_origin_s=self.origin
        # Round only after the last native sample of the complete epoch arrived.
        covered = min(s.times[-1] + 1/s.rate for s in streams)
        complete = max(0, int(np.floor((covered-self.origin+1e-7)/30)))
        end = self.origin + complete*30
        if self.future is not None and self.future.done():
            token, job_end = self.job
            try:
                result = self.future.result()
            except Exception as exc:
                result = {'start_s': job_end-30, 'end_s': job_end, 'stage': 'UNKNOWN',
                          'reason': 'online_model_error', 'error': f'{type(exc).__name__}: {exc}',
                          'probabilities': None, 'quality': None, 'review_required': True}
            self.future = None
            if token == self.generation:
                if self.four is not None and result.get('reason') == 'online_model_error':
                    self.four.reset()
                    result.update(engine='boundary4',channels=['Fp1','Fp2','C3','C4'])
                self.quality_cache = result.pop('_quality_history', {})
                self.feature_history = result.pop('_feature_history', {})
                result['session_id'] = self.identifier
                result['audio_control'] = self.config.online_audio_enabled
                self.stabilizer.update(result)
                if self.n1_review is not None:
                    self.n1_review.update(result)
                if result['stage'] in STAGES:
                    self.prediction_count += 1
                    self.class_counts[result['stage']] += 1
                self.result = result
                self.new_records.append(result)
        if complete >= 2 and (self.submitted_end is None or end > self.submitted_end + .1) and self.future is None:
            if self.four is not None:
                s = streams[0]
                start = end-30
                left = max(0,np.searchsorted(s.times,start,side='right')-1)
                right = np.searchsorted(s.times,end,side='left')
                self.submitted_end = end
                self.job = (self.generation,end)
                self.future = self.executor.submit(self.four.score, s.times[left:right].copy(),
                                                    s.values[left:right,:].copy(), start, end)
            else:
                from offline_sleep.io import Signal
                start = self.origin + max(0, complete-HISTORY_S//30)*30
                snapshots = []
                for name, s, c in zip(names, streams, columns):
                    left = max(0, np.searchsorted(s.times, start, side='right')-1)
                    right = min(len(s.times), np.searchsorted(s.times, end-1/s.rate, side='left')+1)
                    snapshots.append(Signal(f'{name.upper()}_column_{c}', name, s.times[left:right].copy(), s.values[left:right, c].copy(), s.rate))
                self.submitted_end = end
                self.job = (self.generation, end)
                kwargs = ({'policy': self.config.online_options.model_dump(),
                           'quality_cache': copy.deepcopy(self.quality_cache),
                           'feature_history': copy.deepcopy(self.feature_history),
                           'recording_origin_s':self.recording_origin_s,
                           'planned_duration_s':self.config.duration_s} if self.analyzer is analyze else {})
                self.future = self.executor.submit(self.analyzer, snapshots, start, end,
                            self.config.raw_full_scale_uv, self.config.eeg_position, self.config.eeg_reference, **kwargs)
        age = max(0, now-self.result['end_s']) if self.result else None
        valid = bool(self.result and self.result['stage'] in STAGES and age <= MAX_RESULT_AGE_S)
        status = self.result['reason'] if self.result else 'online_warming'
        if self.result and age > MAX_RESULT_AGE_S:
            status = 'online_result_expired'
        support = self.stabilizer.support_end_s
        hold_age = max(0, now-support) if support is not None else None
        holding = bool(self.result and not valid and age <= MAX_RESULT_AGE_S
            and self.result['reason'] != 'online_model_error'
            and (self.result.get('quality') or {}).get('blocking') != 'hard'
            and self.stabilizer.stage in STAGES and hold_age <= self.config.online_options.hold_s)
        if holding:
            status = 'online_holding'
        display = self.stabilizer.stage if valid or holding else 'UNKNOWN'
        # Keep the preview in last_result only. No calibration class drives the player.
        if self.four is not None and self.result and self.result.get('preview_only'):
            status='calibration_preview'
        remaining = (self.result.get('warmup_remaining_s', MIN_CONTEXT_S) if self.result
                     else max(0, MIN_CONTEXT_S-(covered-self.origin)))
        self.last_status = {'status': status, 'stage': display,
                            'valid': valid, 'processing': self.busy, 'result_age_s': age,
                            'holding': holding, 'stable_source_end_s': support,
                            'held_result_age_s': hold_age if holding else None,
                            'raw_stage': self.result['stage'] if valid else 'UNKNOWN',
                            'prediction_count': self.prediction_count, 'class_counts': self.class_counts.copy(),
                            'pending_stage': self.stabilizer.pending, 'pending_epochs': self.stabilizer.count,
                            'online_options': self.config.online_options.model_dump(),
                            'warmup_remaining_s': remaining, 'minimum_context_s': MIN_CONTEXT_S,
                            'recommended_context_s': RECOMMENDED_CONTEXT_S,
                            'history_limit_s': HISTORY_S, 'epoch_s': 30, 'last_result': self.result,
                            'scope': 'rolling_online_unvalidated', 'audio_control': self.config.online_audio_enabled}
        if self.four is not None:
            self.last_status.update(engine='boundary4',scope='boundary4_online_experimental',
                                    history_limit_s=3600,recommended_context_s=180)
        return self.last_status

    def close(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.last_status = {**self.last_status, 'valid': False, 'holding': False,
                            'status': 'online_stopped', 'stage': 'UNKNOWN', 'raw_stage': 'UNKNOWN'}
