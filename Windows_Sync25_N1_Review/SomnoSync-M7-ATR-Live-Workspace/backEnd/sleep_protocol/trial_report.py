"""Session summary for the 0.80 pilot. The comparison is computed after recording stops."""
import csv,json,math,io
import numpy as np
from .monitor import GAIN,SHIFT,normalized,mapped,logit,FLOOR_Z
REF_B=logit(.35+.55*.85)
REF_K=(logit(.35)-REF_B)/FLOOR_Z
def earlier(v):
    if not 0<v<1:raise ValueError('arousal cannot be inverted')
    z=(logit(v)-SHIFT)/GAIN
    return 1/(1+math.exp(-REF_K*z-REF_B))
def pair(q):
    if q.get('map_id')!='baseline80_floor225' or q.get('mode')!='DYNAMIC' or q.get('source')!='smoothed_arousal':
        return None
    a=q.get('history') or []
    if not a:raise ValueError('empty control history')
    u=float(q['u'])
    if not math.isfinite(u) or abs(normalized(sum(a)/len(a))-u)>1e-8:raise ValueError('wrong mapping')
    return u,normalized(sum(earlier(v) for v in a)/len(a))
def parse(p):
    if not p.is_file() or p.is_symlink():return []
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def metrics(name,values):
    n=len(values)
    low=sum(v<=1e-10 for v in values)
    high=sum(v>=1-1e-10 for v in values)
    span=float(np.quantile(values,.95)-np.quantile(values,.05))
    return f'{name}　{n} 个点　触底 {low}　触顶 {high}　合计 {(low+high)/n:.2%}　跨度 {span:.3f}'
def attach(archive,folder,meta,controller):
    prev=parse(folder/'monitor_2s.csv')
    alarms=parse(folder/'rhythm_30s.csv')
    points=[float(q['u_preview']) for q in prev if q.get('u_preview')]
    a=meta.get('m7_atr_input') or {}
    cal=a.get('calibration',{}).get('status','未完成')
    result=[];errors=fixed=skips=total=0;seen=set()
    if controller.is_file() and not controller.is_symlink():
        for line in controller.read_text(encoding='utf8',errors='replace').splitlines():
            total+=1
            try:
                q=json.loads(line)
                if q.get('source')=='fixed_w_endpoint':fixed+=1
                p=pair(q)
                if p is None:continue
                key=q['pid'],q['feature_end_s']
                if key in seen:skips+=1;continue
                seen.add(key)
                result.append([q['session_s'],q['feature_end_s'],q['stage'],q['pid'],len(q['history']),*p])
            except (KeyError,TypeError,ValueError,OverflowError,AttributeError):errors+=1
    lines=['SomnoSync  EEG4 v2.5 Max  /  本次四导试验',f'记录方式　{meta.get("config",{}).get("mode","未知")}　会话　{folder.name}',
           '通道顺序　'+'　'.join((r.get('electrode') or 'EEG')+' → '+r['port'] for r in meta.get('channel_map',[])),
           f'校准状态　{cal}　采集结束原因　{meta.get("end_reason") or "请看 session.json"}',
           '自适应设定　基线 u=0.80　触底 z=−2.25　平滑 20 秒　分期与控制分开记录',
           f'1.3 Hz 持续报警　{sum(q.get("streak")=="2" for q in alarms)} 段　可判读窗 {sum(q.get("status") in ("clear","candidate","alert") for q in alarms)} 个',
           '报警只提示可疑共同节律。没有可判读窗时，零段不代表信号正常。','',
           '一　平滑预览（无需启动音乐）',
           metrics('0.80 预览',[*points]) if points else '未得到有效预览。请核对校准和 Fp1 信号。',
           '','二　播放器动态控制（同一输入离线比较）',
           f'回传 {total} 条　固定 W {fixed} 条　重复特征 {skips} 条　不可复算 {errors} 条']
    if result:
        lines += [metrics('0.80 实际控制',[q[-2] for q in result]),metrics('0.85 离线回算',[q[-1] for q in result]),
                  '0.85 仅在导出时按同一批有效输入计算，未用来发声。逐点数值见 u_compare.csv。']
    elif not total:lines+=['没有播放器回传。仅静音采集时属于预期情况。若已启动播放器，请核查日志。']
    else:lines+=['没有可比较的动态输入。检查固定 W、分期、置信度、信号质量与播放器状态。']
    lines+=['','每个播放器进程只统计每个特征时刻的首条可复算动态回传。固定 W、保护和停止旋律不计入。','跨度取第 95 百分位与第 5 百分位之差。时点少时请以原始日志为准。','音源沿用原版。发送日志仅表示本机发包。请结合 Max 回传和实录 WAV 核查声音。同一段输入的比较仅用于工程复核，不能据此比较实际听感、睡眠效果或分期准确率。']
    mix=meta.get('mix') or {}
    clock=mix.get('sync') or {}
    lines+=['','三　Max 最终混音与时钟',f'录音　{mix.get("state","未启用")}　同步通过　{clock.get("valid",False)}　{clock.get("issue","")}',
        '若通过，使用 max_mix.wav 与 eeg_audio_index.csv。时间为同机软件估计，不含实际扬声器传播或听者延迟。']
    archive.writestr(folder.name+'/trial_summary.txt',('\r\n'.join(lines)+'\r\n').encode('utf-8-sig'))
    out=io.StringIO(newline='')
    w=csv.writer(out);w.writerow(['session_s','feature_end_s','model_stage','player_pid','n_smoothed','u80_controller','u85_offline']);w.writerows(result)
    archive.writestr(folder.name+'/u_compare.csv',out.getvalue().encode('utf-8-sig'))
def self_test():
    for z,x,y in [(0.,.8,.85),(-2.25,0.,0.),(4.,1.,1.)]:
        row=dict(map_id='baseline80_floor225',mode='DYNAMIC',source='smoothed_arousal',u=x,history=[mapped(z)]*11)
        a,b=pair(row)
        assert abs(a-x)<1e-9 and abs(b-y)<1e-9
        assert pair(row|{'source':'fixed_w_endpoint'}) is None
        assert pair(row|{'mode':'SAFE'}) is None
