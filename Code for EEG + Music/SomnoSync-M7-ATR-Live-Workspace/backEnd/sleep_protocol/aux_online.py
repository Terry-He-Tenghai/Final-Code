"""Bounded, asynchronous rolling YASA estimates. Acquisition never runs inference.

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


def analyze_m7(signals, start, end, full_scale, position, reference, *,
               peer_signal=None, peer_column=None, peer_cache=None, **kwargs):
    """Both channels use one receiver clock. Isolate all peer QC, histories and failures."""
    from .m7_transition import clock_check, clean
    result = analyze(signals, start, end, full_scale, position, reference, **kwargs)
    result.update(clock_check(signals[0], end))
    result.update(m7_peer_column=peer_column, m7_peer_status='single')
    if peer_signal is None:
        if peer_column is not None:
            result['m7_peer_status'] = 'missing'
        return result
    if result['m7_clock_status'] != 'ok':
        result['m7_peer_status'] = 'clock'
        return result
    try:
        if np.array_equal(peer_signal.values_uv, signals[0].values_uv):
            result['m7_peer_status'] = 'duplicate'
            return result
        prev = peer_cache or {}
        other = analyze([peer_signal], start, end, full_scale, 'unknown', 'unknown',
                        **{**kwargs, 'quality_cache': prev.get('quality'),
                           'feature_history': prev.get('features')})
        result['_peer_cache'] = {'quality': other.pop('_quality_history'),
                                 'features': other.pop('_feature_history')}
        result.update(m7_peer_stage=other['stage'],
                      m7_peer_status='ok' if clean(other) else 'quality',
                      m7_peer_p_n1=(other.get('probabilities') or {}).get('N1'))
        result['_peer_result'] = other
    except Exception as exc:
        result.update(m7_peer_status='error', m7_peer_error=type(exc).__name__)
    return result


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
        self.n1_hold_end_s = None

    def update(self, result):
        end = result['end_s']
        if self.last_epoch is not None and end <= self.last_epoch:
            return  # A UI poll is never a second vote.
        n1_hold_end_s, self.n1_hold_end_s = self.n1_hold_end_s, None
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
        quality = result.get('quality') or {}
        quality_ok = (
            quality.get('passed') is True and quality.get('accepted_for_model') is True
            and quality.get('blocking') != 'hard'
        )
        held_n1 = False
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
            n1_entry = (
                self.options.n1_entry_assist and self.stage == 'W' and proposed == 'N1'
                and quality_ok
                and probabilities.get('N1', 0) >= .45
                and probabilities.get('N1', 0) - old_probability >= .10
            )
            held_n1 = (
                self.options.n1_hold_next_w_epoch and self.stage == 'N1' and proposed == 'W'
                and quality_ok and not result.get('veto') and n1_hold_end_s is not None
                and abs(end - n1_hold_end_s - 30) <= 1e-5
            )
            # Valid new predictions have their own bounded debounce window.
            # Setting interruption hold=0 must not silently disable switch voting.
            expired = self.support_end_s is not None and end-self.support_end_s >= 30*self.options.switch_epochs
            if held_n1:
                # Count this as the first W vote, without refreshing N1 support.
                reason = 'n1_hold_one_w_epoch'
            elif self.stage == 'UNKNOWN' or fast or n1_entry or self.count >= self.options.switch_epochs or expired:
                reason = ('initial_model_class' if self.stage == 'UNKNOWN' else
                          'high_confidence_switch' if fast else 'clean_w_to_n1' if n1_entry else 'consecutive_epochs'
                          if self.count >= self.options.switch_epochs else 'bounded_state_carry')
                self.stage, self.support_end_s = proposed, end
                self.pending, self.count = None, 0
            else:
                reason = 'pending_switch'
        if proposed == self.stage == 'N1' and quality_ok and not result.get('veto'):
            self.n1_hold_end_s = end
        result.update(raw_stage=proposed, stable_stage=self.stage, stability_reason=reason,
                      stable_source_end_s=self.support_end_s, pending_stage=self.pending, pending_epochs=self.count,
                      stable_is_held=bool(held_n1))


class OnlineClassifier:
    def __init__(self, config, identifier, analyzer=analyze):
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
        self.prediction_count = 0
        self.class_counts = {s:0 for s in STAGES}
        self.m7_classifier = None
        self.transition = None
        self.peer_cache = {}
        self.m7_counts = {s: 0 for s in STAGES}
        if config.m7_atr_input_enabled:
            from .m7_n1 import M7Staging
            self.m7_classifier = M7Staging(config.online_options.m7_n1_assist)
            opts = config.online_options
            if (opts.m7_n1_assist and opts.m7_transition and config.input_profile == 'eeg_only'
                    and opts.temporal_context == 'causal_session' and analyzer is analyze):
                from .m7_transition import Transition
                self.transition = Transition()

    @property
    def busy(self):
        return self.future is not None and not self.future.done()

    def invalidate(self, reason, after_s=None):
        self.generation += 1
        self.origin = self.submitted_end = self.result = None
        self.quality_cache.clear()
        self.feature_history.clear()
        self.stabilizer.reset()
        if self.m7_classifier is not None:
            self.m7_classifier.reset()
        self.peer_cache.clear()
        if self.transition is not None:
            self.transition.reset()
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
                self.quality_cache = result.pop('_quality_history', {})
                self.feature_history = result.pop('_feature_history', {})
                result['session_id'] = self.identifier
                result['audio_control'] = self.config.online_audio_enabled
                self.stabilizer.update(result)
                if self.m7_classifier is not None:
                    # Only the last row is new. Earlier features can change after refiltering.
                    key = max(self.feature_history, default=None)
                    latest = self.feature_history[key] if key is not None and abs(key-job_end+30)<1e-5 else None
                    self.peer_cache = result.pop('_peer_cache', {})
                    peer = result.pop('_peer_result', None)
                    self.m7_classifier.update(result, latest)
                    if self.transition is not None:
                        if result.get('m7_clock_status') != 'ok':
                            self.m7_classifier.reset()
                            result.update(m7_stage='UNKNOWN', m7_reason='timing_or_no_prediction',
                                          m7_context_epochs=0, m7_n1_score=None)
                        self.transition.update(result, latest, peer)
                    if result['m7_stage'] in STAGES:
                        self.m7_counts[result['m7_stage']] += 1
                if result['stage'] in STAGES:
                    self.prediction_count += 1
                    self.class_counts[result['stage']] += 1
                self.result = result
                self.new_records.append(result)
        if complete >= 2 and (self.submitted_end is None or end > self.submitted_end + .1) and self.future is None:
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
            analyzer = self.analyzer
            if self.transition is not None:
                analyzer = analyze_m7
                peer = self.config.online_options.m7_peer_column
                if peer == 'auto':
                    peer = next((k for k in range(streams[0].values.shape[1]) if k != columns[0]), None)
                kwargs.update(peer_column=peer, peer_cache=copy.deepcopy(self.peer_cache))
                if peer is not None and peer < streams[0].values.shape[1]:
                    # This route is EEG-only. Use exactly the main snapshot's sample indices.
                    kwargs['peer_signal'] = Signal(f'EEG_column_{peer}', 'eeg', snapshots[0].times,
                        streams[0].values[left:right, peer].copy(), streams[0].rate)
            self.future = self.executor.submit(analyzer, snapshots, start, end,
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
        if self.m7_classifier is not None:
            self.last_status.update(m7_stage=self.result['m7_stage'] if valid else 'UNKNOWN',
                                    m7_class_counts=self.m7_counts.copy())
        return self.last_status

    def close(self):
        self.closed = True
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.last_status = {**self.last_status, 'valid': False, 'holding': False,
                            'status': 'online_stopped', 'stage': 'UNKNOWN', 'raw_stage': 'UNKNOWN'}
        if self.m7_classifier is not None:
            self.last_status['m7_stage'] = 'UNKNOWN'
