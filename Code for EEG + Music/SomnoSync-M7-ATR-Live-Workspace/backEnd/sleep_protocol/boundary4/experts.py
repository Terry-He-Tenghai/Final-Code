"""Two distinct first-hour binary tasks. Only labeled W/N1 or N1/N2 rows in each fit."""
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
import numpy as np
import pandas as pd
import lightgbm as lgb
from .train29 import PEOPLE, say
from .hour_data import split_sets
from .specialist import inputs
from .context import _summary

NEG=('W','N2')
BINARY_PARAMS=dict(objective='binary',n_estimators=145,num_leaves=7,learning_rate=.041,
    min_child_samples=25,reg_lambda=3,reg_alpha=.14,colsample_bytree=.50,
    subsample=.86,subsample_freq=1,max_bin=63,random_state=140,n_jobs=1,
    verbosity=-1,deterministic=True,force_col_wise=True)

def pair_features(h,X):
    # Previous fully observed epochs only. Work on the continuous sequence BEFORE subsetting the classes.
    d=h[h.used].reset_index(drop=True)
    z=_summary(d)
    g=(d.subject.ne(d.subject.shift()) | (d.start_s-d.end_s.shift()).abs().gt(1e-5)).cumsum()
    anchors=pd.DataFrame(index=d.index)
    for r in ('F','C'):
        for a in ('log_at','log_std','pow_alpha','pow_sigma','pow_theta','pow_beta','pow_delta','mobility'):
            k=r+'_'+a
            anchors[k]=z[k]
        for a,b in [('alpha','beta'),('sigma','theta'),('sigma','beta'),('delta','theta'),('theta','beta')]:
            anchors[r+'_'+a+'_'+b]=z[r+'_'+a]-z[r+'_'+b]
    # Two and ten minutes. Measure changes relative to the past rather than smoothing into the future.
    prev=anchors.groupby(g,sort=False).shift(1)
    pieces=[X]
    for n in (4,20):
        rr=prev.groupby(g,sort=False).rolling(n,min_periods=2)
        avg=rr.mean().reset_index(level=0,drop=True).sort_index()
        std=rr.std(ddof=0).reset_index(level=0,drop=True).sort_index()
        delta=anchors-avg
        pieces.extend([delta.add_prefix(f'rel{n}_'),std.add_prefix(f'past_sd{n}_')])
    # Symmetry, frontal-vs-central activity and strength of sigma vs neighboring bands
    extras={}
    for name,a,b in [('F','Fp1','Fp2'),('C','C3','C4')]:
        for k in ['alpha','sigma','theta','beta','delta']:
            extras[name+'_asym_'+k]=abs(np.log(d[a+'_'+k].clip(lower=1e-8))-np.log(d[b+'_'+k].clip(lower=1e-8)))
        extras[name+'_sigma_contrast']=z[name+'_sigma']-.5*(z[name+'_alpha']+z[name+'_beta'])
    pieces.append(pd.DataFrame(extras))
    result=pd.concat(pieces,axis=1)
    if result.columns.has_duplicates or np.isinf(result.to_numpy()).any() or len(result)!=len(d):
        raise ValueError('二分类特征构建失败')
    return result

def fit_pair(X,y,kind):
    idx=np.isin(y,['N1',kind])
    target=(np.asarray(y)[idx]=='N1').astype(int)
    if not (kind in NEG and 0<target.sum()<len(target)):raise ValueError('二分类标签异常')
    model=lgb.LGBMClassifier(**BINARY_PARAMS)
    model.fit(X.loc[idx],target)
    return model

def init_pair(X,y,people):
    global FEATS,TRUTH,WHO
    FEATS,TRUTH,WHO=X,np.asarray(y),np.asarray(people)

def one_task(task):
    train,val=split_sets(task)
    tr=np.isin(WHO,train);te=np.isin(WHO,val)
    prob=[]
    for kind in NEG:
        model=fit_pair(FEATS.loc[tr],TRUTH[tr],kind)
        prob.append(model.predict_proba(FEATS.loc[te])[:,1])
    return task,np.column_stack(prob)

def pairs(v,X,workers,store=None):
    jobs=[(i,j) for j in (4,0,1,2,3) for i in range(len(PEOPLE))]
    b={};start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers,initializer=init_pair,initargs=(X,v.true_stage,v.subject)) as pool:
        for n,fut in enumerate(as_completed([pool.submit(one_task,t) for t in jobs]),1):
            task,s=fut.result();b[task]=s
            if store is not None:np.save(store/('dual_%02d_%d.npy'%task),s)
            if n%10==0 or n in (1,len(jobs)):say(f'两组二分类 [{n}/{len(jobs)}]  已用 {time.monotonic()-start:.0f} 秒')
    return b
