from dataclasses import dataclass, asdict
from typing import Optional
import math

STAGES=("W","N1","N2","N3","REM")

@dataclass
class Prediction:
    time_s: float
    stage: str
    confidence: float
    quality_ok: bool=True
    veto: bool=False

class M6StateController:
    """Music-layer state confirmation with asymmetric recovery hysteresis."""
    def __init__(self, config):
        self.cfg=config
        self.confirmed_stage="W"
        self.pending_stage=None
        self.pending_since=None
        self.last_prediction_time=None
        self.last_valid_time=None
        self.events=[]

    def observe(self, p: Prediction):
        if p.stage not in STAGES or not 0<=p.confidence<=1:
            return {"status":"REJECTED","reason":"invalid_stage_or_confidence"}
        if self.last_prediction_time is not None and p.time_s<=self.last_prediction_time:
            return {"status":"REJECTED","reason":"non_monotonic_prediction_time"}
        self.last_prediction_time=p.time_s
        if not p.quality_ok or p.veto:
            self.pending_stage=None; self.pending_since=None
            self.last_valid_time=None
            return {"status":"HELD","reason":"quality_or_veto"}
        if self.last_valid_time is not None and p.time_s-self.last_valid_time > float(self.cfg.get("max_prediction_gap_seconds",35.0)):
            self.pending_stage=None; self.pending_since=None
        self.last_valid_time=p.time_s
        if p.stage==self.confirmed_stage:
            self.pending_stage=None; self.pending_since=None
            return {"status":"NO_CHANGE","confirmed_stage":self.confirmed_stage}
        # A short W rebound during N1/N2/N3 is deliberately ignored unless it
        # clears a higher threshold and remains present for a longer dwell.
        is_w_recovery=(p.stage=="W" and self.confirmed_stage in ("N1","N2","N3"))
        threshold=self.cfg["confidence_thresholds"]["N1_to_W" if is_w_recovery else "default"]
        dwell=self.cfg["dwell_seconds"]["N1_to_W" if is_w_recovery else "default"]
        if p.confidence<threshold:
            self.pending_stage=None; self.pending_since=None
            return {"status":"HELD","reason":"confidence_below_threshold","threshold":threshold}
        if self.pending_stage!=p.stage:
            self.pending_stage=p.stage; self.pending_since=p.time_s
            return {"status":"DWELL_STARTED","stage":p.stage,"threshold":threshold,"required_dwell_s":dwell}
        if p.time_s-self.pending_since < dwell:
            return {"status":"DWELL_PENDING","stage":p.stage,"elapsed_dwell_s":p.time_s-self.pending_since,
                    "required_dwell_s":dwell}
        old=self.confirmed_stage
        self.confirmed_stage=p.stage
        self.pending_stage=None; self.pending_since=None
        ev={"status":"STATE_CONFIRMED","from":old,"to":p.stage,"time_s":p.time_s,
            "threshold":threshold,"dwell_s":dwell}
        self.events.append(ev)
        return ev

    def observe_online_record(self, record):
        """Validate the existing Phase-O online epoch schema before music control.

        Expected fields: end_s, raw_stage, stable_stage, stable_is_held,
        probabilities (W/N1/N2/N3/REM), confidence, quality.
        """
        record=dict(record or {})
        if record.get("provisional", False) and not self.cfg.get("allow_provisional_predictions", False):
            return {"status":"HELD","reason":"provisional_classifier_record_not_authorized_for_music_control"}
        if record.get("audio_control") is False:
            return {"status":"HELD","reason":"session_audio_control_disabled"}
        end=record.get("end_s")
        probs_in=record.get("probabilities")
        if end is None or not isinstance(probs_in,dict):
            return {"status":"REJECTED","reason":"missing_epoch_time_or_probabilities"}
        try:
            probs={s:float(probs_in[s]) for s in STAGES}
        except (KeyError,TypeError,ValueError):
            return {"status":"REJECTED","reason":"five_stage_probabilities_invalid"}
        if any(not 0<=v<=1 for v in probs.values()) or abs(sum(probs.values())-1)>1e-5:
            return {"status":"REJECTED","reason":"probability_distribution_invalid"}
        raw=record.get("raw_stage",record.get("stage"))
        if raw not in STAGES or raw!=max(STAGES,key=lambda s:probs[s]):
            return {"status":"REJECTED","reason":"raw_stage_argmax_mismatch"}
        confidence=record.get("confidence")
        if confidence is None or abs(float(confidence)-max(probs.values()))>1e-5:
            return {"status":"REJECTED","reason":"confidence_mismatch"}
        quality=record.get("quality") or {}
        quality_ok=(quality.get("passed") is True and quality.get("accepted_for_model") is True
                    and quality.get("blocking")!="hard")
        stable=record.get("stable_stage",raw)
        if not quality_ok or record.get("stable_is_held",False) or stable not in STAGES:
            return {"status":"HELD","reason":"quality_or_stable_stage_not_accepted"}
        # Use probability of the stabilized stage, not a stale/raw class.
        stable_conf=float(probs[stable])
        return self.observe(Prediction(float(end),stable,stable_conf,quality_ok,False))


