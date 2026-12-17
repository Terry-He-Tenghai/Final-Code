"""Rolling four-bar MIDI phrase generator for SomnoSync M7 Lite v0.1.

The runtime source is the W reference MIDI plus the phrase skeleton and role map.
The selected N1 MIDI is never opened by this module.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any
import csv
import json
import hashlib
import io
import math
import time

try:
    import mido
except ImportError as exc:  # pragma: no cover
    raise ImportError("m7_generator requires the existing 'mido' package") from exc

try:
    from .m7_config import M7Config
except ImportError:  # direct script execution
    from m7_config import M7Config


@dataclass(frozen=True)
class NoteEvent:
    track_name: str
    track_index: int
    event_index: int
    channel: int
    pitch: int
    velocity: int
    start_tick: int
    end_tick: int
    role: str = ""
    section: str = ""
    phrase_candidate: str = ""
    score_skeleton_event_id: str = ""
    n1_action: str = ""

    @property
    def duration_ticks(self) -> int:
        return self.end_tick - self.start_tick


@dataclass(frozen=True)
class PreparedMaster:
    """Startup snapshot of W, roles and skeleton; never contains generated phrases.

    events are immutable source NoteEvents. The generator additionally clones
    them for each call, so chord merges cannot contaminate a later W phrase.
    track_programs entries are (source_track_name, MIDI_channel, program).
    """

    source_duration_tick: int
    ticks_per_beat: int
    tempo_us_per_beat: int
    phrase_duration_tick: int
    events: tuple[NoteEvent, ...]
    track_programs: tuple[tuple[str, int, int], ...]
    master_validation: dict[str, Any]
    config_signature: str


def _track_name(track: mido.MidiTrack, index: int) -> str:
    for msg in track:
        if msg.is_meta and msg.type == "track_name":
            return msg.name
    return f"track_{index}"


def _read_role_map(path: Path, *, data: bytes | None = None) -> dict[tuple[str, int], dict[str, str]]:
    mapping: dict[tuple[str, int], dict[str, str]] = {}
    text = (path.read_bytes() if data is None else data).decode("utf-8-sig")
    for row in csv.DictReader(io.StringIO(text, newline="")):
        key = (row["track"], int(row["event_index"]))
        if key in mapping:
            raise ValueError(f"Duplicate role-map event: {key}")
        mapping[key] = row
    return mapping


def _parse_notes(midi_path: Path, role_map: dict, *, data: bytes | None = None
                 ) -> tuple[mido.MidiFile, list[NoteEvent], int, int]:
    midi = mido.MidiFile(file=io.BytesIO(data)) if data is not None else mido.MidiFile(str(midi_path))
    if midi.type not in (0, 1) or midi.ticks_per_beat <= 0:
        raise ValueError("M7 requires a synchronized MIDI file with positive PPQ")
    ticks_per_beat = midi.ticks_per_beat
    tempo = 500000
    for track in midi.tracks:
        for msg in track:
            if msg.is_meta and msg.type == "set_tempo":
                tempo = msg.tempo
                break
        else:
            continue
        break

    events: list[NoteEvent] = []
    for track_index, track in enumerate(midi.tracks):
        name = _track_name(track, track_index)
        absolute_tick = 0
        event_index = 0
        active: dict[tuple[int, int], list[tuple[int, int, int]]] = {}
        for msg in track:
            absolute_tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                key = (msg.channel, msg.note)
                active.setdefault(key, []).append((absolute_tick, msg.velocity, event_index))
                event_index += 1
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                key = (msg.channel, msg.note)
                queue = active.get(key, [])
                if not queue:
                    raise ValueError(f"Orphan note_off in {name}: channel={msg.channel}, pitch={msg.note}, tick={absolute_tick}")
                start_tick, velocity, idx = queue.pop(0)
                if absolute_tick <= start_tick:
                    raise ValueError(f"Non-positive note duration in {name}: event={idx}")
                role = role_map.get((name, idx), {})
                events.append(NoteEvent(
                    track_name=name,
                    track_index=track_index,
                    event_index=idx,
                    channel=msg.channel,
                    pitch=msg.note,
                    velocity=velocity,
                    start_tick=start_tick,
                    end_tick=absolute_tick,
                    role=role.get("role", ""),
                    section=role.get("section", ""),
                    phrase_candidate=role.get("phrase_candidate", ""),
                    score_skeleton_event_id=role.get("score_skeleton_event_id", ""),
                    n1_action=role.get("n1_action", ""),
                ))
        if any(active.values()):
            raise ValueError(f"Unclosed note_on in {name}")
    events.sort(key=lambda e: (e.track_index, e.event_index))
    return midi, events, ticks_per_beat, tempo


def _is_core_anchor(event: NoteEvent, core_ids: set[int], octave_times: set[float],
                    ticks_per_beat: int, tempo: int) -> bool:
    start_s = mido.tick2second(event.start_tick, ticks_per_beat, tempo)
    if event.track_name == "M6_W_Melody":
        if event.section == "CODA":
            return True
        if event.section in {"A", "B", "C"} and event.score_skeleton_event_id:
            if int(event.score_skeleton_event_id) in core_ids:
                return True
        if event.role == "octave_doubling_layer":
            return any(abs(start_s - t) <= 0.002 for t in octave_times)
    return False


def _select_melody_events(events: list[NoteEvent], requested_density: float,
                           core_ids: set[int], octave_times: set[float],
                           ticks_per_beat: int, tempo: int,
                           phrase_start_tick: int, phrase_end_tick: int,
                           n1_density_floor: float
                           ) -> tuple[set[int], dict[str, Any]]:
    # Density is applied independently to the current four-bar window. This is
    # essential: a low target must not delete early phrases while leaving later
    # phrases untouched.
    melody = [
        e for e in events
        if e.track_name == "M6_W_Melody"
        and phrase_start_tick <= e.start_tick < phrase_end_tick
    ]
    core = [e for e in melody if _is_core_anchor(e, core_ids, octave_times, ticks_per_beat, tempo)]
    optional = [e for e in melody if e not in core]

    progress = 1.0 if n1_density_floor >= 1.0 else (
        (requested_density - n1_density_floor) / (1.0 - n1_density_floor)
    )
    progress = max(0.0, min(1.0, progress))
    target_count = len(core) + int(round((len(melody) - len(core)) * progress))
    to_delete = max(0, len(melody) - target_count)

    def deletion_priority(event: NoteEvent) -> tuple[int, int]:
        if event.role in {"added_arrangement_event_unclassified", "octave_doubling_layer"}:
            priority = 0  # ornament / arrangement layer first
        elif event.role == "theme_skeleton_anchor":
            priority = 1  # non-core score connector / passing material
        else:
            priority = 2  # unknown secondary material last
        return priority, event.start_tick

    deletion_order = sorted(optional, key=deletion_priority)
    deleted = deletion_order[:to_delete]
    deleted_indices = {e.event_index for e in deleted}
    selected = {e.event_index for e in melody if e.event_index not in deleted_indices}
    selected.update(e.event_index for e in core)
    report = {
        "source_melody_events": len(melody),
        "core_anchor_events": len(core),
        "target_melody_events": target_count,
        "actual_selected_melody_events": len(selected),
        "actual_melody_density": len(selected) / len(melody) if melody else 1.0,
        "requested_melody_density": requested_density,
        "interpolation_progress_from_n1": progress,
        "anchor_retention": 1.0,
        "deleted_by_priority": {
            "ornament_or_arrangement": sum(e.role in {"added_arrangement_event_unclassified", "octave_doubling_layer"} for e in deleted),
            "non_core_theme_connector": sum(e.role == "theme_skeleton_anchor" for e in deleted),
            "other": sum(e.role not in {"added_arrangement_event_unclassified", "octave_doubling_layer", "theme_skeleton_anchor"} for e in deleted),
        },
        "density_floor_applied": target_count == len(core) and requested_density <= n1_density_floor,
    }
    return selected, report


def _apply_chord_merges(events: list[NoteEvent], chord_density: float,
                        density_bounds: dict[str, float]) -> tuple[list[NoteEvent], int]:
    chord_events = [e for e in events if e.track_name == "M6_W_Chord_Accompaniment"]
    n1 = float(density_bounds["N1"])
    w = float(density_bounds["W"])
    if w <= n1:
        return events, 0
    progress_to_n1 = max(0.0, min(1.0, (w - chord_density) / (w - n1)))
    merge_groups = int(round(3 * progress_to_n1))
    groups = [
        (3740, 4180),
        (14300, 14740),
        (24860, 25300),
    ][:merge_groups]
    remove_ids: set[int] = set()
    replacements: dict[int, int] = {}
    chord_pitches = {55, 59, 62, 65}
    for first_tick, second_tick in groups:
        for pitch in chord_pitches:
            first = next((e for e in chord_events if e.start_tick == first_tick and e.pitch == pitch), None)
            second = next((e for e in chord_events if e.start_tick == second_tick and e.pitch == pitch), None)
            if first and second:
                replacements[id(first)] = max(first.end_tick, second.end_tick)
                remove_ids.add(id(second))
    result = []
    for event in events:
        if id(event) in remove_ids:
            continue
        if id(event) in replacements:
            event = replace(event, end_tick=replacements[id(event)])
        result.append(event)
    return result, len(remove_ids)



def _validate_master_alignment(config: M7Config, events: list[NoteEvent],
                               ticks_per_beat: int, tempo: int,
                               skeleton: dict[str, Any], hashes: dict[str, str]
                               ) -> dict[str, Any]:
    expected_hash = skeleton.get("sources", {}).get("midi_w_sha256")
    actual_hash = hashes["source_w"]
    if expected_hash != actual_hash:
        raise ValueError("W master SHA-256 does not match the phrase skeleton reference")
    score_meter = skeleton.get("score_metadata", {}).get("time_signature")
    if score_meter and score_meter != "3/4":
        raise ValueError(f"Unexpected score skeleton meter: {score_meter}")
    midi_meta = skeleton.get("midi_metadata", {})
    configured_bpm = float(config.raw["generation"]["tempo_bpm"])
    actual_bpm = 60_000_000.0 / float(tempo)
    if abs(actual_bpm - configured_bpm) > 0.01:
        raise ValueError(f"W MIDI tempo ({actual_bpm:.3f} BPM) does not match M7 config ({configured_bpm:.3f} BPM)")
    if int(midi_meta.get("tempo_bpm", config.raw["generation"]["tempo_bpm"])) != int(configured_bpm):
        raise ValueError("Phrase skeleton tempo does not match M7 generation configuration")
    if midi_meta.get("time_signature", "3/4") != "3/4":
        raise ValueError("W MIDI meter does not match M7 Lite 3/4 configuration")

    rules = config.raw["anchor_policy"]
    core_ids = set(int(x) for x in rules["core_score_event_ids"])
    octave_times = set(float(x) for x in rules["keep_octave_absolute_times_s"])
    melody = [e for e in events if e.track_name == "M6_W_Melody"]
    protected = [e for e in melody if _is_core_anchor(e, core_ids, octave_times, ticks_per_beat, tempo)]
    counts = {
        section: sum(1 for e in protected if e.section == section)
        for section in ("A", "B", "C", "CODA")
    }
    if counts != {"A": 28, "B": 28, "C": 32, "CODA": 14}:
        raise ValueError(f"Scheme A protected-anchor layout mismatch: {counts}")
    if len(protected) != 102:
        raise ValueError(f"Scheme A must protect 102 melody events, found {len(protected)}")
    source_end = max(e.end_tick for e in events)
    duration = mido.tick2second(source_end, ticks_per_beat, tempo)
    if abs(duration - float(midi_meta.get("duration_s", duration))) > 0.002:
        raise ValueError("W MIDI duration does not match the phrase skeleton")
    for key, track_name in (("melody_events", "M6_W_Melody"),
                            ("chord_events", "M6_W_Chord_Accompaniment"),
                            ("bass_events", "M6_W_Bass_Support")):
        if key in midi_meta and int(midi_meta[key]) != sum(e.track_name == track_name for e in events):
            raise ValueError(f"W MIDI {key} count does not match the phrase skeleton")
    return {
        "master_sha256": actual_hash,
        "source_sha256": dict(hashes),
        "protected_melody_events": len(protected),
        "protected_by_section": counts,
        "source_duration_tick": source_end,
    }


def _config_signature(config: M7Config) -> str:
    relevant = {
        "paths": [str(config.source_w), str(config.role_map), str(config.skeleton)],
        "generation": config.raw["generation"],
        "anchor_policy": config.raw["anchor_policy"],
        "music_bounds": config.raw["music_bounds"],
        "source_sha256": config.raw.get("source_sha256", {}),
    }
    return hashlib.sha256(json.dumps(relevant, sort_keys=True, allow_nan=False).encode()).hexdigest()


def prepare_master(config: M7Config) -> PreparedMaster:
    """Read/validate W, roles and skeleton once at startup; no N1 MIDI is opened.

    All three fingerprints are recorded. W is checked against the skeleton's
    fixed fingerprint; optional config.source_sha256 verifies additional pinned
    fingerprints. Role rows are checked against their exact W note events.
    """
    data = {"source_w": config.source_w.read_bytes(), "role_map": config.role_map.read_bytes(),
            "skeleton": config.skeleton.read_bytes()}
    hashes = {name: hashlib.sha256(value).hexdigest() for name, value in data.items()}
    expected = config.raw.get("source_sha256", {})
    if not isinstance(expected, dict) or any(name not in hashes for name in expected):
        raise ValueError("source_sha256 must map source_w/role_map/skeleton to expected hashes")
    for name, value in expected.items():
        if value != hashes[name]:
            raise ValueError(f"{name} SHA-256 mismatch")
    roles = _read_role_map(config.role_map, data=data["role_map"])
    skeleton = json.loads(data["skeleton"].decode("utf-8-sig"))
    midi, events, tpb, tempo = _parse_notes(config.source_w, roles, data=data["source_w"])
    if not events:
        raise ValueError("W master has no note events")
    for track in midi.tracks:
        for msg in track:
            if msg.type == "set_tempo" and msg.tempo != tempo:
                raise ValueError("M7 Lite requires one constant source tempo")
            if msg.type == "time_signature" and (msg.numerator, msg.denominator) != (3, 4):
                raise ValueError("M7 Lite requires source MIDI meter 3/4")
    source_keys = {(e.track_name, e.event_index) for e in events}
    if set(roles) != source_keys:
        raise ValueError("Role map must cover each W note event exactly once")
    for event in events:
        row = roles[(event.track_name, event.event_index)]
        start_s, end_s = float(row["start_s"]), float(row["end_s"])
        if (int(row["pitch"]) != event.pitch or int(row["velocity"]) != event.velocity
            or not math.isfinite(start_s) or not math.isfinite(end_s)
            or abs(start_s - mido.tick2second(event.start_tick, tpb, tempo)) > 0.002
            or abs(end_s - mido.tick2second(event.end_tick, tpb, tempo)) > 0.002):
            raise ValueError(f"Role map does not match W event {event.track_name}:{event.event_index}")
    validation = _validate_master_alignment(config, events, tpb, tempo, skeleton, hashes)
    validation["role_rows_verified"] = len(roles)
    validation["pinned_hashes_verified"] = sorted(set(expected) | {"source_w"})
    programs: list[tuple[str, int, int]] = []
    for track_index, track in enumerate(midi.tracks):
        name = _track_name(track, track_index)
        channels = sorted({e.channel for e in events if e.track_index == track_index})
        for channel in channels:
            program = next((msg.program for msg in track if msg.type == "program_change"
                            and msg.channel == channel), 0)
            programs.append((name, channel, program))
    return PreparedMaster(
        source_duration_tick=max(e.end_tick for e in events), ticks_per_beat=tpb,
        tempo_us_per_beat=tempo,
        phrase_duration_tick=int(round(mido.second2tick(config.phrase_seconds, tpb, tempo))),
        events=tuple(events), track_programs=tuple(programs), master_validation=validation,
        config_signature=_config_signature(config),
    )


def _write_phrase_midi(notes: list[dict[str, Any]], master: PreparedMaster, path: Path) -> None:
    midi = mido.MidiFile(ticks_per_beat=master.ticks_per_beat)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=master.tempo_us_per_beat, time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=3, denominator=4, time=0))
    midi.tracks.append(meta)
    programs = {(track, channel): program for track, channel, program in master.track_programs}
    for name in dict.fromkeys(note["track"] for note in notes):
        track_notes = [note for note in notes if note["track"] == name]
        track = mido.MidiTrack()
        track.append(mido.MetaMessage("track_name", name=name.replace("M6_W_", "M7_"), time=0))
        for channel in sorted({note["channel"] for note in track_notes}):
            track.append(mido.Message("program_change", channel=channel,
                                      program=programs.get((name, channel), 0), time=0))
        timeline = [(note[key], kind, note) for note in track_notes
                    for key, kind in (("start_tick", 1), ("end_tick", 0))]
        timeline.sort(key=lambda item: (item[0], item[1]))
        previous_tick = 0
        for tick, kind, note in timeline:
            track.append(mido.Message("note_on" if kind else "note_off", channel=note["channel"],
                                      note=note["pitch"], velocity=note["velocity"] if kind else 0,
                                      time=tick - previous_tick))
            previous_tick = tick
        track.append(mido.MetaMessage("end_of_track", time=0))
        midi.tracks.append(track)
    path.parent.mkdir(parents=True, exist_ok=True)
    midi.save(str(path))


def generate_phrase(
    config: M7Config,
    phrase_index: int,
    parameters: dict[str, float],
    *,
    output_path: str | Path | None = None,
    prepared: PreparedMaster | None = None,
    write_midi: bool = True,
) -> dict[str, Any]:
    """Generate one rolling phrase (four bars; final tail may be shorter).

    phrase_index is zero-based. For the 120 s M6 source, indices 0..12 are
    9-second windows and index 13 is the final 3-second tail.
    """
    generation_started = time.perf_counter()
    if type(phrase_index) is not int or phrase_index < 0:
        raise ValueError("phrase_index must be a non-negative integer")
    if type(write_midi) is not bool:
        raise ValueError("write_midi must be boolean")
    if not isinstance(parameters, dict):
        raise ValueError("parameters must be an object")
    required = {"melody_density", "velocity_scale", "duration_scale", "chord_density", "cutoff_hz"}
    missing = required - parameters.keys()
    if missing:
        raise ValueError(f"Missing generation parameters: {sorted(missing)}")
    for key, value in parameters.items():
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError(f"{key} must be finite numeric (booleans are not numbers)")
    density = float(parameters["melody_density"])
    chord_density = float(parameters["chord_density"])
    if not 0.0 <= density <= 1.0 or not 0.0 <= chord_density <= 1.0:
        raise ValueError("melody_density and chord_density must be in [0, 1]")
    if float(parameters["velocity_scale"]) <= 0 or float(parameters["duration_scale"]) <= 0:
        raise ValueError("velocity_scale and duration_scale must be positive")
    if not 20 <= parameters["cutoff_hz"] <= 20000:
        raise ValueError("cutoff_hz must be in [20, 20000]")

    master = prepare_master(config) if prepared is None else prepared
    if not isinstance(master, PreparedMaster) or master.config_signature != _config_signature(config):
        raise ValueError("Prepared master does not match this M7 configuration")
    events = [replace(event) for event in master.events]
    tpb, tempo = master.ticks_per_beat, master.tempo_us_per_beat
    master_validation = dict(master.master_validation)
    rules = config.raw["anchor_policy"]
    core_ids = set(int(x) for x in rules["core_score_event_ids"])
    octave_times = set(float(x) for x in rules["keep_octave_absolute_times_s"])

    source_duration_s = mido.tick2second(master.source_duration_tick, tpb, tempo)
    start_tick = phrase_index * master.phrase_duration_tick
    if start_tick >= master.source_duration_tick:
        raise IndexError(f"phrase_index {phrase_index} starts after source duration ({source_duration_s:.3f}s)")
    end_tick = min(start_tick + master.phrase_duration_tick, master.source_duration_tick)
    start_s = mido.tick2second(start_tick, tpb, tempo)
    end_s = mido.tick2second(end_tick, tpb, tempo)
    partial = end_tick - start_tick < master.phrase_duration_tick

    selected_melody, melody_report = _select_melody_events(
        events, density, core_ids, octave_times, tpb, tempo, start_tick, end_tick,
        float(config.raw["music_bounds"]["melody_density"]["N1"])
    )
    events, merged_chord_notes = _apply_chord_merges(
        events, chord_density, config.raw["music_bounds"]["chord_density"]
    )

    melody_track_name = "M6_W_Melody"
    retained = []
    for event in events:
        # Each phrase owns note onsets inside its window. Notes may sustain past
        # the boundary; the event queue carries their note-off across windows.
        if not (start_tick <= event.start_tick < end_tick):
            continue
        if event.track_name == melody_track_name and event.event_index not in selected_melody:
            continue
        retained.append(event)

    # Inside this window, deleted notes leave room for the preceding retained
    # note. Outside it, the next W onset is the safe bound: the next window's u
    # is not known yet and may retain every W note. The source end is also fixed.
    retained_onsets = sorted({e.start_tick for e in retained if e.track_name == melody_track_name})
    next_window_onset = min((e.start_tick for e in master.events
                            if e.track_name == melody_track_name and e.start_tick >= end_tick),
                           default=master.source_duration_tick)
    output_notes = []
    for event in retained:
        clipped_start = event.start_tick
        clipped_end = event.end_tick
        if event.track_name == melody_track_name:
            following = next((tick for tick in retained_onsets if tick > event.start_tick), next_window_onset)
            cap = min(following, master.source_duration_tick)
            # Cap before multiplying, so even a huge finite input cannot overflow.
            stretch_scale = min(float(parameters["duration_scale"]),
                                (cap - event.start_tick) / event.duration_ticks)
            stretched = int(round(event.duration_ticks * stretch_scale))
            proposed_end = event.start_tick + stretched
            clipped_end = min(max(event.end_tick, proposed_end), cap)
        velocity = max(1, int(round(event.velocity * min(float(parameters["velocity_scale"]),
                                                       127.0 / event.velocity))))
        output_notes.append({
            "source_event_id": f"{event.track_name}:{event.event_index}",
            "absolute_start_tick": event.start_tick,
            "absolute_end_tick": event.end_tick,
            "continuation": event.start_tick < start_tick,
            "track": event.track_name,
            "channel": event.channel,
            "pitch": event.pitch,
            "velocity": velocity,
            "start_tick": clipped_start - start_tick,
            "end_tick": max(clipped_start - start_tick + 1, clipped_end - start_tick),
            "role": event.role,
        })

    written_path = None
    if write_midi:
        path = Path(output_path) if output_path is not None else (
            config.project_root / "outputs" / "m7_smoke_test" / f"m7_phrase_{phrase_index:02d}.mid"
        )
        _write_phrase_midi(output_notes, master, path)
        written_path = str(path)

    melody_out = sum(1 for n in output_notes if n["track"] == melody_track_name)
    chord_out = sum(1 for n in output_notes if n["track"] == "M6_W_Chord_Accompaniment")
    bass_out = sum(1 for n in output_notes if n["track"] == "M6_W_Bass_Support")
    result = {
        "success": True,
        "master_validation": master_validation,
        "phrase_index": phrase_index,
        "start_s": round(start_s, 6),
        "end_s": round(end_s, 6),
        "duration_s": round(end_s - start_s, 6),
        "start_tick_absolute": start_tick,
        "window_duration_tick": end_tick - start_tick,
        "partial_final_window": partial,
        "output_midi": written_path,
        "parameters": {k: float(v) for k, v in parameters.items()},
        "source_melody_events_in_phrase": melody_report["source_melody_events"],
        "target_melody_events_in_phrase": melody_report["target_melody_events"],
        "requested_melody_density": melody_report["requested_melody_density"],
        "actual_melody_density_in_phrase": round(melody_report["actual_melody_density"], 6),
        "core_anchor_events_in_phrase": melody_report["core_anchor_events"],
        "density_floor_applied": melody_report["density_floor_applied"],
        "anchor_retention": 1.0,
        "melody_events_in_phrase": melody_out,
        "unique_source_events_in_phrase": len({n["source_event_id"] for n in output_notes}),
        "events": [
            {
                "source_event_id": n["source_event_id"],
                "track": n["track"],
                "channel": n["channel"],
                "pitch": n["pitch"],
                "velocity": n["velocity"],
                "start_tick": n["start_tick"],
                "duration_tick": n["end_tick"] - n["start_tick"],
                "absolute_start_tick": n["absolute_start_tick"],
                "absolute_end_tick": n["end_tick"] + start_tick,
                "role": n["role"],
            }
            for n in output_notes
        ],
        "chord_events_in_phrase": chord_out,
        "bass_events_in_phrase": bass_out,
        "chord_note_events_merged_full_source": merged_chord_notes,
        "generation_time_ms": round((time.perf_counter() - generation_started) * 1000.0, 3),
        "cutoff_hz_note": "Metadata only in MIDI-only phase; no audible LPF change until audio engine integration."
    }
    return result
