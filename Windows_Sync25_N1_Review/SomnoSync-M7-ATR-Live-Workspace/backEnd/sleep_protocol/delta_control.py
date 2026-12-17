"""Causal Delta control. No future samples, sleep decisions, or phase-lock claim."""
from collections import deque
import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi
from .timing import DEFAULT_DELTA_PLAYOUT_S, MIN_DELTA_SOURCE_AGE_LIMIT_S

WARMUP_S = 10.
PLAYOUT_S = DEFAULT_DELTA_PLAYOUT_S
VERSION = 'causal-delta-low-latency-20261030'


class DeltaControl:
    def __init__(self, full_scale=187500., scale_uv=50., playout_s=PLAYOUT_S):
        if not np.isfinite(playout_s) or not 0 <= playout_s <= .5:
            raise ValueError('Delta playout must be between 0 and 0.5 seconds')
        self.full_scale, self.scale_uv = full_scale, scale_uv
        self.playout_s = float(playout_s)
        self.rate = self.last_time = self.last_raw = self.segment_start = None
        self.same = 0
        self.zi = None
        self.recent = deque()

    def feed(self, times, values, rate):
        """Return native-rate Delta, bounded envelope, validity; never modify input."""
        t, x = np.asarray(times, float), np.asarray(values, float)
        if len(t) != len(x) or rate < 20:
            raise ValueError('Invalid Delta input shape or sampling rate')
        if self.rate != rate:
            self.rate = rate
            self.sos = butter(4, [.5, 4], fs=rate, btype='bandpass', output='sos')
            self.zi = self.segment_start = self.last_time = self.last_raw = None
            self.same = 0
            self.recent.clear()
        breaks = np.zeros(len(t), bool)
        usable = np.zeros(len(t), bool)
        for i, (stamp, value) in enumerate(zip(t, x)):
            gap = self.last_time is None or not 0 < stamp-self.last_time <= 1.5/rate
            if gap:
                self.same, self.last_raw = 0, None
            self.same = self.same+1 if value == self.last_raw else 1
            usable[i] = np.isfinite(value) and abs(value) < .98*self.full_scale and self.same < 2*rate
            breaks[i] = gap or not usable[i] or (i > 0 and not usable[i-1])
            self.last_time, self.last_raw = stamp, value
        d = np.zeros(len(t)); valid = np.zeros(len(t), bool)
        bounds = np.unique(np.r_[0, np.flatnonzero(breaks), len(t)])
        for a, b in zip(bounds[:-1], bounds[1:]):
            if breaks[a]:
                self.zi = self.segment_start = None
            if not usable[a]:
                continue
            if self.zi is None:
                self.zi = sosfilt_zi(self.sos)*x[a]
                self.segment_start = t[a]
            filtered, self.zi = sosfilt(self.sos, x[a:b], zi=self.zi)
            ready = t[a:b]-self.segment_start >= WARMUP_S
            d[a:b] = np.where(ready, filtered, 0.)
            valid[a:b] = ready
        env = np.where(valid, .6+.4*np.tanh(d/self.scale_uv), 0.)
        self.recent.extend(zip(t.tolist(), d.tolist(), env.tolist(), valid.tolist()))
        if len(t):
            while self.recent and self.recent[0][0] < t[-1]-4:
                self.recent.popleft()
        return d, env, valid

    def status(self, elapsed, stale_s=2.):
        result = dict(version=VERSION, valid=False, delta_uv=0., envelope=0.,
                      source_time_s=None, playout_delay_s=self.playout_s, warmup_s=WARMUP_S,
                      effective_delay_s=None, sample_age_s=None, sampling_mode=None,
                      buffer_limited=False, timing_scope='host_timestamp_to_control_not_ADC_to_ear',
                      scale_uv=self.scale_uv, band_hz=[.5, 4], phase_locked=False)
        if not self.recent or elapsed-self.recent[-1][0] > stale_s:
            result['reason'] = 'delta_waiting_for_eeg'
            return result
        values = np.asarray(self.recent)
        # A received sample with a future-dated timestamp never supplies this
        # control tick, including in the zero-buffer engineering setting.
        values = values[values[:, 0] <= elapsed]
        if not len(values):
            result['reason'] = 'delta_buffering'
            return result
        age = float(elapsed-values[-1, 0])
        limit = min(stale_s, max(MIN_DELTA_SOURCE_AGE_LIMIT_S, self.playout_s+1/self.rate+1e-9))
        result.update(sample_age_s=age, source_age_limit_s=limit)
        if age > limit:
            result['reason'] = 'delta_latency_exceeded'
            return result
        target = elapsed-self.playout_s
        if target >= values[-1, 0]:
            # Use an actually received past sample, never extrapolate a future
            # waveform. Record its real timestamp age rather than claiming the
            # requested buffer was achieved during arrival jitter.
            if not values[-1, 3]:
                result['reason'] = 'delta_warmup_or_gap'
                return result
            source_time, value = float(values[-1, 0]), float(values[-1, 1])
            result.update(valid=True, delta_uv=value, envelope=float(.6+.4*np.tanh(value/self.scale_uv)),
                          source_time_s=source_time, effective_delay_s=elapsed-source_time,
                          buffer_limited=age > self.playout_s+1e-9,
                          sampling_mode='latest_received_past_sample', reason='delta_live')
            return result
        right = int(np.searchsorted(values[:, 0], target))
        if right == 0 or right >= len(values):
            result['reason'] = 'delta_buffering'
            return result
        a, b = values[right-1], values[right]
        if not a[3] or not b[3] or b[0]-a[0] > 1.5/self.rate:
            result['reason'] = 'delta_warmup_or_gap'
            return result
        value = float(np.interp(target, [a[0], b[0]], [a[1], b[1]]))
        result.update(valid=True, delta_uv=value, envelope=float(.6+.4*np.tanh(value/self.scale_uv)),
                      source_time_s=target, effective_delay_s=elapsed-target,
                      sampling_mode='past_interpolation', reason='delta_live')
        return result


