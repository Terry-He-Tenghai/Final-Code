from pathlib import Path
import numpy as np
import pandas as pd
from .events import detect,META
from .train29 import KEY,verify,digest,save,BASE
from .base_fusion import contiguous
def aggregate(signal,keys):
    feat,events=detect(signal)
    return dict(**keys,**feat),[dict(**keys,**item) for item in events]
def public_one(path,ref):
    with np.load(path,allow_pickle=False) as buf:
        subj=str(buf['subject'])
        q,step,ts=buf['q'],buf['step'],buf['start_s']
        if q.shape!=(120,2,7500) or int(buf['fs'])!=250:raise ValueError('波形不完整')
    group=ref[ref.subject==subj].reset_index(drop=True)
    if len(group)!=120 or not np.array_equal(group.start_s.to_numpy(),ts):
        raise ValueError(subj+' 时间轴不匹配')
    rows=[];events=[]
    for i in np.flatnonzero(group.used):
        signal=q[i].astype(float)*step[i,:,None]
        row,items=aggregate(signal,group.loc[i,KEY].to_dict())
        rows.append(row);events.extend(items)
    return pd.DataFrame(rows),pd.DataFrame(events,columns=KEY+META)
def save_pair(folder,stem,ex,items):
    for suffix,frame in (('_features',ex),('_candidates',items)):
        name=folder/(stem+suffix+'.csv')
        save(frame,name)
        name.with_suffix('.sha256').write_text(digest(name)+'  '+name.name+'\n',encoding='ascii')
def tab(path,v):
    verify(path)
    return check(pd.read_csv(path),v)
def check(data,v):
    if not data[KEY].equals(v[KEY].reset_index(drop=True)) or data[KEY].duplicated().any():
        raise ValueError('事件特征和有效窗口不能逐窗配对')
    features=data.drop(columns=KEY)
    if len(features.columns)!=71 or not all(k.startswith(('sigma_','sp_','K_')) for k in features.columns) or not np.isfinite(features.to_numpy()).all():
        raise ValueError('事件特征不完整')
    return features
def build(v,ex):
    # No reference label is used here. Restart temporal features after any quality gap.
    blocks=pd.Series((~contiguous(v)).cumsum())
    # Retain exact count and density in the CSV. Do not fit both copies.
    E=ex[[k for k in ex if not k.endswith('_per_min')]].copy()
    target=['sigma_C3_power98','sigma_C4_power98','sigma_C3_rel95','sigma_C4_rel95',
        'sigma_C3_burst_ratio','sigma_C4_burst_ratio','sigma_envelope_corr',
        'K_any','K_paired','sp_any','sp_paired']
    for kind in ('sp','K'):
        for field in ('count','max_uv','seconds','first15','last15'):
            key=kind+'_both_'+field
            E[key]=E[kind+'_C3_'+field]+E[kind+'_C4_'+field]
            target.append(key)
        E[kind+'_boundary']=E[kind+'_both_first15']+E[kind+'_both_last15'].groupby(blocks).shift(1).fillna(0.)
    z=E[target]
    prev=z.groupby(blocks,sort=False).shift(1)
    avg=z.groupby(blocks,sort=False).rolling(4,min_periods=1).mean().reset_index(level=0,drop=True).sort_index()
    E=pd.concat([E,prev.add_suffix('_previous'),avg.add_suffix('_mean4')],axis=1)
    if len(E)!=len(v) or E.columns.duplicated().any():raise ValueError('事件历史长度错误')
    return E
