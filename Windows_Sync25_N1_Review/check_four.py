"""Offline integration check, no hardware, no network, no music."""
from pathlib import Path
import os,sys,tempfile,csv
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
root=Path(__file__).resolve().parent
base=root/'SomnoSync-M7-ATR-Live-Workspace'
sys.path.insert(0,str(base/'backEnd'))
import numpy as np
from sleep_protocol.service import ProtocolService
from sleep_protocol.config import ProtocolConfig, Packet
from sleep_protocol.api import Start
from sleep_protocol.exports import export_recording
from sleep_protocol.boundary4.live import VERSION, CHANNELS, STAGES

def check():
    from test_n1_review25 import ReviewTests
    import unittest
    if not unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(ReviewTests)).wasSuccessful():
        raise AssertionError('N1 review checks failed')
    conf=dict(mode='replay',participant='CHECK',m7_atr_input_enabled=True,input_profile='eeg_only',
              classification_engine='boundary4',duration_s=3600,condition='baseline',osc_enabled=False,
              eeg_position='Fp1,Fp2,C3,C4',eeg_reference='REF (SRB2)')
    for bad in [dict(eeg_indices=[0,2]),dict(eeg_indices=[0,1,3,3]),dict(board_channels=8,eeg_indices=[0,1,2,8]),dict(eeg_position='Fp1,Fp2,C4,C3'),
                dict(input_profile='eeg_eog'),dict(duration_s=3601)]:
        try:
            Start(**(conf|dict(eeg_indices=[0,1,2,3])|bad))
        except ValueError:pass
        else:raise AssertionError(bad)
    assert Start(**conf,eeg_indices=[0,1,2,3]).protocol_version=='m7-boundary4-v1'
    print('PASS 1   strict configuration and order checks')
    import mido, uvicorn, pylsl, brainflow.board_shim
    music=root/'SomnoSync_M7_Live_ATR'/'M6_music_project'
    sys.path.insert(0,str(music))
    from m7.m7_config import load_m7_config
    from m7.m7_phase_o_input import PhaseOInput

    load_m7_config(music/'config/m7_adaptive_bounds.json')
    receiver=PhaseOInput("http://127.0.0.1:8012")
    rng=np.random.default_rng(412)
    with tempfile.TemporaryDirectory() as temp:
        service=ProtocolService(temp)
        service.start(ProtocolConfig(**conf))
        try:
            from sleep_protocol.boundary4.live import Scorer
            trial=Scorer(service.online.four.models)
            # A complete jittered window and a real missing sample must be distinguished.
            samples=np.random.default_rng(16).normal(size=(7496,4))*5
            times=np.arange(len(samples))*30/len(samples)
            assert trial.score(times,samples,0.,30.)['stage'] in STAGES
            mask=np.arange(len(samples))!=700
            assert trial.score(times[mask],samples[mask],0.,30.)['stage']=='UNKNOWN'
            print('PASS 2   verified all 10 models  ',VERSION)
            def packet(s,nch=4,rate=250):
                t=s+np.arange(rate)/rate
                x=4*rng.normal(size=(rate,nch))+np.sin(2*np.pi*10*t)[:,None]*(6+2*np.cos(s*.3))
                if s>=240 and nch==4:x[:,3]=0
                return Packet(modality='eeg',unit='uV',sample_rate_hz=rate,timestamps_s=t.tolist(),samples=x.tolist())
            records=[]
            for s in range(270):
                service.ingest(packet(s))
                state=service.tick(s+1)
                if service.online.future is not None:
                    service.online.future.result(timeout=20)
                    state=service.tick(s+1+.001)
                    entry=state['classification']['last_result']
                    records.append(entry)
                    assert entry['engine']=='boundary4' and entry['channels']==list(CHANNELS)
                    assert state['m7_atr_input']['stage']==entry['stable_stage']
                    assert state['m7_atr_input']['stage_engine']=='boundary4'
                if s==209:assert state['classification']['stage']=='UNKNOWN'
                if s==239:
                    assert state['m7_atr_input']['calibration']['status']=='ready',state['m7_atr_input']
                    assert state['m7_atr_input']['signal_valid'],state['m7_atr_input']
                    receiver.observe_status(state,s+1)
                    frame=receiver.frame(s+1,received_at=s+1)
                    assert frame is not None and frame['stage']==state['classification']['stage']
            assert [r['end_s'] for r in records]==[60,90,120,150,180,210,240,270]
            assert all(r['stage'] in STAGES and r['quality']['passed'] for r in records[:-1])
            print('PASS 3   synthetic 250 Hz -> model -> stable stage -> M7, calibration ready')
            assert records[-1]['stage']=='UNKNOWN' and records[-1]['channel_qc']['C4']=='flat'
            assert not state['m7_atr_input']['signal_valid']
            clipped=packet(270)
            for row in clipped.samples[:10]:row[2]=187500.
            service.ingest(clipped)
            assert not service.tick(271)['classification']['valid']
            for bad in (packet(271,3),packet(271,4,125)):
                try:service.ingest(bad)
                except ValueError as e:assert '250' in str(e)
                else:raise AssertionError('invalid shape/rate accepted')
            assert not service.tick(276)['classification']['valid']
            print('PASS 4   C4 flat, C3 rail, missing channel, wrong rate and stale data blocked')
        finally:
            service.stop()
        out=export_recording(service.path,'classifications.csv')
        try:
            with out.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            assert len(rows)==8 and rows[0]['model_version']==VERSION and rows[0]['n1_score']
            assert rows[-1]['stage']=='UNKNOWN'
        finally:out.unlink(missing_ok=True)
        print('PASS 5   CSV audit trail')
    check_monitor(music)
    from sleep_protocol.trial_report import self_test
    self_test()
    print("PASS 9   0.80 active and 0.85 offline, skip fixed/safe modes")
    import socket,hashlib,json
    from sleep_protocol.m7_player import MAX_DIR,MAX_PATCH,MAX_DEPENDENCIES
    from m7.m7_max_bridge import MaxOSCBridge,note_event_to_osc
    from pythonosc.osc_message import OscMessage
    manifest=json.loads((root/'sync25_files.json').read_text(encoding='utf-8'))
    changed=[name for name,digest in manifest.items() if not (root/name).is_file() or hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest]
    for item in [MAX_PATCH,*(MAX_DIR/k for k in MAX_DEPENDENCIES)]:
        if not item.is_file():raise FileNotFoundError('Missing original Max file: '+item.name)
    if changed:raise ValueError('Sync25 file mismatch: '+str(changed))
    else:print('PASS 10  Sync25 components and Max files verified by SHA-256')
    # Private ephemeral port only. Startup must never send test notes to a live Max patch.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as rx:
        rx.bind(('127.0.0.1',0));rx.settimeout(1.5)
        with MaxOSCBridge(*rx.getsockname()) as bridge:
            assert bridge.address[1]!=9000
            bridge.send_heartbeat(0)
            assert OscMessage(rx.recv(2048)).address=='/somnosync/control/heartbeat'
            event=dict(kind='note_on',track='M7_Melody',channel=0,pitch=64,velocity=50,tick=25)
            bridge.send(*note_event_to_osc(event))
            msg=OscMessage(rx.recv(2048))
            assert msg.address=='/somnosync/midi/note' and msg.params==[64,50,0,0,25]
            bridge.send_transport_stop()
            assert OscMessage(rx.recv(2048)).address=='/somnosync/transport/stop'
    print('PASS 11  OSC private loopback, no messages to Max')
    check_selected(conf)
    print('EEG4 CHECK PASSED   |   v2.5 Max   |   no EEG capture or audio started')

