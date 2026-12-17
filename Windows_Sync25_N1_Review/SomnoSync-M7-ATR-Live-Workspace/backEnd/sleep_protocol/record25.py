"""Loopback WAV sample clock. An unavailable recorder never blocks EEG acquisition."""
import csv, json, math, os, socket, threading, time, re, errno, shutil
from pathlib import Path
import numpy as np
from pythonosc.osc_message import OscMessage
from pythonosc.osc_message_builder import OscMessageBuilder

MAXDIR=Path(__file__).resolve().parents[3]/'SomnoSync_M7_Max_Interface'
FIELDS='seq send_s recv_s session_s rtt_ms elapsed_ms rate_hz dsp peak armed heartbeat authorized fading hold mode stage'.split()

def mapping(folder,sid,closed=True):
    import soundfile as sf
    f=sf.info(str(folder/'max_mix.wav'))
    meta={'session_id':sid,'sample_rate':f.samplerate,'channels':f.channels,'frames':f.frames,
          'wav_seconds':f.frames/f.samplerate,'subtype':f.subtype,'clock':'EEG session seconds at OSC round-trip midpoint',
          'equipment_delay_included':False,'closed_ack':bool(closed),'valid':False}
    if f.channels!=2 or f.frames<1 or f.format not in ('WAV','WAVEX','RF64'):return dict(meta,issue='bad_wav')
    with (folder/'max_anchors.csv').open(encoding='utf-8') as h:
        rows=list(csv.DictReader(h))
    a=np.array([[float(v[k]) for k in ['session_s','elapsed_ms','rtt_ms','rate_hz']] for v in rows])
    if len(a)<5 or not np.isfinite(a).all():return dict(meta,issue='few_anchors')
    if np.any(np.abs(a[:,3]-f.samplerate)>1):return dict(meta,issue='rate_changed')
    if np.any(np.diff(a[:,1])<0):return dict(meta,issue='recording_clock_reset')
    a=a[(a[:,2]<=60)&(a[:,1]>0)]
    if len(a)<5:return dict(meta,issue='few_fast_anchors')
    t=a[:,0];x=a[:,1]/1000
    if x[-1]-x[0]<1:return dict(meta,issue='no_progress')
    # Median offset initialization. No wall-clock-derived intercept or inferred missing samples.
    mask=np.abs(t-x-np.median(t-x))<max(.2,.003*(x[-1]-x[0]))
    for _ in range(3):
        if mask.sum()<5 or np.ptp(x[mask])<1:return dict(meta,issue='insufficient_span')
        slope,offset=np.polyfit(x[mask],t[mask],1)
        err=t-(slope*x+offset)
        mask=np.abs(err-np.median(err))<=max(.015,5*np.median(abs(err-np.median(err))))
    err=np.abs(err)
    meta.update(anchor_count=len(rows),fit_count=int(mask.sum()),offset_s=float(offset),slope=float(slope),
        drift_ppm=float((slope-1)*1e6),residual_p95_ms=float(np.quantile(err,.95)*1000),
        rtt_median_ms=float(np.median(a[:,2])),max_gap_s=float(np.diff(t).max()),max_residual_ms=float(err.max()*1000),
        first_anchor_s=float(t[0]),last_anchor_s=float(t[-1]),formula='session_s = offset_s + slope * sample_index / sample_rate')
    if not closed:return dict(meta,issue='unconfirmed_close')
    if abs(slope-1)>.003 or np.quantile(err,.95)>.035 or err.max()>.1 or np.max(np.diff(t))>4 or x[0]>2 or abs(f.frames/f.samplerate-x[-1])>2:
        return dict(meta,issue='clock_qc_failed')
    return dict(meta,valid=True)

def make_index(folder,meta):
    if not meta.get('valid'):return
    def ix(t):
        return round((float(t)-meta['offset_s'])*meta['sample_rate']/meta['slope'])
    for src,dst in [('classifications.jsonl','eeg_audio_index.csv'),('monitor_2s.csv','monitor_audio_index.csv')]:
        if not (folder/src).is_file():continue
        with (folder/src).open(encoding='utf-8-sig') as rf,(folder/dst).open('w',encoding='utf-8-sig',newline='') as out:
            w=None
            if src.endswith('jsonl'):
                iterable=(json.loads(line) for line in rf if line.strip())
            else:iterable=csv.DictReader(rf)
            for row in iterable:
                if src.endswith('jsonl'):
                    data={k:row.get(k) for k in 'start_s end_s available_s raw_stage stable_stage preview_only confidence confidence_source stability_reason'.split()}
                    i,j=ix(row['start_s']),ix(row['end_s'])
                else:
                    data=dict(row);i=ix(row['session_s']);j=i+1
                ok=0<=i<j<=meta['frames']
                data.update(sample_start=i if ok else '',sample_stop_exclusive=j if ok else '',covered=int(ok))
                if w is None:w=csv.DictWriter(out,fieldnames=list(data));w.writeheader()
                w.writerow(data)

