"""One local OSC sender for the originally supplied Max patches. No audio acknowledgement."""
from pathlib import Path
import threading
import time
import subprocess
import sys
import json
import uuid

ROOT=Path(__file__).resolve().parents[2]
DEFAULT_PROJECT=ROOT.parent/'SomnoSync_M7_Live_ATR'/'M6_music_project'
DEFAULT_PYTHON=Path(sys.executable)
MAX_DIR=ROOT.parent/'SomnoSync_M7_Max_Interface'
MAX_PATCH=MAX_DIR/'SomnoSync_Receiver.maxpat'
MAX_DEPENDENCIES=('SomnoSync_Audio_Engine.maxpat','melodyPoly.maxpat','somno_osc_session.js','SomnoSync_LCD_Notes.maxpat')
TARGET='127.0.0.1:9000'

def latest_dispatch(folder, pid):
    if folder is None:return None
    try:
        with (folder/'osc_sent.jsonl').open('rb') as f:
            f.seek(max(0,f.seek(0,2)-12288))
            for line in reversed(f.read().splitlines()):
                try:event=json.loads(line)
                except (ValueError, UnicodeError):continue
                if event['pid']==pid:
                    return dict(address=event['address'],age_s=round(max(0.,time.time()-event['unix']),2),seconds=event['t'])
    except (KeyError,TypeError,OSError):pass
    return None

class M7Player:
    def __init__(self,service,project=DEFAULT_PROJECT,python=DEFAULT_PYTHON,output_root=None):
        self.service=service
        self.project=Path(project).resolve()
        self.python=Path(python).absolute()
        self.output_root=Path(output_root) if output_root else service.root/'m7_playback'
        self.lock=threading.RLock()
        self.process=self.log=self.folder=self.last_pid=self.session_id=None
        self.test_capture=None
        self.fixed_w=False
        self.mode=None
        self.message='等待手动启动'
        self._closed=threading.Event()
        self.watch=threading.Thread(target=self._watch,daemon=True,name='max-player-watchdog')
        self.watch.start()
    def _reap(self):
        if self.process and self.process.poll() is not None:
            code=self.process.returncode
            if self.mode=='test' and self.test_capture:self.test_capture.finish()
            self.process=None
            if self.log:self.log.close()
            self.log=None
            self.message=(f'发送进程异常结束（{code}），请查看 player.log' if code else
                          '联调已结束，请在 Max 核实声音' if self.mode=='test' else '发送已停止')
    def status(self):
        with self.lock:
            self._reap()
            return dict(running=self.process is not None,mode=self.mode,session_id=self.session_id,
                        pid=self.process.pid if self.process else None,message=self.message,
                        fixed_w=self.fixed_w,engine='original-max-osc',target=TARGET,
                        log=str(self.folder/'player.log') if self.folder else None,
                        mix_test=self.test_capture.status.copy() if self.test_capture else None,last_send=latest_dispatch(self.folder,self.last_pid),osc_delivery_confirmed=False)
    def _available(self):
        self._reap()
        if self.process:raise ValueError('已有 OSC 发送任务，请先停止')
        if self._closed.is_set():raise ValueError('服务器正在退出')
        missing=[p.name for p in (MAX_PATCH,*(MAX_DIR/n for n in MAX_DEPENDENCIES),self.python,
                    self.project/'run_m7.py',self.project/'session_osc.py',self.project/'m7'/'m7_max_bridge.py') if not p.is_file()]
        if missing:raise ValueError('缺少运行文件，请完整解压。'+', '.join(missing))
    def start(self,base_url,fixed_w=False):
        if type(fixed_w) is not bool:raise ValueError('fixed_w 必须为布尔值')
        with self.lock:
            self._available()
            state=self.service.status()
            conf=state.get('config') or {}
            atr=state.get('m7_atr_input') or {}
            if (not state.get('running') or not conf.get('m7_atr_input_enabled') or
                conf.get('osc_enabled') or conf.get('m7_shadow_routing_enabled') or conf.get('somno',{}).get('enabled')):
                raise ValueError('请先从当前页面开始静音采集，保持旧版发送通道关闭')
            if atr.get('calibration',{}).get('status')!='ready' or atr.get('signal_valid') is not True:
                raise ValueError('需要校准 ready 且当前信号有效')
            remaining=float(conf.get('duration_s',0))-float(state.get('elapsed_s',0))
            if remaining<=5:raise ValueError('会话即将结束')
            sid=state['id']
            return self._launch('live',sid,self.output_root/sid,['--phase-o-url',base_url],remaining,fixed_w)
    def test(self):
        with self.lock:
            self._available()
            if self.service.status().get('running'):raise ValueError('采集期间不能联调')
            # This synthetic stream is kept completely separate from participant data.
            return self._launch('test',None,self.output_root.parent/'max_checks'/uuid.uuid4().hex,
                                ['--demo','max-check'],15,False)
    def _launch(self,mode,sid,folder,source,duration,fixed_w):
        folder=folder.resolve()
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'stop.request').unlink(missing_ok=True)
        command=[str(self.python),'-B','run_m7.py',*source,'--realtime','--osc','--host','127.0.0.1',
                 '--port','9000','--duration',str(duration),'--output',str(folder)]
        if fixed_w:command.append('--fixed-w')
        log=(folder/'player.log').open('a',encoding='utf-8')
        import os
        env=os.environ.copy()
        env.pop('SS25_LSL_ORIGIN',None)
        if mode=='live' and self.service.lsl_origin_s is not None:env['SS25_LSL_ORIGIN']=str(self.service.lsl_origin_s)
        try:
            process=subprocess.Popen(command,cwd=self.project,env=env,stdin=subprocess.DEVNULL,stdout=log,
                    stderr=subprocess.STDOUT,start_new_session=sys.platform!='win32',
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform=='win32' else 0)
        except OSError as exc:
            log.close()
            raise ValueError('无法启动 OSC 发送器。'+str(exc)) from exc
        if mode=='test':
            from .record25 import Capture
            origin=time.monotonic()
            self.test_capture=Capture(folder,lambda:time.monotonic()-origin,kind='test')
        self.folder,self.log,self.process,self.last_pid=folder,log,process,process.pid
        self.fixed_w,self.mode,self.session_id=fixed_w,mode,sid
        self.message='15 秒合成输入联调' if mode=='test' else '四导实时输入' if not fixed_w else '固定 W 对照'
        time.sleep(.12)
        self._reap()
        if not self.process:raise ValueError('播放器启动失败，请查看 '+str(folder/'player.log'))
        return self.status()
    def stop(self):
        with self.lock:
            self._reap()
            if self.process:
                forced=False
                try:
                    (self.folder/'stop.request').touch()
                    self.process.wait(timeout=3)
                except (OSError,subprocess.TimeoutExpired):
                    forced=True
                    self.process.terminate()
                    try:self.process.wait(timeout=1.5)
                    except subprocess.TimeoutExpired:
                        self.process.kill()
                        self.process.wait(timeout=1)
                self._reap()
                if forced:self.message='发送器已强制停止，请关闭 Max 允许发声并检查日志'
            return self.status()
    def _watch(self):
        while not self._closed.wait(.35):
            with self.lock:
                self._reap()
                if not self.process:continue
                state=self.service.status()
                if ((self.mode=='live' and (not state.get('running') or self.session_id!=state.get('id')))
                 or (self.mode=='test' and state.get('running'))):self.stop()
    def close(self):
        self._closed.set()
        self.stop()
        self.watch.join(timeout=1)
