from .train29 import *
from .context import design
from concurrent.futures import ProcessPoolExecutor,as_completed
import time
def intervals(data):
    origin=data.groupby('subject',sort=False)['start_s'].transform('first')
    return data.end_s-origin<=3600.00001
def load_public():
    z=load(BASE/'data/ANPHY_29.csv',True)
    z['second']=z.start_s-z.groupby('subject',sort=False).start_s.transform('first')
    d=z[z.used].reset_index(drop=True)
    h=z[intervals(z)].reset_index(drop=True)
    view=h[h.used].reset_index(drop=True)
    if len(h)!=3480 or not h.groupby('subject').size().eq(120).all() or len(view)!=3456:
        raise ValueError('首小时样本数量与预期不符')
    return z,d,h,view
def splits():
    for i,k in enumerate(PEOPLE):
        others=[t for t in PEOPLE if t!=k]
        yield i,k,others,[others[j::4] for j in range(4)]
def split_sets(task):
    i,j=task
    _,k,other,inner=list(splits())[i]
    valid=[k] if j==4 else inner[j]
    train=sorted(set(other)-set(valid))
    assert k not in train and not set(train).intersection(valid)
    return train,valid
def init_base(X,y,persons,ages):
    global BX,BY,BP,AGE
    BX,BY,BP,AGE=X,np.asarray(y),np.asarray(persons),np.asarray(ages)
def train_five(X,y):
    m=lgb.LGBMClassifier(**{**PARAMS,'n_jobs':1})
    m.fit(X[FULL],y,sample_weight=np.where(y=='N1',1.5,1.))
    return m
def prob(model,X):
    p=model.predict_proba(X[FULL])
    return p[:,[list(model.classes_).index(k) for k in STAGES]]
def base_fold(task):
    train,val=split_sets(task)
    tr=np.isin(BP,train);te=np.isin(BP,val)&(AGE<3600)
    model=train_five(BX.loc[tr],BY[tr])
    proba=prob(model,BX.loc[te])
    return task,proba
def bases(d,workers,store=None):
    tasks=[(i,j) for j in (4,0,1,2,3) for i in range(len(PEOPLE))]
    b={};start=time.monotonic()
    with ProcessPoolExecutor(max_workers=workers, initializer=init_base,
              initargs=(d[FULL],d.true_stage,d.subject,d.second)) as pool:
        for n,fut in enumerate(as_completed([pool.submit(base_fold,t) for t in tasks]),1):
            task,p=fut.result()
            b[task]=p
            if store is not None:np.save(store/('base_%02d_%d.npy'%task),p)
            if n%5==0 or n==1:say(f'整夜五分类模型 [{n}/{len(tasks)}]  已用 {time.monotonic()-start:.0f} 秒')
    return b
