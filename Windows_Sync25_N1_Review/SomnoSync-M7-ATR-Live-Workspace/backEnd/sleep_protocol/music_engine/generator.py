"""Causal event scheduler driven by explicit EEG summaries and local time."""
from .schemas import MusicConfig, MusicEvent
from .state_controller import StateController
from .sleep_acoustic_rules import target
from .grammar import Grammar
from .rhythm import onset_interval
from .dynamics import note_velocity
from .transition import Transition


class MusicEngine:
    def __init__(self, config=None):
        self.config = config or MusicConfig()
        self.state = StateController(self.config)
        self.grammar = Grammar(self.config)
        self.transition = Transition(self.config.transition_s)
        self.stage = "UNKNOWN"
        self.next_note = None
        self.last_tick = None
        self.stopped = False

    def observe(self, summary):
        if self.stopped:
            return
        stage = self.state.update(summary)
        if stage != self.stage:
            self._change(stage, summary.time_s)

    def _change(self, stage, now):
        self.stage = stage
        if stage == "UNKNOWN":
            self.grammar.clear()
            self.next_note = None
            self.transition.set(now, (0., 0.), min(2., self.config.transition_s))
        else:
            t = target(stage, self.config)
            self.transition.set(now, (t.gain, t.pad), self.config.transition_s)
            if stage not in ("W", "N1"):
                self.grammar.clear()
                self.next_note = None
            elif self.next_note is None and (stage == "W" or self.grammar.index < len(self.grammar.phrase)):
                self.next_note = now + t.interval_s

    def tick(self, now):
        if self.last_tick is not None and now < self.last_tick:
            raise ValueError("Clock must increase")
        self.last_tick = now
        if self.stopped:
            return []
        if self.state.current(now) == "UNKNOWN" and self.stage != "UNKNOWN":
            self._change("UNKNOWN", now)
        gain, pad = self.transition.level(now)
        events = [MusicEvent(now, "gain", (gain,)), MusicEvent(now, "pad", (pad,))]
        if self.stage not in ("W", "N1") or self.next_note is None:
            return events
        t = target(self.stage, self.config)
        # Late ticks do not replay a burst of missed notes.
        if now >= self.next_note:
            item = self.grammar.next(t.allow_new_phrases)
            if item is None:
                self.next_note = None
            else:
                pitch, index, count = item
                events.append(MusicEvent(now, "note", (float(pitch), note_velocity(t, index, count), 0.25 if self.stage == "N1" else .08)))
                self.next_note = now + onset_interval(t, index)
        return events

    def invalidate(self, now):
        if not self.stopped:
            self.state.invalidate()
            if self.stage != "UNKNOWN":
                self._change("UNKNOWN", now)

    def emergency_stop(self, now):
        self.stopped = True
        self.next_note = None
        self.grammar.clear()
        return [MusicEvent(now, "stop"), MusicEvent(now, "gain", (0.,)), MusicEvent(now, "pad", (0.,))]
