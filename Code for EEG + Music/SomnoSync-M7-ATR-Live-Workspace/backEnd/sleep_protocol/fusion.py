"""Common-clock buffers. Interpolation never substitutes for clock correction."""
from dataclasses import dataclass
import numpy as np
from .config import Packet

MODALITIES = ('eeg', 'eog', 'imu', 'emg')


@dataclass
class Stream:
    rate: float
    times: np.ndarray
    values: np.ndarray


class ScoringWindow(dict):
    """Scored samples plus contiguous earlier samples for filter initialization."""
    def __init__(self):
        super().__init__()
        self.context = {}


class FusionBuffer:
    def __init__(self, keep_s=90, modalities=MODALITIES):
        self.keep_s = keep_s
        self.modalities = tuple(modalities)
        if not self.modalities or len(set(self.modalities)) != len(self.modalities) or not set(self.modalities).issubset(MODALITIES):
            raise ValueError('Unknown or duplicate input modalities')
        self.streams = {}

    def add(self, packet: Packet):
        if packet.modality not in self.modalities:
            raise ValueError('Packet modality is not enabled for this input profile')
        t, x = np.asarray(packet.timestamps_s), np.asarray(packet.samples, dtype=float)
        if not np.isfinite(x).all() or not np.isfinite(t).all():
            raise ValueError('Nonfinite samples or timestamps')
        previous = self.streams.get(packet.modality)
        if previous is not None and t[0] <= previous.times[-1]:
            raise ValueError('Duplicate/out-of-order packet')
        discontinuity = False
        if previous is not None:
            if previous.rate != packet.sample_rate_hz or previous.values.shape[1] != x.shape[1]:
                raise ValueError('Rate/channel count changed within session')
            discontinuity = t[0] - previous.times[-1] > 1.5 / previous.rate
        if len(t) > 1:
            spacing = np.diff(t)
            if np.median(spacing) < .5 / packet.sample_rate_hz:
                raise ValueError('Timestamps inconsistent with declared sample rate')
            gaps = np.flatnonzero(spacing > 1.5 / packet.sample_rate_hz)
            if len(gaps):
                # Retain only the last contiguous segment; original packet is still recorded.
                # Observable gaps are not filled by interpolation or hidden by dejittering.
                t, x = t[gaps[-1] + 1:], x[gaps[-1] + 1:]
                discontinuity = True
        if previous is not None and not discontinuity:
            t = np.r_[previous.times, t]
            x = np.concatenate((previous.values, x))
        keep = t >= t[-1] - self.keep_s
        self.streams[packet.modality] = Stream(packet.sample_rate_hz, t[keep], x[keep])
        return discontinuity

    def snapshot(self, now_s, window_s, stale_s, context_s=0):
        missing = [m for m in self.modalities if m not in self.streams]
        if missing:
            return None, 'missing:' + ','.join(missing)
        if any(now_s - self.streams[m].times[-1] > stale_s for m in self.modalities):
            return None, 'stale_stream'
        end = min(self.streams[m].times[-1] for m in self.modalities)
        start = end - window_s
        result = ScoringWindow() if context_s else {}
        for m in self.modalities:
            s = self.streams[m]
            if s.times[0] > start + 1 / s.rate:
                return None, 'collecting_continuous_window'
            grid = end - np.arange(round(window_s * s.rate) - 1, -1, -1) / s.rate
            if grid[0] < s.times[0] - 1e-6:
                return None, 'collecting_continuous_window'
            # Clocks and continuity were checked before mapping onto sample grids.
            result[m] = (np.column_stack([np.interp(grid, s.times, s.values[:, c])
                                          for c in range(s.values.shape[1])]), s.rate)
            if context_s:
                count = max(0, min(round(context_s * s.rate),
                                   int(np.floor((grid[0] - s.times[0]) * s.rate + 1e-6))))
                context_grid = grid[0] - np.arange(count, 0, -1) / s.rate
                result.context[m] = np.column_stack([np.interp(context_grid, s.times, s.values[:, c])
                                                     for c in range(s.values.shape[1])])
        return (end, result), None

    def motion(self, config, modalities=('imu', 'emg')):
        """Fast veto over the latest 250ms, independent of the 30s stage window."""
        reasons, values = [], {}
        for m in modalities:
            if m not in self.streams:
                continue
            s = self.streams[m]
            x = s.values[-max(1, round(s.rate * .25)):]
            if m == 'imu':
                value = float(np.maximum(np.linalg.norm(x, axis=1) - 1, 0).max())
                threshold = config.thresholds.imu_enmo_g
            else:
                # Detrend to avoid confusing the electrode DC offset with tone.
                value = float(np.sqrt(np.mean((x - x.mean(axis=0)) ** 2)))
                threshold = config.thresholds.emg_rms_uv
            values[m] = value
            if value > threshold:
                reasons.append(m)
        return reasons, values
