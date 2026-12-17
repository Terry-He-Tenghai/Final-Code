"""Aligned stereo feature extraction. Never normalizes, resamples or alters the source."""
from pathlib import Path
from contextlib import contextmanager
import json,csv,sys,os,math,zipfile,tempfile,shutil,bisect,argparse
import numpy as np
import soundfile as sf
ROOT=Path(__file__).resolve().parent
SESS=ROOT/'SomnoSync-M7-ATR-Live-Workspace'/'backEnd'/'protocol_data'/'sessions'
def read_csv(p):
    if not p.is_file():return []
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def lines(p):
    if p.is_file():
        with p.open(encoding='utf-8') as f:
            for t in f:
                if t.strip():yield json.loads(t)
def write(p,rows):
    if not rows:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
@contextmanager
def locate(arg):
    if not arg:
        p=sorted(SESS.glob('*/session.json'),key=lambda f:f.stat().st_mtime)
        if not p:raise ValueError('未找到已完成采集。可把完整 ZIP 拖到 05_Analyze.cmd。')
        arg=p[-1].parent
    p=Path(arg).resolve()
    if p.is_file() and p.suffix.lower()=='.zip':
        with tempfile.TemporaryDirectory() as tmp,zipfile.ZipFile(p) as z:
            names=[n for n in z.namelist() if n.endswith('/session.json')]
            if len(names)!=1:raise ValueError('请选择一场完整记录 ZIP')
            tag=names[0].rsplit('/',1)[0]
            d=Path(tmp)
            for name in ['audio_sync.json','session.json','max_mix.wav','max_anchors.csv','controller_live.jsonl','eeg_audio_index.csv','monitor_2s.csv','music/osc_sent.jsonl','music/phrases.jsonl']:
                src=tag+'/'+name
                if src not in z.namelist():continue
                if z.getinfo(src).file_size>4*1024**3:raise ValueError('单文件过大')
                (d/name).parent.mkdir(exist_ok=True)
                with z.open(src) as a,(d/name).open('wb') as b:shutil.copyfileobj(a,b)
            yield d,d/'music'
    else:
        d=p if p.is_dir() else p.parent
        yield d,d/'music' if (d/'music').is_dir() else d.parent.parent/'m7_playback'/d.name

def measure(x,sr,lib=None):
    # Independent channel spectra, pooled in magnitude to avoid phase cancellation.
    y=x.T.astype('float64',copy=False)
    if not np.isfinite(y).all():raise ValueError('WAV contains non-finite values')
    rms=float(np.sqrt(np.mean(y*y)));peak=float(abs(y).max())
    fft,hop=2048,512
    res=dict(rms=rms,rms_dbfs=round(20*math.log10(max(rms,1e-12)),4) if rms else '',peak=peak,
             at_fullscale_samples=int(np.count_nonzero(abs(y)>=1)),digital_silence=int(peak==0),
             centroid_hz='',rolloff85_hz='',high_gt4k_power_ratio='')
    if peak==0 or y.shape[-1]<fft:return res
    if lib:
        S=np.abs(lib.stft(y,n_fft=fft,hop_length=hop,center=False,window='hann')).mean(axis=0)
    else:
        from scipy.signal import stft
        _,_,spec=stft(y,fs=sr,nperseg=fft,noverlap=fft-hop,boundary=None,padded=False,axis=-1)
        S=np.abs(spec).mean(axis=0)
    valid=S.sum(axis=0)>0
    if not valid.any():return res
    S=S[:,valid]
    f=np.fft.rfftfreq(fft,1/sr)
    if lib:
        centroid=lib.feature.spectral_centroid(S=S,sr=sr,n_fft=fft,hop_length=hop,center=False)
        roll=lib.feature.spectral_rolloff(S=S,sr=sr,n_fft=fft,hop_length=hop,roll_percent=.85,center=False)
    else:
        centroid=(S*f[:,None]).sum(axis=0)/S.sum(axis=0)
        roll=f[(np.cumsum(S,axis=0)>=.85*S.sum(axis=0)).argmax(axis=0)]
    res.update(centroid_hz=float(np.mean(centroid)),rolloff85_hz=float(np.mean(roll)),
               high_gt4k_power_ratio=float(np.square(S[f>4000]).sum()/np.square(S).sum()))
    return res

def load_clock(d):
    if not (d/'audio_sync.json').is_file():raise ValueError('该场没有同步文件。旧记录无法还原成 Max 实录。')
    sync=json.loads((d/'audio_sync.json').read_text())
    session=json.loads((d/'session.json').read_text(encoding='utf8'))
    if session.get('running') or sync['session_id']!=session['id'] or not sync.get('valid') or sync.get('kind')!='eeg':
        raise ValueError('同步未通过，停止自动分析。请检查 audio_sync.json 和 WAV，原因 '+str(sync.get('issue','session mismatch')))
    return sync,session