class Capture:
    def __init__(self,folder,clock,*,maxdir=MAXDIR,ports=(9012,9013),kind='eeg'):
        self.path=Path(folder)
        self.sid=self.path.name
        assert re.fullmatch('[0-9a-f]{32}',self.sid)
        self.token='s'+self.sid
        self.wav=Path(maxdir)/('ss25_'+self.token+'.wav')
        self.permit=self.wav.with_suffix('.permit')
        self.clock=clock
        self.ports=ports;self.kind=kind
        self.status={'state':'connecting','id':self.sid,'kind':kind}
        self.ending=threading.Event()
        self.job=threading.Thread(target=self._run,name='EEG4-Max-sample-clock',daemon=True)
        self.job.start()
    def _talk(self,addr):
        self.seq+=1
        b=OscMessageBuilder(address='/ss25/'+addr)
        b.add_arg(self.token);b.add_arg(self.seq)
        ts=self.clock();self.sock.sendto(b.build().dgram,('127.0.0.1',self.ports[0]))
        until=time.monotonic()+.24
        while time.monotonic()<until:
            try:
                packet,_=self.sock.recvfrom(2048);ended=self.clock()
            except socket.timeout:continue
            try:
                msg=OscMessage(packet);a=msg.params
                if msg.address!='/ss25/ack' or len(a)!=14 or a[:2]!=[self.token,self.seq]:continue
                code=a[2]
                if code not in ('opening','position','closed','no_dsp','no_permit','exists','busy','idle'):continue
                if code!='position':return code
                ms,sr,dsp,peak,armed,hb,auth,fade,hold=map(float,a[3:12])
                if not all(math.isfinite(n) for n in (ms,sr,dsp,peak,armed,hb,auth,fade,hold)):continue
                if a[-2] not in ('DEEP','ADAPTIVE','NO_RX','IDLE','FADE') or a[-1] not in ('W','N1','N2','N3','REM','UNKNOWN'):continue
                self.writer.writerow([self.seq,ts,ended,(ts+ended)/2,(ended-ts)*1000,*a[3:]])
                self.log.flush()
                adv=ms>self.prev and ms>0
                self.prev=ms
                self.status=dict(state='recording' if adv else 'stalled',id=self.sid,kind=self.kind,seconds=ms/1000,
                    rate=sr,peak=peak,receiver=a[-2],stage=a[-1],dsp=dsp,armed=armed,hb=hb,auth=auth,fade=fade,hold=hold,
                    rtt_ms=round(1000*(ended-ts),2))
                return code
            except Exception:continue
        return 'no_reply'
    def _run(self):
        self.prev=0.;self.seq=0;closed=False;owned=False;reason='no_reply'
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as self.sock:
                self.sock.bind(('127.0.0.1',self.ports[1]));self.sock.settimeout(.055)
                if self.wav.exists():raise FileExistsError('existing_recording')
                self.permit.touch(exist_ok=False);owned=True
                with (self.path/'max_anchors.csv').open('w',newline='',encoding='utf-8') as self.log:
                    self.writer=csv.writer(self.log);self.writer.writerow(FIELDS)
                    first=time.monotonic()
                    while not self.ending.is_set():
                        reason=self._talk('start' if self.prev<=0 else 'ping')
                        if reason!='position':
                            self.status=dict(self.status,state=reason)
                        if reason in ('closed','exists','busy','no_permit'):break
                        if self.prev<=0 and time.monotonic()-first>10:break
                        if self.ending.wait(.48):break
                    for _ in range(3):
                        if self._talk('stop')=='closed':closed=True;break
        except Exception as exc:
            reason='recorder_'+type(exc).__name__
        finally:
            if owned:
                try:self.permit.unlink(missing_ok=True)
                except OSError:pass
        info=dict(valid=False,issue=reason,session_id=self.sid)
        try:
            if owned and reason!='exists' and self.wav.is_file() and not self.wav.is_symlink():
                dest=self.path/'max_mix.wav'
                for _ in range(15):
                    time.sleep(.08)
                    try:
                        if dest.exists():raise FileExistsError('destination already exists')
                        self.wav.rename(dest);break
                    except PermissionError:continue
                    except OSError as e:
                        if e.errno!=errno.EXDEV:raise
                        with self.wav.open('rb') as a, dest.open('xb') as b:shutil.copyfileobj(a,b,1024*1024)
                        if self.wav.stat().st_size!=dest.stat().st_size:raise IOError('incomplete copy')
                        self.wav.unlink()
                        break
                info=mapping(self.path,self.sid,closed)
                if info.get('valid'):
                    info['covered_from_s']=info['offset_s']
                    info['covered_to_s']=info['offset_s']+info['slope']*info['wav_seconds']
                    if reason=='closed' or not self.ending.is_set():info.update(valid=False,issue='premature_close')
                    elif abs(info['covered_from_s'])>2 or abs(info['covered_to_s']-self.stop_s)>2:info.update(valid=False,issue='missing_start_or_end')
                if self.kind=='test':
                    import soundfile as sf
                    info['clock']='test monotonic seconds'
                    peak=0.
                    with sf.SoundFile(str(dest)) as sound:
                        for block in sound.blocks(32768,dtype='float32',always_2d=True):
                            if not np.isfinite(block).all():raise ValueError('nonfinite output')
                            peak=max(peak,float(np.max(abs(block))))
                    info.update(test_peak=peak,digital_silence=peak==0)
                make_index(self.path,info)
        except Exception as exc:info=dict(valid=False,issue='wav_'+type(exc).__name__,session_id=self.sid)
        info['kind']=self.kind
        self.status=dict(self.status,state='saved' if info.get('valid') else 'unverified',sync=info)
        try:(self.path/'audio_sync.json').write_text(json.dumps(info,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
        except OSError:self.status['state']='disk_error'
    def finish(self):
        if not self.ending.is_set():self.stop_s=self.clock()
        self.ending.set()
        self.job.join(3.5)
        return self.status.copy() if not self.job.is_alive() else dict(state='finalizing',id=self.sid,kind=self.kind)
