"""Unchanged M7 OSC wire format. Supervise the sender and keep a local dispatch log."""
import os
import time
import json
import threading
import queue
from pathlib import Path
from m7.m7_max_bridge import MaxOSCBridge


class SessionOSC(MaxOSCBridge):
    def __init__(self,host,port,folder):
        super().__init__(host,port)
        self.folder=Path(folder)
        self.folder.mkdir(parents=True,exist_ok=True)
        self.resume=(self.folder/'audio_runs.jsonl').exists()
        self.stop_flag=self.folder/'stop.request'
        self.next_check=0.
        self.lsl_time=lambda:None
        if os.environ.get('SS25_LSL_ORIGIN'):
            import pylsl
            origin=float(os.environ['SS25_LSL_ORIGIN'])
            self.lsl_time=lambda:pylsl.local_clock()-origin
        self.start=time.monotonic()
        self.log=(self.folder/'osc_sent.jsonl').open('a',encoding='utf-8')
        self.q=queue.SimpleQueue()
        self.error=None
        self.worker=threading.Thread(target=self._write,daemon=True,name='osc-log')
        self.worker.start()
    def send(self,address,args):
        size=super().send(address,args)
        self.q.put((time.time(),round(time.monotonic()-self.start,6),address,list(args),size,self.lsl_time()))
        return size
    def _write(self):
        try:
            with self.log as f:
                while True:
                    v=self.q.get()
                    if v is None:break
                    when,elapsed,path,args,n,ts=v
                    f.write(json.dumps(dict(pid=os.getpid(),unix=when,session_s=ts,t=elapsed,address=path,args=args,bytes=n),
                                       ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
                    if path in ('/somnosync/control/heartbeat','/somnosync/transport/stop','/somnosync/phrase/commit'):f.flush()
        except Exception as e:self.error=str(e)
    def check_stop(self):
        now=time.monotonic()
        if now>=self.next_check:
            self.next_check=now+.04
            if self.stop_flag.is_file():raise KeyboardInterrupt
            if self.error:raise OSError('OSC log unavailable: '+self.error)
    def close(self):
        self.q.put(None)
        self.worker.join(2)
        super().close()
        if self.error or self.worker.is_alive():raise OSError(self.error or 'OSC log close timeout')
