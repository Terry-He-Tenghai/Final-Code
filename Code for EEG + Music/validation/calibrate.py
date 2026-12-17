"""Second-level calibration on archived out-of-person predictions. No device labels."""
from pathlib import Path
import sys, hashlib, json
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import LeaveOneGroupOut
src=Path(sys.argv[1])
assert hashlib.sha256(src.read_bytes()).hexdigest()=="42e39d6e1162e4bf9721ce173274139e597d5729b030f92f733df74bf20699dc"
df=pd.read_csv(src);assert len(df)==3456 and df.subject.nunique()==29
dst=Path(__file__).resolve().parent
out={}
metrics=[]
for k in ['W','N1','N2','N3','REM']:
 d=df[df.consensus==k].copy()
 print(k,len(d),d.true_stage.value_counts().to_dict())
 if k not in ['W','N1','N2']:continue
 d['margin']=d.events_score-d.events_cut
 cols=['p5_'+k,'margin','p_N1_vs_W','event_N1vN2','transition','weighted_pair']
 X=d[cols].to_numpy();y=(d.true_stage==k).astype(int).to_numpy()
 p=np.empty(len(d))
 for a,b in LeaveOneGroupOut().split(X,y,d.subject):
  p[b]=LogisticRegression(C=.8).fit(X[a],y[a]).predict_proba(X[b])[:,1]
 model=LogisticRegression(C=.8).fit(X,y)
 out[k]=dict(cols=cols,coef=model.coef_[0].tolist(),bias=model.intercept_[0])
 for name,q in [('stage5',X[:,0]),('fusion',p)]:
  f=q>=.7
  metrics.append(dict(stage=k,method=name,n=len(y),brier=float(np.mean((q-y)**2)),accepted=int(f.sum()),correct=int(y[f].sum()),wrong=int((1-y[f]).sum())))
 print(metrics[-2:])
(dst/'calibration_checks.json').write_text(json.dumps(metrics,indent=2))
(dst/'../SomnoSync-M7-ATR-Live-Workspace/backEnd/sleep_protocol/reliability.json').write_text(json.dumps(out,indent=2))
