"""Board numbers and LSL *columns* are distinct. Never permute a direct stream twice."""
import re
import numpy as np
from .monitor import CHANNELS, power

def mapping(indices,source,four):
    prefix='LSL' if source=='lsl' else 'CH'
    return [dict(index_zero=i,number=i+1,source=source,port=f'{prefix}{i+1}',
                 electrode=CHANNELS[k] if four else None,stored_column=k+1) for k,i in enumerate(indices)]

def select_columns(info,indices,from_board,four):
    node=info.desc().child('channels').child('channel')
    labels=[]
    while not node.empty():
        labels.append(node.child_value('label').strip())
        node=node.next_sibling('channel')
    if info.nominal_srate()!=250:raise ValueError('当前模式要求 250 Hz 的脑电流')
    if len(labels)!=info.channel_count():raise ValueError('LSL 通道元数据与列数不一致')
    # BrainFlow has already selected rows in the requested order.
    if from_board:
        expected=[f'CH{i+1}' for i in indices]
        if labels!=expected:raise ValueError(f'直连通道顺序不一致，需要 {expected}，收到 {labels}')
        columns=list(range(len(indices)))
    else:
        columns=list(indices)
        if max(columns)>=len(labels):
            raise ValueError(f'外部 LSL 只有 {len(labels)} 列，请重新选择流内列号')
    chosen=[labels[i] for i in columns]
    if four:
        norm=[s.casefold() for s in chosen]
        if len(chosen)!=4 or len(set(norm))!=4:
            raise ValueError('四导需要 4 个不同的 LSL 通道标签')
        if norm!=[s.lower() for s in CHANNELS] and not all(re.fullmatch(r'ch[1-9][0-9]*',s) for s in norm):
            raise ValueError(f'所选顺序为 {chosen}。需为 Fp1、Fp2、C3、C4，或已核实的 CH 编号')
    return columns,chosen

def preview(eeg,labels,rail,now,stale):
    if eeg is None or not len(eeg.times):return {'status':'missing'}
    if now-eeg.times[-1]>stale:return {'status':'stale'}
    recent=eeg.values[-500:]
    stats=[dict(label=name,ptp=round(float(np.ptp(x)),2),std=round(float(x.std()),2))
           for name,x in zip(labels,recent.T)]
    return dict(power(eeg,rail,labels),metrics=stats)
