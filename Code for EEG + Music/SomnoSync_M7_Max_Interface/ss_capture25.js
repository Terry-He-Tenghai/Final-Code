/* Stereo post-gate recording only. No adc~, no microphone, no synthesis.
 * All commands are idempotent. Local Python must create a one-time permit.
 */
autowatch=0; inlets=1; outlets=4;
var active="",finished="",seq=-1,at=0,rateHz=0,powerOn=0,peak=0,armFlag=0,hb=0,auth=0,fade=0,hold=0;
var modeName="IDLE",stageName="UNKNOWN",stateAt=0,timer=null,busyStart=0;
var capturePatch=this.patcher,folder="";
function updateFolder(){folder=String(capturePatch.filepath||"").replace(/\\/g,"/").replace(/[^/]*$/,"");}
function now25(){return new Date().getTime();}
function ssstate(a,b,c,d,m,s,h){
    armFlag=+a;hb=+b;auth=+c;fade=+d;modeName=String(m);stageName=String(s);hold=+h;stateAt=now25();
}
function peak25(v){if(isFinite(v))peak=Math.max(peak,Math.abs(v));}
function sr25(v){rateHz=+v;}
function dsp25(v){powerOn=+v;if(!powerOn && active)finish("dsp_off");}
function permitted(s){
    if(!folder || !/^s[a-f0-9]{32}$/.test(s))return false;
    var f=new File(folder+"ss25_"+s+".permit","read");
    var ok=f.isopen;
    if(ok)f.close();
    return ok;
}
function tell(id,n,what,ms){
    var fresh=(now25()-stateAt<1500);
    outlet(1,"/ss25/ack",id,+n,what,+ms,+rateHz,+powerOn,peak,
           fresh?armFlag:-1,fresh?hb:0,fresh?auth:0,fresh?fade:0,fresh?hold:0,
           fresh?modeName:"NO_RX",fresh?stageName:"UNKNOWN");
    peak=0;
}
function finish(reason){
    if(!active)return;
    outlet(0,0);
    finished=active; active=""; busyStart=0;
    outlet(3,"set","CLOSED_"+reason);
}
function idle25(){if(active && now25()-at>5000)finish("watchdog");}
function loadbang(){
    if(timer){timer.cancel();timer.freepeer();}
    timer=new Task(idle25,this);timer.interval=500;timer.repeat();
    outlet(2,"bang");outlet(3,"set","SYNC_READY");
}
function notifydeleted(){if(active)finish("close");if(timer){timer.cancel();timer.freepeer();}}
function anything(){
    var addr=messagename,a=arrayfromargs(arguments);
    if(addr!=="/ss25/stop" && addr!=="/ss25/ping" && addr!=="/ss25/start")return;
    var id=String(a[0]),n=Number(a[1]);
    if(!/^s[a-f0-9]{32}$/.test(id) || !isFinite(n) || n<0 || n%1!==0)return;
    if(addr==="/ss25/stop"){
        if(id===active)finish("stop");
        if(id===finished)tell(id,n,"closed",-1);
        return;
    }
    if(id===finished){tell(id,n,"closed",-1);return;}
    if(!active && addr==="/ss25/start"){
        outlet(2,"bang");
        if(!powerOn || rateHz<8000){tell(id,n,"no_dsp",-1);return;}
        updateFolder();
        if(!permitted(id)){tell(id,n,"no_permit",-1);return;}
        var path=folder+"ss25_"+id+".wav";
        var test=new File(path,"read");if(test.isopen){test.close();tell(id,n,"exists",-1);return;}
        active=id;seq=-1;at=now25();busyStart=at;
        outlet(0,"samptype","float32");
        outlet(0,"open",path,"wave");
        outlet(0,1);
        outlet(3,"set","REC_"+id.substr(1,8));
    }
    if(active!==id){tell(id,n,active?"busy":"idle",-1);return;}
    if(n<=seq)return;
    at=now25();seq=n;
    if(at-busyStart<150){tell(id,n,"opening",-1);return;}
    outlet(2,"bang");
}
function pos25(ms){
    if(active && seq>=0 && now25()-busyStart>=150 && isFinite(ms))tell(active,seq,"position",ms);
}
