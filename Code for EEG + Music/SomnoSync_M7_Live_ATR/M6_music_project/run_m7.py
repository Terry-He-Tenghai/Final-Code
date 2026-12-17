"""Runnable M7 host: live Phase O input, label replay, synthetic demo and OSC.

Python schedules notes. The supplied Max Receiver and Audio Engine render them.
Live stage and calibrated alpha/theta values come from Phase O.
"""
from __future__ import annotations

import argparse
import copy
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
import json
import math
from pathlib import Path
import time
from typing import Any

import mido
from m7.m7_config import M7Config, load_m7_config
from m7.m7_controller import M7Controller
from m7.m7_epoch_replay import load_epoch_csv
from m7.m7_event_queue import PhraseBoundaryQueue
from m7.m7_fallback import decide_fallback
from m7.m7_generator import generate_phrase, prepare_master, _parse_notes
from m7.m7_max_bridge import (MaxOSCBridge, control_to_osc, fallback_to_osc, bed_to_osc,
                              note_event_to_osc, phrase_commit_to_osc, encode_osc_message)
from m7.m7_phase_o_input import PhaseOInput

ROOT = Path(__file__).resolve().parent
TRACKS = ("Melody", "Chord_Accompaniment", "Bass_Support")


def _write_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def csv_frames(dataset):
    """The observation becomes available after its complete 30 s epoch."""
    return [{"timestamp": r["available_at_s"], "stage": r["stage"],
             "input_source": "reference_annotation", "confidence": None, "arousal": None,
             "signal_valid": r["eligible"], "veto": False,
             "epoch_index_window": r["epoch_index_window"], "quality_reasons": r["quality_reasons"]}
            for r in dataset.rows]


def demo_frames(kind="normal", duration_s=360):
    """Explicitly synthetic 1 Hz controls; no claim of physiological calibration."""
    frames = []
    for second in range(int(duration_s) + 1):
        if kind == "faults" and 180 <= second < 188:
            continue  # actual gap in this synthetic input, not old frames repeated
        if second < 75:
            stage, arousal = "W", max(0.7, 0.95 - second * 0.002)
        elif second < 85:
            stage, arousal = "N1", 0.65  # 10 s label fluctuation must not confirm
        elif second < 101:
            stage, arousal = "W", 0.75
        elif second < 170:
            stage, arousal = "N1", max(0.35, 0.65 - (second - 101) * 0.006)
        elif second < 250:
            stage, arousal = "N2", 0.2
        elif second < 320:
            stage, arousal = "REM", 0.2
        else:
            stage, arousal = "W", 0.9
        frame = {"timestamp": float(second), "stage": stage, "arousal": arousal,
                 "confidence": 0.95, "signal_valid": True, "veto": False,
                 "input_source": "synthetic_classifier"}
        if kind == "faults":
            if 110 <= second < 114:
                frame["veto"] = True
            if 150 <= second < 154:
                frame["confidence"] = 0.2
            if 260 <= second < 310:
                frame["stage"] = "UNKNOWN"
        frames.append(frame)
    return frames


@dataclass(frozen=True)
class Window:
    index: int
    cycle: int
    source_index: int
    start: int
    length: int
    prepare: int


