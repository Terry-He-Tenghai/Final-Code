"""Causal N1 assistance for M7 research sessions. Never feeds the audio controller.

Use only features as observed on the first completion of each 30 s window.
The auxiliary scores are model outputs, not calibrated clinical probabilities.
See docs/M7_N1.md for the fitting cohort, operating point and limitations.
"""
from collections import deque
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

STAGES = ('W', 'N1', 'N2', 'N3', 'REM')
EEG = ('sdelta', 'fdelta', 'theta', 'alpha', 'sigma', 'beta', 'abspow',
       'hmob', 'hcomp', 'nzc', 'std', 'iqr', 'higuchi', 'perm')
MODEL = 'm7-onset-v1'
MIN_WINDOWS = 5
MAX_WINDOWS = 20


def observation(base, probabilities):
    """One current feature vector from the existing, unmodified YASA pipeline."""
    signals = np.array([base['eeg_' + key] for key in EEG], dtype=float)
    p = np.array([probabilities[key] for key in STAGES], dtype=float)
    if (not np.isfinite(signals).all() or np.any(signals < 0)
            or not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1)
            or abs(p.sum() - 1.) > 2e-5):
        raise ValueError('Invalid M7 feature or stage probability')
    return np.concatenate((np.log(np.maximum(signals, 1e-7)), np.log(np.maximum(p, .001))))


def design_row(recent):
    """Current, last 90 s, and change in the last minute vs preceding data."""
    a = np.asarray(recent)
    return np.concatenate((a[-1], a[-3:].mean(axis=0),
                           a[-2:].mean(axis=0) - np.median(a[:-2], axis=0)))


@lru_cache(maxsize=1)
def parameters():
    data = json.loads(Path(__file__).with_name('m7_n1.json').read_text(encoding='utf8'))
    if (data['model'] != MODEL or tuple(data['eeg']) != EEG or tuple(data['classes']) != STAGES):
        raise ValueError('Incompatible M7 N1 weights')
    matrices = tuple(np.asarray(data[k], dtype=float) for k in ('mean', 'scale', 'coef', 'intercept'))
    n = 3 * (len(EEG) + len(STAGES))
    if (tuple(a.shape for a in matrices) != ((n,), (n,), (5, n), (5,))
            or not all(np.isfinite(a).all() for a in matrices) or np.any(matrices[1] <= 0)):
        raise ValueError('Invalid M7 N1 weights')
    return matrices


def score(recent):
    mean, scale, coef, intercept = parameters()
    logits = coef @ ((design_row(recent) - mean) / scale) + intercept
    if not np.isfinite(logits).all():
        raise ValueError('Invalid M7 scores')
    weights = np.exp(logits - logits.max())
    return dict(zip(STAGES, map(float, weights / weights.sum())))


def decide(stage, p, scores):
    if stage in ('W', 'REM') and p[stage] < .85 and p['N1'] >= .05 and scores['N1'] >= .45:
        return 'N1', 'assist_' + stage.lower() + '_to_n1'
    return stage, 'original'


class M7Staging:
    """Independent, bounded per-session classification. One call per completed epoch."""
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.recent = deque(maxlen=MAX_WINDOWS)
        self.reset()

    def reset(self):
        self.last_end = None
        self.recent.clear()

    def update(self, result, base):
        end, stage = result['end_s'], result['stage']
        if self.last_end is not None:
            if end <= self.last_end:
                return
            if abs(end - self.last_end - 30) > 1e-5:
                self.recent.clear()
        self.last_end = end
        result.update(m7_stage=stage, m7_reason='disabled', m7_model=None,
                      m7_n1_score=None, m7_context_epochs=0)
        if not self.enabled:
            return
        q = result.get('quality') or {}
        if (stage not in STAGES or q.get('passed') is not True or q.get('accepted_for_model') is not True
                or q.get('blocking') or result.get('veto') or result.get('model_input_accepted') is False):
            self.recent.clear()
            result.update(m7_stage='UNKNOWN', m7_reason='quality_or_no_prediction')
            return
        if q.get('warnings') or not base:
            self.recent.clear()
            result['m7_reason'] = 'quality_warning' if q.get('warnings') else 'no_features'
            return
        p = result.get('probabilities')
        try:
            self.recent.append(observation(base, p))
            result['m7_context_epochs'] = len(self.recent)
            if end - 30 < 180 - 1e-5 or len(self.recent) < MIN_WINDOWS:
                result['m7_reason'] = 'calibration' if end - 30 < 180 - 1e-5 else 'collecting'
                return
            scores = score(self.recent)
            assisted, reason = decide(stage, p, scores)
        except (KeyError, OSError, TypeError, ValueError, ArithmeticError):
            # Preserve the five-stage output and acquisition if the optional model is unavailable.
            self.recent.clear()
            result.update(m7_reason='assist_unavailable', m7_context_epochs=0)
            return
        result.update(m7_stage=assisted, m7_reason=reason, m7_model=MODEL,
                      m7_n1_score=scores['N1'])
        if assisted != stage:
            result['review_required'] = True
            result.setdefault('review_reasons', []).append('m7_assisted_stage')
