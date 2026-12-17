"""Deterministic two-buffer scheduler; Python owns note selection and timing.

The caller supplies one monotonic MIDI clock. Offline replay may drain intervals;
a live host must pass max_lateness_ticks so old note-ons are dropped, not burst.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import math


def _integer(value: Any, name: str, minimum: int = 0, maximum: int | None = None) -> int:
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}]")
    return value


def _identifier(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\0" in value or len(value) > 512:
        raise ValueError(f"{name} must be a non-empty identifier without NUL (max 512 chars)")
    return value


@dataclass(order=True, frozen=True)
class ScheduledEvent:
    tick: int
    priority: int
    track: str = field(compare=False)
    kind: str = field(compare=False)
    pitch: int = field(compare=False)
    velocity: int = field(compare=False)
    channel: int = field(compare=False)
    phrase_index: int = field(compare=False)
    source_event_id: str = field(compare=False)

    @property
    def voice(self) -> tuple[str, int, int]:
        return self.track, self.channel, self.pitch

    def public(self, dispatched_at: int) -> dict[str, Any]:
        return {
            "tick": self.tick, "kind": self.kind, "track": self.track,
            "pitch": self.pitch, "velocity": self.velocity, "channel": self.channel,
            "phrase_index": self.phrase_index, "source_event_id": self.source_event_id,
            "dispatch_tick": dispatched_at, "late_by_ticks": max(0, dispatched_at - self.tick),
        }


class PhraseBoundaryQueue:
    """One active and one replaceable pending phrase; note-offs survive boundaries.

    source_event_id identifies one *performance* of a note. On a source loop the
    host must prefix IDs with session/cycle, retain a globally increasing
    phrase_index, and provide start_tick_absolute/window_duration_tick. This
    explicitly handles the source's short final window without cumulative drift.
    """

    def __init__(self, *, ticks_per_beat: int, tempo_us_per_beat: int,
                 beats_per_bar: int = 3, bars_per_phrase: int = 4):
        self.ticks_per_beat = _integer(ticks_per_beat, "ticks_per_beat", 1)
        self.tempo_us_per_beat = _integer(tempo_us_per_beat, "tempo_us_per_beat", 1)
        self.beats_per_bar = _integer(beats_per_bar, "beats_per_bar", 1)
        self.bars_per_phrase = _integer(bars_per_phrase, "bars_per_phrase", 1)
        self.ticks_per_phrase = self.ticks_per_beat * self.beats_per_bar * self.bars_per_phrase
        self._buffers: list[dict[str, Any] | None] = [None, None]
        self._active_slot: int | None = None
        self._pending_slot: int | None = None
        self._active_phrase_index: int | None = None
        self._last_committed_phrase_index: int | None = None
        self._scheduled: list[ScheduledEvent] = []
        self._active_notes: dict[tuple[str, int, int], ScheduledEvent] = {}
        self._seen_event_ids: set[str] = set()
        self._stopped_tracks: set[str] = set()
        self._last_pop_tick: int | None = None
        self._dropped_late_note_ons = 0
        self._suppressed_note_offs = 0

    def stage_phrase(self, result: dict[str, Any], *, replace: bool = False) -> None:
        """Prepare B atomically; replace=True replaces only the same next phrase."""
        if not isinstance(result, dict) or result.get("success") is not True:
            raise ValueError("Cannot stage an unsuccessful phrase result")
        if type(replace) is not bool:
            raise ValueError("replace must be boolean")
        phrase_index = _integer(result.get("phrase_index"), "phrase_index")
        if self._last_committed_phrase_index is not None:
            expected = self._last_committed_phrase_index + 1
            if phrase_index != expected:
                raise ValueError(f"Expected phrase {expected}, received {phrase_index}")
        if self._pending_slot is not None:
            pending = self._buffers[self._pending_slot]
            if not replace:
                raise RuntimeError("Pending buffer occupied; replace or cancel it explicitly")
            if pending is None or pending["phrase_index"] != phrase_index:
                raise ValueError("Replacement must refer to the same pending phrase")
        slot = self._pending_slot if self._pending_slot is not None else (0 if self._active_slot != 0 else 1)
        start = _integer(result.get("start_tick_absolute", phrase_index * self.ticks_per_phrase),
                         "start_tick_absolute")
        length = _integer(result.get("window_duration_tick", self.ticks_per_phrase), "window_duration_tick", 1)
        if self._active_slot is not None:
            active = self._buffers[self._active_slot]
            if active is not None and start < active["end_tick"]:
                raise ValueError("Next phrase starts before the active window ends")
        if self._last_pop_tick is not None and start < self._last_pop_tick:
            raise ValueError("Cannot stage a past phrase")
        params = result.get("parameters", {})
        if not isinstance(params, dict):
            raise ValueError("parameters must be an object")
        for key, value in params.items():
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError(f"parameter {key} must be finite numeric")
        if not isinstance(result.get("events", []), list):
            raise ValueError("events must be a list")
        staged: list[ScheduledEvent] = []
        local_ids: set[str] = set()
        scheduled_ids: set[str] = set()
        intervals: dict[tuple[str, int, int], list[tuple[int, int]]] = {}
        for note in result.get("events", []):
            if not isinstance(note, dict):
                raise ValueError("each note event must be an object")
            source_id = _identifier(note.get("source_event_id"), "source_event_id")
            if source_id in local_ids or source_id in self._seen_event_ids:
                raise ValueError(f"Duplicate performed source event: {source_id}")
            local_ids.add(source_id)
            track = _identifier(note.get("track"), "track")
            offset = _integer(note.get("start_tick"), "start_tick", 0, length - 1)
            duration = _integer(note.get("duration_tick"), "duration_tick", 1)
            pitch = _integer(note.get("pitch"), "pitch", 0, 127)
            velocity = _integer(note.get("velocity"), "velocity", 1, 127)
            channel = _integer(note.get("channel"), "channel", 0, 15)
            if any(token in track for token in self._stopped_tracks):
                continue
            on, off = start + offset, start + offset + duration
            intervals.setdefault((track, channel, pitch), []).append((on, off))
            scheduled_ids.add(source_id)
            staged.extend((
                ScheduledEvent(on, 1, track, "note_on", pitch, velocity, channel, phrase_index, source_id),
                ScheduledEvent(off, 0, track, "note_off", pitch, 0, channel, phrase_index, source_id),
            ))
        existing_ends = {e.source_event_id: e.tick for e in self._scheduled if e.kind == "note_off"}
        existing_spans: dict[tuple[str, int, int], list[tuple[int, int]]] = {}
        for event in list(self._active_notes.values()) + [e for e in self._scheduled if e.kind == "note_on"]:
            off = existing_ends.get(event.source_event_id)
            if off is not None:
                existing_spans.setdefault(event.voice, []).append((event.tick, off))
        for voice, spans in intervals.items():
            ordered = sorted(spans)
            if any(a[1] > b[0] for a, b in zip(ordered, ordered[1:])):
                raise ValueError(f"Overlapping same-pitch notes in staged phrase: {voice}")
            if any(a < d and c < b for a, b in spans for c, d in existing_spans.get(voice, [])):
                raise ValueError(f"Staged note collides with an existing sounding or scheduled note: {voice}")
        self._buffers[slot] = {
            "phrase_index": phrase_index, "start_tick": start, "end_tick": start + length,
            "events": staged, "source_event_ids": scheduled_ids, "parameters": dict(params),
            "partial_final_window": bool(result.get("partial_final_window", False)),
        }
        self._pending_slot = slot

    def cancel_pending(self) -> dict[str, Any]:
        """Discard B without changing A or any already scheduled note-off."""
        if self._pending_slot is None:
            return {"action": "NO_PENDING_PHRASE", "phrase_index": None}
        pending = self._buffers[self._pending_slot]
        self._buffers[self._pending_slot] = None
        self._pending_slot = None
        return {"action": "PENDING_PHRASE_CANCELLED", "phrase_index": pending["phrase_index"] if pending else None}

    def commit_boundary(self, current_tick: int, *, max_lateness_ticks: int = 0) -> dict[str, Any]:
        """Commit at the boundary, or a caller-bounded late poll; never early."""
        now = _integer(current_tick, "current_tick")
        allowance = _integer(max_lateness_ticks, "max_lateness_ticks")
        if self._pending_slot is None:
            raise RuntimeError("No staged phrase is ready to commit")
        pending = self._buffers[self._pending_slot]
        assert pending is not None
        boundary = pending["start_tick"]
        if now < boundary:
            raise RuntimeError(f"Too early to commit phrase; boundary={boundary}")
        if now - boundary > allowance:
            raise RuntimeError(f"Missed phrase boundary {boundary}; current_tick={now}")
        if self._last_pop_tick is not None and now < self._last_pop_tick:
            raise ValueError("MIDI clock moved backwards")
        self._scheduled.extend(pending["events"])
        self._scheduled.sort()
        self._active_slot = self._pending_slot
        self._pending_slot = None
        self._active_phrase_index = pending["phrase_index"]
        self._last_committed_phrase_index = self._active_phrase_index
        self._seen_event_ids.update(pending["source_event_ids"])
        return {
            "action": "PHRASE_COMMITTED", "phrase_index": self._active_phrase_index,
            "boundary_tick": boundary, "window_end_tick": pending["end_tick"],
            "late_by_ticks": now - boundary, "event_count": len(pending["events"]),
            "buffer_slot": self._active_slot, "parameters": dict(pending["parameters"]),
        }

    def pop_due(self, current_tick: int, *, max_lateness_ticks: int | None = None) -> list[dict[str, Any]]:
        """Drain in time order. In live mode drop overdue note-ons, keep active offs.

        An off is emitted only for its matching performed note; an off belonging
        to a dropped note cannot prematurely release a subsequent same pitch.
        """
        now = _integer(current_tick, "current_tick")
        if self._last_pop_tick is not None and now < self._last_pop_tick:
            raise ValueError("MIDI clock moved backwards")
        if max_lateness_ticks is not None:
            _integer(max_lateness_ticks, "max_lateness_ticks")
        self._last_pop_tick = now
        ends = {e.source_event_id: e.tick for e in self._scheduled if e.kind == "note_off"}
        due: list[dict[str, Any]] = []
        remaining: list[ScheduledEvent] = []
        for event in self._scheduled:
            if event.tick > now:
                remaining.append(event)
                continue
            if event.kind == "note_on":
                if max_lateness_ticks is not None and (
                    now - event.tick > max_lateness_ticks or ends.get(event.source_event_id, now + 1) <= now
                ):
                    self._dropped_late_note_ons += 1
                    continue
                existing = self._active_notes.get(event.voice)
                if existing is not None:
                    raise RuntimeError(f"Same-pitch note already active: {event.voice}; source={existing.source_event_id}")
                self._active_notes[event.voice] = event
                due.append(event.public(now))
            else:
                existing = self._active_notes.get(event.voice)
                if existing is not None and existing.source_event_id == event.source_event_id:
                    del self._active_notes[event.voice]
                    due.append(event.public(now))
                else:
                    self._suppressed_note_offs += 1
        self._scheduled = remaining
        return due

    def stop_track_at_boundary(self, track_token: str, current_tick: int, *,
                               release_active: bool = False) -> list[dict[str, Any]]:
        """Cancel future attacks; normal deep-sleep handoff retains sounding tails.

        Set release_active=True for an emergency note-off, not a normal N2 entry.
        Max owns its release envelope/fade; this function creates no audio DSP.
        """
        token = _identifier(track_token, "track_token")
        now = _integer(current_tick, "current_tick")
        if type(release_active) is not bool:
            raise ValueError("release_active must be boolean")
        if self._last_pop_tick is not None and now < self._last_pop_tick:
            raise ValueError("MIDI clock moved backwards")
        self._stopped_tracks.add(token)
        active_ids = {e.source_event_id for e in self._active_notes.values() if token in e.track}
        stop_events: list[dict[str, Any]] = []
        if release_active:
            for voice, note in list(self._active_notes.items()):
                if token in note.track:
                    event = ScheduledEvent(now, 0, note.track, "note_off", note.pitch, 0,
                                           note.channel, note.phrase_index, note.source_event_id)
                    stop_events.append(event.public(now))
                    del self._active_notes[voice]
            active_ids.clear()
        self._scheduled = [
            e for e in self._scheduled if token not in e.track
            or (e.kind == "note_off" and e.source_event_id in active_ids)
        ]
        if self._pending_slot is not None:
            pending = self._buffers[self._pending_slot]
            if pending is not None:
                pending["events"] = [e for e in pending["events"] if token not in e.track]
                pending["source_event_ids"] = {e.source_event_id for e in pending["events"] if e.kind == "note_on"}
        return sorted(stop_events, key=lambda e: (e["track"], e["channel"], e["pitch"]))

    def resume_track(self, track_token: str, *, confirmed_stage: str) -> None:
        """The controller must explicitly confirm W/N1 before permitting attacks."""
        if confirmed_stage not in {"W", "N1"}:
            raise ValueError("Only a reliable confirmed W/N1 stage may resume a track")
        self._stopped_tracks.discard(_identifier(track_token, "track_token"))

    def status(self) -> dict[str, Any]:
        return {
            "active_phrase_index": self._active_phrase_index,
            "pending_phrase_index": self._buffers[self._pending_slot]["phrase_index"] if self._pending_slot is not None else None,
            "active_buffer_slot": self._active_slot, "pending_buffer_slot": self._pending_slot,
            "queued_events": len(self._scheduled), "active_note_count": len(self._active_notes),
            "next_event_tick": self._scheduled[0].tick if self._scheduled else None,
            "dropped_late_note_ons": self._dropped_late_note_ons,
            "suppressed_note_offs": self._suppressed_note_offs,
            "stopped_tracks": sorted(self._stopped_tracks),
        }