class ReplaySession:
    """Same causal event engine for accelerated audit and optional wall-clock OSC.

    The inactive buffer is generated one beat before a boundary. A state becoming
    unsafe after that snapshot cancels the buffer. A new valid state arriving
    exactly at the boundary uses a same-position preset if needed. Late live
    boundaries become silent windows; stale attacks are never burst-replayed.
    """
    def __init__(self, config, frames, *, duration_s, reference_replay=False,
                 output_dir=None, realtime=False, bridge=None, fail_windows=(), live_input=None, fixed_w=False):
        self.config = config
        self.master = prepare_master(config)
        self.tpb, self.tempo = self.master.ticks_per_beat, self.master.tempo_us_per_beat
        self.ticks_per_second = self.tpb * 1_000_000 / self.tempo
        if not math.isfinite(duration_s) or duration_s <= 0:
            raise ValueError("duration_s must be positive and finite")
        self.duration_s = float(duration_s)
        self.end_tick = round(duration_s * self.ticks_per_second)
        self.frames = [dict(frame) for frame in frames]
        if any(a["timestamp"] >= b["timestamp"] for a, b in zip(self.frames, self.frames[1:])):
            raise ValueError("input observation timestamps must be unique and increasing")
        self.live_input = live_input
        controller_config = config
        if live_input is not None:
            controller_raw = copy.deepcopy(config.raw)
            controller_raw["control"]["stage_dwell_s"] = 0.0
            controller_config = M7Config(config.project_root, controller_raw)
        self.controller = M7Controller(controller_config, reference_replay=reference_replay, fixed_w=fixed_w)
        self.queue = PhraseBoundaryQueue(ticks_per_beat=self.tpb, tempo_us_per_beat=self.tempo)
        self.realtime, self.bridge = bool(realtime), bridge
        if bridge is not None and not realtime:
            raise ValueError("OSC requires realtime=True; accelerated replay must not flood an audio receiver")
        self.tolerance_ticks = max(1, round(0.030 * self.ticks_per_second))
        self.fail_windows = set(fail_windows)
        self.output_dir = Path(output_dir) if output_dir is not None else None
        if isinstance(live_input,PhaseOInput) and self.output_dir is not None:
            self.output_dir.mkdir(parents=True,exist_ok=True)
            live_input.telemetry_path=self.output_dir/'controller_live.jsonl'
        self.windows = self._windows()
        self.observation_index = self.window_index = 0
        self.monitor_second = 0
        self.prepared_window = None
        self.pending = None
        self.preset_cache = {}
        self.notes, self.phrases, self.controls, self.errors = [], [], [], []
        self.generation_ms, self.boundary_late_ticks = [], []
        self.osc_counts = Counter()
        self.bytes_sent = 0
        self.last_safety_key = None
        self.last_logged_route = None
        self.last_boundary_stage = None
        self.last_boundary_mode = None
        self.started = None
        self.interrupted = False
        self.current_tick = 0

    def _windows(self):
        windows = []
        source_ticks = self.master.source_duration_tick
        phrase_ticks = self.master.phrase_duration_tick
        cycle = 0
        while cycle * source_ticks < self.end_tick:
            local = 0
            while local * phrase_ticks < source_ticks:
                start = cycle * source_ticks + local * phrase_ticks
                if start >= self.end_tick:
                    break
                length = min(phrase_ticks, source_ticks - local * phrase_ticks)
                windows.append(Window(len(windows), cycle, local, start, length, max(0, start - self.tpb)))
                local += 1
            cycle += 1
        return windows

    def _now_seconds(self, tick):
        return tick * self.tempo / (1_000_000 * self.tpb)

    def _send(self, messages):
        for address, args in messages:
            packet = encode_osc_message(address, args)  # exercise the exact live codec offline too
            self.osc_counts[address] += 1
            if self.bridge is not None:
                self.bytes_sent += self.bridge.send(address, args)

    def _send_notes(self, events):
        for event in events:
            self.notes.append(event)
            self._send([note_event_to_osc(event)])

    def _safety(self, decision, now):
        """Safety is immediate; normal stage/profile commits stay at boundaries."""
        if decision["mode"] != "SAFE":
            self.last_safety_key = None
            return
        action = decide_fallback(self.config, current_stage="UNKNOWN",
                                 last_reliable_stage="W" if self.controller.fixed_w and self.controller.last_reliable_stage else self.controller.last_reliable_stage,
                                 error_type=decision["reason"],
                                 unknown_duration_s=self.controller.unknown_duration(now))
        key = (decision["reason"], action["action"], self.controller.last_reliable_stage)
        if key == self.last_safety_key:
            return
        self.last_safety_key = key
        safety = dict(decision)
        hold = float(self.config.raw["fallback_policy"]["hold_seconds"])
        safety["fade_out_after_s"] = max(0.0, hold - self.controller.unknown_duration(now))
        safety["fade_duration_s"] = float(self.config.raw["fallback_policy"]["fade_seconds"])
        self._send(control_to_osc(safety))
        # The control above starts the common hold/fade. Deep-sleep continuation
        # may keep Pad/noise, but must not cancel that safety deadline in Max.
        if action["action"] not in {"HOLD_CURRENT_SOFT_PROFILE", "HOLD_CURRENT_PROFILE"}:
            self._send(fallback_to_osc(action))
        self.controls.append({"time_s": now, "kind": "safety", "decision": decision, "fallback": action})
        self.queue.cancel_pending()
        self.pending = self.prepared_window = None
        # Faults are the explicit exception to normal phrase-boundary updates:
        # cancel future attacks immediately, retain every sounding note's off.
        # This mirrors Max's SAFE gate and never promotes an unknown state.
        for token in TRACKS:
            self._send_notes(self.queue.stop_track_at_boundary(token, self.current_tick))

    def _empty(self, window):
        return {"success": True, "phrase_index": window.index, "start_tick_absolute": window.start,
                "window_duration_tick": window.length, "partial_final_window": window.length < self.master.phrase_duration_tick,
                "parameters": {}, "events": [], "generation_time_ms": 0.0}

    def _globalize(self, result, window, origin):
        result = dict(result)
        result["phrase_index"] = window.index
        result["source_phrase_index"] = window.source_index
        result["start_tick_absolute"] = window.start
        result["window_duration_tick"] = window.length
        result["events"] = [dict(note, source_event_id=f"cycle{window.cycle}:{origin}:{note['source_event_id']}")
                            for note in result["events"]]
        return result

    def _preset(self, window, stage):
        """Slice the approved preset at the matching score position, never restart."""
        if stage not in {"W", "N1"}:
            raise ValueError("preset fallback requires a current confirmed W/N1 stage")
        if stage not in self.preset_cache:
            _, events, tpb, tempo = _parse_notes(self.config.fallback_path(stage), {})
            if (tpb, tempo) != (self.tpb, self.tempo):
                raise ValueError("fallback MIDI clock differs from the validated master")
            self.preset_cache[stage] = events
        start = window.source_index * self.master.phrase_duration_tick
        end = start + window.length
        notes = []
        for event in self.preset_cache[stage]:
            if start <= event.start_tick < end:
                # Track identity stays common across generated/preset notes.
                track = event.track_name.replace("M6_N1_", "M6_W_")
                notes.append({"source_event_id": f"{track}:{event.event_index}", "track": track,
                              "channel": event.channel, "pitch": event.pitch, "velocity": event.velocity,
                              "start_tick": event.start_tick-start,
                              "duration_tick": min(event.end_tick, self.master.source_duration_tick)-event.start_tick})
        params = {key: float(self.config.raw["music_bounds"][key][stage])
                  for key in ("melody_density", "velocity_scale", "duration_scale", "chord_density", "cutoff_hz")}
        params["velocity_scale"] = 1.0
        if self.controller.fixed_w:
            params["interpolation_u"] = 1.0
        result = self._empty(window)
        result.update(events=notes, parameters=params)
        return self._globalize(result, window, f"preset_{stage}")

    @staticmethod
    def _render_route(d):
        if d["mode"]=="BED_HOLD":
            return dict(d,mode="STOP_MELODY",confirmed_stage="N2",arousal_smoothed=0.0)
        if d["mode"]=="PRESET":
            return dict(d,mode="DYNAMIC",confirmed_stage="N1",via_preset=True)
        return d

    def _prepare(self, window, decision):
        decision=self._render_route(decision)
        result, fallback, origin = self._empty(window), None, "silence"
        if decision["mode"] == "DYNAMIC":
            for token in TRACKS:
                self.queue.resume_track(token, confirmed_stage=decision["confirmed_stage"])
            try:
                if window.index in self.fail_windows:
                    raise RuntimeError("injected generator failure for regression test")
                if decision.get("via_preset"):
                    result=self._preset(window,"N1")
                    origin="bounded_N1_preset"
                elif self.controller.fixed_w:
                    result = self._preset(window, "W")
                    origin = "original_W_source_fixed_u1"
                else:
                    result = generate_phrase(self.config, window.source_index, decision["parameters"],
                                             prepared=self.master, write_midi=False)
                    self.generation_ms.append(result["generation_time_ms"])
                    result = self._globalize(result, window, "generated")
                    origin = "generated_from_W_master"
                self.queue.stage_phrase(result)
            except Exception as exc:
                self.queue.cancel_pending()
                self.errors.append({"window": window.index, "kind": "generation_or_staging", "error": str(exc)})
                fallback = decide_fallback(self.config, current_stage=decision["confirmed_stage"],
                                           last_reliable_stage="W" if self.controller.fixed_w else self.controller.last_reliable_stage,
                                           error_type="GENERATOR_ERROR", generator_failed=True)
                if fallback["allow_new_melody"]:
                    try:
                        result = self._preset(window, decision["confirmed_stage"])
                        self.queue.stage_phrase(result)
                        origin = "approved_preset_fallback"
                    except Exception as preset_error:
                        self.errors.append({"window": window.index, "kind": "preset", "error": str(preset_error)})
                        result = self._empty(window)
                        self.queue.stage_phrase(result)
                        origin = "preset_failed_silence"
                        fallback = {"action": "FADE_TO_SAFE_SILENCE", "reason": "PRESET_FAILED",
                                    "fade_duration_s": self.config.raw["fallback_policy"]["fade_seconds"]}
                else:
                    result = self._empty(window)
                    self.queue.stage_phrase(result)
        else:
            self.queue.stage_phrase(result)
        self.pending = {"result": result, "decision": decision, "fallback": fallback, "origin": origin,
                        "snapshot_time_s": self._now_seconds(self.current_tick)}
        self.prepared_window = window.index

    def _commit(self, window, decision, actual_tick):
        logged=decision
        decision=self._render_route(decision)
        assert self.pending is not None
        pending = self.pending
        staged = pending["decision"]
        late = max(0, actual_tick - window.start)
        missed = self.realtime and late > self.tolerance_ticks
        changed_route = any(decision.get(k)!=staged.get(k) for k in ("mode","confirmed_stage","via_preset"))
        if missed or changed_route or decision["mode"] != "DYNAMIC":
            self.queue.cancel_pending()
            result, origin, fallback = self._empty(window), "silence", None
            if missed:
                origin = "missed_deadline_silence"
            elif changed_route and decision["mode"] == "DYNAMIC":
                # A fresh confirmation at the exact boundary cannot use a stale
                # prefetched state. The approved same-position preset is ready.
                for token in TRACKS:
                    self.queue.resume_track(token, confirmed_stage=decision["confirmed_stage"])
                try:
                    result = self._preset(window, decision["confirmed_stage"])
                    origin = "boundary_change_preset"
                    fallback = {"action": f"PLAY_{decision['confirmed_stage']}_FALLBACK"}
                except Exception as exc:
                    self.errors.append({"window": window.index, "kind": "boundary_preset", "error": str(exc)})
                    origin = "preset_failed_silence"
            try:
                self.queue.stage_phrase(result)
            except ValueError as exc:
                self.errors.append({"window": window.index, "kind": "boundary_collision", "error": str(exc)})
                result, origin = self._empty(window), "collision_safe_silence"
                self.queue.stage_phrase(result)
            pending = dict(pending, result=result, origin=origin, fallback=fallback)
        if decision["mode"] != "DYNAMIC":
            for token in TRACKS:
                self._send_notes(self.queue.stop_track_at_boundary(token, actual_tick))
        if decision["mode"] == "DYNAMIC":
            # Preset notes already have their approved velocities; no second scale.
            profile = dict(decision, parameters=pending["result"]["parameters"] or decision["parameters"])
            if pending["origin"] not in ("preset_failed_silence","collision_safe_silence","missed_deadline_silence"):
                self._send(control_to_osc(profile))
            else:
                self._send([("/somnosync/control/fade_to_silence",[1.5,"FAILED_COMMIT"])])
        elif decision["mode"] == "STOP_MELODY":
            if decision.get("signal_valid") is True and not decision.get("veto"):
                self._send([("/somnosync/control/confirm_bed",[decision["confirmed_stage"]])])
                self._send(bed_to_osc(decision))
            self._send(control_to_osc(decision))
            self._send(fallback_to_osc({"action": "KEEP_PAD_AND_PINK_NOISE", "reason": decision["reason"]}))
        if pending["fallback"] is not None:
            self._send(fallback_to_osc(pending["fallback"]))
        commit = self.queue.commit_boundary(actual_tick, max_lateness_ticks=late)
        self.boundary_late_ticks.append(late)
        self._send(phrase_commit_to_osc(commit))
        result = pending["result"]
        self.phrases.append({"phrase_index": window.index, "cycle": window.cycle,
                             "source_phrase_index": window.source_index, "boundary_s": self._now_seconds(window.start),
                             "duration_s": self._now_seconds(window.length), "snapshot_time_s": pending["snapshot_time_s"],
                             "last_observation_s": decision["last_observation_s"],
                             "snapshot_last_observation_s": staged["last_observation_s"],
                             "mode": logged["mode"], "confirmed_stage": logged["confirmed_stage"], "profile_stage": decision["confirmed_stage"],
                             "observed_stage": decision["observed_stage"], "fixed_w": self.controller.fixed_w,
                             "input_source": decision["input_source"], "parameter_source": decision["parameter_source"],
                             "confidence": decision["confidence"], "arousal_smoothed": decision["arousal_smoothed"],
                             "snapshot_arousal_smoothed": staged["arousal_smoothed"],
                             "arousal_source_time_s": decision.get("arousal_source_time_s"),
                             "snapshot_arousal_source_time_s": staged.get("arousal_source_time_s"),
                             "origin": pending["origin"], "parameters": result["parameters"],
                             "melody_events": sum("Melody" in n["track"] for n in result["events"]),
                             "note_events": len(result["events"]), "anchor_retention": result.get("anchor_retention"),
                             "generation_time_ms": result.get("generation_time_ms", 0), "late_by_ticks": late})
        self.pending = self.prepared_window = None
        self.window_index += 1
        self.last_boundary_stage, self.last_boundary_mode = decision["confirmed_stage"], decision["mode"]

    def _next_tick(self):
        candidates = [self.end_tick, round(self.monitor_second*self.ticks_per_second)]
        if self.observation_index < len(self.frames):
            candidates.append(round(self.frames[self.observation_index]["timestamp"]*self.ticks_per_second))
        if self.window_index < len(self.windows):
            window = self.windows[self.window_index]
            candidates.append(window.start if self.prepared_window == window.index else window.prepare)
        next_note = self.queue.status()["next_event_tick"]
        if next_note is not None:
            candidates.append(next_note)
        return min(candidates)

    def _step(self, tick):
        def clock_tick():
            elapsed_tick = int((time.perf_counter()-self.started)*self.ticks_per_second) if self.realtime else tick
            return max(tick, self.current_tick, elapsed_tick)

        # Generation, fallback parsing and UDP sends can consume wall time. Each
        # pass samples again, and commits every elapsed window BEFORE advancing
        # the note queue clock. Missed windows are empty; they need no generation.
        while True:
            actual = clock_tick()
            self.current_tick = actual
            now = max(self._now_seconds(actual), getattr(self, "_last_control_time_s", 0.0))
            observation_limit = min(actual, self.end_tick)
            while self.observation_index < len(self.frames):
                frame = self.frames[self.observation_index]
                if round(frame["timestamp"]*self.ticks_per_second) > observation_limit:
                    break
                # Rounded MIDI ticks may precede exact observation times by a
                # fraction of a tick. Preserve the separate control clock too.
                now = max(now, frame["timestamp"])
                decision = self.controller.update(frame, now_s=now)
                self.controls.append({"time_s": now, "kind": "observation", "decision": decision,
                                      "epoch_index_window": frame.get("epoch_index_window"),
                                      "quality_reasons": frame.get("quality_reasons", [])})
                self.observation_index += 1
            self._last_control_time_s = now
            last_frame = self.controller.last_frame_time_s
            if self.live_input is not None and (last_frame is None or now > last_frame):
                frame = self.live_input.frame(now)
                if frame is not None:
                    # A status update is not itself a new EEG epoch. The server
                    # supplies stage validity and its actual epoch and feature clocks.
                    decision = self.controller.update(frame, now_s=now)
                    if isinstance(self.live_input,PhaseOInput):
                        self.live_input.publish(frame,decision,tuple(self.controller.arousal_samples))
                    self.controls.append({"time_s": now, "kind": "live_input",
                                          "input": frame, "decision": decision})
            decision = self.controller.decision_at(now)
            self._safety(decision, now)
            if round(self.monitor_second*self.ticks_per_second) <= actual:
                sequence = self.monitor_second
                if self.realtime and actual < self.end_tick:
                    self._send([("/somnosync/control/heartbeat", [sequence])])
                    # Keep the fixed-W control at unity, without changing the original bridge.
                    bed = dict(decision, arousal_smoothed=1.0) if self.controller.fixed_w else decision
                    self._send(bed_to_osc(self._render_route(bed)))
                self.monitor_second = max(self.monitor_second + 1, int(now) + 1)

            if self.window_index < len(self.windows):
                window = self.windows[self.window_index]
                if window.prepare <= actual:
                    ended = actual >= self.end_tick
                    missed = self.realtime and actual - window.start > self.tolerance_ticks
                    if self.prepared_window != window.index:
                        prepare_decision = dict(decision, mode="SAFE") if missed or ended else decision
                        self._prepare(window, prepare_decision)
                        continue  # resample after preparation before any dispatch
                    if window.start <= actual:
                        commit_decision = dict(decision, mode="SAFE", parameters=None,
                                               reason="END_OF_REPLAY") if ended else decision
                        self._commit(window, commit_decision, actual)
                        continue  # catch up further elapsed windows before pop_due

            # Repeat only for newly actionable work, not merely a changed clock
            # tick; otherwise a busy CPU could indefinitely starve note dispatch.
            fresh = clock_tick()
            if self.window_index < len(self.windows):
                window = self.windows[self.window_index]
                if window.start <= fresh or (window.prepare <= fresh and self.prepared_window != window.index):
                    continue
            if self.observation_index < len(self.frames):
                if round(self.frames[self.observation_index]["timestamp"]*self.ticks_per_second) <= min(fresh, self.end_tick):
                    continue
            if actual < self.end_tick <= fresh:
                continue
            self.current_tick = fresh
            if fresh >= self.end_tick:
                # Deliver the final observation at EOF, never a fresh attack.
                self.queue.cancel_pending()
                for token in TRACKS:
                    self._send_notes(self.queue.stop_track_at_boundary(token, fresh))
            self._send_notes(self.queue.pop_due(
                fresh, max_lateness_ticks=self.tolerance_ticks if self.realtime else None))
            return

    def run(self):
        self.started = time.perf_counter()
        try:
            while True:
                if hasattr(self.bridge,'check_stop'):self.bridge.check_stop()
                target = self._next_tick()
                if target >= self.end_tick:
                    break
                if self.realtime:
                    elapsed = time.perf_counter()-self.started
                    wait = self._now_seconds(target)-elapsed
                    if wait > 0:
                        time.sleep(min(wait, 0.002))
                        continue
                    # The requested deadline has elapsed. A seconds->ticks
                    # float round-trip may floor to the previous tick; retaining
                    # target avoids spinning on that already-reached deadline.
                    target = max(target, self.current_tick, int(elapsed*self.ticks_per_second))
                    if target >= self.end_tick:
                        break
                self._step(target)
            if self.realtime:
                while (remaining := self.duration_s-(time.perf_counter()-self.started)) > 0:
                    if hasattr(self.bridge,'check_stop'):self.bridge.check_stop()
                    time.sleep(min(remaining, 0.002))
            # Last completed epoch is delivered at EOF, but schedules no future music.
            self._step(max(self.end_tick, self.current_tick))
        except KeyboardInterrupt:
            self.interrupted = True
        finally:
            stop_tick = self.current_tick if self.interrupted else max(self.end_tick, self.current_tick)
            if self.realtime:
                stop_tick = max(stop_tick, int((time.perf_counter()-self.started)*self.ticks_per_second))
            self.current_tick = stop_tick
            self.queue.cancel_pending()
            for token in TRACKS:
                self._send_notes(self.queue.stop_track_at_boundary(token, stop_tick, release_active=True))
            self._send([("/somnosync/transport/stop", ["USER_INTERRUPT" if self.interrupted else "END_OF_REPLAY"])])
        summary = self._summary(time.perf_counter()-self.started)
        if self.output_dir is not None:
            self._save(summary)
        return summary

    def _summary(self, wall_s):
        on = [n for n in self.notes if n["kind"] == "note_on"]
        off = [n for n in self.notes if n["kind"] == "note_off"]
        on_ids, off_ids = Counter(n["source_event_id"] for n in on), Counter(n["source_event_id"] for n in off)
        latencies = sorted(self.generation_ms)
        status = self.queue.status()
        return {"reference_replay": self.controller.reference_replay, "realtime": self.realtime,
                "fixed_w": self.controller.fixed_w,
                "replay_duration_s": self.duration_s, "wall_time_s": round(wall_s, 4),
                "source_cycle_s": self._now_seconds(self.master.source_duration_tick),
                "window_s": self._now_seconds(self.master.phrase_duration_tick), "tail_s": 3.0,
                "observations_delivered": self.observation_index, "phrase_windows": len(self.phrases),
                "phrase_modes": dict(Counter(p["mode"] for p in self.phrases)),
                "phrase_origins": dict(Counter(p["origin"] for p in self.phrases)),
                "confirmed_stages_at_boundaries": dict(Counter(p["confirmed_stage"] for p in self.phrases)),
                "note_ons": len(on), "note_offs": len(off),
                "unpaired_note_ids": sum((on_ids-off_ids).values())+sum((off_ids-on_ids).values()),
                "duplicate_note_ons": sum(v-1 for v in on_ids.values() if v>1),
                "melody_on_in_no_melody_window": sum(n["kind"]=="note_on" and "Melody" in n["track"]
                    and self.phrases[n["phrase_index"]]["mode"] not in ("DYNAMIC","PRESET") for n in self.notes),
                "generation_time_ms": {"count": len(latencies), "median": latencies[len(latencies)//2] if latencies else None,
                    "p95": latencies[min(len(latencies)-1, int(len(latencies)*0.95))] if latencies else None,
                    "max": max(latencies) if latencies else None},
                "max_boundary_lateness_ms": round(max(self.boundary_late_ticks, default=0)/self.ticks_per_second*1000,3),
                "live_late_note_tolerance_ms": round(self.tolerance_ticks/self.ticks_per_second*1000,3),
                "encoded_osc_messages": dict(self.osc_counts), "udp_bytes_sent": self.bytes_sent,
                "queue_final": status, "errors": self.errors, "interrupted": self.interrupted,
                "scope": "Phase O online alpha/theta; engineering playback" if self.live_input is not None
                          else "reference annotations; endpoint music profiles; no classifier/arousal validation" if self.controller.reference_replay
                          else "synthetic control-chain test; no physiological inference",
                "master_validation": self.master.master_validation}

    def _save(self, summary):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        # Keep the timeline of all playback intervals, including before a manual stop.
        if hasattr(self.bridge,'resume'):
            import os
            summary['audio_renderer']='original-max-osc'
            summary['pid']=os.getpid()
            with (self.output_dir/'audio_runs.jsonl').open('a',encoding='utf-8') as runs:
                runs.write(json.dumps(summary,ensure_ascii=False,allow_nan=False)+chr(10))
        _write_json(self.output_dir / "summary.json", summary)
        for name, rows in (("phrases", self.phrases), ("controls", self.controls), ("note_events", self.notes)):
            with (self.output_dir/f"{name}.jsonl").open("a" if getattr(self.bridge,"resume",False) else "w", encoding="utf-8") as handle:
                for row in rows:
                    if hasattr(self.bridge,'resume'):row=dict(row,player_pid=os.getpid())
                    handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False)+"\n")
        midi = mido.MidiFile(ticks_per_beat=self.tpb)
        meta = mido.MidiTrack()
        meta.extend((mido.MetaMessage("set_tempo", tempo=self.tempo, time=0),
                     mido.MetaMessage("time_signature", numerator=3, denominator=4, time=0)))
        midi.tracks.append(meta)
        for channel in (0, 1, 2):
            track = mido.MidiTrack()
            track.append(mido.MetaMessage("track_name", name=f"M7_replay_{TRACKS[channel]}", time=0))
            track.append(mido.Message("program_change", channel=channel, program=0, time=0))
            previous = 0
            for event in sorted((n for n in self.notes if n["channel"] == channel),
                                key=lambda n: (n["dispatch_tick"], 0 if n["kind"] == "note_off" else 1)):
                tick = event["dispatch_tick"]
                track.append(mido.Message(event["kind"], channel=channel, note=event["pitch"],
                                          velocity=event["velocity"], time=tick-previous))
                previous = tick
            track.append(mido.MetaMessage("end_of_track", time=max(0,self.current_tick-previous)))
            midi.tracks.append(track)
        midi.save(str(self.output_dir/"replay.mid"))
        if hasattr(self.bridge,'resume'):
            midi.save(str(self.output_dir/('replay_'+str(os.getpid())+'.mid')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path, help="30 s reference-label CSV; no EEG classifier is run")
    source.add_argument("--demo", choices=("normal", "faults", "max-check"), help="explicitly synthetic 1 Hz controls")
    source.add_argument("--phase-o-url", help="local Phase O URL with M7 ATR input enabled")
    parser.add_argument("--config", type=Path, default=ROOT/"config/m7_adaptive_bounds.json")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--duration", type=float, help="optional prefix duration in seconds")
    parser.add_argument("--realtime", action="store_true", help="use wall clock instead of accelerated audit")
    parser.add_argument("--osc", action="store_true", help="send to a running Max receiver; requires --realtime")
    parser.add_argument("--fixed-w", action="store_true", help="play original W MIDI unchanged while retaining EEG safety gates")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9000)
    args = parser.parse_args()
    if args.osc and not args.realtime:
        parser.error("--osc requires --realtime")
    if args.phase_o_url and not args.realtime:
        parser.error("--phase-o-url requires --realtime")
    config = load_m7_config(args.config)
    live_input = None
    if args.csv:
        data = load_epoch_csv(args.csv)
        frames = csv_frames(data)
        duration = max(row["end_s"] for row in data.rows)
        label = data.rows[0]["recording_id"]
    elif args.phase_o_url:
        try:
            live_input = PhaseOInput(args.phase_o_url)
        except ValueError as exc:
            parser.error(str(exc))
        frames, duration, label = [], args.duration or 600.0, "phase_o_alpha_theta"
    else:
        duration = 360.0
        frames = demo_frames(args.demo, duration)
        if args.demo=="max-check":
            # Isolated pre-session signal path test. The two synthetic stages are
            # already confirmed, just as for received stable Phase-O stages.
            duration = 15.0
            frames = frames[:16]
            for frame in frames:
                frame.update(stage="W" if frame["timestamp"]<8 else "N1",
                             arousal=.85 if frame["timestamp"]<8 else .4)
            test_config = copy.deepcopy(config.raw)
            test_config["control"]["stage_dwell_s"] = 0.0
            config = M7Config(config.project_root, test_config)
        label = f"synthetic_{args.demo}"
    if args.duration is not None:
        if not math.isfinite(args.duration) or args.duration <= 0:
            parser.error("--duration must be positive and finite")
        duration = min(duration, args.duration)
    output = args.output or ROOT/"outputs/m7_phase4"/label
    bridge = None
    if args.osc:
        from session_osc import SessionOSC
        bridge=SessionOSC(args.host,args.port,output)
    try:
        session = ReplaySession(config, frames, duration_s=duration, reference_replay=bool(args.csv),
                                output_dir=output, realtime=args.realtime, bridge=bridge, live_input=live_input,
                                fixed_w=args.fixed_w)
        with (live_input if live_input is not None else nullcontext()):
            summary = session.run()
    finally:
        if bridge is not None:
            bridge.close()
    if args.csv:
        _write_json(output/"input_audit.json", data.to_dict(include_rows=False))
    print(json.dumps({"output": str(output.resolve()), "scope": summary["scope"],
                      "duration_s": summary["replay_duration_s"], "observations": summary["observations_delivered"],
                      "windows": summary["phrase_windows"], "note_ons": summary["note_ons"],
                      "note_offs": summary["note_offs"], "errors": len(summary["errors"]),
                      "queue_final": summary["queue_final"]}, ensure_ascii=False, indent=2))
    return 0 if not summary["errors"] and not summary["unpaired_note_ids"] else 1


if __name__ == "__main__":
    import signal
    if hasattr(signal, 'SIGBREAK'):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    raise SystemExit(main())
