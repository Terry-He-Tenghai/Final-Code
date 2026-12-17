"""N1 versus rest on first-hour samples only. Requires closed windows only."""
from .hour_data import *
from .context import _summary
BINARY=dict(objective='binary',n_estimators=125,num_leaves=8,learning_rate=.045,
     min_child_samples=35,reg_lambda=3.5,reg_alpha=.18,colsample_bytree=.55,
     subsample=.88,subsample_freq=1,max_bin=79,random_state=75,n_jobs=1,verbosity=-1,
     deterministic=True,force_col_wise=True)

def inputs(h):
    X,blocks=design(h)
    d=h[h.used].reset_index(drop=True)
    zz=_summary(d)
    group=(d.subject.ne(d.subject.shift(1)) | (d.start_s-d.end_s.shift()).abs().gt(.00001)).cumsum()
    extra={}
    for r in ('F','C'):
        for a,b in (('theta','beta'),('theta','sigma'),('sigma','alpha'),('sigma','beta'),('delta','alpha'),('delta','theta')):
            extra[r+'_'+a+'_vs_'+b]=zz[r+'_'+a]-zz[r+'_'+b]
    for a in ('delta','alpha','theta','sigma','beta','log_std','mobility','pow_theta','pow_beta'):
        extra['FC_'+a]=zz['F_'+a]-zz['C_'+a]
    ratios=pd.DataFrame(extra)
    avg=ratios.groupby(group,sort=False).rolling(4,min_periods=1).mean().reset_index(level=0,drop=True).sort_index()
    q=pd.concat((X,ratios,avg.add_prefix('avg4_')),axis=1)
    assert not q.columns.has_duplicates and q.index.equals(X.index)
    return q

def fit_one(X,y):
    model=lgb.LGBMClassifier(**BINARY)
    model.fit(X,(np.asarray(y)=='N1').astype('int32'))
    return model

def init_special(X,y,subject):
    global A,Y,S
    A,Y,S=X,np.asarray(y),np.asarray(subject)
def one_fold(task):
    train,val=split_sets(task)
    tr=np.isin(S,train);te=np.isin(S,val)
    clf=fit_one(A.loc[tr],Y[tr])
    return task,clf.predict_proba(A.loc[te])[:,1]
def hours(v,X,workers,store=None):
    jobs=[(i,j) for j in (4,0,1,2,3) for i in range(len(PEOPLE))]
    b={};start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers,initializer=init_special,
              initargs=(X,v.true_stage,v.subject)) as pool:
        for n,fut in enumerate(as_completed([pool.submit(one_fold,t) for t in jobs]),1):
            task,p=fut.result();b[task]=p
            if store is not None:np.save(store/('one_%02d_%d.npy'%task),p)
            if n%10==0 or n in (1,len(jobs)):say(f'首小时 N1 模型 [{n}/{len(jobs)}]  已用 {time.monotonic()-start:.0f} 秒')
    return b
