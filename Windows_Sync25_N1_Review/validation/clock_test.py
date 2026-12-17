from pathlib import Path
import tempfile,sys,time,socket,csv,threading,json,zipfile
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'SomnoSync-M7-ATR-Live-Workspace/backEnd')]
import numpy as np, soundfile as sf
from sleep_protocol.record25 import Capture,OscMessageBuilder,OscMessage,mapping,make_index,FIELDS
from sleep_protocol.exports import export_recording
from analyze_sync import analyze,locate

def test():
    temp=tempfile.TemporaryDirectory()
    folder=Path(temp.name)/'sessions'/('f'*32)
    folder.mkdir(parents=True)
    sr=48000
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as fake, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as other:
        fake.bind(('127.0.0.1',0));fake.settimeout(9)
        other.bind(('127.0.0.1',0));ports=fake.getsockname()[1],other.getsockname()[1];other.close()
        def run():
            zero=None
            while True:
                packet,peer=fake.recvfrom(2000)
                o=OscMessage(packet)
                sid,i=o.params
                now=time.monotonic()
                if zero is None:zero=now
                elapsed=now-zero
                code='position'
                if o.address.endswith('stop'):
                    sf.write(folder/('ss25_'+sid+'.wav'),np.zeros((int(sr*elapsed),2)),sr,subtype='FLOAT')
                    code='closed'
                b=OscMessageBuilder(address='/ss25/ack')
                for v in [sid,i,code,elapsed*1000,sr,1,.04,1,1,1,0,0,'ADAPTIVE','W']:b.add_arg(v)
                fake.sendto(b.build().dgram,peer)
                if code=='closed':break
        thread=threading.Thread(target=run,daemon=True);thread.start()
        t=time.monotonic()
        recorder=Capture(folder,lambda:time.monotonic()-t,maxdir=folder,ports=ports)
        time.sleep(3.33)
        a=recorder.finish()
        assert a['state']=='saved',a
        print('OSC timing loopback OK',a['sync']['residual_p95_ms'])
    session={'id':folder.name,'running':False,'elapsed_s':65}
    (folder/'session.json').write_text(json.dumps(session))
    (folder/'classifications.jsonl').write_text(json.dumps(dict(start_s=30.,end_s=60.,available_s=60.2,raw_stage='N1',stable_stage='W'))+'\n')
    (folder/'monitor_2s.csv').write_text('session_s,z,A,u_preview\n30,1,0.8,0.8\n')
    (folder/'max_mix.wav').unlink()
    slope=1.00017;offset=.14
    frames=int(64*sr)
    i0=round((30-offset)/slope*sr)
    x=np.zeros((frames,2),np.float32)
    t=np.arange(sr*2)/sr
    x[i0:i0+len(t),0]=.1*np.sin(2*np.pi*440*t)
    x[i0:i0+len(t),1]=-x[i0:i0+len(t),0]
    sf.write(folder/'max_mix.wav',x,sr,subtype='FLOAT')
    def anchors(bad):
        with (folder/'max_anchors.csv').open('w',newline='') as h:
            w=csv.DictWriter(h,FIELDS);w.writeheader()
            for i in range(1,128):
                st=i/2*slope+offset
                w.writerow(dict(seq=i,session_s=st,elapsed_ms=i*500 if not bad or i<60 else 100,rtt_ms=3,rate_hz=sr))
    anchors(True);assert not mapping(folder,folder.name)['valid']
    anchors(False);sync=mapping(folder,folder.name)
    assert sync['valid'] and abs(sync['offset_s']-offset)<1e-6
    sync.update(kind='eeg')
    from watch_mix import recent_windows
    b,rate,i,buf=recent_windows(folder/'max_mix.wav',folder/'max_anchors.csv',0)
    assert b==62 and rate==48000 and buf.shape==(96000,2)
    (folder/'audio_sync.json').write_text(json.dumps(sync));make_index(folder,sync)
    p=export_recording(folder,'session.zip')
    try:
        with locate(p) as (d,m):
            out=folder/'results'
            stats=analyze(d,m,out)
            f=list(csv.DictReader((out/'features_2s.csv').open(encoding='utf-8-sig')))
            chunk=list(csv.DictReader((out/'features_epochs.csv').open(encoding='utf-8-sig')))[0]
            u=next(v for v in f if float(v['start_s'])==30)
            assert int(chunk['sample_start'])==i0 and int(u['sample_start'])==i0 and abs(float(u['centroid_hz'])-440)<2
            assert float(u['rms'])>.07 and sum(r['digital_silence']=='1' for r in f)>=len(f)-2
            print('Validated known offset, drift, stereo anti-phase, silence, rejection of a clock reset and ZIP roundtrip.')
    finally:p.unlink()
    temp.cleanup()
if __name__=='__main__':test()
