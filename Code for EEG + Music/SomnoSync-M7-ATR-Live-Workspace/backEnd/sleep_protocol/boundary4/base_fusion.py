"""Causal one-step transition correction. No prior stage labels are passed to predict()."""
import math
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
from .train29 import KEY,STAGES,PEOPLE
from .hour_data import splits
CLASSES=list(STAGES)
RAW=['p5_'+k for k in CLASSES]+['p60','p_N1_vs_W','p_N1_vs_N2']
ALPHA=.25
POWER=.20
GOAL=.64
GOALS=dict(simple=GOAL,pair=GOAL,blend=GOAL,history=GOAL,dual=GOAL,dual65=.65,dual66=.66)
def contiguous(v):
    return (v.subject.eq(v.subject.shift()) & (v.start_s-v.end_s.shift()).abs().lt(.00001)).to_numpy()
def learn_transitions(train):
    y=train.true_stage.to_numpy()
    keep=contiguous(train)
    mat=confusion_matrix(np.roll(y,1)[keep],y[keep],labels=CLASSES).astype(float)+.5
    prior=np.array([(y==k).sum() for k in CLASSES],float)+.5
    return dict(T=(mat/mat.sum(axis=1,keepdims=True)).tolist(),freq=(prior/prior.sum()).tolist(),
                strength=POWER,pair_weight=ALPHA)
def soft_context(v,five,s,meta):
    # Assign non-N1 mass in proportion to the original non-N1 class scores.
    prev=five.copy()
    prev[:,1]=0.
    prev*=((1-s)/np.maximum(prev.sum(axis=1),1e-9))[:,None]
    prev[:,1]=s
    prior=np.array(meta['freq'])
    possible=np.roll(prev,1,axis=0)@np.array(meta['T'])
    possible[~contiguous(v)]=prior
    result=prev*(possible/prior)**meta['strength']
    return result[:,1]/result.sum(axis=1)
def scores(v,atoms,meta):
    if not np.isfinite(atoms).all() or len(v)!=len(atoms):raise ValueError('窗口和分数未对齐')
    p=np.clip(atoms,1e-6,1-1e-6)
    w,x,n,d,r,o,f,g=p.T
    s=.5*(atoms[:,1]+atoms[:,5])
    q=(w+x+n)/(1/f+1/g-1)
    b=(1-meta['pair_weight'])*s+meta['pair_weight']*q
    return dict(simple=s,pair=q,blend=b,history=soft_context(v,atoms[:,:5],s,meta),
                dual=soft_context(v,atoms[:,:5],b,meta))
def source(name):
    return 'dual' if name.startswith('dual') else name
def calibrate(y,values):
    n1=(np.asarray(y)=='N1')
    if not n1.any():raise ValueError('没有 N1 校准窗')
    return {k:float(np.sort(values[source(k)][n1])[-math.ceil(n1.sum()*goal)]) for k,goal in GOALS.items()}
def classify(v,atoms,meta):
    z=v[KEY].reset_index(drop=True).copy()
    for j,k in enumerate(RAW):z[k]=atoms[:,j]
    vals=scores(v,atoms,meta)
    for k,col in vals.items():z[k+'_score']=col
    alt=atoms[:,:5].copy();alt[:,1]=-1
    runner=np.array(CLASSES)[alt.argmax(1)]
    for k in GOALS:
        cut=meta['cuts'][k]
        z[k+'_cut']=cut
        z[k]=np.where(vals[source(k)]>=cut,'N1',runner)
    # Post-hoc development alternative, separate from the fixed whole-hour arm.
    z['split30']=np.where(v.second.to_numpy()<1800,z.dual,z.simple)
    return z
def stack(b,m,k,i,j):
    return np.column_stack([b[i,j],m[i,j],k[i,j]])
def nested(v,b,m,k):
    parts=[];outer=[];inner=[];allmeta={}
    p=v.subject.to_numpy()
    for i,who,train,groups in splits():
        mask=p!=who
        tr=v.loc[mask].reset_index(drop=True)
        meta=learn_transitions(tr)
        raw=np.full((len(v),len(RAW)),np.nan)
        for j,valid in enumerate(groups):
            jj=np.isin(p,valid)
            if not mask[jj].all() or not np.isnan(raw[jj]).all():raise ValueError('校准组重复或越界')
            raw[jj]=stack(b,m,k,i,j)
            inner.append(dict(test=who,fold=j+1,training=' '.join(sorted(set(train)-set(valid))),
                calibration=' '.join(valid),cal_rows=int(jj.sum()),cal_N1=int((jj&(v.true_stage=='N1')).sum())))
        if not (np.isfinite(raw[mask]).all() and np.isnan(raw[~mask]).all()):raise ValueError('内部预测不完整')
        # Transition table and cut are two parameters calibrated on the outer training group.
        vals=scores(tr,raw[mask],meta)
        meta['cuts']=calibrate(tr.true_stage,vals)
        allmeta[who]=meta
        z=classify(v.loc[~mask],stack(b,m,k,i,4),meta)
        z['true_stage']=v.true_stage[~mask].to_numpy()
        z['second']=v.second[~mask].to_numpy()
        parts.append(z)
        outer.append(dict(test=who,training=' '.join(train),train_rows=len(tr),
            WN1_train=int(tr.true_stage.isin(['W','N1']).sum()),N1N2_train=int(tr.true_stage.isin(['N2','N1']).sum()),
            test_rows=len(z),**{name+'_cut':cut for name,cut in meta['cuts'].items()}))
    pred=pd.concat(parts,ignore_index=True)
    if not pred[KEY].equals(v[KEY]) or pred.duplicated(['subject','window']).any():raise ValueError('留出顺序异常')
    return pred,pd.DataFrame(outer),pd.DataFrame(inner),allmeta
def final_meta(v,pred):
    if not pred[KEY].equals(v[KEY]) or not pred.true_stage.equals(v.true_stage):
        raise ValueError('跨人预测与公开窗口不匹配')
    meta=learn_transitions(v)
    meta['cuts']=calibrate(v.true_stage,scores(v,pred[RAW].to_numpy(),meta))
    return meta
