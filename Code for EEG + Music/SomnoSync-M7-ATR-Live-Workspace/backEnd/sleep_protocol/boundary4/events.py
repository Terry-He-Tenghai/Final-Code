"""C3/C4 candidate detection on a completed epoch. No stage labels are accepted.
This is a research heuristic, not a clinical scorer or an implementation of YASA.
Unit is uV, time is seconds within this epoch. No filter reads the next epoch.
"""
import numpy as np
from scipy.signal import butter,sosfiltfilt,find_peaks
from scipy.ndimage import uniform_filter1d
FS=250
def band(a,b):
    return butter(4,[a,b],btype='bandpass',fs=FS,output='sos')
BROAD=band(1,30);SIG=band(11,16);FAST=band(12,16);SLOW=band(.3,4)
CENTERS=np.arange(50,7451,10)
DT=10/FS
META=['kind','channel','start','end','peak','duration','amplitude_uv','frequency_hz','strength']
def robust(x):
    med=np.median(x)
    return med,1.4826*np.median(abs(x-med))
def moving(a):
    return uniform_filter1d(a,100,axis=-1,mode='nearest')[...,CENTERS]
def blocks(mask):
    ix=np.flatnonzero(mask)
    if not len(ix):return []
    spans=np.split(ix,np.flatnonzero(np.diff(ix)>5)+1)
    return [(s[0],s[-1]+1) for s in spans]
def center_peaks(sig,broad,fast,ch):
    # 400 ms RMS and local Pearson correlation at 40 ms steps
    sv=np.maximum(moving(sig*sig),1e-12)
    bv=np.maximum(moving(broad*broad),1e-12)
    sm,bm=moving(sig),moving(broad)
    corr=(moving(sig*broad)-sm*bm)/np.sqrt(np.maximum(sv-sm*sm,1e-10)*np.maximum(bv-bm*bm,1e-10))
    rel=np.minimum(1,sv/bv)
    rms=np.sqrt(sv)
    med,mad=robust(rms)
    threshold=max(1.2,med+1.2*mad)
    gate=(rms>=threshold)&(rel>=.14)&(corr>=.50)
    found=[]
    for i,j in blocks(gate):
        dur=(j-i)*DT
        if not (.5<=dur<=2.) or np.mean(gate[i:j])<.65:continue
        a=CENTERS[i]-5;b=CENTERS[j-1]+5
        snip=sig[a:b]
        cycles=np.sum((snip[:-1]<0)&(snip[1:]>=0))
        if cycles<5:continue
        power=np.abs(np.fft.rfft(snip*np.hanning(len(snip)),n=1000))**2
        hz=np.argmax(power)*FS/1000.
        if not 11<=hz<=16:continue
        p=i+int(np.argmax(rms[i:j]))
        found.append(dict(kind='spindle_like',channel=ch,start=a/FS,end=b/FS,peak=CENTERS[p]/FS,duration=dur,
                amplitude_uv=np.ptp(snip),frequency_hz=hz,strength=rms[p]/max(med,.1)))
    # Detailed envelope features are kept even if no burst passes all gates.
    fpower=np.maximum(moving(fast*fast),0)
    q=np.quantile(sv,[.1,.5,.9,.98]);qf=np.quantile(fpower,[.5,.95])
    medrel,highrel=np.quantile(rel,[.5,.95])
    energy=dict(power50=np.log(q[1]+1e-6),power90=np.log(q[2]+1e-6),power98=np.log(q[3]+1e-6),
             burst_ratio=np.log((q[3]+1e-5)/(q[1]+1e-5)),rms_peak=np.max(rms),
             fast50=np.log(qf[0]+1e-6),fast95=np.log(qf[1]+1e-6),
             rel50=medrel,rel95=highrel,high_fraction=np.mean(gate),
             swing=np.mean(abs(np.diff(np.log(sv+1e-5)))),corr95=np.quantile(corr,.95),
             first15_max=np.max(rms[CENTERS<3750]),last15_max=np.max(rms[CENTERS>=3750]))
    return energy,found,rms
