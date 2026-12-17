"""Stopped-session Delta reports. Derived copies only; never model inputs."""
import base64
import csv
import hashlib
import html
import json
from pathlib import Path
import threading
import sys
import zipfile

import numpy as np
from scipy import signal

PROJECT=str(Path(__file__).resolve().parents[2])
if PROJECT not in sys.path:sys.path.insert(0,PROJECT)

VERSION = 'delta-report-en-20261103'
FILES = ('delta.png', 'delta.csv', 'delta-epochs.csv', 'delta-report.html', 'delta-summary.json',
         'delta.wav', 'delta-envelope.wav', 'delta-wav.csv', 'delta-wav.json')
LOCK = threading.RLock()  # Also serializes Matplotlib rendering.
STAGES = ('W', 'N1', 'N2', 'N3', 'REM', 'UNKNOWN')


def derive(eeg, full_scale):
    """Filter each finite, non-railed contiguous run; do not fill any gap."""
    from offline_sleep.pipeline import _raw_epoch
    t, x, rate = eeg.times, eeg.values_uv, eeg.rate
    n = len(x)
    reason = np.full(n, '', dtype=object)
    reason[~np.isfinite(x)] = 'nonfinite'
    reason[np.isfinite(x)&(np.abs(x) >= .98*full_scale)] = 'near_rail'
    changes = np.flatnonzero(np.r_[True, np.diff(x) != 0, True])
    for a,b in zip(changes[:-1],changes[1:]):
        if b-a >= 2*rate: reason[a:b] = 'frozen'
    breaks = np.r_[True, np.diff(t) > 1.5/rate]
    valid = reason == ''
    wide, delta = np.full(n,np.nan), np.full(n,np.nan)
    edge = np.ones(n,dtype=bool)
    boundaries=np.flatnonzero(np.r_[True,(valid[1:]!=valid[:-1])|breaks[1:],True])
    for a,b in zip(boundaries[:-1],boundaries[1:]):
        if not valid[a]:continue
        if b-a < 12*rate:
            reason[a:b] = 'short_contiguous_run'
            continue
        centered = x[a:b]-np.median(x[a:b])
        for target,band in ((wide,(.5,30)),(delta,(.5,4))):
            sos = signal.butter(4,band,fs=rate,btype='bandpass',output='sos')
            target[a:b] = signal.sosfiltfilt(sos,centered)
        margin = round(5*rate)
        edge[a+margin:b-margin] = False
    epochs = []
    count = int((t[-1]-t[0]+1/rate+1e-7)//30)
    for e in range(count):
        start,end = float(t[0]+30*e),float(t[0]+30*(e+1))
        left,right = np.searchsorted(t,[start,end],side='left')
        tx,xx = t[left:right],x[left:right]
        grid_values,_,raw_error=_raw_epoch(eeg,start,full_scale)
        adequate = raw_error is None and not np.any(reason[left:right])
        row = {'start_s':start,'end_s':end,'samples':len(xx),'spectral_usable':bool(adequate),
               'raw_near_rail_samples':int(np.count_nonzero(np.abs(xx)>=.98*full_scale)),
               'filter_edge_samples':int(np.count_nonzero(edge[left:right])),
               'delta_power_uv2':None,'relative_delta_percent':None,'delta_rms_uv':None,'delta_ptp_uv':None}
        if adequate:
            freq,psd = signal.welch(grid_values,fs=rate,nperseg=round(4*rate),
                noverlap=round(2*rate),window='hann',detrend='constant',scaling='density',average='mean')
            def area(low,high):
                mask=(freq>low)&(freq<high)
                f=np.r_[low,freq[mask],high]
                p=np.r_[np.interp(low,freq,psd),psd[mask],np.interp(high,freq,psd)]
                return float(np.trapezoid(p,f))
            power,total=area(.5,4),area(.5,30)
            row.update(delta_power_uv2=power, relative_delta_percent=100*power/total if total>0 else None)
        d=delta[left:right]
        keep=np.isfinite(d)&~edge[left:right]
        if keep.any():
            row.update(delta_rms_uv=float(np.sqrt(np.mean(d[keep]**2))),delta_ptp_uv=float(np.ptp(d[keep])))
        row['delta_measured_samples']=int(np.count_nonzero(keep))
        epochs.append(row)
    return {'times':t,'raw':x,'wide':wide,'delta':delta,'edge':edge,'reason':reason,'epochs':epochs,
            'gap_before':np.r_[False,breaks[1:]],
            'timestamp_gaps':int(np.count_nonzero(breaks)-1)}


def plot_report(data, summary, output, start=None):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    t=data['times']
    if start is None:
        choices=[r for r in summary['epochs'] if r['spectral_usable'] and not r['filter_edge_samples']]
        start=choices[0]['start_s'] if choices else float(t[0])
    if np.isfinite(start) and 0<=start<t[0]:start=float(t[0])
    if not np.isfinite(start) or start<t[0]-1e-6 or start>t[-1]:
        raise ValueError(f'Preview start must be between {t[0]:.3f} and {t[-1]:.3f} session seconds')
    end=min(start+30,float(t[-1]))
    take=(t>=start)&(t<=end)
    fig=Figure(figsize=(11,12),layout='constrained')
    FigureCanvasAgg(fig)
    axes=fig.subplots(5,1)
    fig.suptitle(f"{summary['channel']} | Delta 0.5-4 Hz | derived offline report",fontsize=15)
    for ax,key,color,title in ((axes[0],'wide','#326d94','EEG 0.5-30 Hz'),(axes[1],'delta','#ba6635','Delta 0.5-4 Hz')):
        tx,yy=t[take],data[key][take]
        gaps=np.flatnonzero(np.diff(tx)>1.5/summary['sample_rate_hz'])+1
        ax.plot(np.insert(tx,gaps,np.nan),np.insert(yy,gaps,np.nan),color=color,lw=.7)
        ax.set(title=f'{title} | {start:.1f}-{end:.1f} session seconds',ylabel='uV',xlabel='Session time (s)')
        ax.grid(alpha=.2)
    epochs=summary['epochs'];centers=[(r['start_s']+r['end_s'])/120 for r in epochs]
    power=np.array([np.nan if r['delta_power_uv2'] is None else r['delta_power_uv2'] for r in epochs])
    ratio=[np.nan if r['relative_delta_percent'] is None else r['relative_delta_percent'] for r in epochs]
    axes[2].plot(centers,power,color='#ba6635',marker='.',ms=3,lw=.8)
    if np.any(power>0):axes[2].set_yscale('log')
    axes[2].set(title='Delta power per complete 30 s epoch | Welch on raw EEG',ylabel='uV squared',xlabel='Session time (min)')
    axes[3].plot(centers,ratio,color='#357b63',marker='.',ms=3,lw=.8)
    axes[3].set(title='Delta / total 0.5-30 Hz power | not sleep probability',ylabel='Percent',xlabel='Session time (min)',ylim=(0,100))
    records=summary['classifications']
    if records:
        for key,label,color,style in (('raw_stage','Raw model','#326d94','-'),('stable_stage','Stabilized display','#9a6b43','--')):
            xx=[];yy=[]
            for r in records:
                a,b=r['start_s']/60,r['end_s']/60
                stage=r.get(key) or r.get('stage') or 'UNKNOWN'
                value=STAGES.index(stage) if stage in STAGES else 5
                xx.extend((a,b,np.nan)); yy.extend((value,value,np.nan))
            axes[4].plot(xx,yy,style,color=color,lw=1.1,label=label)
        axes[4].legend(loc='upper right',fontsize=8)
    else:axes[4].text(.5,.5,'No saved model classification log',ha='center',transform=axes[4].transAxes)
    axes[4].set(title='Saved predictions | observations, not reference sleep labels',
        yticks=range(6),yticklabels=STAGES,ylim=(5.5,-.5),xlabel='Session time (min)')
    for ax in axes[2:]:ax.grid(alpha=.2)
    fig.savefig(output,dpi=150)
    fig.clear()


def build_report(recording, metadata, classifications, output, column=0):
    signals=[s for s in recording.signals.values() if s.kind=='eeg']
    if not 0<=column<len(signals):raise ValueError('Selected EEG column does not exist in saved recording')
    eeg=signals[column]
    full_scale=(metadata.get('config') or {}).get('raw_full_scale_uv',187500)
    if not np.isfinite(full_scale) or full_scale<=0:raise ValueError('Invalid saved full scale')
    data=derive(eeg,full_scale)
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    classes=[{k:r.get(k) for k in ('start_s','end_s','stage','raw_stage','stable_stage','stable_is_held','reason')}
             for r in classifications if isinstance(r.get('start_s'),(int,float)) and isinstance(r.get('end_s'),(int,float))]
    summary={'version':VERSION,'session_id':metadata.get('id'),'channel':eeg.name,'column':column,
        'sample_rate_hz':eeg.rate,'samples':len(eeg.times),'start_s':float(eeg.times[0]),'end_s':float(eeg.times[-1]),
        'band_hz':[.5,4],'comparison_band_hz':[.5,30],'filter':'scipy Butterworth order 4 per pass; forward-backward; native rate; per contiguous run',
        'filter_edge_s':5,'power_method':'Welch on raw EEG, 4 s Hann, 50% overlap, constant detrend, mean PSD',
        'spectral_clock':'Nominal EEG grid after clock correction; interpolate clock jitter only, never a missing sample',
        'relative_power_denominator_hz':[.5,30],'timestamp_gaps':data['timestamp_gaps'],
        'raw_modified':False,'used_for_model':False,'sleep_reference':False,'epochs':data['epochs'],
        'classifications':classes,'provenance':recording.provenance}
    with (output/'delta.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['receiver_session_s','raw_eeg_uv','eeg_05_30_uv','delta_05_4_uv','filter_edge','reason','timestamp_gap_before'])
        w.writerows(zip(data['times'],data['raw'],data['wide'],data['delta'],data['edge'],data['reason'],data['gap_before']))
    with (output/'delta-epochs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        fields=list(data['epochs'][0]) if data['epochs'] else ['start_s','end_s','spectral_usable','delta_power_uv2','relative_delta_percent']
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(data['epochs'])
    from .delta_control import write_wavs
    summary['wav'] = write_wavs(eeg, metadata, output)
    plot_report(data,summary,output/'delta.png')
    encoded=base64.b64encode((output/'delta.png').read_bytes()).decode()
    channel=html.escape(eeg.name)
    body=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>EEG and Delta report</title><style>body{{font:16px/1.8 system-ui,sans-serif;color:#20343e;max-width:1100px;margin:24px auto;padding:0 16px}}img{{width:100%}}code{{overflow-wrap:anywhere}}</style>
    <h1>{channel} · EEG and Delta report</h1><p>Delta band 0.5–4 Hz, native sample rate {eeg.rate:g} Hz. Preview: one 30-second epoch. Power trends cover the full recording.</p>
    <p>Plots use offline bidirectional filtering on separate continuous runs. Missing, frozen and near-rail samples remain blank. Five-second filter edges are marked at either end. These derived copies do not replace raw data or model inputs.</p>
    <p>Relative Delta power = power in 0.5–4 Hz / power in 0.5–30 Hz. It is not an N3 probability. Motion, eye movements and other artifacts may increase Delta. Breathing sounds are not model inputs.</p>
    <img src="data:image/png;base64,{encoded}" alt="EEG, Delta waveforms, whole-session power trends and saved stage records">
    <p>CSV timestamps use receiver session seconds; filtered values are uV, power is uV², and relative_delta_percent is %. Power estimation maps normal clock jitter onto the declared rate grid without filling real sample gaps. Raw and stabilized stages are shown as saved; missing stage records are not invented.</p>
    <p>The ZIP includes delta.wav (causal FLOAT signal, 1 WAV unit = 1000 uV, native rate, no gap-time compression), delta-envelope.wav (candidate 0.2–1 envelope), and delta-wav.csv/json (time, validity mask and scaling). Warm-up, restarts and invalid samples are zero with a mask. Signal WAV and offline plots use different filter directions. These are subaudio/control tracks; record audible Max output separately. controls.csv records the actual source-timestamp-to-control age. This excludes filter phase and fixed ADC/transport/acoustic delay and does not establish phase lock.</p>
    <p>Method references: <a href="https://yasa-sleep.org/generated/yasa.bandpower.html">YASA band and power definitions</a>; <a href="https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html">SciPy bidirectional filtering</a>. </p></html>'''
    (output/'delta-report.html').write_text(body,encoding='utf8')
    # Completion marker is written last. Incomplete reports are regenerated.
    (output/'delta-summary.json').write_text(json.dumps(summary,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
    return summary


def ensure_report(directory,column=None):
    from offline_sleep.io import read_session
    directory=Path(directory)
    metadata=json.loads((directory/'session.json').read_text(encoding='utf8'))
    if metadata.get('running'):raise ValueError('Stop and save before generating Delta report')
    if column is None:column=(metadata.get('config') or {}).get('online_eeg_column',0)
    raw=directory/'raw.jsonl';log=directory/'classifications.jsonl'
    signature=[VERSION,column,(directory/'session.json').read_text(encoding='utf8'),
               raw.stat().st_size,raw.stat().st_mtime_ns]
    if log.exists():signature.extend((log.stat().st_size,log.stat().st_mtime_ns))
    key=hashlib.sha256(json.dumps(signature).encode()).hexdigest()[:20]
    cache=directory/'analysis'/'delta'/f'column-{column}-{key}'
    with LOCK:
        if not all((cache/f).is_file() for f in FILES):
            recording=read_session(directory)
            records=[json.loads(s) for s in log.read_text(encoding='utf8').splitlines()] if log.exists() else []
            build_report(recording,metadata,records,cache,column)
        return cache,json.loads((cache/'delta-summary.json').read_text(encoding='utf8'))


def preview(cache,summary,output,start):
    values=np.loadtxt(Path(cache)/'delta.csv',delimiter=',',skiprows=1,usecols=(0,2,3),encoding='utf-8-sig',ndmin=2)
    with LOCK:
        plot_report({'times':values[:,0],'wide':values[:,1],'delta':values[:,2]},summary,output,start)


def export_delta(directory,kind,*,column=None,start=None):
    import shutil,tempfile
    cache,summary=ensure_report(directory,column)
    handle=tempfile.NamedTemporaryFile(prefix='delta-export-',suffix=Path(kind).suffix,delete=False)
    output=Path(handle.name);handle.close()
    try:
        if kind=='delta-report.zip':
            with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as z:
                for name in FILES:z.write(cache/name,name)
        elif kind=='delta.png' and start is not None:preview(cache,summary,output,start)
        elif kind in FILES:shutil.copyfile(cache/kind,output)
        else:raise ValueError('Unsupported Delta export')
        return output
    except BaseException:
        output.unlink(missing_ok=True);raise
