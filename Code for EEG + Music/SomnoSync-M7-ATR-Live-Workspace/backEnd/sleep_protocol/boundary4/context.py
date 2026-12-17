"""Past and present only. Never receives stage labels as input."""
import numpy as np
import pandas as pd
from .train29 import FULL,CHANNELS

def _summary(d):
    # Average log values over symmetric leads, preserving frontal/central differences.
    m={}
    for region,chs in [('F',('Fp1','Fp2')),('C',('C3','C4'))]:
        def pair(n):
            return np.stack([d[c+'_'+n].to_numpy(float) for c in chs],axis=1)
        ls=pair('log_std')
        for name in ['delta','theta','alpha','sigma','beta']:
            logrel=np.log(np.maximum(pair(name),1e-8))
            m[region+'_'+name]=logrel.mean(1)
            # A power proxy, not the unrecorded raw Welch spectrum.
            m[region+'_pow_'+name]=(logrel+2*ls).mean(1)
        for name in ['log_at','log_std','mobility','zcr']:
            m[region+'_'+name]=pair(name).mean(1)
    return pd.DataFrame(m,index=d.index)

def _initial(z,first):
    # Per record, only windows that have closed in the first 180 s.
    a=z.to_numpy(float)
    ref=np.full_like(a,np.nan)
    scale=np.full_like(a,np.nan)
    n=int(first.sum())
    if not n:return pd.DataFrame(ref,columns=z.columns,index=z.index),pd.DataFrame(ref.copy(),columns=z.columns,index=z.index)
    if not first[:n].all():raise ValueError('时序异常')
    floor=np.array([.015 if c.endswith(('mobility','zcr')) else .12 for c in z])
    for i in range(n):
        past=a[:i+1]
        med=np.median(past,axis=0)
        sigma=np.maximum(1.4826*np.median(abs(past-med),axis=0),floor)
        ref[i]=med
        scale[i]=sigma
    ref[n:]=ref[n-1]
    scale[n:]=scale[n-1]
    return pd.DataFrame(ref,columns=z.columns,index=z.index),pd.DataFrame(scale,columns=z.columns,index=z.index)

def features_one(d,origin):
    z=_summary(d)
    # No history across a missing or rejected window. The initial reference remains fixed.
    times=d.start_s.to_numpy(float)
    blocks=np.cumsum(np.r_[True,np.abs(np.diff(times)-30)>1e-5])
    use=(d.end_s.to_numpy(float)<=origin+180+1e-5)
    ref,scale=_initial(z,use)
    reg=[r+'_'+k for r in ('F','C') for k in ('log_std','log_at','alpha','theta','sigma','beta','delta','mobility','zcr')]
    norm=[(z-ref).add_prefix('diff180_'),((z[reg]-ref[reg])/scale[reg]).clip(-8,8).add_prefix('mad180_')]
    # Causal, within-run changes of log relative powers and alpha/theta.
    ch=[r+'_'+k for r in ('F','C') for k in ('alpha','theta','log_at','sigma','delta','beta','log_std','pow_alpha','pow_theta')]
    v=z[ch]; past=v.groupby(blocks,sort=False)
    lag1,lag2,lag3=(past.shift(j) for j in (1,2,3))
    slope=(-3*lag3-lag2+lag1+3*v)/10  # least-squares slope per 30 s
    trend=[(v-lag1).add_prefix('step_'),slope.add_prefix('slope4_')]
    # Context is computed on the same contiguous segment only.
    def roll(frame,n,typ):
        r=frame.groupby(blocks,sort=False).rolling(n,min_periods=1)
        return (r.mean() if typ=='mean' else r.std(ddof=0)).reset_index(level=0,drop=True).reindex(frame.index)
    m10=roll(z,10,'mean')
    m60=roll(z,60,'mean')
    s10=roll(z[reg],10,'std')
    s60=roll(z[reg],60,'std')
    ctx=[lag1.add_prefix('prev_'),m10.add_prefix('avg10_'),s10.add_prefix('sd10_'),
         m60.add_prefix('avg60_'),s60.add_prefix('sd60_'),
         (z-m60).add_prefix('dev60_'),(m10[reg]-m60[reg]).add_prefix('shift10_60_')]
    return [pd.concat(a,axis=1) for a in (norm,trend,ctx)]

def design(all_data):
    # d contains only fully accepted windows. Obtain the origin before filtering.
    base=all_data[['subject','start_s','end_s','used']+FULL].copy()
    origins=base.groupby('subject',sort=False).start_s.first()
    d=base.loc[base.used].copy().reset_index(drop=True)
    if d.empty:raise ValueError('没有四路均通过质检的窗口')
    parts=[features_one(g,origins.loc[k]) for k,g in d.groupby('subject',sort=False)]
    f=[pd.concat(v,axis=0).sort_index() for v in zip(*parts)]
    assert all(x.index.equals(d.index) for x in f)
    columns={'plain':FULL.copy()}
    for name,arr in zip(('norm','trend','context'),f):
        columns[name]=list(arr)
    X=pd.concat([d[FULL]]+f,axis=1)
    if X.columns.has_duplicates or np.isinf(X.to_numpy()).any():raise ValueError('特征异常')
    return X,columns
