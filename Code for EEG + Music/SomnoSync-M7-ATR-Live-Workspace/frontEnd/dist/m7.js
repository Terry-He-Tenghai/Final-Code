'use strict';
const el = id => document.getElementById(id);
const value = id => el(id).value.trim();
const integers = id => value(id).split(',').map(part => {
  if (!/^\d+$/.test(part.trim())) throw Error('通道序号必须是从 0 开始的整数，以逗号分隔');
  return Number(part);
});
let musicCut = null;
let busy = false;
const isFour = () => value('engine') === 'boundary4';
function qcText(r) {
  if (r?.channel_qc) return Object.entries(r.channel_qc).map(([k,v])=>k+' '+(v==='ok'?'✓':v)).join('  ·  ');
  return r?.reason || '—';
}
function audit(s) {
  const c=s.classification||{}, r=c.last_result||{}, a=s.m7_atr_input||{};
  const four=s.config?.classification_engine==='boundary4';
  const used=r.engine==='boundary4' && r.quality?.accepted_for_model === true;
  el('active-model').textContent=!s.id?'等待采集 · 启动后显示实际模型':!four?'旧模式 · 单导 YASA':
    (used?'四导已推理':'四导已配置，等待有效窗口')+' · '+(r.model_version||s.stage_model||'boundary4');
  el('leads').textContent=four && r.channels ? '最近窗口　'+qcText(r) : '';
  const cutoff=Number.isFinite(musicCut)?musicCut.toFixed(2):null;
  const conf=Number.isFinite(a.confidence)?a.confidence.toFixed(3):'—';
  const note=!s.running?'会话未运行':r.error?r.error:r.preview_only?'基线预览，正式分期尚未开始':!c.valid?
      (c.status==='online_warming'?'预热中，连续采集约 60 秒后首次分期':c.status||'等待四路数据'):
    r.stability_reason==='n2_wait_evidence'?'N2 证据不足，等待复核，不插入 N1':c.raw_stage!==c.stage?'等待连续窗口确认，暂不产生新旋律':
    a.calibration?.status!=='ready'?'等待 180 秒基线通过质控':!a.signal_valid?'连续信号未通过检查':
    cutoff && a.confidence<musicCut?(a.preset_candidate?'低置信 N1，仅符合预制候选条件，实际模式见下方':'低于动态门槛，保持保护'):
    fixedW?'已选固定 W 对照':'已送入 M7 输入，实际出声还取决于Max 接收、允许发声和 DSP';
  el('why').textContent=s.id?
    (r.preview_only?'预览 ':'原始 ')+(c.raw_stage||'—')+'　/　稳定 '+(c.stage||'—')+'　/　五分类对原始标签的支持度 '+(r.stage5_support?.toFixed(3)??'—')+'　/　播放器可信度 '+conf+(cutoff?'（门槛 '+cutoff+'）':'')+'　·　'+note:
    '首个窗口约在 60 秒后完成，此后每 30 秒更新。';
  el('exports').hidden=!!s.running || !s.id;
  if (!el('exports').hidden) {
    const url='/api/sleep-protocol/sessions/'+encodeURIComponent(s.id)+'/download/';
    const test=s.config?.classification_engine==='channel_test';
    el('lastSession').textContent='上次记录 · '+(s.config?.participant||'')+' '+(test?'信号测试':'分期');
    el('csv').hidden=test;
    el('eegcsv').href=url+'eeg.csv';
    el('allfiles').textContent=test?'下载完整记录 ZIP（含通道表）':s.mix?.sync?.valid?'下载完整记录 ZIP（含 WAV 与同步索引）':'下载完整记录 ZIP（查看录音状态）';
    el('csv').href=url+'classifications.csv'; el('allfiles').href=url+'session.zip';
  }
}
let compatible = false;
let polling = false;
let state = null;
let player = null, lastWasTest=false;
let fixedW = false;
const modeKey = id => `somnosync-m7-fixed-w:${id}`;
function savedMode(id) {
  try { return sessionStorage.getItem(modeKey(id)); }
  catch { return null; }
}
function saveMode(id, enabled) {
  try { sessionStorage.setItem(modeKey(id), enabled ? '1' : '0'); }
  catch { /* Private browsing may disable storage; keep the in-memory selection. */ }
}

