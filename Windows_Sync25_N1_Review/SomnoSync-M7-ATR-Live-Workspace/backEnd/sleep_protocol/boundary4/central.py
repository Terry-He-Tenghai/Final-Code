"""Window-local preparation for C3 and C4. Input channels ordered as Fp1, Fp2, C3, C4."""
import numpy as np
from scipy.signal import resample_poly
from math import gcd
def encode_center(raw,fs):
    x=np.asarray(raw[-2:],float)
    if x.shape!=(2,30*fs) or not np.isfinite(x).all():raise ValueError('C3、C4 不是完整的 30 秒窗')
    x=x-np.median(x,axis=1,keepdims=True)
    if fs!=250:
        d=gcd(250,fs)
        x=resample_poly(x,250//d,fs//d,axis=-1,padtype='line')
    scale=np.maximum(.01,np.max(np.abs(x),axis=1)/32000)
    q=np.rint(x/scale[:,None]).astype('<i2')
    if np.max(np.abs(q))>32000:raise ValueError('量化超界')
    return q,scale
def center(raw,fs):
    q,s=encode_center(raw,fs)
    return q.astype(float)*s[:,None]
