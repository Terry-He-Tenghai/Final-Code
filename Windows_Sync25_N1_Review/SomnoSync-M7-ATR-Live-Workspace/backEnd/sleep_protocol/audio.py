"""Bounded template replay and reproducible offline pink-noise rendering."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import uuid
import numpy as np
from scipy import signal


@dataclass
class Template:
    values: np.ndarray
    metadata: dict
    rate: int = 20

    def value(self, elapsed_s):
        # Cyclic interpolation, including last-to-first interpolation.
        index = max(0, elapsed_s) * self.rate % len(self.values)
        a = int(index)
        return float(self.values[a] * (1 - index + a) + self.values[(a + 1) % len(self.values)] * (index - a))


class TemplateStore:
    def __init__(self, root):
        self.root = Path(root)

    def create(self, values_uv, rate, participant, source, *, verified_n3, synthetic=False):
        values = np.asarray(values_uv, dtype=float)
        if values.ndim != 1 or not np.isfinite(values).all() or not 100 <= rate <= 1000:
            raise ValueError('Expected finite EEG waveform at 100–1000 Hz')
        if not 10 <= len(values) / rate <= 120 or not verified_n3:
            raise ValueError('Template needs 10–120 seconds and independent N3 confirmation')
        if np.std(values) < .1 or not source.strip():
            raise ValueError('Template requires non-flat data and source provenance')
        sos = signal.butter(4, [.5, 2], fs=rate, btype='bandpass', output='sos')
        # Offline preprocessing of a previously scored recording, not online phase estimation.
        slow = signal.sosfiltfilt(sos, values)
        lo, hi = np.quantile(slow, [.01, .99])
        if hi - lo < 1:
            raise ValueError('Insufficient slow-wave variation')
        env = .2 + .8 * np.clip((slow - lo) / (hi - lo), 0, 1)
        env = np.interp(np.arange(0, len(values) / rate, .05), np.arange(len(values)) / rate, env)
        # Bridge the loop seam over 1 second without changing the control frequency units.
        seam = min(20, len(env) // 4)
        target = (env[0] + env[-1]) / 2
        env[:seam] = target + (env[:seam] - target) * np.linspace(0, 1, seam)
        env[-seam:] = target + (env[-seam:] - target) * np.linspace(1, 0, seam)
        identifier = uuid.uuid4().hex
        metadata = {'id': identifier, 'participant': participant, 'source': source,
                    'verified_n3': True, 'synthetic': synthetic, 'control_rate_hz': 20,
                    'source_rate_hz': rate, 'source_seconds': len(values) / rate,
                    'source_sha256': hashlib.sha256(values.astype('<f8').tobytes()).hexdigest(),
                    'mechanism': 'prerecorded_0.5_2_hz_template_replay_not_live_phase_lock'}
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / f'{identifier}.json').write_text(json.dumps({**metadata, 'envelope': env.tolist()},
                                                               allow_nan=False), encoding='utf8')
        return Template(env, metadata)

    def load(self, identifier):
        if len(identifier) != 32 or any(c not in '0123456789abcdef' for c in identifier):
            raise ValueError('Invalid template identifier')
        payload = json.loads((self.root / f'{identifier}.json').read_text(encoding='utf8'))
        values = np.asarray(payload.pop('envelope'), dtype=float)
        if len(values) < 200 or not np.isfinite(values).all() or values.min() < 0 or values.max() > 1:
            raise ValueError('Corrupt template envelope')
        return Template(values, payload)

    def from_scored_session(self, session_path, start_s, end_s, channel=0):
        session_path = Path(session_path)
        session = json.loads((session_path / 'session.json').read_text(encoding='utf8'))
        annotation = json.loads((session_path / 'annotation.json').read_text(encoding='utf8'))
        if session['running'] or session['config']['mode'] != 'live' or not session.get('raw_complete'):
            raise ValueError('Template extraction requires a completed live recording')
        if not annotation.get('verified_reference') or not annotation.get('scorer'):
            raise ValueError('Independent N3 annotation is required')
        if not 10 <= end_s - start_s <= 120:
            raise ValueError('Select 10–120 seconds')
        covered = start_s
        for epoch in sorted(annotation['epochs'], key=lambda e: e['start_s']):
            a, b = epoch['start_s'], epoch['start_s'] + epoch['duration_s']
            if b <= covered or a >= end_s:
                continue
            if a > covered + 1e-6 or epoch['stage'] != 'N3':
                raise ValueError('Entire selected interval must have contiguous independent N3 labels')
            covered = min(b, end_s)
        if covered < end_s - 1e-6:
            raise ValueError('N3 scoring does not cover the selected interval')
        times, values, rates = [], [], set()
        with (session_path / 'raw.jsonl').open(encoding='utf8') as stream:
            for line in stream:
                packet = json.loads(line)
                if packet['modality'] != 'eeg':
                    continue
                t, x = np.asarray(packet['timestamps_s']), np.asarray(packet['samples'])
                if not 0 <= channel < x.shape[1]:
                    raise ValueError('EEG channel index outside recording')
                keep = (t >= start_s) & (t < end_s)
                if keep.any():
                    rates.add(packet['sample_rate_hz']); times.extend(t[keep]); values.extend(x[keep, channel])
        if len(rates) != 1:
            raise ValueError('Need a single stable EEG sample rate')
        rate = rates.pop()
        if len(times) < round((end_s-start_s)*rate) - 2 or np.any(np.abs(np.diff(times) - 1/rate) > .5/rate):
            raise ValueError('EEG template interval has missing or discontinuous samples')
        return self.create(values, rate, session['config']['participant'],
            f"session={session['id']};interval={start_s}-{end_s};channel={channel};scorer={annotation['scorer']}",
            verified_n3=True)


def render_preview(path, seconds=30, cutoff_hz=800, gain=.03, template=None, seed=42, rate=48000):
    if not 1 <= seconds <= 120 or not 100 <= cutoff_hz <= 18000 or not 0 <= gain <= .1:
        raise ValueError('Preview parameters outside supported limits')
    count = round(seconds * rate)
    rng = np.random.default_rng(seed)
    f = np.fft.rfftfreq(count, 1 / rate)
    spectrum = np.fft.rfft(rng.normal(size=count))
    spectrum[0] = 0
    spectrum[1:] /= np.sqrt(f[1:])  # PSD ~ 1/f, not amplitude ~ 1/f.
    pink = np.fft.irfft(spectrum, n=count)
    pink /= max(float(np.abs(pink).max()), 1e-9)
    pink = signal.sosfilt(signal.butter(4, cutoff_hz, fs=rate, output='sos'), pink)
    times = np.arange(count) / rate
    env = np.ones(count) if template is None else np.interp(times, np.arange(0, seconds + .05, .05),
                           [template.value(t) for t in np.arange(0, seconds + .05, .05)])
    fade = np.minimum(np.minimum(times / min(5, seconds / 2), (seconds - times) / min(5, seconds / 2)), 1)
    audio = np.clip(pink * env * gain * fade, -.1, .1)
    import soundfile as sf
    sf.write(path, audio, rate, subtype='PCM_24')
    return {'seconds': seconds, 'sample_rate_hz': rate, 'seed': seed,
            'peak': float(np.abs(audio).max()), 'cutoff_hz': cutoff_hz,
            'scope': 'offline digital preview; no measured ear SPL or clinical effect'}
