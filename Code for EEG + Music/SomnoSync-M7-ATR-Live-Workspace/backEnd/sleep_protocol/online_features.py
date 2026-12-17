"""Past-only session feature history for the fixed YASA model.

Raw feature extraction/units and model weights are unchanged. Temporal features
use observed session time and the predeclared duration, not the unknown final
recording duration. That timeline is an explicit approximation, not retraining
or independent accuracy validation. No class score is biased toward sleep.
"""
import warnings
import numpy as np
import pandas as pd
from sklearn.preprocessing import robust_scale

STAGES = ('W','N1','N2','N3','REM')
MAX_EPOCHS = 360  # The configured maximum session is three hours.


def session_features(raw_features, start_s, origin_s, planned_duration_s, history=None):
    """Merge completed base features, then reproduce YASA smoothing over history."""
    if not 60 <= planned_duration_s <= 10800 or start_s < origin_s-1e-5:
        raise ValueError('Invalid session timeline for online features')
    base = raw_features.drop(columns=[c for c in raw_features.columns
        if c in ('time_hour','time_norm') or c.endswith(('_c7min_norm','_p2min_norm'))])
    columns = list(base.columns)
    if not len(base) or not np.isfinite(base.to_numpy()).all():
        raise ValueError('Invalid base features')
    merged = {float(t):dict(row) for t,row in (history or {}).items()}
    # Do not silently bridge an unanalysed or invalid epoch with cached context.
    before = [t for t in merged if t < start_s-1e-5]
    if before and abs(max(before)+30-start_s) > 1e-4:
        merged = {}
    for i,row in enumerate(base.to_dict(orient='records')):
        merged[round(start_s+i*30,6)] = row
    end = start_s+len(base)*30
    merged = {t:r for t,r in merged.items() if t < end-1e-5}
    times = np.asarray(sorted(merged),dtype=float)
    if len(times)>MAX_EPOCHS or (len(times)>1 and not np.allclose(np.diff(times),30,atol=1e-4,rtol=0)):
        raise ValueError('Online feature history is noncontiguous or outside the session bound')
    frame=pd.DataFrame([merged[t] for t in times],columns=columns)
    if not np.isfinite(frame.to_numpy()).all():raise ValueError('Cached feature schema changed')
    # Same smoothing definitions as pinned YASA 0.7.0. All rows here already exist.
    center=frame.rolling(window=15,center=True,min_periods=1,win_type='triang').mean()
    past=frame.rolling(window=4,min_periods=1).mean()
    center[columns]=robust_scale(center,quantile_range=(5,95))
    past[columns]=robust_scale(past,quantile_range=(5,95))
    result=frame.join(center.add_suffix('_c7min_norm')).join(past.add_suffix('_p2min_norm'))
    elapsed=np.maximum(times-origin_s,0)
    result['time_hour']=elapsed/3600
    result['time_norm']=np.clip(elapsed/max(30,planned_duration_s-30),0,1)
    result=result.astype(np.float32).sort_index(axis=1)
    return result.iloc[-len(base):].reset_index(drop=True),merged,len(times)


def predict_session_yasa(data_uv,rates,with_eog,*,start_s,origin_s,planned_duration_s,history=None):
    import joblib
    from sklearn.exceptions import InconsistentVersionWarning
    from offline_sleep.pipeline import _make_staging,model_info
    staging=_make_staging(data_uv,rates,with_eog)
    features,merged,count=session_features(staging.get_features(),start_s,origin_s,planned_duration_s,history)
    path,info=model_info(with_eog)  # Verify the bundled, trusted model hash.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always',InconsistentVersionWarning)
        model=joblib.load(path)
    info['load_warnings']=sorted(set(str(w.message) for w in caught))
    if set(features.columns)!=set(model.feature_name_):raise ValueError('Online model feature schema mismatch')
    probabilities=model.predict_proba(features.loc[:,model.feature_name_])
    names=['REM' if s=='R' else 'W' if s=='WAKE' else s for s in model.classes_]
    if set(names)!=set(STAGES):raise ValueError('Unexpected online model classes')
    values=probabilities[:,[names.index(s) for s in STAGES]]
    info.update(online_feature_method='causal_session_planned_timeline_v1',weights_modified=False,
                timeline_is_approximation=True)
    detail={'inference_method':'causal_session_planned_timeline_v1','normalization_epochs':count,
            'feature_history_start_s':min(merged),'recording_origin_s':origin_s,
            'planned_duration_s':planned_duration_s,'time_hour':float(features.iloc[-1]['time_hour']),
            'time_norm':float(features.iloc[-1]['time_norm'])}
    return values,info,merged,detail
