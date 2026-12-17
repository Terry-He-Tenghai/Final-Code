"""Shared 29-person data validation and metrics. Run train_boundary.py or START.cmd."""
from pathlib import Path
import argparse, hashlib, json, sys, platform, time, importlib.metadata
import numpy as np
import pandas as pd
import lightgbm as lgb
from sklearn.metrics import confusion_matrix, f1_score
from .features import CHANNELS, STAGES, BANDS

BASE = Path(__file__).resolve().parent
PEOPLE = tuple('EPCTL%02d' % i for i in range(1,30))
KEY = ['subject','window','start_s','end_s']
QC = [c+'_qc' for c in CHANNELS]
FEATURES = list(BANDS)+['log_at','log_std','mobility','zcr']
# Only these 72 columns enter the classifier. No time, subject ID, quality flag or score.
FULL = sorted(c+'_'+p+f for c in CHANNELS for p in ('','mean4_') for f in FEATURES)
WEIGHTS = {'full':1.0, 'full_15':1.5}
PARAMS = dict(objective='multiclass',n_estimators=100,num_leaves=15,learning_rate=.05,
              min_child_samples=20,reg_lambda=1.,random_state=42,n_jobs=2,verbosity=-1,
              deterministic=True,force_col_wise=True)

def say(*args):
    print(*args,flush=True)

def save(df,path):
    df.to_csv(path,index=False,encoding='utf-8-sig')

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def verify(path):
    expected = path.with_suffix('.sha256').read_text(encoding='ascii').strip().split()[0]
    if digest(path)!=expected:
        raise ValueError('数据校验未通过，请从原 ZIP 重新解压。不要在 Excel 中保存原表。'+str(path))

def validate(z,public):
    expected = KEY+QC+FULL+(['true_stage'] if public else [])
    if set(z.columns)!=set(expected) or len(z.columns)!=len(expected):
        raise ValueError('数据列与四导特征不符。请保留原始 CSV。')
    if z.empty or z[KEY+QC].isna().any().any() or z.duplicated(['subject','window']).any():
        raise ValueError('场次、窗口号、质检或时间有缺失或重复。')
    if not np.isfinite(z[['start_s','end_s']].to_numpy(float)).all() or not np.allclose(
            z.end_s-z.start_s,30,atol=1e-5,rtol=0):
        raise ValueError('窗口时长异常。')
    for _,g in z.groupby('subject'):
        if (np.diff(g.start_s)<29.99999).any() or (np.diff(g.window)<=0).any():
            raise ValueError('窗口没有按时间排序或存在重叠。')
    if public and (set(z.subject)!=set(PEOPLE) or not z.true_stage.isin(STAGES).all()):
        raise ValueError('公开受试者或分期不完整。')
    if not public and set(z.subject)&set(PEOPLE):
        raise ValueError('设备与公开编号重叠。')
    z=z.copy()
    z['used']=z[QC].eq('ok').all(axis=1)
    if not np.isfinite(z.loc[z.used,FULL].to_numpy(float)).all():
        raise ValueError('合格窗口有非有限特征。')
    if public and set(z.loc[z.used,'subject'])!=set(PEOPLE):
        raise ValueError('有受试者没有合格数据。')
    return z

def load(path,public):
    verify(path)
    return validate(pd.read_csv(path,dtype={'subject':str}),public)

def coverage(z):
    rows=[]
    for k,g in list(z.groupby('subject',sort=True))+[('ALL',z)]:
        used=g.loc[g.used,'true_stage']
        rows.append(dict(subject=k,windows=len(g),used=len(used),excluded=len(g)-len(used),
                         **{stage+'_all':int((g.true_stage==stage).sum()) for stage in STAGES},
                         **{stage+'_used':int((used==stage).sum()) for stage in STAGES}))
    return pd.DataFrame(rows)

def metrics(data,model,who):
    truth,pred=data.true_stage,data[model]
    cm=confusion_matrix(truth,pred,labels=STAGES)
    n=int(cm[1].sum());m=int(cm[:,1].sum());tp=int(cm[1,1])
    return dict(model=model,subject=who,windows=len(data),true_N1=n,pred_N1=m,correct_N1=tp,
                false_N1=m-tp,missed_N1=n-tp,N1_precision=tp/m if m else np.nan,
                N1_recall=tp/n if n else np.nan,N1_F1=2*tp/(n+m) if n+m else np.nan,
                macro_F1=f1_score(truth,pred,labels=list(STAGES),average='macro',zero_division=0),
                accuracy=np.trace(cm)/len(data),
                **{s+'_to_N1':int(cm[i,1]) for i,s in enumerate(STAGES) if s!='N1'},
                **{'N1_to_'+s:int(cm[1,i]) for i,s in enumerate(STAGES) if s!='N1'})

def next_folder():
    for i in range(1,10000):
        p=BASE/f'run{i:02d}'
        try:
            p.mkdir()
            return p
        except FileExistsError:
            continue
    raise ValueError('输出目录已满。')

if __name__=='__main__':
    from train_boundary import main
    main()