def analyze(d,music,output,lib=None):
    sync,session=load_clock(d)
    slope,off,sr=sync['slope'],sync['offset_s'],sync['sample_rate']
    def ix(t):return round((float(t)-off)*sr/slope)
    def tm(i):return off+i*slope/sr
    start=tm(0);end=min(tm(sync['frames']),session['elapsed_s'])
    if not (math.isfinite(slope) and .997<=slope<=1.003 and -2<=start<=end<=3610):
        raise ValueError('时间范围异常')
    def mapping(rows,key):
        data=sorted([v for v in rows if v.get(key) not in (None,'')],key=lambda r:float(r[key]))
        t=[float(v[key]) for v in data]
        def at(w,limit=3.1):
            i=bisect.bisect_right(t,w)-1
            return data[i] if i>=0 and 0<=w-t[i]<=limit else {}
        return at
    at=mapping(read_csv(d/'monitor_2s.csv'),'session_s')
    controls=d/'controller_live.jsonl'
    control=mapping(lines(controls if controls.is_file() else music/'controller_live.jsonl'),'session_s')
    ack=mapping(read_csv(d/'max_anchors.csv'),'session_s')
    epochs=read_csv(d/'eeg_audio_index.csv')
    pred=mapping(epochs,'available_s')
    def annotate(a,b):
        p=pred(a,35);r=at(a);c=control(a);z=ack(a,1.5)
        return dict(start_s=round(a,7),end_s=round(b,7),sample_start=ix(a),sample_stop_exclusive=ix(b),
          last_result_available_s=p.get('available_s',''),last_raw=p.get('raw_stage',''),last_stable=p.get('stable_stage',''),
          controller_mode=c.get('mode',''),controller_reason=c.get('reason',''),u_control=c.get('u',''),
          feature_at_s=r.get('session_s',''),A=r.get('A',''),z=r.get('z',''),u_preview=r.get('u_preview',''),
          max_mode=z.get('mode',''),max_gate_authorized=z.get('authorized',''),max_armed=z.get('armed',''))
    rows=[];chunks=[];events=[]
    with sf.SoundFile(str(d/'max_mix.wav')) as wav:
        if (wav.channels,wav.samplerate,len(wav))!=(2,sr,sync['frames']):raise ValueError('WAV 与同步记录不匹配')
        def clip(i,j):
            if not 0<=i<j<=len(wav):raise ValueError('时间范围超出录音')
            wav.seek(i)
            return measure(wav.read(j-i,always_2d=True,dtype='float32'),sr,lib)
        for a in np.arange(math.ceil(start/2)*2,end-1.999999,2):
            b=a+2
            if ix(b)>len(wav):break
            rows.append(annotate(a,b)|clip(ix(a),ix(b)))
        for ep in epochs:
            if str(ep['covered'])!='1':continue
            a,b=float(ep['start_s']),float(ep['end_s'])
            if not (abs(b-a-30)<.01 and b<=end+1e-4):continue
            chunks.append(dict(ep)|clip(ix(a),ix(b)))
        for event in lines(music/'osc_sent.jsonl'):
            t=event.get('session_s')
            if t is not None:
                i=ix(t)
                events.append(dict(session_s=t,estimated_sample=i if 0<=i<len(wav) else '',address=event['address'],
                       args=json.dumps(event['args'],ensure_ascii=False),pid=event['pid']))
    output.mkdir(parents=True,exist_ok=True)
    write(output/'features_2s.csv',rows);write(output/'features_epochs.csv',chunks);write(output/'osc_to_audio.csv',events)
    summary={'session_id':session['id'],'backend':'librosa '+lib.__version__ if lib else 'scipy','covered_2s':len(rows),'covered_epochs':len(chunks),
        'osc_dispatches':len(events),'sync':sync,'no_normalization':True,'silent_2s':sum(x['digital_silence'] for x in rows)}
    (output/'analysis.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print('分析引擎',summary['backend'],'完整 2 秒窗',len(rows),'分期窗',len(chunks),'纯静音 2 秒窗',summary['silent_2s'])
    print('结果',output)
    if rows and all(r['digital_silence'] for r in rows):print('警告　完整 2 秒窗全部为数字静音，请核对 Max 允许发声、DSP 与音量。')
    return summary

if __name__=='__main__':
    arg=argparse.ArgumentParser();arg.add_argument('source',nargs='?');arg.add_argument('--librosa',action='store_true')
    a=arg.parse_args()
    lib=None
    if a.librosa:import librosa as lib
    try:
        with locate(a.source) as (d,m):
            info,_=load_clock(d)
            if not __import__('re').fullmatch('[0-9a-f]{32}',info['session_id']):raise ValueError('无效会话')
            out=ROOT/'Analysis'/(info['session_id']+('_librosa' if lib else '_scipy'))
            analyze(d,m,out,lib)
    except (ValueError,OSError,KeyError) as e:raise SystemExit(str(e))
