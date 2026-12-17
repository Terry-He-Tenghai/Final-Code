'use strict';
/* Simulated Max legacy JS callbacks only. Does not emulate MSP DSP or open UDP. */
const path=require("path"),assert=require("assert"),vm=require("vm"),fs=require("fs");
const dir=path.join(__dirname,"../SomnoSync_M7_Max_Interface");
const mix=JSON.parse(fs.readFileSync(path.join(dir,"SomnoSync_Audio_Engine.maxpat"))).patcher;
const connected=(from,i,to,j)=>mix.lines.some(({patchline:p})=>p.source[0]===from&&p.destination[0]===to&&p.source[1]===i&&p.destination[1]===j);
for(const [n,c] of [[0,'gate-left'],[1,'gate-right']]){
  assert(connected(c,0,'sync-wav',n));assert(connected(c,0,'obj-1045',n));
}
const names=mix.boxes.map(v=>v.box.id);assert.equal(new Set(names).size,names.length);
assert(connected('sync-wav',0,'sync-snap',0));
function script(f,fn,opt={}){
 let c={outlet:fn,arrayfromargs:a=>Array.from(a),Task:function(){this.repeat=()=>{}},...opt};
 vm.createContext(c);vm.runInContext(fs.readFileSync(path.join(dir,f),'utf8'),c);
 c.cmd=(m,...args)=>{c.messagename=m;c.anything(...args)};return c
}
let t=100000,out=[];
const r=script('somno_osc_session.js',(...a)=>out.push(a));
r.now=()=>t;
const msg=(n,...a)=>r.cmd('/somnosync/control/'+n,...a);
function hb(){msg('heartbeat',0)}
function note(){r.cmd('note',60,90,0,0,10)}
function count(){return out.filter(x=>x[1]==='note'&&x[3]>0).length}
r.cmd('arm',1); hb();msg('profile','W',1800,.9);note();assert.equal(count(),1);
msg('safe_hold','uncertain',.4,1);note();assert.equal(count(),1);
t+=500;r.tick();assert(r.fading);
msg('bed','N2',.5,600);msg('stop_melody','N2');assert(!r.authorized);
msg('confirm_bed','N2');msg('bed','N2',.5,600);note();
assert(r.authorized && r.mode==='DEEP' && r.bedGain===.5);assert.equal(count(),1);
t+=4000;r.tick();msg('confirm_bed','N2');note();assert(!r.authorized);
hb();msg('profile','N1',800,.5);note();assert.equal(count(),2);
r.cmd('arm',0);msg('confirm_bed','N2');msg('profile','W',1500,.6);note();assert(!r.authorized && count()===2);
const sid='s'+'e'.repeat(32),acks=[],write=[];
let rec, fileOK=true;
rec=script('ss_capture25.js',(n,...a)=>{
 if(n===0)write.push(a);
 if(n===1)acks.push(a);
 if(n===2){rec.sr25(48000);rec.dsp25(1);rec.pos25(501.5)}
},{patcher:{filepath:'C:/project/My Files/engine.maxpat'},File:function(f){this.isopen=fileOK&&f.endsWith('.permit');this.close=()=>{}}});
rec.now25=()=>t;
fileOK=false;rec.cmd('/ss25/start',sid,1);assert.equal(write.length,0);
fileOK=true;rec.cmd('/ss25/start',sid,2);t+=500;rec.cmd('/ss25/start',sid,3);
assert.equal(write.filter(a=>a[0]==='open').length,1);
assert.equal(acks.at(-1).length,15);assert.equal(acks.at(-1)[3],'position');assert.equal(acks.at(-1)[4],501.5);
rec.cmd('/ss25/stop',sid,4);assert.equal(acks.at(-1)[3],'closed');
t+=500;rec.cmd('/ss25/start',sid,5);assert.equal(write.length,4);
console.log('PASS Max routing and recorded clock messages, one-shot open, stop, lock, bounded hold, heartbeat and background-only recovery.');
