"""EEG/EOG quality separates ADC rails from the analysis-band amplitude.

Raw packets are never altered. Only the past scoring window is filtered, using
step steady-state initial conditions rather than a synthetic zero-input step.
"""
import numpy as np
from scipy import signal


class SignalQualityError(ValueError):
    def __init__(self, reason, quality):
        super().__init__(reason)
        self.quality = quality


def steady_sos(sos, values):
    x = np.asarray(values, dtype=float)
    zi = signal.sosfilt_zi(sos)[:, :, None] * x[0][None, None, :]
    return signal.sosfilt(sos, x, axis=0, zi=zi)[0]


def steady_bandpass(values, rate, low, high):
    sos = signal.butter(4, [low, min(high, rate * .45)], fs=rate,
                        btype='bandpass', output='sos')
    return steady_sos(sos, values)


def raw_metrics(values, full_scale_uv):
    x = np.asarray(values, dtype=float)
    return {'raw_min_uv': x.min(axis=0).tolist(), 'raw_max_uv': x.max(axis=0).tolist(),
            'raw_median_uv': np.median(x, axis=0).tolist(), 'raw_ptp_uv': np.ptp(x, axis=0).tolist(),
            'near_rail_fraction': np.mean(np.abs(x) >= .98 * full_scale_uv, axis=0).tolist(),
            'near_rail_count': np.sum(np.abs(x) >= .98 * full_scale_uv, axis=0).tolist(),
            'filtered_ptp_uv': None, 'filtered_rms_uv': None}


def prepare_dual(window, thresholds, full_scale_uv, mains_notch_hz=50):
    quality = {'scope': 'scoring_window', 'passed': False, 'streams': {},
               'raw_full_scale_uv': full_scale_uv, 'mains_notch_hz': mains_notch_hz,
               'filter_initialization': 'step_steady_state', 'raw_preserved': True}
    for name in ('eeg', 'eog'):
        x, rate = window[name]
        if not np.isfinite(x).all():
            raise SignalQualityError(f'{name}:nonfinite', quality)
        quality['streams'][name] = {**raw_metrics(x, full_scale_uv), 'sample_rate_hz': rate}
    # Check ADC-domain failures before filtering; a visually smooth clipped signal
    # is still invalid, regardless of its post-filter amplitude.
    for name in ('eeg', 'eog'):
        x, _ = window[name]
        metrics = quality['streams'][name]
        if max(metrics['near_rail_count']) >= 3:
            raise SignalQualityError(f'{name}:raw_saturation', quality)
        if np.any(np.std(x, axis=0) < .1):
            raise SignalQualityError(f'{name}:flat_signal', quality)
    prepared = {}
    for name in ('eeg', 'eog'):
        x, rate = window[name]
        metrics = quality['streams'][name]
        prefix = getattr(window, 'context', {}).get(name)
        reset_after_rail = False
        if prefix is not None and len(prefix):
            # A previously clipped prefix must not re-initialize every later
            # clean window with that clipping transient. Reset only the earlier
            # filter history; every scored sample still faces raw rail checks.
            bad = np.flatnonzero(np.any(np.abs(prefix) >= .98 * full_scale_uv, axis=1))
            if len(bad):
                prefix = prefix[bad[-1] + 1:]
                reset_after_rail = True
        full = np.concatenate((prefix, x)) if prefix is not None and len(prefix) else x
        centered = full - full.mean(axis=0)
        applied = bool(mains_notch_hz and mains_notch_hz < rate / 2)
        if applied:
            b, a = signal.iirnotch(mains_notch_hz, 30, fs=rate)
            centered = steady_sos(signal.tf2sos(b, a), centered)
        low, high = (.5, 35) if name == 'eeg' else (.1, 15)
        filtered = steady_bandpass(centered, rate, low, high)
        analyzed = filtered[-len(x):]
        metrics.update(analysis_band_hz=[low, min(high, rate * .45)], notch_applied=applied,
            filter_context_s=(len(full) - len(x)) / rate,
            filter_context_reset_after_raw_rail=reset_after_rail,
            filtered_ptp_uv=np.ptp(analyzed, axis=0).tolist(),
            filtered_rms_uv=np.sqrt(np.mean(analyzed ** 2, axis=0)).tolist(),
            amplitude_limit_uv=(thresholds.eeg_peak_to_peak_uv if name == 'eeg' else thresholds.eog_peak_to_peak_uv))
        # EOG slow-eye features keep their own 0.1–0.5Hz branch; avoid an
        # unintended second high-pass stage in front of that branch.
        prepared[name] = filtered if name == 'eeg' else centered
    for name, metrics in quality['streams'].items():
        if max(metrics['filtered_ptp_uv']) > metrics['amplitude_limit_uv']:
            raise SignalQualityError(f'{name}:high_filtered_amplitude', quality)
    quality['passed'] = True
    return prepared['eeg'], prepared['eog'], quality