def write_wavs(signal, metadata, output):
    """Scientific FLOAT WAV + envelope. Missing time remains silence with a mask."""
    import csv, json
    from pathlib import Path
    import soundfile as sf
    output = Path(output)
    config = metadata.get('config') or {}
    rate = int(round(signal.rate))
    if not np.isclose(rate, signal.rate):
        raise ValueError('Delta WAV requires an integer native sampling rate')
    # Historical sessions without this setting used the original 0.5 s buffer.
    configured_playout = config.get('delta_playout_s', .5)
    processor = DeltaControl(config.get('raw_full_scale_uv', 187500), config.get('delta_scale_uv', 50), configured_playout)
    times, raw = signal.times, signal.values_uv
    count = int(round((times[-1]-times[0])*rate))+1
    delta, envelope, valid = np.zeros(count), np.zeros(count), np.zeros(count, bool)
    seen = np.zeros(count, bool)
    for a in range(0, len(times), 5000):
        t = times[a:a+5000]
        d, e, v = processor.feed(t, raw[a:a+5000], signal.rate)
        indices = np.rint((t-times[0])*rate).astype(int)
        for index, value, env, ok in zip(indices, d, e, v):
            if seen[index]:
                delta[index], envelope[index], valid[index] = 0., 0., False
            else:
                delta[index], envelope[index], valid[index] = value, env, ok
            seen[index] = True
    sf.write(output/'delta.wav', (delta/1000).astype('float32'), rate, subtype='FLOAT')
    sf.write(output/'delta-envelope.wav', envelope.astype('float32'), rate, subtype='FLOAT')
    with (output/'delta-wav.csv').open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f)
        w.writerow(['receiver_session_s', 'causal_delta_uv', 'envelope', 'valid', 'sample_received'])
        w.writerows((float(times[0]+i/rate), delta[i], envelope[i], int(valid[i]), int(seen[i])) for i in range(count))
    summary = dict(version=VERSION, channel=signal.name, sample_rate_hz=rate, samples=count,
        duration_s=count/rate, start_s=float(times[0]), delta_wav_uv_per_unit=1000,
        delta_wav_subtype='FLOAT', delta_wav_clipped=False, valid_samples=int(valid.sum()),
        invalid_or_warmup_samples=int((~valid).sum()), missing_grid_samples=int((~seen).sum()),
        band_hz=[.5, 4], filter='Butterworth order 4, causal SOS, persistent state, native rate',
        warmup_s=WARMUP_S, live_playout_delay_s=configured_playout, scale_uv=processor.scale_uv,
        envelope_formula='0.6 + 0.4*tanh(causal_delta_uv/scale_uv)',
        wav_alignment='native acquisition time; configured live buffer is recorded separately; actual source timestamp age is in controls.csv',
        validity_mask='delta-wav.csv; invalid and warmup samples are zero; gaps retain elapsed time',
        audible_audio=False, max_audio_recording=False, phase_locked=False, raw_modified=False,
        note='Delta signal and control envelope, not audible carrier or recorded Max output. Offline plot uses a different zero-phase filter.')
    (output/'delta-wav.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    return summary
