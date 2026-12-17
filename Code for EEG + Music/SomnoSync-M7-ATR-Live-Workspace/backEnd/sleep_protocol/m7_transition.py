"""Optional causal evidence for M7. Never writes raw stages, probabilities or audio state."""
from collections import deque
from functools import lru_cache
from pathlib import Path
import json

import numpy as np

from .m7_n1 import STAGES

MODEL = 'm7-transition-v2'
FEATURES = ('sdelta','fdelta','theta','alpha','sigma','beta','at','ds','dt','db',
            'nzc','hmob','perm','higuchi','iqr','std','abspow')
FIELDS = ('m7_transition_model','m7_transition_score','m7_transition_status',
          'm7_peer_column','m7_peer_stage','m7_peer_p_n1','m7_peer_status',
          'm7_clock_status','m7_clock_samples','m7_clock_max_step_ms')


def clock_check(signal, end):
    """Check actual receiver times. Never substitute timestamps from another recording."""
    t, rate = signal.times, signal.rate
    lo, hi = np.searchsorted(t, [end - 30, end])
    times = t[max(0, lo-1):hi]
    steps = np.diff(times)
    largest = float(steps.max()) if steps.size else 0.
    ok = (steps.size > 0 and np.isfinite(times).all() and steps.min() > 0
          and largest <= 1.5 / rate and abs(hi - lo - 30 * rate) <= max(2, .002 * 30 * rate)
          and times[0] <= end - 30 + 1 / rate and times[-1] >= end - 1.5 / rate)
    return dict(m7_clock_status='ok' if ok else 'irregular', m7_clock_samples=int(hi-lo),
                m7_clock_max_step_ms=1000 * largest if np.isfinite(largest) else None)


def clean(row):
    q = row.get('quality') or {}
    return (row.get('stage') in STAGES and q.get('passed') is True
            and q.get('accepted_for_model') is True and not q.get('warnings')
            and not q.get('blocking') and not row.get('veto')
            and row.get('model_input_accepted') is not False)


def log_probs(row):
    p = np.asarray([row['probabilities'][k] for k in STAGES], float)
    if (not np.isfinite(p).all() or np.any(p < 0) or np.any(p > 1)
            or abs(p.sum()-1) > 2e-5 or STAGES[int(np.argmax(p))] != row['stage']):
        raise ValueError('Invalid prediction')
    return np.log(np.maximum(p,.001))


def observation(row, base):
    bands = [base['eeg_'+k] for k in FEATURES]
    if not np.isfinite(bands).all() or min(bands) < 0:
        raise ValueError('Invalid base features')
    shape = np.log(max(.001,base['eeg_std']/max(.01,base['eeg_iqr'])))
    return np.r_[log_probs(row), np.log(np.maximum(1e-6,bands)), shape]


def vector(main, peer):
    def summarize(a):
        a = np.asarray(a)
        med = np.median(a,axis=0)
        recent = a[-3:].mean(axis=0)
        return a[-1], recent, a[-1]-med, recent-med
    if peer is not None:
        return np.concatenate((*summarize(np.asarray(main)[:,:5]), *summarize(peer)))
    now, _, delta, trend = summarize(main)
    return np.r_[delta,trend,now[:5]]


@lru_cache(maxsize=2)
def weights(kind):
    obj = json.loads(Path(__file__).with_name('m7_transition.json').read_text(encoding='utf8'))
    if obj['model'] != MODEL or tuple(obj['classes']) != STAGES or tuple(obj['eeg']) != FEATURES:
        raise ValueError('Transition schema mismatch')
    arrays = tuple(np.array(obj[kind][k],float) for k in ('mean','scale','coef','intercept'))
    width = 40 if kind == 'pair' else 51
    if (tuple(a.shape for a in arrays) != ((width,), (width,), (5,width), (5,))
            or not all(np.isfinite(a).all() for a in arrays) or min(arrays[1]) <= 0):
        raise ValueError('Invalid transition model')
    return arrays


def predict(main, peer):
    center,scale,coef,bias = weights('pair' if peer is not None else 'single')
    logits = coef @ ((vector(main, peer)-center)/scale) + bias
    if not np.isfinite(logits).all():
        raise ValueError('Non-finite transition score')
    w = np.exp(logits-logits.max())
    return float(w[STAGES.index('N1')]/w.sum())


def qualifies(stage, p, stages, score, peer):
    # Preserve confident predictions and protect established sleep.
    if stage not in ('W','N2','REM') or p[stage] >= .80 or p['N3'] >= .18 or p['N1'] < .05:
        return False
    if stage == 'N2' and (p['N2'] >= .60 or p['W'] < .10 or p['N1'] < .10
                          or 'W' not in stages[:-1] or stages[-3:] == ['N2']*3):
        return False
    if peer and (peer['N3'] >= .5 or max(peer.values()) >= .85 and peer['N1'] < .05):
        return False
    if score >= .40:
        return True
    # For weaker evidence require a W/N2 transition and agreement when a peer is configured.
    mixed = (stage in ('W','N2') and p[stage] < .60 and p['REM'] < .25 and p['N1'] >= .10
             and stages.count('W') >= 2 and 'N2' in stages and 'N3' not in stages
             and stages.count('W')+stages.count('N2') >= 4)
    return (score >= .25 and mixed and
            (peer is None or (peer['N1'] >= .10 and max(peer.values()) < .70 and peer['N3'] < .20)))


class Transition:
    def __init__(self):
        self.main, self.peer = deque(maxlen=20), deque(maxlen=20)
        self.stages = deque(maxlen=5)
        self.reset()

    def reset(self):
        self.main.clear()
        self.peer.clear()
        self.stages.clear()
        self.last_end = None

    def update(self, row, base, other=None):
        end = row['end_s']
        if self.last_end is not None:
            if end <= self.last_end:
                return
            if abs(end-self.last_end-30) > 1e-5:
                self.reset()
        self.last_end = end
        row.update(m7_transition_model=MODEL, m7_transition_score=None,
                   m7_transition_status='collecting')
        if row.get('m7_clock_status') != 'ok' or not clean(row) or not base:
            self.reset()
            row['m7_transition_status'] = 'clock' if row.get('m7_clock_status') != 'ok' else 'quality'
            return
        try:
            self.main.append(observation(row,base))
            self.stages.append(row['stage'])
            if other and abs(other['end_s']-end)<1e-5 and clean(other):
                self.peer.append(log_probs(other))
            else:
                self.peer.clear()
            if end-30 < 180-1e-5:
                row['m7_transition_status'] = 'calibration'
                return
            if len(self.main)<3:
                return
            pair = len(self.peer)>=3
            val = predict(self.main, self.peer if pair else None)
            row.update(m7_transition_model=MODEL+('-pair' if pair else '-single'),
                       m7_transition_score=val, m7_transition_status='scored')
            if row.get('m7_stage') != row['stage'] or row['stage']=='N1':
                return
            if qualifies(row['stage'],row['probabilities'],list(self.stages),val,
                         other['probabilities'] if pair else None):
                row.update(m7_stage='N1',m7_reason='transition_'+row['stage'].lower()+'_to_n1',
                           m7_transition_status='assisted', review_required=True)
                row.setdefault('review_reasons',[]).append('m7_transition_review')
        except (OSError, TypeError, ValueError, ArithmeticError, KeyError):
            self.reset()
            row.update(m7_transition_status='unavailable',m7_transition_score=None)
