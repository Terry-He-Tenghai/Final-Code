"""Nested first-hour training. Reuse the same frozen out-of-fold base scores across arms."""
from pathlib import Path
import numpy as np
import pandas as pd
from concurrent.futures import ProcessPoolExecutor,as_completed
from .train29 import BASE,KEY,PEOPLE,verify,digest,say
from .hour_data import split_sets,splits,bases
from .specialist import hours,fit_one
from .experts import fit_pair,pairs
from .base_fusion import RAW as BASE_RAW,CLASSES,learn_transitions,scores as base_scores,stack
from .event_table import build
import time,math
RAW=BASE_RAW+['sigma_rest','sigma_N1vN2','event_rest','event_N1vN2']
GOALS={'simple':.64,'dual':.64,'focus':.64,'sigma':.64,'events':.64,'mean':.64,'events65':.65,'mean65':.65,'sigma_pair':.64}
EXTRA=['sigma_rest','sigma_N1vN2','event_rest','event_N1vN2']
def extend(X,P,E):
    s=E[[k for k in E if k.startswith('sigma_')]]
    return [pd.concat([a,b],axis=1) for b in (s,E) for a in (X,P)]
def fit_extra(mat,y,j):
    return fit_pair(mat,y,'N2') if j%2 else fit_one(mat,y)
def init_extra(X,P,E,y,people):
    global MATRICES,TRUTH,WHO
    MATRICES,TRUTH,WHO=extend(X,P,E),np.asarray(y),np.asarray(people)
def task_extra(task):
    train,val=split_sets(task)
    tr=np.isin(WHO,train);te=np.isin(WHO,val)
    return task,np.column_stack([fit_extra(a.loc[tr],TRUTH[tr],j).predict_proba(a.loc[te])[:,1] for j,a in enumerate(MATRICES)])
def event_fits(v,X,P,E,jobs):
    tasks=[(i,j) for j in (4,0,1,2,3) for i in range(len(PEOPLE))]
    result={};start=time.monotonic()
    with ProcessPoolExecutor(max_workers=jobs,initializer=init_extra,initargs=(X,P,E,v.true_stage,v.subject)) as pool:
        for n,fut in enumerate(as_completed([pool.submit(task_extra,t) for t in tasks]),1):
            task,atoms=fut.result()
            result[task]=atoms
            if n%5==0 or n in (1,len(tasks)):say(f'短时特征验证 [{n}/{len(tasks)}] 每组拟合 4 个模型，已用 {time.monotonic()-start:.0f} 秒')
    return result
def base_archive(d,v,X,P,jobs,rebuild=False):
    path=BASE/'checks'/'base_folds.npz';verify(path)
    out={}
    with np.load(path,allow_pickle=False) as src:
        for i,who,train,groups in splits():
            for j,valid in enumerate(groups+[[who]]):
                name=f'f{i:02d}_{j}'
                ref=v[v.subject.isin(valid)]
                if not np.array_equal(src['index_'+name],ref.index.to_numpy()):raise ValueError('基线校准样本不匹配')
                out[i,j]=src[name]
    if not rebuild:return out
    b=bases(d,jobs);m=hours(v,X,jobs);k=pairs(v,P,jobs)
    diffs=[]
    for i,j in out:
        arr=stack(b,m,k,i,j)
        diffs.append(np.max(np.abs(arr-out[i,j])));out[i,j]=arr
    say('基线与上版保存的跨人分数最大差异',max(diffs))
    return out
def scores(v,raw,meta):
    base=raw[:,:8]
    main=base_scores(v,base,meta)
    def variant(one,n2):
        altered=base.copy()
        altered[:,5]=raw[:,one];altered[:,7]=raw[:,n2]
        return base_scores(v,altered,meta)['dual']
    full=variant(10,11)
    return dict(simple=main['simple'],dual=main['dual'],focus=variant(5,11),
              sigma=variant(8,9),sigma_pair=variant(5,9),events=full,mean=(main['dual']+full)/2)
def source(k):return k[:-2] if k.endswith('65') else k
def cuts_for(y,score):
    ok=np.asarray(y)=='N1'
    if not ok.any():raise ValueError('缺少 N1')
    return {k:float(np.sort(score[source(k)][ok])[-math.ceil(ok.sum()*goal)]) for k,goal in GOALS.items()}
def predict(v,raw,meta):
    z=v[KEY].copy().reset_index(drop=True)
    for j,k in enumerate(RAW):z[k]=raw[:,j]
    vals=scores(v,raw,meta)
    for k,col in vals.items():z[k+'_score']=col
    alt=raw[:,:5].copy();alt[:,1]=-1
    runner=np.array(CLASSES)[alt.argmax(1)]
    for k in GOALS:
        c=meta['cuts'][k]
        z[k+'_cut']=c;z[k]=np.where(vals[source(k)]>=c,'N1',runner)
    return z
def final_meta(v,pred):
    if not pred[KEY].equals(v[KEY]) or not pred.true_stage.equals(v.true_stage):raise ValueError('最终校准的跨人预测与数据不符')
    meta=learn_transitions(v)
    meta['cuts']=cuts_for(v.true_stage,scores(v,pred[RAW].to_numpy(),meta))
    return meta
def nested(v,b,e):
    parts=[];outer=[];inner=[];allmeta={}
    for i,who,train,groups in splits():
        mask=v.subject.to_numpy()!=who
        tr=v.loc[mask].reset_index(drop=True)
        meta=learn_transitions(tr)
        raw=np.full((len(v),len(RAW)),np.nan)
        for j,valid in enumerate(groups):
            jj=v.subject.isin(valid).to_numpy()
            if not mask[jj].all() or not np.isnan(raw[jj]).all():raise ValueError('校准分组重叠')
            raw[jj]=np.column_stack((b[i,j],e[i,j]))
            inner.append(dict(test=who,fold=j+1,training=' '.join(sorted(set(train)-set(valid))),
                 calibration=' '.join(valid),cal_rows=int(jj.sum()),cal_N1=int((jj&(v.true_stage=='N1')).sum())))
        if not (np.isfinite(raw[mask]).all() and np.isnan(raw[~mask]).all()):raise ValueError('留出分数不完整')
        meta['cuts']=cuts_for(tr.true_stage,scores(tr,raw[mask],meta))
        allmeta[who]=meta
        held=v.loc[~mask]
        z=predict(held,np.column_stack((b[i,4],e[i,4])),meta)
        z['true_stage']=held.true_stage.to_numpy();z['second']=held.second.to_numpy()
        parts.append(z)
        outer.append(dict(test=who,training=' '.join(train),train_rows=len(tr),test_rows=len(z),
            **{name+'_cut':cut for name,cut in meta['cuts'].items()}))
    pred=pd.concat(parts,ignore_index=True)
    if not pred[KEY].equals(v[KEY]) or pred.duplicated(['subject','window']).any():raise ValueError('留出窗口次序异常')
    return pred,pd.DataFrame(outer),pd.DataFrame(inner),allmeta