def check_selected(conf):
    import zipfile
    from sleep_protocol.selected import preview,select_columns
    from pylsl import StreamInfo
    assert Start(**conf,eeg_indices=[7,1,15,3]).eeg_indices==[7,1,15,3]
    info=StreamInfo('Offline','EEG',16,250,'float32','offline-channel-check')
    channels=info.desc().append_child('channels')
    for j in range(16):
        channels.append_child('channel').append_child_value('label','CH'+str(j+1))
    assert select_columns(info,[7,1,15,3],False,True)==([7,1,15,3],['CH8','CH2','CH16','CH4'])
    args=conf|dict(classification_engine='channel_test',duration_s=60,m7_atr_input_enabled=False,
                   eeg_position='CH3,CH8',eeg_indices=[2,7])
    for bad in (dict(eeg_indices=[]),dict(eeg_indices=[-1]),dict(eeg_indices=[16]),
                dict(eeg_indices=[True]),dict(eeg_indices=[1,1]),dict(m7_atr_input_enabled=True)):
        try:Start(**(args|bad))
        except ValueError:pass
        else:raise AssertionError(bad)
    for n in (1,2,4,8,16):
        assert len(Start(**(args|dict(eeg_indices=list(range(n))))).eeg_indices)==n
    with tempfile.TemporaryDirectory() as td:
        svc=ProtocolService(td)
        svc.start(ProtocolConfig(**args))
        try:
            assert svc.online is None and svc.m7_atr is None
            t=np.arange(3000)/250
            data=12*np.sin(2*np.pi*t[:,None]*np.array([7,13]))
            svc.ingest(Packet(modality='eeg',unit='uV',sample_rate_hz=250,
                        timestamps_s=t.tolist(),samples=data.tolist()))
            status=svc.tick(12)
            assert status['stage']=='UNKNOWN' and status['classification']['status']=='disabled'
            v=preview(svc.buffer.streams['eeg'],['CH3','CH8'],187500,12,2)
            assert [r['peak_hz'] for r in v['rows']]==[7,13]
        finally:svc.stop('check_complete')
        raw=export_recording(svc.path,'eeg.csv')
        try:
            with raw.open(encoding='utf-8-sig') as stream:
                assert next(csv.reader(stream))==['receiver_session_s','CH3','CH8']
        finally:raw.unlink(missing_ok=True)
        pack=export_recording(svc.path,'session.zip')
        try:
            with zipfile.ZipFile(pack) as z:
                table=z.read(svc.path.name+'/channel_map.csv')
                assert b'CH3' in table and b'CH8' in table
        finally:pack.unlink(missing_ok=True)
    print('PASS 12  selectable channels, LSL column order, test-only spectra and CSV export')

