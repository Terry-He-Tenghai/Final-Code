"""EEG4 music mapping and passive observation. Never edits a model input or label."""
from collections import deque
import csv, json, math
import numpy as np
from scipy.signal import welch
from .rhythm13 import measure

TARGET_U = .80
FLOOR_Z = -2.25
LO, HI = .35, .90
HORIZON = 20.
CHANNELS = ('Fp1','Fp2','C3','C4')
def logit(v): return math.log(v / (1.-v))
SHIFT = logit(LO+(HI-LO)*TARGET_U)
GAIN = (logit(LO)-SHIFT)/FLOOR_Z

def mapped(z):
    return 1./(1.+math.exp(-max(-60.,min(60.,GAIN*z+SHIFT))))

def normalized(a):
    return min(1.,max(0.,(a-LO)/(HI-LO)))

def detect(raw):
    """Called on the worker's closed, qualified epoch. Copy retained apart from scoring."""
    try:
        return {k:float(v) if isinstance(v,np.floating) else v for k,v in measure(raw[2:4].copy()).items()}
    except Exception as exc:
        return {'error':type(exc).__name__}

def power(eeg,rail,labels=CHANNELS):
    if eeg is None or eeg.rate!=250 or eeg.values.ndim!=2 or eeg.values.shape[1]!=len(labels):
        return {'status':'missing'}
    t=eeg.times
    if len(t)<2475 or t[-1]-t[0]<9.996-1e-6:
        return {'status':'collecting'}
    points=t[-1] + (np.arange(2500)-2499)/250.
    i=max(0,np.searchsorted(t,points[0],side='right')-1)
    t=t[i:]; raw=eeg.values[i:]
    if (not 2475<=len(t)<=2527 or not np.isfinite(t).all() or
         np.min(np.diff(t))<=0 or np.max(np.diff(t))>.00601):
        return {'status':'gap'}
    # A 10 s Hann periodogram. Explicitly interpolate small clock drift only.
    x=np.stack([np.interp(points,t,y) for y in raw.T])
    rows=[]
    for j,c in enumerate(labels):
        v=x[j]
        if not np.isfinite(raw[:,j]).all(): reason='invalid'
        elif (np.abs(raw[:,j])>=.98*rail).any(): reason='near_rail'
        elif v.std()<.1 or np.max(np.diff(np.flatnonzero(np.r_[True,np.diff(raw[:,j])!=0,True])))>=500: reason='flat'
        else:reason=None
        if reason:
            rows.append(dict(channel=c,qc=reason));continue
        hz,p=welch(v,fs=250,nperseg=2500,noverlap=0,window='hann',detrend='constant',scaling='density')
        vdb=np.maximum(-100.,10*np.log10(np.maximum(p[5:301],1e-10)))
        rows.append(dict(channel=c,qc='ok',peak_hz=round(float(hz[5+np.argmax(p[5:301])]),1),
                         db=np.round(vdb,2).tolist()))
    return dict(status='ok',end_s=float(t[-1]),start_hz=.5,step_hz=.1,rows=rows)

def append_row(path,row):
    create=not path.exists()
    with path.open('a',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(row))
        if create:writer.writeheader()
        writer.writerow(row)

class Monitor:
    def __init__(self,folder):
        self.folder=folder
        self.points=deque(maxlen=310)
        self.preview=deque()
        self.spectrum={'status':'collecting'}
        self.last_epoch=None
        self.streak=0
        self.count=0
        self.alert_count=0
        self.recent=deque(maxlen=10)
        self.alert={'status':'collecting'}
        self.error=None

    def invalidate(self):
        self.streak=0
        self.preview.clear()
        self.spectrum={'status':'missing'}
        self.alert={'status':'unavailable'}

    def on_epoch(self,r):
        if not r or r.get('end_s') is None or r['end_s']==self.last_epoch:return
        end=float(r['end_s'])
        if self.last_epoch is None or abs(end-self.last_epoch-30)>1.e-5:self.streak=0
        self.last_epoch=end
        d=r.get('rhythm13') or {}
        ok=bool((r.get('quality') or {}).get('passed') and d and not d.get('error'))
        self.streak=self.streak+1 if ok and d.get('periodic') else 0
        status=('error' if d.get('error') else 'unavailable' if not ok else
                'alert' if self.streak>=2 else 'candidate' if self.streak else 'clear')
        if self.streak==2:
            self.count+=1
            self.recent.append(round(end,2))
        self.alert_count+=int(status=='alert')
        self.alert=dict(start_s=float(r['start_s']),end_s=end,status=status,streak=self.streak,
                        episode_count=self.count,alert_windows=self.alert_count,
                        reason=d.get('error') or ('' if ok else r.get('reason','unavailable')),
                        **{k:d.get(k) for k in ['peak3','peak4','power3','power4','r','cycles','shape']})
        append_row(self.folder/'rhythm_30s.csv', self.alert)

    def update(self,buffer,now,online,fresh,changed,frame,rail):
        if not fresh or online.get('status') in ('stream_gap_recollect','four_requires_4ch_250Hz','eeg:raw_saturation'):
            self.invalidate()
        else:
            self.on_epoch(online.get('last_result'))
        if not changed:return
        self.spectrum=power(buffer.streams.get('eeg'),rail) if fresh else {'status':'missing'}
        a=frame.get('arousal')
        if a is None or (self.preview and now-self.preview[-1][0]>3.05):self.preview.clear()
        if a is not None:self.preview.append((now,a))
        while self.preview and self.preview[0][0]<now-HORIZON:self.preview.popleft()
        smooth=sum(v for t,v in self.preview)/len(self.preview) if self.preview else None
        u=normalized(smooth) if smooth is not None else None
        row=dict(map_id="baseline80_floor225",session_s=round(float(now),4),feature_end_s=frame.get('feature_end_s'),
            z=frame.get('z'),A=a,A_preview_mean=smooth,u_preview=u,stage=frame.get('stage'),
            signal_valid=frame.get('signal_valid'),confidence=frame.get('confidence'),
            atr=frame.get('log_alpha_theta'),rhythm13=self.alert['status'])
        self.points.append(row)
        peaks={v['channel']:v.get('peak_hz') for v in self.spectrum.get('rows',[])}
        append_row(self.folder/'monitor_2s.csv',dict(**row,**{c+'_peak_Hz':peaks.get(c) for c in CHANNELS}))

    def snapshot(self,now):
        alert=self.alert
        spec=self.spectrum
        if alert.get('end_s') is not None and now-alert['end_s']>35:
            alert={'status':'unavailable'}
        if spec.get('end_s') is not None and now-spec['end_s']>4.6:
            spec={'status':'missing'}
        return dict(points=list(self.points),spectrum=spec,alert=alert,alarm_count=self.count,
            alarm_windows=self.alert_count,recent=list(self.recent),error=self.error,
            mapping=dict(z_floor=FLOOR_Z,u_baseline=TARGET_U,shift=SHIFT,gain=GAIN,seconds=HORIZON))

def player_tail(path):
    """The current controller process writes one record per observation off the audio thread."""
    try:
        with path.open('rb') as f:
            f.seek(0,2)
            f.seek(max(0,f.tell()-145000))
            data=f.read().splitlines()
        result=[]
        for line in data[-350:]:
            try:
                v=json.loads(line)
                if isinstance(v,dict) and v.get('session_s') is not None:result.append(v)
            except (ValueError,UnicodeError):continue
        return result
    except OSError:return []
