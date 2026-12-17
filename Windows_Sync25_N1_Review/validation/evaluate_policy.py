"""Pass path of EEG4_Boundary60 directory. Reuse fixed, held-out base outputs only."""
from pathlib import Path
import sys,hashlib
import numpy as np,pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'SomnoSync-M7-ATR-Live-Workspace/backEnd'))
from sleep_protocol.online import StageStabilizer, OnlineOptions
folder=Path(sys.argv[1])
for name in ['reference/held_out','data/central_features']:
    fp=folder/(name+'.csv')
    assert hashlib.sha256(fp.read_bytes()).hexdigest()==(folder/(name+'.sha256')).read_text(encoding='utf-8-sig').split()[0]
df=pd.read_csv(folder/'reference/held_out.csv').merge(pd.read_csv(folder/'data/central_features.csv'),on=['subject','window','start_s','end_s'],validate='one_to_one')
df=df.copy()
assert len(df)==3456
df['margin']=df.events_score-df.events_cut
df['old']=[r['p5_'+r.consensus] for _,r in df.iterrows()];df['new']=df.old
for k in ('W','N1','N2'):
    d=df[df.consensus==k]
    X=d[['p5_'+k,'margin','p_N1_vs_W','event_N1vN2','transition','weighted_pair']].to_numpy()
    y=(d.true_stage==k).astype(int).to_numpy()
    for a,b in LeaveOneGroupOut().split(X,y,d.subject):
        df.loc[d.index[b],'new']=LogisticRegression(C=.8).fit(X[a],y[a]).predict_proba(X[b])[:,1]
result=[]
for mode in ['old','new']:
    rows=[]
    for _,g in df.groupby('subject'):
        v=StageStabilizer(OnlineOptions())
        for _,r in g.sort_values('start_s').iterrows():
            if r.second<30:continue
            u=dict(engine='boundary4' if mode=='new' else 'legacy',start_s=r.second,end_s=r.second+30,
                   confidence=r[mode],stage=r.consensus,probabilities={c:r['p5_'+c] for c in ['W','N1','N2','N3','REM']},
                   quality=dict(accepted_for_model=True,passed=True),
                   sp_candidates=r.sp_C3_count+r.sp_C4_count,k_candidates=r.K_C3_count+r.K_C4_count)
            v.update(u)
            if r.second>=180:
                rows.append([r.true_stage,r.consensus,u['stable_stage'],u['stable_stage']==r.consensus and r[mode]>=.70])
    a=pd.DataFrame(rows,columns=['truth','raw','stable','passes'])
    result.append(dict(version=mode,n=len(a),unknown=(a.stable=='UNKNOWN').sum(),
         stable_N2_when_true_W=((a.truth=='W')&(a.stable=='N2')).sum(),
         stable_N2_hits=((a.truth=='N2')&(a.stable=='N2')).sum(),
         true_N2=(a.truth=='N2').sum(),true_N1=(a.truth=='N1').sum(),
         stable_N1_correct=((a.truth=='N1')&(a.stable=='N1')).sum(),stable_N1_wrong=((a.truth!='N1')&(a.stable=='N1')).sum(),
         admitted_N1_correct=((a.truth=='N1')&(a.raw=='N1')&a.passes).sum(),admitted_N1_wrong=((a.truth!='N1')&(a.raw=='N1')&a.passes).sum(),
         admitted_W_correct=((a.truth=='W')&(a.raw=='W')&a.passes).sum(),admitted_W_wrong=((a.truth!='W')&(a.raw=='W')&a.passes).sum()))
print(pd.DataFrame(result).to_string(index=False))
pd.DataFrame(result).to_csv(root/'validation'/'policy.csv',index=False)
