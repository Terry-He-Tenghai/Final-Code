"""Causal EEG4 display policy, separate from the frozen raw model."""
import json, math
from pathlib import Path
import numpy as np
from scipy.signal import welch
CAL=json.loads(Path(__file__).with_name('reliability.json').read_text())
def confidence(row, stage):
    if stage not in CAL: return float(row['p5_'+stage]), 'stage5_support'
    p=CAL[stage]
    vals=[float(row['events_score']-row['events_cut']) if k=='margin' else float(row[k]) for k in p['cols']]
    score=p['bias']+sum(a*b for a,b in zip(vals,p['coef'],strict=True))
    if not math.isfinite(score): raise ValueError('nonfinite EEG4 score')
    return 1/(1+math.exp(-score)), 'fusion_oof29_v25'

def annotate(z,ex,raw):
    stage=str(z.consensus)
    c,src=confidence(z,stage)
    f,v=welch(raw,fs=250,nperseg=1000,axis=-1,average='median')
    def level(a,b): return np.sqrt(v[:,(f>=a)&(f<b)].sum(axis=-1)*.25)
    x=level(49,51)
    return dict(confidence=c,confidence_source=src,stage5_support=float(z['p5_'+stage]),
        sp_candidates=sum(int(ex['sp_'+ch+'_count']) for ch in ['C3','C4']),
        k_candidates=sum(int(ex['K_'+ch+'_count']) for ch in ['C3','C4']),
        line50_uv=x.tolist(),line50_alert=[k for k,v in zip(['Fp1','Fp2','C3','C4'],
                      (x>5)&(x>level(.5,30)*.5)) if v])

def vote(s,r):
    """Each complete interval votes once. Never insert a stage to fill a gap."""
    t=r['end_s']; raw=r['stage']
    def record(reason):
        r.update(raw_stage=raw,stable_stage=s.stage,stable_source_end_s=s.support_end_s,
            stability_reason=reason,pending_stage=s.pending,pending_epochs=s.count,
            stable_is_held=False,preview_only=r['start_s']<180-1e-6)
    if r['start_s']<180-1e-6:
        s.reset();record('calibration_preview');return
    if s.last_epoch is not None:
        if t<=s.last_epoch:return
        if abs(t-s.last_epoch-30)>1e-4:s.reset()
    if raw not in ('W','N1','N2','N3','REM') or not (r.get('quality') or {}).get('accepted_for_model'):
        s.reset();record('unusable_epoch');return
    s.last_epoch=t;s.last_prediction_end_s=t
    if raw==s.stage:
        s.support_end_s=t;s.pending=None;s.count=0;s.recent=[]
        record('same_stage');return
    if s.pending!=raw:
        s.pending=raw;s.count=0;s.recent=[]
    s.count+=1
    s.recent=(s.recent+[(r['confidence'],r.get('sp_candidates',0)+r.get('k_candidates',0))])[-3:]
    # N2 follows W or a fresh start only after corroboration. If unsupported,
    # display UNKNOWN rather than prolonging a W prediction indefinitely.
    guarded=raw=='N2' and s.stage in ('W','UNKNOWN')
    n2_event=(any(ev for _,ev in s.recent[-2:]) and r['confidence']>=.70)
    persistent=len(s.recent)==3 and min(q for q,_ in s.recent)>=.80
    # Preserve high-evidence switches (including the established W-to-N1 aid)
    # after initialization. There is no shortcut for W-to-N2 or UNKNOWN.
    p5=r['probabilities']
    early=(s.stage!='UNKNOWN' and not guarded and
           ((r['confidence']>=s.options.fast_switch_probability and
             p5[raw]-p5.get(s.stage,0)>=.20) or
            (s.options.n1_entry_assist and raw=='N1' and s.stage=='W' and
             ((p5['N1']>=.45 and p5['N1']-p5['W']>=.10) or r['confidence']>=.80))))
    if early or (s.count>=max(2,s.options.switch_epochs) and (not guarded or n2_event or persistent)):
        s.stage=raw;s.support_end_s=t;s.pending=None;s.count=0;s.recent=[]
        record(('n2_event_supported' if n2_event else 'n2_persistent') if guarded else 'supported_switch' if early else 'consecutive_epochs')
    else:
        if s.support_end_s is not None and t-s.support_end_s>=60:
            s.stage='UNKNOWN';s.support_end_s=None
        record('n2_wait_evidence' if guarded and s.count>=2 else 'pending_switch')
