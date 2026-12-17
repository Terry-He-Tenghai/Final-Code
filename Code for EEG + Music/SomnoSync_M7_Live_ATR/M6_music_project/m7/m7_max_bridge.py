"""OSC transport for M7. Python sends performed notes; Max executes audio only.

velocity_scale in control packets is audit metadata. MIDI note velocities are
already scaled by Python and must never be multiplied again in the Max patch.
"""
from __future__ import annotations

import math
import socket
import struct
from typing import Any


TRACK_IDS = {
    "M6_W_Melody": 0, "M6_W_Chord_Accompaniment": 1, "M6_W_Bass_Support": 2,
    "M6_N1_Melody": 0, "M6_N1_Chord_Accompaniment": 1, "M6_N1_Bass_Support": 2,
    "M7_Melody": 0, "M7_Chord_Accompaniment": 1, "M7_Bass_Support": 2,
}


def _integer(value: Any, name: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be an integer in [{minimum}, {maximum}]")
    return value


def _number(value: Any, name: str, minimum: float, maximum: float) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be finite numeric in [{minimum}, {maximum}]")
    return float(value)


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or "\0" in value:
        raise ValueError(f"{name} must be a string without NUL")
    return value


def _osc_string(value: str) -> bytes:
    raw = _text(value, "OSC string").encode("utf-8") + b"\0"
    return raw + b"\0" * ((-len(raw)) % 4)


def encode_osc_message(address: str, args: list[Any]) -> bytes:
    address = _text(address, "OSC address")
    if not address.startswith("/") or any(c.isspace() for c in address):
        raise ValueError("OSC address must start with / and contain no whitespace")
    if not isinstance(args, list):
        raise TypeError("OSC arguments must be a list")
    tags, payload = [","], bytearray()
    for value in args:
        if type(value) is bool:
            tags.append("i")
            payload.extend(struct.pack(">i", int(value)))
        elif type(value) is int:
            _integer(value, "OSC integer", -(2 ** 31), 2 ** 31 - 1)
            tags.append("i")
            payload.extend(struct.pack(">i", value))
        elif type(value) is float:
            _number(value, "OSC float", -3.402823466e38, 3.402823466e38)
            tags.append("f")
            payload.extend(struct.pack(">f", value))
        elif isinstance(value, str):
            tags.append("s")
            payload.extend(_osc_string(value))
        else:
            raise TypeError(f"Unsupported OSC argument type: {type(value).__name__}")
    return _osc_string(address) + _osc_string("".join(tags)) + bytes(payload)


def note_event_to_osc(event: dict[str, Any]) -> tuple[str, list[Any]]:
    kind = event.get("kind")
    if kind not in {"note_on", "note_off"}:
        raise ValueError(f"Unsupported MIDI event kind: {kind}")
    track = event.get("track")
    if track not in TRACK_IDS:
        raise ValueError(f"Unknown M7 track: {track}")
    pitch = _integer(event.get("pitch"), "pitch", 0, 127)
    velocity = _integer(event.get("velocity"), "velocity", 1 if kind == "note_on" else 0, 127)
    channel = _integer(event.get("channel"), "channel", 0, 15)
    tick = _integer(event.get("tick", 0), "tick", 0, 2 ** 31 - 1)
    return "/somnosync/midi/note", [pitch, velocity if kind == "note_on" else 0, channel, TRACK_IDS[track], tick]


def phrase_commit_to_osc(commit: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    params = commit.get("parameters") or {}
    return [("/somnosync/phrase/commit", [
        _integer(commit.get("phrase_index"), "phrase_index", 0, 2 ** 31 - 1),
        _number(params.get("cutoff_hz", 0.0), "cutoff_hz", 0, 20000),
        _number(params.get("velocity_scale", 1.0), "velocity_scale", 0, 2),
    ])]


def _safe_hold(reason: Any, fade_after: Any = 30.0, fade_duration: Any = 15.0) -> list[tuple[str, list[Any]]]:
    return [("/somnosync/control/safe_hold", [
        _text(reason, "reason"),
        _number(fade_after, "fade_after_s", 0, 3600),
        _number(fade_duration, "fade_duration_s", 0, 3600),
    ])]


def control_to_osc(decision: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    mode = decision.get("mode")
    stage = decision.get("confirmed_stage", "UNKNOWN")
    if mode == "STOP_MELODY":
        if stage not in {"N2", "N3", "REM"}:
            raise ValueError("STOP_MELODY requires an explicit N2/N3/REM stage")
        return [("/somnosync/control/stop_melody", [stage])]
    if mode == "SAFE":
        return _safe_hold(
            decision.get("reason", "SAFE"), decision.get("fade_out_after_s", 30.0),
            decision.get("fade_duration_s", 15.0),
        )
    if mode == "DYNAMIC":
        if stage not in {"W", "N1"}:
            raise ValueError("DYNAMIC requires an explicit W/N1 stage")
        params = decision.get("parameters") or {}
        return [("/somnosync/control/profile", [
            stage, _number(params.get("cutoff_hz"), "cutoff_hz", 20, 20000),
            _number(params.get("velocity_scale"), "velocity_scale", 0, 2),
        ])]
    if mode == "HOLD":
        return []
    raise ValueError(f"Unsupported controller mode: {mode}")


def bed_to_osc(decision: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    """A continuous background control, independent of phrase-boundary MIDI."""
    if decision.get("mode") not in {"DYNAMIC", "STOP_MELODY"} or decision.get("signal_valid") is not True:
        return []
    stage = decision.get("confirmed_stage")
    cutoffs = {"W": 2500, "N1": 1200, "N2": 600, "N3": 300, "REM": 300}
    if stage not in cutoffs:
        return []
    arousal = decision.get("arousal_smoothed")
    # A is Phase O's calibrated alpha/theta arousal index; MIDI velocity is independent.
    gain = 0.7 if arousal is None else 0.25 + 0.75 * _number(arousal, "arousal", 0, 1)
    return [("/somnosync/control/bed", [stage, gain, cutoffs[stage]])]


def fallback_to_osc(decision: dict[str, Any]) -> list[tuple[str, list[Any]]]:
    """Preset command is a status identifier only; Python sends fallback notes.

    Max must not launch a second independent preset player: this would duplicate
    notes and restart the tune at the wrong position.
    """
    action = decision.get("action")
    if action in {"PLAY_W_FALLBACK", "PLAY_N1_FALLBACK"}:
        return [("/somnosync/fallback/play_preset", ["W" if action == "PLAY_W_FALLBACK" else "N1"])]
    if action == "KEEP_PAD_AND_PINK_NOISE":
        return [("/somnosync/control/deep_sleep", [_text(decision.get("reason", "NO_NEW_MELODY"), "reason")])]
    if action == "HOLD_CURRENT_SOFT_PROFILE":
        return _safe_hold(decision.get("reason", "SAFE"), decision.get("fade_out_after_s", 30.0),
                          decision.get("fade_duration_s", 15.0))
    if action == "FADE_TO_SAFE_SILENCE":
        return [("/somnosync/control/fade_to_silence", [
            _number(decision.get("fade_duration_s", 15.0), "fade_duration_s", 0, 3600),
            _text(decision.get("reason", "SAFE_TIMEOUT"), "reason"),
        ])]
    if action in {"HOLD_CURRENT_PROFILE", "NO_ACTION"}:
        return []
    raise ValueError(f"Unsupported fallback action: {action}")


class MaxOSCBridge:
    """UDP sender. Local send success does not assert receipt or audio execution."""

    def __init__(self, host: str = "127.0.0.1", port: int = 9000):
        self.address = (_text(host, "host"), _integer(port, "port", 1, 65535))
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, address: str, args: list[Any]) -> int:
        return self._socket.sendto(encode_osc_message(address, args), self.address)

    def send_many(self, messages: list[tuple[str, list[Any]]]) -> int:
        return sum(self.send(address, args) for address, args in messages)

    def send_note_events(self, events: list[dict[str, Any]]) -> int:
        return self.send_many([note_event_to_osc(event) for event in events])

    def send_control_decision(self, decision: dict[str, Any]) -> int:
        return self.send_many(control_to_osc(decision))

    def send_phrase_commit(self, commit: dict[str, Any]) -> int:
        return self.send_many(phrase_commit_to_osc(commit))

    def send_fallback_decision(self, decision: dict[str, Any]) -> int:
        return self.send_many(fallback_to_osc(decision))

    def send_heartbeat(self, sequence: int) -> int:
        return self.send("/somnosync/control/heartbeat", [_integer(sequence, "sequence", 0, 2 ** 31 - 1)])

    def send_transport_stop(self, reason: str = "END_OF_REPLAY") -> int:
        return self.send("/somnosync/transport/stop", [_text(reason, "reason")])

    def close(self) -> None:
        self._socket.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
