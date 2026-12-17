import pandas as pd,numpy as np
from scipy.special import logit,expit
from .edge import lag,KINDS
from .base_fusion import contiguous,learn_transitions
from . import event_model as old
from .train29 import KEY,PEOPLE
from .hour_data import splits
ARMS=['dual','events','boundary','dual_edge','strict','fixed','consensus']
def odds(x):return logit(np.clip(x,1.e-6,1.-1.e-6))

def inputs(z,ref,kind):
    cont=contiguous(z)
    base=z[ref].to_numpy()
    prior=lag(base,cont)
    # Guard against converting likely wake, N3 or REM to N2.
    runner=z[['p5_W','p5_N2','p5_N3','p5_REM']].to_numpy().argmax(axis=1)
    gate=(prior=='N1') & (runner==1) & np.isin(base,['N1','N2'])
    margin=odds(z[ref+'_cut'].to_numpy())-odds(z[ref+'_score'].to_numpy())
    t=odds(z.transition.to_numpy());w=odds(z.weighted_pair.to_numpy())
    e=t if kind=='strict' else .5*(t+w)
    return base,gate,margin,e

def choose(z,truth,ref,kind):
    base,gate,margin,e=inputs(z,ref,kind)
    cont=contiguous(z)
    first=(lag(truth,cont)=='N1')&(truth=='N2')
    t1=truth=='N1'
    # Preserve the original number of N1 hits among the windows open to correction.
    ok=gate&t1
    n=int((ok&(base=='N1')).sum())
    def stats(pred):
        hits=int(((pred=='N1')&t1).sum())
        fp=int(((pred=='N1')&~t1).sum())
        missed=int((first&(pred!='N2')).sum())
        match=int((first&(pred=='N2')&(lag(pred,cont)=='N1')).sum())
        switch=(pred=='N2')&(lag(pred,cont)=='N1')
        bad=int((switch&~first).sum())
        return hits,fp,missed,match,bad
    h0,f0,m0,k0,b0=stats(base)
    candidates=[]
    for gain in (0.,.25,.5,1.,2.):
        val=margin+gain*e
        if not gain:cut=0.
        elif n<=0 or n>=ok.sum():continue
        else:
            sort=np.sort(val[ok])
            cut=float(.5*(sort[n-1]+sort[n]))
        pred=base.copy()
        if gain:pred[gate]=np.where(val[gate]>cut,'N2','N1')
        h,f,m,k,b=stats(pred)
        # Optimize transition accuracy subject to no increase of calibration FP or loss of hits.
        if kind=='fixed':
            if gain!=.5:continue
        elif h<h0 or f>f0 or m>m0 or k<k0:continue
        candidates.append(((m-k,f,b,gain),dict(ref=ref,gain=gain,cut=cut,cal_hits=h,cal_fp=f,
            cal_first_missed=m,cal_match=k,cal_false_transition=b,cal_candidates=int(gate.sum()))))
    if not candidates:return dict(ref=ref,gain=0.,cut=0.)
    return min(candidates,key=lambda x:x[0])[1]

def calibrate(v,raw):
    meta=learn_transitions(v)
    meta['cuts']=old.cuts_for(v.true_stage,old.scores(v,raw[:,:12],meta))
    z=make(v,raw,meta)
    meta['boundary']={m:choose(z,v.true_stage.to_numpy(),'dual' if m=='dual_edge' else 'events',m) for m in ARMS[2:-1]}
    return meta
def make(v,raw,meta):
    z=old.predict(v,raw[:,:12],meta)
    z['transition']=raw[:,12]
    z['weighted_pair']=raw[:,13]
    return z
def predict(v,raw,meta):
    z=make(v,raw,meta)
    out=z[KEY+old.RAW+KINDS+['dual_score','dual_cut','dual','events_score','events_cut','events']].copy()
    for name,params in meta['boundary'].items():
        base,gate,margin,e=inputs(z,params['ref'],name)
        val=margin+params['gain']*e
        pred=base.copy()
        if params['gain']:pred[gate]=np.where(val[gate]>params['cut'],'N2','N1')
        out[name]=pred
        out[name+'_gate']=gate
        out[name+'_gain']=params['gain']
        out[name+'_margin']=val-params['cut']
    # Post-hoc agreement check. Symmetric. Use only present and earlier EEG, never human staging.
    joint=np.where((z.transition>.5)&(z.weighted_pair>.5),'N2',
                  np.where((z.transition<.5)&(z.weighted_pair<.5),'N1','keep'))
    decision=(out.fixed_gate & (joint==out.fixed) & (out.fixed==out.dual))
    out['consensus']=np.where(decision,out.fixed,out.events)
    return out
def run(v,b,e,extra):
    parts=[];outer=[];inner=[];metas={}
    for i,who,train,groups in splits():
        mask=v.subject.to_numpy()!=who
        tr=v.loc[mask].reset_index(drop=True)
        raw=np.full((len(v),14),np.nan)
        for j,valid in enumerate(groups):
            jj=v.subject.isin(valid).to_numpy()
            if not mask[jj].all() or not np.isnan(raw[jj]).all():raise ValueError('校准组交叉')
            raw[jj]=np.column_stack((b[i,j],e[i,j],extra[i,j]))
            inner.append(dict(test=who,fold=j+1,training=' '.join(sorted(set(train)-set(valid))),calibration=' '.join(valid)))
        if not (np.isfinite(raw[mask]).all() and np.isnan(raw[~mask]).all()):raise ValueError('分折数据不完整')
        meta=calibrate(tr,raw[mask]);metas[who]=meta
        held=v.loc[~mask].reset_index(drop=True)
        z=predict(held[KEY],np.column_stack((b[i,4],e[i,4],extra[i,4])),meta)
        z['true_stage']=held.true_stage;z['second']=held.second
        parts.append(z)
        outer.append(dict(test=who,training=' '.join(train),train_rows=len(tr),test_rows=len(z),
             **{k+'_'+f:info[f] for k,info in meta['boundary'].items() for f in ['gain','cut']}))
    pred=pd.concat(parts,ignore_index=True)
    if not pred[KEY].equals(v[KEY]) or pred.duplicated(['subject','window']).any():raise ValueError('分期时间未对齐')
    return pred,pd.DataFrame(outer),pd.DataFrame(inner),metas
