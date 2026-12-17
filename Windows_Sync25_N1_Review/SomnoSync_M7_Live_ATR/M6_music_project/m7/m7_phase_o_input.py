"""Poll the local Phase O status without blocking the music event clock."""

import json
import math
from http.client import HTTPException
import threading
import os
from queue import SimpleQueue, Empty
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen


class PhaseOInput:
    def __init__(self, base_url):
        url = urlsplit(base_url)
        if (url.scheme not in {"http", "https"} or url.hostname not in {"localhost", "127.0.0.1", "::1"}
                or url.path not in {"", "/"} or url.query or url.fragment or url.username):
            raise ValueError("Use the local Phase O base URL, for example http://127.0.0.1:8000")
        self.url = base_url.rstrip("/") + "/api/sleep-protocol/status"
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._sample = None
        self._session = None
        self._elapsed = -1.0
        self._delivered = None
        self.telemetry_path = None
        self.reports = SimpleQueue()
        self._log_failed=False

    def __enter__(self):
        self.thread = threading.Thread(target=self._poll, daemon=True, name="m7-phase-o")
        self.thread.start()
        return self

    def __exit__(self, *_exc):
        self._stop.set()
        self.thread.join(timeout=1.5)
        if not self.thread.is_alive():self._flush()

    def publish(self, frame, decision, samples=()):
        if self.telemetry_path is None or self._log_failed or frame.get("session_s") is None:return
        self.reports.put(dict(session_s=frame['session_s'],pid=os.getpid(),mode=decision['mode'],
            stage=decision['confirmed_stage'],reason=decision['reason'],confidence=frame.get('confidence'),
            input_stage=frame.get('stage'),epoch_end_s=frame.get('phase_o_epoch_end_s'),
            confidence_source=frame.get('confidence_source'),
            map_id=frame.get('map_id'),feature_end_s=frame.get('phase_o_feature_end_s'),
            control_s=frame.get('timestamp'),history=[v for _,v in samples],
            first_history_s=samples[0][0] if samples else None,
            A_mean=decision.get('arousal_smoothed'),u=(decision.get('parameters') or {}).get('interpolation_u'),
            source=decision.get('parameter_source')))

    def _flush(self):
        # Local observation log only. Keep disk I/O off the music scheduling thread.
        if self.telemetry_path is None or self.reports.empty() or self._log_failed:return
        try:
            with self.telemetry_path.open('a',encoding='utf-8') as stream:
                while True:
                    try:item=self.reports.get_nowait()
                    except Empty:break
                    stream.write(json.dumps(item,allow_nan=False,separators=(',',':'))+'\n')
        except (OSError,ValueError) as exc:
            self._log_failed=True
            print('Controller monitoring log unavailable:',exc,flush=True)

    def _poll(self):
        while not self._stop.is_set():
            try:
                with urlopen(self.url, timeout=0.75) as response:
                    status = json.load(response)
                self.observe_status(status, time.monotonic())
            except (URLError, OSError, ValueError, HTTPException):
                # A stalled or malformed server cannot refresh the last observation.
                pass
            self._flush()
            self._stop.wait(0.25)

    def observe_status(self, status, received_at):
        with self._lock:
            if not isinstance(status, dict):
                return
            session = status.get("id")
            if self._session is not None and session != self._session:
                self._sample = None
                return
            source = status.get("m7_atr_input")
            if status.get("running") is not True or not session or not isinstance(source, dict):
                self._sample = None
                return
            elapsed = source.get("elapsed_s")
            if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed <= self._elapsed:
                return
            self._session, self._elapsed = session, elapsed
            self._sample = (received_at, source)

    def frame(self, now_s, received_at=None):
        received_at = time.monotonic() if received_at is None else received_at
        with self._lock:
            sample = self._sample
        if sample is None or received_at - sample[0] > 1.5:
            key = ("unavailable",)
            source = {"signal_valid": False, "quality_reasons": ["phase_o_status_unavailable"]}
        else:
            source = sample[1]
            key = tuple(source.get(k) for k in ("feature_end_s", "epoch_end_s", "stage", "signal_valid"))
        if key == self._delivered:
            return None
        self._delivered = key
        return {
            "session_s":source.get("elapsed_s"),"map_id":source.get("mapping"),"timestamp": now_s, "stage": source.get("stage", "UNKNOWN"),
            "allow_return_preset":source.get("allow_return_preset") is True,"preset_candidate":source.get("preset_candidate") is True,"confidence_source":source.get("confidence_source"),
            "confidence": source.get("confidence"), "arousal": source.get("arousal"),
            "signal_valid": source.get("signal_valid") is True, "input_source": "phase_o_alpha_theta",
            "quality_reasons": source.get("quality_reasons", []),
            "phase_o_feature_end_s": source.get("feature_end_s"),
            "phase_o_epoch_end_s": source.get("epoch_end_s"),
            "log_alpha_theta": source.get("log_alpha_theta"),
        }
