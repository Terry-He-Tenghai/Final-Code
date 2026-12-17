"""M6 profile router: validates Phase-O online records and queues profiles at phrase boundaries."""
import json
from pathlib import Path
from .m6_control.controller import M6ControlRuntime

class M6ProfileRouter:
    def __init__(self, event_path, config_path=None):
        self.path=Path(event_path); self.path.parent.mkdir(parents=True,exist_ok=True)
        cfg_path=Path(config_path) if config_path else Path(__file__).parent/"m6_control"/"m6_control_config.json"
        self.runtime=M6ControlRuntime(json.loads(cfg_path.read_text(encoding="utf-8")))
        self.last_result=None

    def _write(self,event,**data):
        row={"event":event,**data}
        with self.path.open("a",encoding="utf-8") as f:
            f.write(json.dumps(row,ensure_ascii=False,allow_nan=False,default=str)+"\n")
        self.last_result=row
        return row

    def heartbeat(self,time_s):
        self.runtime.heartbeat(float(time_s))

    def ingest_epoch(self,record):
        result=self.runtime.state.observe_online_record(record)
        if result.get("status")=="STATE_CONFIRMED":
            self.runtime.scheduler.request(result["to"],result["time_s"])
            self.runtime.dsp.set_stage(result["to"])
        return self._write("m6_epoch_control",result=result,
            confirmed_stage=self.runtime.state.confirmed_stage,
            pending_profile=self.runtime.scheduler.pending_stage)

    def on_phrase_boundary(self,boundary_time_s):
        result=self.runtime.boundary(float(boundary_time_s))
        return self._write("m6_phrase_boundary",result=result,
            active_profile=self.runtime.scheduler.current_stage,
            pending_profile=self.runtime.scheduler.pending_stage)

    def snapshot(self,time_s):
        return self.runtime.tick(float(time_s))
