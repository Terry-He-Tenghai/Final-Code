'use strict';
// UI numbers are 1-based. Positions are always listed in model order.
const roles=['Fp1','Fp2','C3','C4'];
const isTest=()=>value('engine')==='channel_test';
const isLSL=()=>value('source')==='lsl';
const portCount=()=>isLSL()?16:+value('board');
const port=num=>(isLSL()?'LSL':'CH')+num;
const portLabel=num=>isLSL()?'第 '+num+' 列':'CH'+num;
const inputsBySource={};
let restored=null, previousMode='', durations={channel_test:'60',boundary4:'2700',yasa_rolling:'2700'};
function selection(){
  return inputsBySource[value('source')]??={four:[1,2,3,4],free:[]};
}
function numbers(){
  if(isFour())return [...el('plugs').querySelectorAll('select')].map(s=>+s.value);
  return [...el('picks').querySelectorAll('input:checked')].map(s=>+s.value);
}
function mapIsValid(){
  if(!isFour()&&!isTest())return true;
  const a=numbers();
  return a.length>0&&(!isFour()||a.length===4)&&a.every(n=>n>=1&&n<=portCount())&&new Set(a).size===a.length;
}
function sameMapping(s){
  if(!s?.id)return true;
  if(s.config?.classification_engine!==value('engine'))return false;
  if(!isFour()&&!isTest())return true;
  return (s.config?.eeg_indices||[]).join(',')===value('eegindices') &&
    (!s.channel_settings||s.channel_settings.source==='external'||s.channel_settings.source===value('source'));
}
function auditBlank(){
  el('active-model').textContent='已更改设置，等待新一轮采集';
  el('why').textContent=el('leads').textContent='';
  for (const id of ['calibration','signal','feature'])el(id).textContent='—';
}
function checkRoutes(){
  el('verified').checked=false;
  if (isFour()||isTest()){
    const a=numbers(),ok=mapIsValid(),four=isFour();
    selection()[four?'four':'free']=a;
    el('eegindices').value=ok?a.map(n=>n-1).join(','):'';
    el('position').value=four?roles.join(','):a.map(port).join(',');
    el('maincolumn').value='0';
    for(const s of el('plugs').querySelectorAll('select')){
      s.setAttribute('aria-invalid',String(four&&(!+s.value||a.filter(n=>n===+s.value).length>1)));
    }
    el('choice').classList.toggle('err',!ok);
    el('choice').textContent=ok?('已选 '+a.length+' 路　'+a.map((n,i)=>(four?roles[i]+' → ':'')+portLabel(n)).join('　')):
      !a.length?'请先勾选至少一路。':a.includes(0)?'所选编号超出当前板卡范围，请重新指定。':'同一个输入不能分配给两个电极，请修改重复项。';
  }
  if(state&&!sameMapping(state))renderVisualization(null);
  renderPlayer();
}
function buildPorts(){
  const data=selection();
  const n=portCount();
  el('route-title').textContent=isFour()?'为四个电极指定输入':'勾选要测试的'+(isLSL()?'数据列':'通道');
  el('helpPort').textContent=(isLSL()?'按 LSL 流内列号选择，支持 1–16 列的流，只选实际存在的列。':'按采集板上的 CH 编号选择，无需减 1。')+
    (isFour()?(isLSL()?'所选标签须依次为 Fp1、Fp2、C3、C4 或已核实的 CH 编号。':'四个输入可以不连续，须与实际电极对应。'):'可选 1–'+n+' 路，按编号从小到大保存。仅测试信号，不分期、不播放音乐。');
  el('plugs').hidden=!isFour();
  el('picks').hidden=!isTest();
  el('resetPorts').hidden=!isFour();
  for(const id of ['pickAll','pickNone'])el(id).hidden=!isTest();
  el('plugs').replaceChildren();el('picks').replaceChildren();
  if(isFour())roles.forEach((role,i)=>{
    const l=document.createElement('label'),s=document.createElement('select');
    l.textContent=role;s.id='port'+role;s.add(new Option('请选择',''));
    for(let j=1;j<=n;j++)s.add(new Option(portLabel(j),String(j)));
    s.value=data.four[i]&&data.four[i]<=n?String(data.four[i]):'';
    s.onchange=checkRoutes;l.append(s);el('plugs').append(l);
  });
  if(isTest())for(let j=1;j<=n;j++){
    const l=document.createElement('label'),cb=document.createElement('input');
    cb.type='checkbox';cb.id='pick'+j;cb.value=String(j);cb.checked=data.free.includes(j);
    cb.onchange=checkRoutes;l.append(cb,portLabel(j));el('picks').append(l);
  }
  checkRoutes();
}
function initChannels(){
  for(const btn of el('modebar').querySelectorAll('button'))btn.onclick=()=>{
    if(btn.dataset.mode===value('engine'))return;
    el('engine').value=btn.dataset.mode;setEngine();Live4.render(null,null,null);
  };
  for(const k of ['board','source'])el(k).onchange=()=>{updateInputs();buildPorts()};
  for(const k of ['boardip','reference','eegstream','eegindices','position'])el(k).oninput=()=>el('verified').checked=false;
  el('resetPorts').onclick=()=>{selection().four=[1,2,3,4];buildPorts()};
  for(const k of ['pickAll','pickNone'])el(k).onclick=()=>{
    el('picks').querySelectorAll('input').forEach(c=>c.checked=k==='pickAll');checkRoutes();
  };
}
function setEngine(){
  const mode=value('engine'),four=isFour(),test=isTest(),mapped=four||test;
  if(previousMode)durations[previousMode]=value('duration');
  previousMode=mode;
  el('duration').min=test?60:181;el('duration').max=four?3600:10800;
  el('duration').value=durations[mode]||2700;
  el('durtext').textContent=test?'测试时长（秒，可提前停止）':'采集时长（秒，含 180 秒校准）';
  for(const btn of el('modebar').querySelectorAll('button'))btn.setAttribute('aria-pressed',String(mode===btn.dataset.mode));
  el('routing').hidden=!mapped;
  for(const id of ['eegindices','position','maincolumn']){
    el(id).parentElement.hidden=mapped;el(id).readOnly=mapped;
  }
  if(!mapped){el('eegindices').value='0,2';el('position').value='';el('maincolumn').value='0'}
  el('reference').readOnly=four;el('reference').value=mapped?'REF (SRB2)':'';
  el('eog').parentElement.hidden=mapped;el('eog').checked=false;
  el('fixed-w').parentElement.hidden=test;
  el('n1review').parentElement.hidden=!four;
  if(test){el('fixed-w').checked=false;fixedW=false;}
  el('map4').hidden=el('mapinfo').hidden=!four;
  el('testPanel').hidden=!test;
  el('runTitle').textContent=test?'2. 信号测试与保存':'2. 脑电采集与校准';
  el('start').textContent=test?'开始通道测试':'开始静音采集';
  for(const k of ['resultTable','music-section','calNote'])el(k).hidden=test;
  for(const k of ['signal','calibration','feature'])el(k).parentElement.hidden=test;
  el('active-model').parentElement.hidden=test;
  el('instruction').textContent=test?'测试时只记录所选信号。':'确认硬件后再开始采集。';
  updateInputs();buildPorts();
}
function restoreRouting(s){
  restored=s.id;const c=s.config,o=s.channel_settings;
  if(!o||!['boundary4','channel_test'].includes(c.classification_engine)){
    if(value('engine')!==c.classification_engine){el('engine').value=c.classification_engine;setEngine()}
    return;
  }
  el('engine').value=c.classification_engine;
  if(['brainflow','lsl'].includes(o.source))el('source').value=o.source;
  el('board').value=String(o.board_channels);
  selection()[isTest()?'free':'four']=c.eeg_indices.map(i=>i+1);
  setEngine();el('duration').value=c.duration_s;el('participant').value=c.participant;
  el('reference').value=c.eeg_reference;el('boardip').value=o.board_ip||'';
  el('eegstream').value=o.stream;el('verified').checked=!!s.running;
}
function renderSignals(view){
  const d=view?.test_signals||{},g=el('signalGrid');
  g.replaceChildren();
  const notes={missing:'等待所选通道的数据。',stale:'数据中断，等待恢复。',collecting:'正在积累连续 10 秒数据。',gap:'最近 10 秒有采样间断，等待更新。',ok:'最近 10 秒频谱 · 0.5–30 Hz · 各图独立缩放'};
  el('spectrumNote').textContent=(view?.error||notes[d.status]||'采集后显示所选通道的波形和频谱。')+(d.metrics?'　峰峰值取最近 2 秒，单位 µV。':'');
  for(const [i,metric] of (d.metrics||[]).entries()){
    const r=d.rows?.[i],item=document.createElement('div'),title=document.createElement('strong'),txt=document.createElement('p');
    title.textContent=metric.label+'　'+(r?.qc==='ok'?'主峰 '+r.peak_hz.toFixed(1)+' Hz':({flat:'信号平直',near_rail:'接近量程',invalid:'数据无效'}[r?.qc]||''));
    txt.textContent='峰峰值 '+metric.ptp.toFixed(2)+' µV';item.append(title,txt);
    if(r?.db?.length){
      const cv=document.createElement('canvas'),ctx=cv.getContext('2d');cv.width=360;cv.height=99;
      const lo=Math.min(...r.db),hi=Math.max(...r.db);
      ctx.fillStyle='#516864';ctx.font='14px system-ui';
      for(const hz of [.5,10,20,30]){
        const x=12+324*(hz-.5)/29.5;ctx.fillText(hz===30?'30 Hz':hz,x-8,95);
        ctx.fillRect(x,4,0.6,75);
      }
      ctx.beginPath();ctx.strokeStyle='#116355';ctx.lineWidth=1.6;
      r.db.forEach((db,j)=>ctx.lineTo(12+j*324/(r.db.length-1),5+70*(hi-db)/Math.max(1,hi-lo)));ctx.stroke();item.append(cv);
    }
    g.append(item);
  }
}