def check_monitor(music):
    from types import SimpleNamespace
    from sleep_protocol.monitor import Monitor, mapped, normalized, power, detect
    from m7.m7_controller import M7Controller
    from m7.m7_config import load_m7_config
    from sleep_protocol.monitor import HORIZON
    controller=M7Controller(load_m7_config(music/'config/m7_adaptive_bounds.json'))
    assert controller.control['arousal_smoothing_window_s']==HORIZON
    for z,u in [(0.,.80),(-2.25,0.),(4.,1.)]:
        value=mapped(z)
        assert np.isclose(normalized(value),u)
        assert np.isclose(controller._interpolate_parameters(value,'W')['interpolation_u'],u)
    assert np.all(np.diff([mapped(z) for z in np.linspace(-8,8,100)])>0)
    print('PASS 6   EEG4 v2.5 Max u=0.80 floor=-2.25 and actual interpolation')
    t=np.arange(7500)/250
    x=12*np.sin(2*np.pi*np.outer([10.,6.,1.3,1.3],t))
    x+=np.random.default_rng(100).normal(0,.2,x.shape)
    before=x.copy()
    stream=SimpleNamespace(rate=250,times=t,values=x.T)
    y=power(stream,187500)
    assert [r['peak_hz'] for r in y['rows']]==[10.,6.,1.3,1.3]
    assert all(len(r['db'])==296 for r in y['rows'])
    altered=x.copy()
    altered[3]=0
    assert power(SimpleNamespace(rate=250,times=t,values=altered.T),187500)['rows'][3]['qc']=='flat'
    print('PASS 7   four spectra, frequency peaks, flat channel')
    match=detect(x)
    assert match['periodic'] and np.array_equal(before,x)
    altered[3]=-x[3]
    normal=detect(altered)
    assert not normal['periodic']
    with tempfile.TemporaryDirectory() as d:
        m=Monitor(Path(d))
        def add(end,status,det=match,ok=True):
            m.on_epoch(dict(start_s=end-30,end_s=end,rhythm13=det,quality={'passed':ok}))
            assert m.alert['status']==status,m.alert
        add(60,'candidate')
        add(60,'candidate')
        add(90,'alert')
        m.invalidate()
        assert m.alert['status']=='unavailable'
        add(120,'candidate')
        add(150,'unavailable',ok=False)
        add(180,'candidate')
        add(240,'candidate')
        add(270,'clear',det=normal)
        assert m.count==m.alert_count==1
        with (Path(d)/'rhythm_30s.csv').open(encoding='utf8') as log:
            assert len(list(csv.DictReader(log)))==7
        buf=SimpleNamespace(streams={'eeg':stream})
        for i in range(12):
            m.update(buf,300+2*i,{},True,True,dict(arousal=mapped(-2.25 if i==0 else 0)),187500.)
        assert len(m.preview)==11 and np.isclose(m.points[-1]['u_preview'],.80)
        m.update(buf,324,{},False,True,dict(arousal=None),187500.)
        assert not m.preview and m.points[-1]['u_preview'] is None
        assert m.spectrum['status']=='missing'
    print('PASS 8   20s preview, quiet alarm, duplicate, gap and QC reset, logs')

if __name__=='__main__':check()