class M6PhraseScheduler:
    """Queues discrete M6 music profiles until a later configured phrase boundary."""
    def __init__(self, initial_stage="W", profiles=None):
        self.profiles=profiles or {}
        self.current_stage=initial_stage
        self.pending_stage=None
        self.pending_requested_at=None
        self.boundary_index=-1
        self.events=[]

    def request(self, stage, time_s):
        if stage==self.current_stage:
            self.pending_stage=None; self.pending_requested_at=None
            return {"status":"NO_CHANGE"}
        self.pending_stage=stage
        self.pending_requested_at=float(time_s)
        return {"status":"QUEUED","stage":stage,"requested_at_s":time_s}

    def on_boundary(self, boundary_time_s):
        if self.pending_stage is None:
            return {"status":"NO_PENDING"}
        if float(boundary_time_s)<=self.pending_requested_at:
            return {"status":"BOUNDARY_NOT_AFTER_REQUEST"}
        old=self.current_stage
        self.current_stage=self.pending_stage
        self.pending_stage=None; self.pending_requested_at=None
        ev={"status":"PROFILE_COMMITTED","from":old,"to":self.current_stage,
            "profile":dict(self.profiles.get(self.current_stage,{})),
            "boundary_time_s":float(boundary_time_s)}
        self.events.append(ev)
        return ev

class M6DSPMapper:
    """Continuous parameter targets with bounded first-order ramping."""
    def __init__(self,cfg):
        self.cfg=cfg; self.values={k:float(v["W"]) for k,v in cfg["dsp"].items() if k in ("cutoff_hz","gain","attack_ms","reverb_mix")}
        self.target=dict(self.values); self.last_t=None

    def set_stage(self,stage):
        for key in self.values:
            self.target[key]=float(self.cfg["dsp"][key][stage])

    def step(self,time_s):
        if self.last_t is None: dt=0.
        else: dt=max(0.,float(time_s)-self.last_t)
        self.last_t=float(time_s)
        tau=float(self.cfg["dsp"]["ramp_seconds"])
        alpha=1-math.exp(-dt/max(tau,1e-6))
        for k in self.values:
            self.values[k]+=alpha*(self.target[k]-self.values[k])
        return dict(self.values)

class M6Watchdog:
    def __init__(self,cfg):
        self.timeout=float(cfg["timeout_seconds"])
        self.fade=float(cfg["fade_seconds"])
        self.last_packet=None
        self.safe_gain=1.0
        self.last_eval=None
        self.tripped=False

    def heartbeat(self,time_s):
        self.last_packet=float(time_s)
        self.tripped=False

    def step(self,time_s):
        t=float(time_s)
        if self.last_packet is None or t-self.last_packet>self.timeout:
            self.tripped=True
        if self.tripped:
            dt=0 if self.last_eval is None else max(0,t-self.last_eval)
            self.safe_gain=max(0.,self.safe_gain-dt/max(self.fade,1e-6))
        self.last_eval=t
        return {"watchdog_tripped":self.tripped,"safe_gain":self.safe_gain,
                "action":"FADE_TO_SAFE_SILENCE" if self.tripped else "NORMAL"}

class M6ControlRuntime:
    def __init__(self,cfg):
        self.cfg=cfg
        self.state=M6StateController(cfg)
        self.scheduler=M6PhraseScheduler("W",cfg.get("profiles",{}))
        self.dsp=M6DSPMapper(cfg)
        self.watchdog=M6Watchdog(cfg["watchdog"])

    def heartbeat(self,time_s):
        """Call from raw sensor packet reception, independently of EEG scoring epochs."""
        self.watchdog.heartbeat(time_s)

    def ingest(self,p):
        result=self.state.observe(p)
        if result.get("status")=="STATE_CONFIRMED":
            self.scheduler.request(p.stage,p.time_s)
            self.dsp.set_stage(p.stage)
        return result

    def boundary(self,t):
        return self.scheduler.on_boundary(t)

    def tick(self,t):
        dsp_values=self.dsp.step(t)
        safety=self.watchdog.step(t)
        dsp_values["effective_gain_after_watchdog"]=dsp_values["gain"]*safety["safe_gain"]
        return {"confirmed_eeg_music_stage":self.state.confirmed_stage,
                "active_music_profile":self.scheduler.current_stage,
                "pending_profile":self.scheduler.pending_stage,
                "profile_config":dict(self.cfg.get("profiles",{}).get(self.scheduler.current_stage,{})),
                "dsp":dsp_values,"safety":safety}
