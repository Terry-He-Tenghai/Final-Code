"""Replay Phase-O-shaped classifier records through the M6 router adapter.

This is classifier-record replay, not raw EEG/LSL replay and not a YASA re-run.
"""
import json
from pathlib import Path
from .m6_music import M6ProfileRouter

def run_replay(records, boundary_times, output_path, heartbeat_times=None):
    router=M6ProfileRouter(output_path)
    events=[]
    timeline=[]
    for t in (heartbeat_times or []): timeline.append((float(t),0,"heartbeat",None))
    for r in records: timeline.append((float(r["end_s"]),1,"epoch",r))
    for t in boundary_times: timeline.append((float(t),2,"boundary",None))
    for t,_,kind,payload in sorted(timeline,key=lambda x:(x[0],x[1])):
        if kind=="heartbeat":
            router.heartbeat(t)
            events.append({"kind":kind,"time_s":t})
        elif kind=="epoch":
            result=router.ingest_epoch(payload)
            events.append({"kind":kind,"time_s":t,"result":result})
        else:
            result=router.on_phrase_boundary(t)
            events.append({"kind":kind,"time_s":t,"result":result})
    end=max([float(x) for x in (heartbeat_times or [0])])
    events.append({"kind":"snapshot","time_s":end,"result":router.snapshot(end)})
    Path(output_path).with_suffix(".replay.json").write_text(
        json.dumps(events,ensure_ascii=False,indent=2),encoding="utf-8")
    return events

def make_record(t,stage,confidence,quality_ok=True):
    stages=("W","N1","N2","N3","REM")
    remaining=(1-confidence)/4
    probs={s:remaining for s in stages}
    probs[stage]=confidence
    return {"start_s":t-30,"end_s":t,"raw_stage":stage,"stable_stage":stage,
            "stable_is_held":False,"probabilities":probs,"confidence":confidence,
            "quality":{"passed":quality_ok,"accepted_for_model":quality_ok,
                       "blocking":None if quality_ok else "hard"},
            "provisional":False,"review_required":False,"review_reasons":[]}

def main():
    records=[
      make_record(30,"W",.95),
      make_record(60,"N1",.80),make_record(90,"N1",.80),
      make_record(120,"N2",.82),make_record(150,"N2",.82),
      make_record(180,"N3",.84),make_record(210,"N3",.84),
      make_record(240,"W",.80),make_record(270,"N3",.84),
      make_record(300,"W",.92),make_record(330,"W",.92),
      make_record(360,"W",.92),make_record(390,"W",.92)]
    heartbeat=list(range(0,451))
    boundaries=[108,162,216,432]
    out=Path(__file__).resolve().parents[1]/"reports"/"phaseO_record_replay.json"
    out.parent.mkdir(exist_ok=True)
    events=run_replay(records,boundaries,out,heartbeat)
    print(json.dumps({"events":len(events),
        "confirmed":[e["result"]["result"] for e in events if e["kind"]=="epoch" and e["result"]["result"].get("status")=="STATE_CONFIRMED"],
        "commits":[e["result"]["result"] for e in events if e["kind"]=="boundary"]},ensure_ascii=False,indent=2))
if __name__=="__main__": main()
