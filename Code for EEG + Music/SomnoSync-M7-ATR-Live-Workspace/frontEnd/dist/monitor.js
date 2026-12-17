'use strict';
window.Live4 = (() => {
  const E=id=>document.getElementById(id), put=(id,v)=>{if(E(id).textContent!==String(v))E(id).textContent=v;};
  const valid=Number.isFinite, fmt=(n,d=3)=>valid(n)?n.toFixed(d):'—', perc=n=>valid(n)?(100*n).toFixed(1)+'%':'—';
  const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');
  const colors=['#006d65','#176693','#58449d','#a1552c'];
  let range=120, band=30, saved=null;
  const channels=['Fp1','Fp2','C3','C4'];
  E('sgrid').innerHTML=channels.map((ch,i)=>'<article><div class="row4"><strong style="color:'+colors[i]+'">'+ch+' · CH'+(i+1)+'</strong><small id="peak'+i+'"></small></div><canvas id="sp'+i+'" role="img" aria-label="'+ch+' 功率谱"></canvas></article>').join('');
  function setup(k,cb){
    const node=E(k);
    node.onclick=ev=>{
      const t=ev.target.closest('button');if(!t)return;
      node.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(t===b)));
      cb(+t.dataset.val);if(saved)render(...saved);
    };
  }
  setup('span4',v=>{range=v}); setup('band4',v=>{band=v});
  function chart(id,start,end,min,max,xt,yt,series,opts={}) {
    const cv=E(id),w=cv.clientWidth,h=cv.clientHeight;
    if(!w||!h)return;
    const dpr=Math.min(2.5,devicePixelRatio||1);
    cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr);
    const ctx=cv.getContext('2d');ctx.scale(dpr,dpr);
    const L=36,R=w-22,T=12,B=h-(opts.noX?10:25);
    const x=v=>L+(R-L)*(v-start)/(end-start);
    const y=v=>B-(B-T)*(v-min)/(max-min);
    function line(x1,y1,x2,y2,col,wide=1){
      ctx.strokeStyle=col;ctx.lineWidth=wide;ctx.beginPath();ctx.moveTo(x1,y1);ctx.lineTo(x2,y2);ctx.stroke();
    }
    ctx.font='11px system-ui';ctx.textAlign='right';ctx.fillStyle='#53696e';
    if(opts.spectrum){
      ctx.fillStyle='#ffebd1';ctx.fillRect(x(1.1),T,Math.max(3,x(1.5)-x(1.1)),B-T);
      line(x(1.3),T,x(1.3),B,'#eaac5f');ctx.fillStyle='#53696e';
    }
    for(const t of yt){
      line(L,y(t),R,y(t),t===0?'#b0c5cb':'#e3ecec');
      ctx.fillText(t,L-6,y(t)+4);
    }
    ctx.textAlign='center';
    for(const t of xt){
      line(x(t),T,x(t),B,'#e7efef');
      if(!opts.noX)ctx.fillText(opts.spectrum?String(t):time(t),x(t),h-6);
    }
    if(valid(opts.ref)){
      ctx.setLineDash([4,4]);line(L,y(opts.ref),R,y(opts.ref),'#9066b9');ctx.setLineDash([]);
    }
    ctx.save();ctx.beginPath();ctx.rect(L-2,T-3,R-L+5,B-T+6);ctx.clip();
    let count=0;
    for(const [pts,c,dots] of series) {
      ctx.strokeStyle=c;ctx.lineWidth=opts.spectrum?1.55:2.25;ctx.lineJoin='round';
      ctx.setLineDash(dots?[6,4]:[]);ctx.beginPath();let prev=null,sites=[];
      for(const [i,v,key] of pts){
        if(!valid(i)||!valid(v)){prev=null;continue}
        if(i<start||i>end)continue;
        if(!prev||i-prev[0]>3.15||key!==prev[1])ctx.moveTo(x(i),y(v));else ctx.lineTo(x(i),y(v));
        prev=[i,key];sites.push([i,v]);count++;
      }
      ctx.stroke();ctx.setLineDash([]);ctx.fillStyle=c;
      if(!opts.spectrum)sites.forEach(([i,v],n)=>{
        ctx.beginPath();ctx.arc(x(i),y(v),n===sites.length-1?3.3:1.5,0,2*Math.PI);ctx.fill()
      });
    }
    ctx.restore();
    if(!count){ctx.fillStyle='#506971';ctx.font='13px system-ui';ctx.fillText(opts.empty||'等待合格数据',(L+R)/2,(T+B)/2+4)}
  }
  function render(view,player,state){
    saved=[view,player,state];
    const four=state?.config?.classification_engine?state.config.classification_engine==='boundary4':E('engine').value==='boundary4';
    E('live4').hidden=!four;E('rhfloat').hidden=!(four&&view?.running===true&&!view?.error&&view?.monitor?.alert?.status==='alert');
    if(!four)return;
    const error=!!view?.error, m=view?.monitor||{},now=view?.elapsed_s||0, run=view?.running===true&&!error;
    const paused=!!view?.session_id&&!run, s=m.spectrum||{}, r=m.alert||{};
    const pts=m.points||[], vals=m.player||[], t=pts.at(-1), status=error?'offline':r.status||'collecting';
    const p=player?.running&&player.session_id===view?.session_id&&run?player:null;
    const active=p?vals.filter(q=>q.pid===p.pid):[], last=active.at(-1);
    const current=run&&t&&now-t.session_s<=3.1&&valid(state?.m7_atr_input?.arousal);
    const recent=last&&now-last.session_s>=-1&&now-last.session_s<=3.1;
    const usable=state?.m7_atr_input?.signal_valid===true;
    const modes={
      collecting:['等待分期窗','连续采集约 60 秒后开始判读。仅在连续两窗符合条件时报警。'],
      unavailable:['当前无法判读','检查四路信号和最近窗口质控。中断后从第一窗重新计数。'],
      candidate:['候选 · 1 窗','发现一次共同节律，等待下一个合格分期窗。'],
      clear:['本窗未触发','本窗没有同时满足共同节律的全部条件。'],
      alert:['持续节律 · 静音报警','请记录时刻，核对枕头压迫、线束牵拉及参考电极接触。分期和音乐继续按原规则运行。'],
      offline:['监测中断','无法获取当前数据，请检查后端连接。'],
      error:['检测暂不可用','请检查监测日志。']
    };
    const info=modes[status]||modes.unavailable;
    E('rhname').parentElement.parentElement.dataset.status=paused?'stopped':status;
    put('rhname',(paused?'历史末窗　':'')+'1.3 Hz　'+info[0]);
    put('rhcount','本场 '+(m.alarm_count||0)+' 段报警 · '+(m.alarm_windows||0)+' 个报警窗');
    put('rhmsg',paused?'采集已结束，以下为最后一次回传。':info[1]);
    put('rhd',valid(r.peak3)?time(r.start_s)+'–'+time(r.end_s)+'　C3 '+fmt(r.peak3,1)+' Hz / '+perc(r.power3)+'　C4 '+fmt(r.peak4,1)+' Hz / '+perc(r.power4)+'　相关系数 '+fmt(r.r,2)+'　连续 '+r.streak+' 窗':'');
    if(run&&status==='alert'){
      E('rhfloat').hidden=false;put('rhfloat','1.3 Hz 共同节律持续出现 · 连续 '+r.streak+' 窗　查看详情');
    }
    put('alarmlog',m.recent?.length?'最近报警开始时刻（分:秒）　'+m.recent.map(time).join('　'):'本场暂无报警记录。');
    put('monfail',m.error?'监测记录异常　'+m.error:error?'实时数据未更新，当前数值不可用。':'');
    const cal=state?.m7_atr_input?.calibration?.status;
    const hint=error?'监测已中断':paused?'历史曲线':!run?'等待开始采集':cal==='insufficient_clean_baseline'?'闭眼合格数据不足，请检查接触与基线':cal!=='ready'?'基线采集中，需 180 秒':!current?'等待有效 Fp1 信号':'闭眼基线已就绪';
    put('atrhint',hint+'　·　Fp1 每约 2 秒更新　·　横轴为采集时间（分:秒）');
    put('z4',fmt(current?t.z:null,2));put('a4',fmt(current?t.A:null));put('u4',fmt(current?t.u_preview:null));
    put('pu4',fmt(recent&&usable?last.u:null));
    const route=!p?'静音预览。播放器尚未启动，橙色虚线展示连续控制趋势。':!usable?'当前输入无效，等待分期与信号恢复。':!recent?'等待播放器回传，超过 3 秒的数值不再显示。':
      last.mode==='BED_HOLD'?'低置信保护 · 最多 30 秒仅保留背景，不计为新分期。':last.mode==='PRESET'?'低置信保护 · 最多 30 秒 N1 预制乐句，不计为动态控制。':last.mode==='SAFE'?'保护 · '+last.reason+'，不输出动态 u。':last.mode==='STOP_MELODY'?'当前分期停止生成新旋律。':
      p.fixed_w?'固定 W 对照，播放器 u 保持为 1。':'播放器已回传动态 u，乐句边界应用。';
    put('routestate',error?'监测暂不可用。':paused?'已停止。曲线仅供回看。':route);
    const end=Math.max(range,Math.ceil(now)),start=end-range;
    const ticks=E('zline').clientWidth<520?3:6;
    const xt=Array.from({length:ticks+1},(_,i)=>start+range*i/ticks);
    const visible=pts.filter(q=>q.session_s>=start);
    const extent=Math.max(3,Math.ceil(Math.max(0,...visible.map(q=>Math.abs(q.z||0)))));
    const series=k=>visible.map(q=>[q.session_s,q[k]]);
    const empty=cal==='ready'?'等待质量合格的特征':'等待闭眼基线';
    chart('zline',start,end,-extent,extent,xt,[-extent,0,extent],[[series('z'),'#7655a0']],{ref:-2.25,noX:true,empty});
    chart('auline',start,end,0,1,xt,[0,.5,1],[[series('A'),'#067565'],[series('u_preview'),'#ab6915',true],[vals.map(q=>[q.session_s,q.u,q.pid]),'#1a58aa']],{empty});
    const good=s.status==='ok'&&s.rows?.length===4;
    put('spectime',(good?'最近 10 秒 · 截至 '+time(s.end_s):error?'连接中断':s.status==='missing'?'信号中断，等待恢复':'等待连续 10 秒四导数据')+'　·　0.1 Hz 频率间隔　·　主峰取 0.5–30 Hz');
    const spectral=channels.map((c,i)=>good&&s.rows[i]?.qc==='ok'?s.rows[i].db.slice(0,band*10-4).map((v,j)=>[(j+5)/10,v]):[]);
    const levels=spectral.flat().map(x=>x[1]);
    const top=levels.length?Math.max(10,Math.ceil((Math.max(...levels)+1)/10)*10):30;
    const bot=top-80;
    channels.forEach((c,i)=>{
      const q=good?s.rows[i]:null,desc=({near_rail:'接近量程',flat:'信号平直',invalid:'数据异常'})[q?.qc];
      put('peak'+i,desc||((q?'主峰 '+fmt(q.peak_hz,1)+' Hz':'等待数据')));
      chart('sp'+i,.5,band,bot,top,band===4?[.5,1.3,2,3,4]:[.5,5,10,15,20,25,30],
        [bot,bot+20,bot+40,bot+60,top],[[spectral[i],colors[i]]],{spectrum:true,empty:desc||'等待连续信号'});
    })
  }
  window.addEventListener('resize',()=>{if(saved)render(...saved)});
  return {render};
})();