def kc_candidates(x,ch):
    # Morphology only. No sleep/arousal labels, no assumption that every slow wave is a K complex.
    med,scale=robust(x);x=x-med
    peaks,_=find_peaks(-x,distance=int(.8*FS),height=max(35.,2.25*scale),prominence=max(45.,2.7*scale))
    downs=np.flatnonzero((x[:-1]>=0)&(x[1:]<0))+1
    ups=np.flatnonzero((x[:-1]<0)&(x[1:]>=0))+1
    hits=[]
    for p in peaks:
        li=np.searchsorted(downs,p,side='right');ii=np.searchsorted(ups,p,side='right')
        if li==0 or li>=len(downs) or ii>=len(ups):continue
        left=downs[li-1];right=downs[li];cross=ups[ii]
        dur=(right-left)/FS
        if not (.5<=dur<=2.0 and .15<=(cross-left)/FS<=1.0 and cross<right):continue
        j=cross+np.argmax(x[cross:right])
        if not (.12<=(j-p)/FS<=.95 and x[j]>=max(12.,.7*scale)):continue
        amp=x[j]-x[p]
        if not (max(60.,3*scale)<=amp<=350):continue
        if hits and left/FS<hits[-1]['end']:continue
        hits.append(dict(kind='K_like',channel=ch,start=left/FS,end=right/FS,peak=p/FS,duration=dur,
                         amplitude_uv=amp,frequency_hz=np.nan,strength=amp/max(scale,1.)))
    return hits
def event_summary(items):
    n=len(items)
    return dict(count=n,per_min=n*2,mean_s=sum(k['duration'] for k in items)/max(n,1),
            longest_s=max([k['duration'] for k in items],default=0.),
            seconds=sum(k['duration'] for k in items),max_uv=max([k['amplitude_uv'] for k in items],default=0.),
            max_strength=max([k['strength'] for k in items],default=0.),
            first15=sum(k['peak']<15 for k in items),last15=sum(k['peak']>=15 for k in items))
def n_matches(left,right,kind):
    seen=set()
    for x in left:
        for j,y in enumerate(right):
            if j in seen:continue
            match=abs(x['peak']-y['peak'])<=.25 if kind=='K' else (min(x['end'],y['end'])-max(x['start'],y['start'])>=.2)
            if match:seen.add(j);break
    return len(seen)
def detect(signal):
    """Return numeric features plus channel-level event table, using only these 30 s."""
    x=np.asarray(signal,float)
    if x.shape!=(2,7500) or not np.isfinite(x).all():raise ValueError('需要两路 250 Hz 的 30 秒窗口')
    broad,sig,fast,slow=[sosfiltfilt(b,x,axis=-1) for b in [BROAD,SIG,FAST,SLOW]]
    values={};rows=[];envelopes=[];all_sp=[];all_k=[]
    for j,ch in enumerate(['C3','C4']):
        energy,sp,rms=center_peaks(sig[j],broad[j],fast[j],ch)
        kc=kc_candidates(slow[j],ch)
        for group,features in [('sigma',energy),('sp',event_summary(sp)),('K',event_summary(kc))]:
            values.update({group+'_'+ch+'_'+name:v for name,v in features.items()})
        values['sp_'+ch+'_avg_hz']=sum(item['frequency_hz'] for item in sp)/max(1,len(sp))
        rows+=sp+kc;all_sp.append(sp);all_k.append(kc);envelopes.append(rms)
    for kind,parts in [('K',all_k),('sp',all_sp)]:
        values[kind+'_paired']=n_matches(*parts,kind)
        values[kind+'_any']=int(bool(parts[0] or parts[1]))
    e=np.asarray(envelopes);e-=e.mean(axis=1,keepdims=True)
    values['sigma_envelope_corr']=e[0]@e[1]/max(1e-8,np.linalg.norm(e[0])*np.linalg.norm(e[1]))
    return values,rows
