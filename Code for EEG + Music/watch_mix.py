"""Read-only live preview of the trailing stereo WAV. Never controls either device."""
import os, time, csv, sys, json, struct
from urllib.request import build_opener,ProxyHandler
from pathlib import Path
from analyze_sync import ROOT, SESS, measure,np
import re
client=build_opener(ProxyHandler({}))
def current():
    with client.open('http://127.0.0.1:8012/api/sleep-protocol/status',timeout=1.5) as r:return json.load(r)
def decode_header(f):
    f.seek(0);h=f.read(12)
    if h[:4] not in (b'RIFF',b'RF64') or h[8:]!=b'WAVE':raise ValueError('等待 WAVE 头')
    fmt=None
    while f.tell()<1048576:
        h=f.read(8)
        if len(h)<8:break
        key,n=struct.unpack('<4sI',h)
        if key==b'data' and fmt:return (*fmt,f.tell())
        if n>1048576:break
        b=f.read(n+n%2)
        if len(b)<n:break
        if key==b'fmt ' and len(b)>=16:
            code,ch,sr,_,align,bits=struct.unpack('<HHIIHH',b[:16])
            if code==65534 and len(b)>=40:code=struct.unpack_from('<H',b,24)[0]
            if ch!=2 or not 8000<=sr<=192000 or align!=2*(bits//8) or (code,bits) not in ((3,32),(1,16),(1,24),(1,32)):
                raise ValueError('请检查 Max 立体声 WAV 编码')
            fmt=(code,sr,align,bits)
    raise ValueError('等待 Max 写入 WAV 头')
def recent_windows(wav,anchors,last):
    # Use only a short trailing set of fast round trips. The final fit uses every good anchor.
    with anchors.open('rb') as h:
        head=h.readline().decode('utf8').strip()
        h.seek(0,2)
        if h.tell()>12288:h.seek(-12288,2);h.readline()
        else:h.seek(0);h.readline()
        text=h.read().decode('utf8',errors='ignore').strip()
    a=[]
    for r in csv.DictReader([head]+text.splitlines()):
        try:
            if float(r['rtt_ms'])<=60 and float(r['elapsed_ms'])>0:
                a.append([float(r['session_s']),float(r['elapsed_ms'])/1000,float(r['rate_hz'])])
        except (ValueError,TypeError,KeyError):pass
    if len(a)<4:raise ValueError('等待 4 个有效时钟锚点')
    v=np.array(a[-18:]);t=v[:,0];x=v[:,1]
    if np.any(np.diff(x)<=0) or max(np.diff(t))>3 or np.ptp(t-x)>.09:raise ValueError('时钟变化过大，暂停实时估计')
    off=float(np.median(t-x))
    with wav.open('rb') as f:
        code,sr,align,bits,origin=decode_header(f)
        if not np.all(v[:,2]==sr):raise ValueError('实际采样率与回传时钟不一致')
        count=(os.fstat(f.fileno()).st_size-origin)//align
        b=2*int(min(x[-1]+off,count/sr+off)//2)
        if b<=last or b-2<off:return None
        i=round((b-2-off)*sr)
        f.seek(origin+i*align)
        block=f.read(2*sr*align)
    if len(block)!=2*sr*align:return None
    if code==3:y=np.frombuffer(block,'<f4')
    elif bits==24:
        v=np.frombuffer(block,'u1').astype(np.int32).reshape(-1,3)
        u=v[:,0]+(v[:,1]<<8)+(v[:,2]<<16);y=((u^8388608)-8388608)/8388608.
    else:y=np.frombuffer(block,'<i'+str(bits//8)).astype(np.float64)/(2**(bits-1))
    return b,sr,i,y.reshape(-1,2)
def main():
    lib=None
    if '--librosa' in sys.argv:
        import librosa as lib
        measure(np.ones((4800,2))*.01,48000,lib)
    print('实时预览　',('librosa '+lib.__version__ if lib else 'SciPy'),'　请先启动四导采集。关闭此窗口不影响采集。')
    sid=None;last=0;warn=''
    while True:
        try:
            s=current()
            if sid and (not s.get('running') or s.get('id')!=sid):break
            if not s.get('running'):raise ValueError('等待四导采集')
            if not re.fullmatch('[0-9a-f]{32}',s.get('id','')):raise ValueError('无有效会话')
            sid=s['id']
            if s.get('mix',{}).get('state')!='recording':raise ValueError('请检查录音与 DSP 状态')
            wav=ROOT/'SomnoSync_M7_Max_Interface'/('ss25_s'+sid+'.wav')
            read=recent_windows(wav,SESS/sid/'max_anchors.csv',last)
            if read:
                b,sr,i,y=read
                result={'session_start_s':b-2,'session_end_s':b,'sample_start_est':i,'sr':sr,'engine':'librosa' if lib else 'scipy',**measure(y,sr,lib)}
                path=ROOT/'Analysis'/(sid+'_live.csv');path.parent.mkdir(exist_ok=True)
                new=not path.exists()
                with path.open('a',newline='',encoding='utf-8-sig') as f:
                    w=csv.DictWriter(f,fieldnames=list(result))
                    if new:w.writeheader()
                    w.writerow(result)
                print('%4d–%4d s   RMS %s dBFS   频谱质心 %s Hz'%(b-2,b,round(result['rms_dbfs'],1) if result['rms'] else '静音',round(result['centroid_hz'],1) if result['centroid_hz']!='' else '—'),flush=True)
                last=b;warn=''
        except PermissionError:
            print('当前 Max 或系统锁定了正在写入的 WAV。录音不受影响，停止保存后运行 05_Analyze.cmd。');return
        except (OSError,ValueError) as e:
            if warn!=str(e):print('等待更新　',str(e),flush=True);warn=str(e)
        time.sleep(.65)
    print('预览结束。运行 05_Analyze.cmd 生成最终对齐数据。')
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:pass
