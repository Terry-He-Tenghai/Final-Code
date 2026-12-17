"""Offline features for completed 30 s epochs, EEG in microvolts; never look ahead."""
from collections import deque
import numpy as np
from scipy.signal import butter, sosfiltfilt, welch, resample_poly
from math import gcd

CHANNELS = ('Fp1', 'Fp2', 'C3', 'C4')
STAGES = ('W', 'N1', 'N2', 'N3', 'REM')
FILTER = butter(4, [.5, 30], btype='bandpass', fs=250, output='sos')
BANDS = {'delta':(.5,4),'theta':(4,8),'alpha':(8,12),'sigma':(12,16),'beta':(16,30)}

def closed_epoch(raw, fs, rail=None):
    """One input per channel. Filter only inside this completed epoch."""
    if raw.shape != (4, 30*fs) or int(fs)!=fs or fs<100:
        raise ValueError('需要四行 × 每行恰好 30 秒采样，频率为整数且至少 100 Hz')
    fs=int(fs)
    problems=['']*4
    for i,v in enumerate(raw):
        if not np.isfinite(v).all(): problems[i]='invalid'
        elif rail is not None and np.count_nonzero(abs(v)>=.98*rail)>=3: problems[i]='near_rail'
        elif np.std(v)<.1 or np.max(np.diff(np.flatnonzero(np.r_[True,np.diff(v)!=0,True])))>=2*fs: problems[i]='flat'
    x=np.nan_to_num(raw.astype(float))
    x-=np.median(x,axis=1,keepdims=True)
    if fs!=250:
        g=gcd(fs,250)
        x=resample_poly(x,250//g,fs//g,axis=-1,padtype='line')
    y=sosfiltfilt(FILTER,x,axis=-1)
    f,p=welch(y,fs=250,nperseg=1000,noverlap=500,average='median',axis=-1)
    pow_band={b:p[:,(f>=a)&(f<e)].sum(axis=1)*.25 for b,(a,e) in BANDS.items()}
    total=sum(pow_band.values())+1e-12
    matrix={b:w/total for b,w in pow_band.items()}
    matrix['log_at']=np.log((pow_band['alpha']+1e-8)/(pow_band['theta']+1e-8))
    matrix['log_std']=np.log(y.std(axis=1)+1e-8)
    matrix['mobility']=np.diff(y,axis=1).std(axis=1)/(y.std(axis=1)+1e-8)
    matrix['zcr']=np.mean(np.diff(y>0,axis=1),axis=1)
    for i,v in enumerate(y):
        if not problems[i] and (v.std()<.1 or np.ptp(v)>1000): problems[i]='band_qc'
    return [{k:v[i] for k,v in matrix.items()} for i in range(4)],problems

class History:
    def __init__(self):
        self.buf=[deque(maxlen=4) for _ in CHANNELS]
        self.last=None
    def add(self,start,raw,fs=250,rail=None,names=CHANNELS):
        if self.last is not None and abs(start-self.last-30)>1e-4:
            for buf in self.buf:buf.clear()
        self.last=start
        features,problems=closed_epoch(raw,fs,rail)
        out={}
        for c,vals,q,buf in zip(names,features,problems,self.buf):
            out[c+'_qc']=q or 'ok'
            if q:buf.clear()
            else:buf.append(vals)
            for k,v in vals.items():
                out[c+'_'+k]=v if not q else np.nan
                out[c+'_mean4_'+k]=np.mean([x[k] for x in buf]) if buf else np.nan
        return out