const base = location.origin;
el('baseurl').textContent = base;
el('pageurl').textContent = location.href;
function message(error) { el('error').textContent = error instanceof Error ? error.message : String(error); }
async function api(path, body) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), path==='/start'||path.endsWith('/stop')?30000:9000);
  try {
    const response = await fetch('/api/sleep-protocol' + path, {
      signal: controller.signal, cache: 'no-store',
      ...(body === undefined ? {} : {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)
      })
    });
    const data = await response.json().catch(() => null);
    if (!response.ok || data === null) {
      throw Error(typeof data?.detail === 'string' ? data.detail :
        data?.detail ? JSON.stringify(data.detail) : `${path} · HTTP ${response.status}`);
    }
    return data;
  } finally { clearTimeout(timer); }
}

function renderVisualization(view) {
  const matches=sameMapping(state);
  if (!matches) view=null;
  Live4.render(view,player,matches?state:null);
  if (isTest()) renderSignals(view);
  const canvas = el('wave');
  const ctx = canvas.getContext('2d');
  const times = view?.wave?.timestamps_s || [];
  const samples = view?.wave?.samples_uv || [];
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  el('wave-info').textContent = view?.error || '等待脑电数据。';
  if (times.length > 1 && samples.length === times.length) {
    const channels = samples[0].length;
    canvas.height=Math.max(240,channels*64);
    const lane = canvas.height / channels;
    const left = 103, width = canvas.width - left - 8;
    for (let ch = 0; ch < channels; ch++) {
      const values = samples.map(row => row[ch]);
      const lo = Math.min(...values), hi = Math.max(...values);
      const center = (lo + hi) / 2, span = Math.max(1, hi - lo);
      const y0 = (ch + 0.5) * lane;
      ctx.strokeStyle = '#dce7e3';
      ctx.beginPath(); ctx.moveTo(left, y0); ctx.lineTo(left + width, y0); ctx.stroke();
      ctx.fillStyle = '#243437';
      const mapping=view.channel_map?.[ch];
      ctx.font='bold 14px system-ui';
      ctx.fillText(mapping ? [mapping.electrode,mapping.port].filter(Boolean).join(' · ') : '列 '+(ch+1),4,y0,95);
      ctx.strokeStyle = ch % 2 ? '#97612e' : '#20675d';
      ctx.beginPath();
      for (let i = 0; i < times.length; i++) {
        const x = left + width * (times[i] - times[0]) / (times.at(-1) - times[0]);
        const y = y0 - (values[i] - center) / span * lane * 0.8;
        if (i === 0 || times[i] - times[i - 1] > 1.5 / view.wave.sample_rate_hz) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    el('wave-info').textContent = (view.test_signals?.status==='stale'?'信号中断，显示最后收到的数据 · ':'')+`${times[0].toFixed(1)}–${times.at(-1).toFixed(1)} 秒 · ${channels} 通道 · ${view.wave.sample_rate_hz} Hz · 按通道自动缩放${view.running ? '' : ' · 已停止，显示末段'}`;
  }
  const rows=view?.aux_rows||[];
  const added=rows.filter(r=>r.m7_stage==='N1'&&r.stage!=='N1');
  el('auxN1').textContent=(view?.aux_error||('辅助 N1 '+rows.filter(r=>r.m7_stage==='N1').length+' 窗，新增 '+added.length+' 窗。最近 20 窗'))+'\n结束秒 | YASA → 辅助 | 辅助分 | 过渡分 | 状态\n'+rows.slice(-20).reverse().map(r=>[r.end_s.toFixed(1),r.stage+' → '+r.m7_stage,r.m7_n1_score?.toFixed(3),r.m7_transition_score?.toFixed(3),r.m7_transition_status||r.m7_reason].join(' | ')).join('\n');
  el('saveN1').disabled=!rows.length;
  el('saveN1').onclick=()=>{
    const keys=Object.keys(rows[0]);
    const csv=[keys,...rows.map(r=>keys.map(k=>r[k]))].map(row=>row.map(x=>'"'+String(x??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
    const link=document.createElement('a');link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));link.download=view.session_id+'-m7_n1.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),5000);
  };
  const epochs = view?.epochs || [];
  const counts = new Map();
  for (const epoch of epochs.filter(e=>!e.preview_only)) counts.set(epoch.stage, (counts.get(epoch.stage) || 0) + 1);
  el('epoch-info').textContent = view?.error || (epochs.length ?
    `${epochs.length} 个窗口（含校准预览），正式原始分期 ${Array.from(counts, ([stage, n]) => `${stage || 'UNKNOWN'} ${n}`).join(' · ')}` :
    '等待首个分期窗口。');
  el('epochs').replaceChildren(...epochs.slice(-20).reverse().map(epoch => {
    const row = document.createElement('tr');
    for (const value of [
      Number.isFinite(epoch.end_s) ? epoch.end_s.toFixed(1) : '—',
      epoch.preview_only?'预览 '+epoch.stage:epoch.stage || 'UNKNOWN',
      (epoch.stable_stage || 'UNKNOWN') + (epoch.stable_is_held ? '（沿用）' : ''),
      Number.isFinite(epoch.probabilities?.N1) ? epoch.probabilities.N1.toFixed(3) : '—',
      Number.isFinite(epoch.n1_score) ? epoch.n1_score.toFixed(3)+' / '+epoch.n1_cut.toFixed(3) : '—',
      qcText(epoch)
    ]) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.appendChild(cell);
    }
    return row;
  }));
}
function updateInputs() {
  const lsl = value('source') === 'lsl';
  document.querySelectorAll('.board-field').forEach(node => { node.hidden = lsl; });
  document.querySelectorAll('.lsl-field').forEach(node => { node.hidden = !lsl; });
  el('eog-fields').hidden = !el('eog').checked;
  el('eogreference').required = el('eog').checked;
}
function requestBody() {
  if (!mapIsValid()) throw Error('请核对通道选择');
  if (!el('settings').reportValidity() || !el('verified').checked) throw Error('先确认真实硬件接线和必填信息');
  const eog = el('eog').checked;
  const eeg = integers('eegindices');
  if (!eeg.length || Number(value('maincolumn')) >= eeg.length) throw Error('分期 EEG 通道必须存在于已选 EEG 通道中');
  return {
    participant: value('participant'), period: 1, sequence: '', mode: 'live', source: value('source'),
    input_profile: eog ? 'eeg_eog' : 'eeg_only', classification_engine: value('engine'),
    duration_s: Number(value('duration')), condition: 'baseline', osc_enabled: false,
    somno: {enabled: false}, m6_profile_routing_enabled: false,
    m7_shadow_routing_enabled: false, m7_atr_input_enabled: !isTest(),
    board_ip: value('boardip'), board_channels: portCount(),
    eeg_indices: eeg, eog_indices: eog ? integers('eogindices') : [],
    online_eeg_column: Number(value('maincolumn')),
    eeg_position: value('position'), eeg_reference: value('reference'),
    eog_reference: eog ? value('eogreference') : '', wiring_verified: true,
    lsl_streams: eog ? {eeg: value('eegstream'), eog: value('eogstream')} : {eeg: value('eegstream')}
  };
}
function render(s) {
  state = s;
  const running = s.running === true;
  if (s.id && s.config && s.id!==restored && (running || restored===null)) restoreRouting(s);
  audit(s);
  if (running && s.id && player?.session_id !== s.id) {
    const saved = savedMode(s.id);
    if (saved !== null) fixedW = saved === '1';
    el('fixed-w').checked = fixedW;
  }
  if (running && player?.session_id === s.id) {
    fixedW = player.fixed_w === true;
    el('fixed-w').checked = fixedW;
  }
  el('settings').querySelectorAll('input,select,button').forEach(input => { input.disabled = running || busy; });
  el('start').disabled = busy || running || !compatible;
  el('stop').disabled = busy || !running;
  const m7 = s.m7_atr_input || {};
  const calibration = m7.calibration || {};
  const elapsed = Number(s.elapsed_s || 0);
  el('session').textContent = running ? `采集中 · ${elapsed.toFixed(0)} 秒` : s.end_reason ? `已停止 · ${s.end_reason}` : '未开始';
  el('calibration').textContent = calibration.status || '未开始';
  el('signal').textContent = m7.signal_valid === true ? '有效' : running ? '待确认 / 不可用' : '未验证';
  el('feature').textContent = `${m7.stage || s.classification?.stage || s.stage || 'UNKNOWN'} / ${Number.isFinite(m7.log_alpha_theta) ? m7.log_alpha_theta.toFixed(3) : '—'}`;
  el('instruction').textContent = !running ? (s.end_reason ? `采集已结束：${s.end_reason}` : '确认硬件后再开始采集。') : elapsed < 60 ? '现在请睁眼，保持安静。' : elapsed < 180 ? '现在请闭眼，保持安静。' : calibration.status === 'ready' ? (s.config?.classification_engine==='boundary4'?'校准就绪。需要听音乐时，确认信号有效后手动启动播放器。':'校准就绪。信号有效后手动启动播放器。') : '校准尚未就绪；检查电极接触及原始状态。';
  if (!running && s.id && s.id===restored && el('verified').dataset.session===s.id){
    el('verified').checked=false; delete el('verified').dataset.session;
  }
  if (running) el('verified').dataset.session=s.id;
  if (isTest()) el('instruction').textContent=running?'正在记录所选通道。随时可停止并保存。':s.end_reason?'上次采集已结束，可下载数据或重新选择通道。':'确认接线后开始。测试期间不分期、不播放音乐。';
  else if(!sameMapping(s)) auditBlank();
  el('evidence').textContent = JSON.stringify({m7_atr_input: m7, stream_health: s.stream_health, classification: s.classification, adapter_error: s.adapter_error, runtime_error: s.runtime_error}, null, 2);
  if (s.adapter_error || s.runtime_error) message(JSON.stringify(s.adapter_error || s.runtime_error));
  renderPlayer();
}
function renderPlayer() {
  const running = player?.running === true;
  const sameSession = player?.session_id && player.session_id === state?.id;
  if (state?.running && sameSession && player?.running) {
    fixedW = player.fixed_w === true;
    el('fixed-w').checked = fixedW;
  }
  const testing=running&&player?.mode==='test';
  el('rec25').disabled=el('preset25').disabled=!!state?.running||busy||running;
  if(state?.running){el('preset25').checked=!!state.allow_return_preset;el('rec25').checked=!!state.mix;}
  const tst=player?.mix_test;
  el('wavtest').hidden=!tst?.sync?.frames;
  const showTest=tst&&!state?.running&&(testing||!state?.mix||lastWasTest);
  const z=showTest?tst:state?.mix, ss=z?.sync;
  const names={connecting:'正在联系 Max',no_reply:'未收到 Max 回传，检查新版 Engine 和 UDP 9012/9013',no_dsp:'请开启 DSP',stalled:'录音时钟停滞，请检查 DSP 和存储空间',recording:'录音中',no_permit:'无法访问本机录音目录，请用同一解压目录的 Max 补丁',opening:'正在打开 WAV',saved:'已保存并通过时钟检查',unverified:'未通过同步检查，请先查看原因',exists:'文件已存在',busy:'录音器正忙',closed:'录音提前中断',disk_error:'存储失败'};
  el('mix25').textContent=z?(showTest?'联调 · ':'本场 · ')+(names[z.state]||z.state)+(ss?.issue?' · '+ss.issue:'')+
    (ss?.valid?' · '+ss.sample_rate+' Hz · '+ss.wav_seconds.toFixed(1)+' 秒 · 拟合残差 P95 '+ss.residual_p95_ms.toFixed(1)+' ms':'')+
    (showTest&&ss?.test_peak!=null?(ss.digital_silence?'　警告　测试 WAV 全为静音，核查允许发声和 Receiver。':('　测试 WAV 峰值 '+(20*Math.log10(ss.test_peak)).toFixed(1)+' dBFS'+(ss.test_peak>=1?'　请检查输出电平':''))):''):
    state?.running?'本场没有启动 Max 录音':'先进行 15 秒联调，确认录音、音量和接收状态。';
  const peak=z?.peak>0?(20*Math.log10(z.peak)).toFixed(1)+' dBFS':'静音';
  el('meter25').textContent=z?.state==='recording'?z.seconds.toFixed(1)+' s　'+z.rate+' Hz　峰值 '+peak+'　'+
    (z.armed<0?'未收到 Receiver 状态':!z.armed?'未勾选允许发声':!z.hb?'等待播放器心跳':z.fade?'淡出／静音':z.hold?'保护保持':!z.auth?'等待播放配置':z.receiver==='DEEP'?'仅背景声':'已放行 '+z.stage+' 音符'):'';
  const r25=state?.classification?.last_result,rail=state?.rail_alert;
  const line=r25?.line50_uv?.map((a,i)=>['Fp1','Fp2','C3','C4'][i]+' '+a.toFixed(1)).join(' / ');
  el('qc25').textContent=[rail?'量程饱和 '+rail.count+' 包，最近 '+rail.end_s.toFixed(1)+' 秒':'',line?'上个有效窗 50 Hz 附近 RMS（µV）　'+line:'',r25?.line50_alert?.length?'检查工频干扰　'+r25.line50_alert.join('、'):''].filter(Boolean).join('　');

  el('fixed-w').disabled = Boolean(state?.running);
  el('start').disabled = busy || !compatible || !!state?.running || running || !mapIsValid();
  el('maxlink').hidden=isTest()&&!testing;
  el('testosc').disabled = isTest() || busy || !compatible || running || !player || !!state?.running;
  el('teststop').disabled = busy || !testing;
  const last=player?.last_send;
  const recent=last&&last.age_s<=3.0;
  let tx=!player?'发送状态未知':running?
      (recent?(testing?'测试发包中':'实时发包中'):(last?'近期无新发包':'等待首个数据包')):
      (last?'发送已结束':'尚未发送');
  el('txstate').textContent=tx;
  el('txinfo').textContent=running&&last?
    '最近一次发包距今 '+last.age_s.toFixed(1)+' 秒' : player?.message||'等待状态';
  el('streamNote').textContent=running?tx+'　·　OSC → 127.0.0.1:9000':'';
  const ready = state?.running === true && state.m7_atr_input?.calibration?.status === 'ready' && state.m7_atr_input?.signal_valid === true;
  el('play').disabled = busy || !compatible || !ready || running || !player;
  el('mute').disabled = busy || !running || testing;
  el('player').textContent = player ? `${running ? '播放器运行中' : '播放器未运行'} · ${player.fixed_w ? 'Control W · ' : ''}${player.message}` : '正在检查播放器…';
  const input = state?.m7_atr_input || {};
  el('music-readiness').textContent = testing?'正在发送模拟输入。联调结束后即可开始静音采集。':!state?.running ? '采集未运行。' : !ready ? '等待校准 ready 和有效信号；音乐保持静音。' :
    !player?.running ? '未启动音乐，点击启动 M7 音乐，录音不会自动启动播放器。' :
    input.confidence<musicCut ? '低于动态门槛，查看实时保护或预制状态。' :
    fixedW ? `Control W：EEG 继续采集与安全监测；有效信号时播放原始 W。` :
    !['W', 'N1'].includes(input.stage) ? `当前 ${input.stage || 'UNKNOWN'}：M7 不生成新旋律。` :
    `当前 ${input.stage}。有效信号将在乐句边界用于生成旋律。`;
}
async function refresh() {
  if (polling) return;
  polling = true;
  try {
    if (!compatible) {
      const caps = await api('/capabilities').catch(()=>null);
      compatible = Boolean(caps?.m7_atr_input && caps?.boundary4?.monitor_version===25 && caps?.m7_atr_input?.renderer==='original-max-osc' && caps?.boundary4?.map_id==="baseline80_floor225");
      musicCut=caps?.boundary4?.music_threshold;
      el('engine').querySelector('option[value="yasa_rolling"]').disabled=!caps?.boundary4?.legacy_installed;
    }
    const status = await api('/status');
    render(status);
    el('server').textContent = compatible ? `EEG4 v2.5 Max 监测后端已连接 · ${base}` : '当前页面需要 EEG4 v2.5 Max，请关闭旧服务并从新文件夹重新启动。';
    await Promise.all([
      api('/m7/player').then(playback => { player = playback; renderPlayer(); }).catch(error => {
        player = null; renderPlayer(); el('player').textContent = `播放器状态不可用 · ${error.message}`;
      })
    ]);
    await api('/m7/visualization').then(view => {
        if (view.session_id === status.id || (!view.session_id && !status.id)) renderVisualization(view);
      }).catch(error => renderVisualization({error: `波形与分期列表不可用 · ${error.message}`}))
  } catch (error) {
    compatible = false;
    el('start').disabled = true;
    el('play').disabled = true;
    el('testosc').disabled=true;el('txstate').textContent='与后端断开';el('txinfo').textContent='请在 Max 取消允许发声';
    renderVisualization({error: '后端未连接。'});
    el('server').textContent = '本机后端断开；请检查启动服务的终端是否仍在运行。';
    message(error);
  } finally { polling = false; }
}
el('engine').addEventListener('change',()=>{setEngine();Live4.render(null,null,null);});
initChannels();
el('eog').addEventListener('change', updateInputs);
el('fixed-w').addEventListener('change', () => { fixedW = el('fixed-w').checked; });
async function maxTest(starting){
  if(busy||!compatible||(starting&&(player?.running||state?.running)))return;
  busy=true;
  el('linkError').textContent='';
  renderPlayer();
  try{
    lastWasTest=true; player=starting?await api('/m7/player/test',{source:'synthetic'}):await api('/m7/player/stop',{});
    renderPlayer();
  }catch(e){el('linkError').textContent=e.message}
  finally{busy=false;await refresh()}
}
el('testosc').onclick=()=>maxTest(true);
el('teststop').onclick=()=>maxTest(false);
el('start').addEventListener('click', async () => {
  if (busy || !compatible) return;
  busy = true; el('error').textContent = ''; el('start').disabled = true;
  try {
    const req=requestBody();
    req.online_options={m7_n1_assist:el('assistN1').checked,m7_transition:el('assistN1').checked&&el('transN1').checked}; req.record_mix=isFour()&&el('rec25').checked; req.allow_return_preset=isFour()&&el('preset25').checked;
    el('settings').querySelectorAll('input,select,button').forEach(n=>n.disabled=true);
    const started = await api('/start', req);
    lastWasTest=false; if (started.id) saveMode(started.id, fixedW);
    render(started);
  }
  catch (error) { message(error); }
  finally { busy = false; await refresh(); }
});
el('stop').addEventListener('click', async () => {
  if (busy) return;
  busy = true; el('stop').disabled = true;
  try { render(await api('/stop', {})); }
  catch (error) { message(error); }
  finally { busy = false; await refresh(); }
});
el('play').addEventListener('click', async () => {
  if (busy || !compatible || player?.running || !state?.running || state.m7_atr_input?.calibration?.status !== 'ready' || state.m7_atr_input?.signal_valid !== true) return;
  busy = true; el('error').textContent = ''; renderPlayer();
  try {
    player = await api('/m7/player/start', {fixed_w: fixedW});
    if(!player.running || player.engine!=='original-max-osc')throw Error('播放器未启动，请查看日志');
    renderPlayer();
  }
  catch (error) { message(error); }
  finally { busy = false; await refresh(); }
});
el('mute').addEventListener('click', async () => {
  if (busy || !player?.running) return;
  busy = true; el('error').textContent = ''; renderPlayer();
  try { player = await api('/m7/player/stop', {}); renderPlayer(); }
  catch (error) { message(error); }
  finally { busy = false; await refresh(); }
});
setEngine();
refresh();
setInterval(refresh, 1000);
