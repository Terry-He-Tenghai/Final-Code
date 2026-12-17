"""Research-only detector for a shared periodic signal. No diagnoses or live control."""
import numpy as np
from scipy.signal import butter, sosfiltfilt, find_peaks, welch
FS=250
def band(x,lo,hi):
    return sosfiltfilt(butter(4,[lo,hi],fs=FS,btype='bandpass',output='sos'),x,axis=-1)
def measure(x):
    """2 by 7500 central channels in microvolts. No stage inputs."""
    if x.shape!=(2,7500) or not np.all(np.isfinite(x)):
        raise ValueError('C3 and C4 should contain 30 seconds at 250 Hz')
    x=x-np.median(x,axis=1,keepdims=True)
    y=band(x,.5,30)
    corr=float(np.corrcoef(y)[0,1]) if min(y.std(axis=1))>.001 else 0.
    f,p=welch(y,FS,nperseg=2500,noverlap=1250,average='median')
    ii=5+np.argmax(p[:,5:300],axis=1)
    h=int(np.round(ii.mean()))
    power=(p[:,h-1:h+2].sum(1)/(p[:,5:300].sum(1)+1e-10))
    ok=corr>=.6 and 11<=ii[0]<=15 and 11<=ii[1]<=15 and abs(int(ii[0])-int(ii[1]))<=1 and power.min()>=.25
    inf=dict(r=corr,peak3=f[ii[0]],peak4=f[ii[1]],power3=power[0],power4=power[1],periodic=False)
    if not ok:return inf
    yh=band(x.mean(0),.6,4.)
    target=FS/f[h]
    loc=find_peaks(-yh,distance=int(.65*target),prominence=.8*yh.std())[0]
    intervals=np.diff(loc)
    valid=(intervals>=.78*target)&(intervals<=1.22*target)
    if valid.sum()<18 or valid.mean()<.80:return inf
    # Per-window robust periodic template, from complete neighboring intervals only.
    z=band(x.mean(0),.55,6.)
    jj=np.flatnonzero(valid[:-1]&valid[1:])+1
    if len(jj)<15:return inf
    ph=np.linspace(-.5,.5,201)
    samples=loc[jj,None]+np.where(ph[None,:]<0,intervals[jj-1,None],intervals[jj,None])*ph[None,:]
    pieces=np.interp(samples,np.arange(len(z)),z)
    pieces-=pieces.mean(axis=1,keepdims=True)
    proto=np.median(pieces,axis=0)
    proto-=proto.mean()
    proto[0]=proto[-1]=(proto[0]+proto[-1])/2
    sim=(pieces@proto)/np.maximum(1e-10,np.linalg.norm(pieces,axis=1)*np.linalg.norm(proto))
    inf.update(cycles=len(jj),shape=float(np.median(sim)))
    if np.median(sim)<.70:return inf
    inf["periodic"]=True
    return inf
