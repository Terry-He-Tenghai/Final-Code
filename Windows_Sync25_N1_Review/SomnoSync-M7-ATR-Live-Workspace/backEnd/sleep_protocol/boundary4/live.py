"""Frozen Boundary60 inference. Only completed, past windows; one Scorer per stream."""
from pathlib import Path
import hashlib, json, time
import numpy as np
import pandas as pd
import lightgbm as lgb
from . import rules, specialist, experts, edge, central, event_table, event_model
from .features import History, CHANNELS, STAGES
from .train29 import KEY, FULL
from .integrity import SETTINGS_HASH
from ..monitor import detect
from ..fusion25 import annotate

ENGINE = 'boundary4'
VERSION = 'ANPHY29-Boundary60-consensus-' + SETTINGS_HASH[:12]

def verified(path, expected):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('四导文件校验失败 '+path.name)
    return data.decode('utf-8')

class Models:
    def __init__(self, folder=Path(__file__).parent/'models'):
        info = json.loads(verified(folder/'settings.json', SETTINGS_HASH))
        self.meta = info['calibration']
        self.items = []
        for name, rec in info['models'].items():
            model = lgb.Booster(model_str=verified(folder/rec['name'], rec['sha256']))
            if model.num_feature() != len(rec['features']):
                raise ValueError('四导特征数错误 '+name)
            self.items.append((name, rec, model))
        if len(self.items) != 10:
            raise ValueError('四导模型组不完整')

    def last(self,v,X,P,E,T):
        matrices = [v[FULL], X, P, P] + event_model.extend(X,P,E) + [T,T]
        values = []
        for (name,rec,model),mat in zip(self.items, matrices, strict=True):
            if list(mat) != rec['features']:
                raise ValueError('四导特征顺序错误 '+name)
            y = model.predict(mat.iloc[[-1]], num_threads=1)
            if name == 'stage5':
                y = y[:, [rec['order'].index(s) for s in STAGES]]
            values.extend(y.ravel())
        if len(values)!=14 or not np.isfinite(values).all():
            raise ValueError('四导输出无效')
        return values

class Scorer:
    def __init__(self, models, rail=187500.):
        self.models, self.rail = models, rail
        self.reset()

    def reset(self):
        self.buf = History()
        self.rows, self.extra, self.values = [], [], []

    def score(self,t,x,start,end):
        tic = time.perf_counter()
        start, end = float(start), float(end)
        def result(reason, qc, stage='UNKNOWN', **fields):
            ok = stage in STAGES
            return dict(start_s=start,end_s=end,stage=stage,reason=reason,engine=ENGINE,
                model_version=VERSION,channels=list(CHANNELS),channel_qc=qc,review_required=True,
                probabilities=None, warmup_remaining_s=0, elapsed_s=time.perf_counter()-tic,
                quality=dict(passed=ok,accepted_for_model=ok,blocking=None if ok else 'hard',
                             reason=reason,streams={'eeg':dict(passed=ok,channel_qc=qc,source_columns=[0,1,2,3])})) | fields
        grid = start + np.arange(7500)/250.
        # LSL clock correction moves individual samples across epoch edges. Verify real
        # coverage, nominal rate and every interval before mapping to a 7500-point grid.
        if (not 7425<=len(t)<=7576 or x.shape!=(len(t),4) or abs(end-start-30)>1e-6
            or not np.isfinite(t).all() or np.any(np.diff(t)<=0) or t[-1]>=end
            or abs(t[0]-start)>.00601 or t[-1]<grid[-1]-.00601 or np.max(np.diff(t))>.00601):
            self.reset()
            return result('four_window_gap',dict.fromkeys(CHANNELS,'gap'))
        if self.rows and abs(start-self.rows[-1]['end_s'])>1e-5:
            self.reset()
        raw = np.stack([np.interp(grid,t,y) for y in x.T])
        row = self.buf.add(start,raw,250,rail=self.rail)
        for idx,k in enumerate(CHANNELS):
            # Interpolation must never conceal saturated original ADC samples.
            if np.sum(np.abs(x[t>=start,idx])>=.98*self.rail)>=3:
                row[k+'_qc']='near_rail'
                self.buf.buf[idx].clear()
        qc = {k:row[k+'_qc'] for k in CHANNELS}
        ok = all(v=='ok' for v in qc.values())
        self.rows.append(dict(subject='LIVE',window=len(self.rows)+1,start_s=start,end_s=end,used=ok,**row))
        if not ok:
            return result('four_channel_qc',qc)
        ex,_ = event_table.aggregate(central.center(raw,250),{})
        self.extra.append(ex)
        g = pd.DataFrame(self.rows)
        v = g[g.used].reset_index(drop=True)
        X = specialist.inputs(g)
        P = experts.pair_features(g,X)
        ev = pd.DataFrame(self.extra)
        vals = self.models.last(v,X,P,event_table.build(v,ev),edge.features(v,ev))
        self.values.append(vals)
        z = rules.predict(v[KEY],np.asarray(self.values),self.models.meta).iloc[-1]
        stage = str(z.consensus)
        p = {s:float(z['p5_'+s]) for s in STAGES}
        # The N1 event score is not a calibrated probability. Calibration is applied only after raw fusion.
        if stage not in STAGES or not np.isfinite([*p.values(),z.events_score,z.events_cut]).all():
            raise ValueError('四导分期无效')
        return result('online_prediction',qc,stage,rhythm13=detect(raw),probabilities=p,**annotate(z,ex,x.T), n1_score=float(z.events_score),n1_cut=float(z.events_cut),
            before_boundary=str(z.events), boundary_gate=bool(z.fixed_gate), boundary_changed=bool(z.events!=stage),decision='consensus')
