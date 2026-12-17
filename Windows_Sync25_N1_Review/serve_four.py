"""Dedicated entry point. Do not start a second copy over the original backend."""
import os, sys, socket, webbrowser, threading
from pathlib import Path
here=Path(__file__).resolve().parent
work=here/'SomnoSync-M7-ATR-Live-Workspace'/'backEnd'
sys.path.insert(0,str(work))
os.chdir(work)
os.environ['EEG_M7_PLAYER_PYTHON']=sys.executable
os.environ['EEG_M7_PLAYER_PROJECT']=str(here/'SomnoSync_M7_Live_ATR'/'M6_music_project')
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'

def run():
    import uvicorn
    from sleep_protocol.standalone import app
    from sleep_protocol.boundary4.live import Models,VERSION
    Models()
    address=('127.0.0.1',8012)
    url='http://127.0.0.1:8012/m7.html?v=25'
    with socket.socket() as client:
        if client.connect_ex(address)==0:
            # Reopen an existing v2.5 local service without restarting its acquisition.
            import json,urllib.request
            try:
                probe=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with probe.open('http://127.0.0.1:8012/api/sleep-protocol/capabilities',timeout=3) as r:
                    version=json.load(r)['boundary4']['monitor_version']
            except Exception:
                version=None
            if version==25:
                print('Existing EEG4 v2.5 service. Reopening '+url,flush=True)
                webbrowser.open(url)
                return
            raise SystemExit('Port 8012 is already used by another service.')
    print('EEG4 v2.5 Max OSC / u=0.80 / floor=-2.25',VERSION,'\n'+url+'\nKeep this window open. Stop and save in the browser first.',flush=True)
    server=uvicorn.Server(uvicorn.Config(app,host=address[0],port=address[1],access_log=False,timeout_graceful_shutdown=2))
    def browser():
        import time
        for _ in range(200):
            if server.started:
                webbrowser.open(url)
                return
            time.sleep(.1)
    threading.Thread(target=browser,daemon=True).start()
    try:
        server.run()
    except KeyboardInterrupt:
        print('EEG4 server stopped.')
if __name__=='__main__':run()
