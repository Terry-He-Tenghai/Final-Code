"""Two EEG-only N1/N2 experts. No previous annotation is ever an input to prediction."""
import numpy as np,pandas as pd
from .context import _summary
from .base_fusion import contiguous
from .train29 import lgb,KEY,PEOPLE,say
from .hour_data import splits,split_sets
from concurrent.futures import ProcessPoolExecutor,as_completed
from scipy.special import logit,expit

PARAM=dict(objective='binary',n_estimators=90,learning_rate=.045,num_leaves=5,min_child_samples=14,
  reg_lambda=4.,reg_alpha=.08,colsample_bytree=.6,subsample=.9,subsample_freq=1,
  max_bin=47,random_state=20261215,n_jobs=1,verbosity=-1,deterministic=True,force_col_wise=True)
def lag(x,cont,fill=''):
    y=np.roll(np.asarray(x),1).copy();y[~cont]=fill
    return y

def features(v,ex):
    """Features of current, last and previous four contiguous epochs. ex is event summary only."""
    g=pd.Series((~contiguous(v)).cumsum())
    a=_summary(v)
    z={}
    for r in ('C','F'):
        for name in ('delta','theta','alpha','sigma','beta','log_std','log_at','mobility','zcr','pow_sigma','pow_delta'):
            z[r+'_'+name]=a[r+'_'+name]
        for f,h in [('sigma','alpha'),('sigma','theta'),('sigma','beta'),('delta','theta')]:
            z[r+'_'+f+'_'+h]=a[r+'_'+f]-a[r+'_'+h]
    for f in ('delta','theta','alpha','sigma','beta'):
        z['FC_'+f]=a['F_'+f]-a['C_'+f]
    for name in ['power50','power98','fast95','rel95','burst_ratio','high_fraction','first15_max','last15_max','corr95']:
        z['burst_'+name]=.5*(ex['sigma_C3_'+name]+ex['sigma_C4_'+name])
    z['envelope_corr']=ex.sigma_envelope_corr
    for name in ['seconds','longest_s','count','max_uv','first15','last15','avg_hz']:
        z['sp_'+name]=.5*(ex['sp_C3_'+name]+ex['sp_C4_'+name])
    z['sp_coincident']=ex.sp_paired
    z['slow_amplitude']=.5*(ex.K_C3_max_uv+ex.K_C4_max_uv)
    z['intra_sigma']=np.log((z['burst_last15_max']+.01)/(z['burst_first15_max']+.01))
    z['intra_sp']=z['sp_last15']-z['sp_first15']
    Z=pd.DataFrame(z)
    L=Z.groupby(g,sort=False).shift(1)
    past=L.groupby(g,sort=False).rolling(4,min_periods=1).mean().reset_index(level=0,drop=True).sort_index()
    diff=pd.DataFrame({'around_sigma':np.log((Z.burst_first15_max+.01)/(L.burst_last15_max+.01)),
         'around_sp':Z.sp_first15-L.sp_last15,'near_sigma':np.log1p(Z.burst_first15_max+L.burst_last15_max),
         'near_sp':Z.sp_first15+L.sp_last15})
    X=pd.concat([Z,L.add_prefix('prev_'),(Z-L).add_prefix('step_'),(Z-past).add_prefix('dev_'),diff],axis=1)
    if not X.index.equals(v.index) or not X.columns.is_unique or np.isinf(X.to_numpy()).any():raise ValueError('边界特征未对齐')
    return X

def train(X,y,prev,kind):
    y=np.asarray(y);prev=np.asarray(prev)
    ok=np.isin(y,['N1','N2']) & (prev!='')
    if kind=='transition':ok &= prev=='N1'
    is_2=(y[ok]=='N2').astype(int)
    if not is_2.any() or is_2.all():raise ValueError('边界样本不足')
    w=np.where(prev[ok]=='N1',1.,.25)
    # Equal total positive and negative weight. Interpretation is a ranking score.
    w=w*np.where(is_2,len(w)/2/w[is_2==1].sum(),len(w)/2/w[is_2==0].sum())
    clf=lgb.LGBMClassifier(**PARAM)
    clf.fit(X.loc[ok],is_2,sample_weight=w)
    return clf
KINDS=['transition','weighted_pair']
def init(X,y,prev,people):
    global DATA,Y,PR,WHO
    DATA=X;Y=y;PR=prev;WHO=people
def job(t):
    train_people,valid=split_sets(t)
    tr=np.isin(WHO,train_people);te=np.isin(WHO,valid)
    return t,np.column_stack([train(DATA.loc[tr],Y[tr],PR[tr],kind).predict_proba(DATA.loc[te])[:,1] for kind in KINDS])
def fit_folds(v,X,n):
    tasks=[(i,j) for j in (4,0,1,2,3) for i in range(len(PEOPLE))]
    y=v.true_stage.to_numpy();prev=lag(y,contiguous(v))
    result={}
    with ProcessPoolExecutor(max_workers=n,initializer=init,initargs=(X,y,prev,v.subject.to_numpy())) as pool:
        for num,f in enumerate(as_completed([pool.submit(job,t) for t in tasks]),1):
            t,p=f.result();result[t]=p
            if num%10==0 or num==145:say(f'边界分类器 [{num}/145]  每组 2 个模型')
    return result
