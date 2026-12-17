"""Configurable physiological candidates; not an AASM-certified scorer."""
import numpy as np
from scipy import signal
from .preprocessing import prepare_dual, steady_bandpass


def bandpass(x, rate, low, high):
    return signal.sosfilt(signal.butter(4, [low, min(high, rate * .45)], fs=rate,
                                        btype='bandpass', output='sos'), x, axis=0)


def slow_wave_coverage(x, rate, threshold, *, steady_start=False, tail_samples=None):
    """Fraction occupied by complete 0.5–2 Hz cycles exceeding the PTP threshold."""
    slow = (steady_bandpass if steady_start else bandpass)(x, rate, .5, 2)
    if tail_samples is not None:
        slow = slow[-tail_samples:]
    fractions = []
    for c in range(slow.shape[1]):
        y = slow[:, c]
        rising = np.flatnonzero((y[:-1] <= 0) & (y[1:] > 0))
        covered = 0
        for a, b in zip(rising, rising[1:]):
            duration = (b - a) / rate
            if .5 <= duration <= 2 and np.ptp(y[a:b + 1]) >= threshold:
                covered += b - a
        fractions.append(covered / len(y))
    return float(np.mean(fractions))


def check_raw_quality(modality, values, full_scale_uv):
    """Configured rail proximity is a quality failure, not evidence of body motion."""
    x = np.asarray(values, dtype=float)
    if not np.isfinite(x).all():
        raise ValueError(f'{modality}:nonfinite')
    if np.any(np.sum(np.abs(x) >= .98 * full_scale_uv, axis=0) >= 3):
        raise ValueError(f'{modality}:raw_saturation')


def extract(window, thresholds, eog_correlation_mode='either', input_profile='multimodal', raw_full_scale_uv=187500,
            mains_notch_hz=50):
    eeg, rate = window['eeg']
    eog, eog_rate = window['eog']
    quality = None
    if input_profile == 'eeg_eog':
        eeg, eog, quality = prepare_dual(window, thresholds, raw_full_scale_uv, mains_notch_hz)
    else:
        for name, (x, fs) in window.items():
            if not np.isfinite(x).all():
                raise ValueError(f'{name}:nonfinite')
            if name != 'imu' and np.any(np.std(x, axis=0) < .1):
                raise ValueError(f'{name}:flat_signal')
        eeg = bandpass(eeg, rate, .5, 35)
        if np.ptp(eeg, axis=0).max() > thresholds.eeg_peak_to_peak_uv:
            raise ValueError('eeg:high_amplitude')
        if np.ptp(eog, axis=0).max() > thresholds.eog_peak_to_peak_uv:
            raise ValueError('eog:high_amplitude')
    analysis_filter = steady_bandpass if input_profile == 'eeg_eog' else bandpass
    eeg_context = eeg
    if input_profile == 'eeg_eog':
        eeg = eeg[-len(window['eeg'][0]):]
    f, psd = signal.welch(eeg, fs=rate, nperseg=min(len(eeg), round(rate * 4)), axis=0)
    powers = {}
    for name, lo, hi in [('delta', .5, 4), ('theta', 4, 8), ('alpha', 8, 13),
                         ('sigma', 11, 16), ('beta', 13, 30), ('total', .5, 30)]:
        mask = (f >= lo) & (f < hi)
        powers[name] = float(np.mean(np.trapezoid(psd[mask], f[mask], axis=0)))
    relative = {k: v / max(powers['total'], 1e-12) for k, v in powers.items() if k != 'total'}
    sem = analysis_filter(eog, eog_rate, .1, .5)
    if input_profile == 'eeg_eog':
        sem = sem[-len(window['eog'][0]):]
    correlation = float(np.corrcoef(sem.T)[0, 1]) if np.std(sem, axis=0).min() > .1 else 0.
    sem_rms = float(np.sqrt(np.mean(sem ** 2)))
    # Bilateral inferior periocular leads can correlate with either sign,
    # depending on movement direction and reference. This is a slow EOG
    # candidate, not proof of SEM or removal of common-mode artifacts.
    minimum_correlation = abs(thresholds.sem_correlation)
    if eog_correlation_mode == 'either':
        coherent = abs(correlation) >= minimum_correlation
    elif eog_correlation_mode == 'same':
        coherent = correlation >= minimum_correlation
    elif eog_correlation_mode == 'opposed':
        coherent = correlation <= -minimum_correlation
    else:
        raise ValueError('eog:unknown_correlation_mode')
    spindle = analysis_filter(eeg_context, rate, 11, 16)[-len(eeg):]
    envelope = np.sqrt(np.maximum(0, signal.convolve(spindle ** 2, np.ones((round(.2 * rate), 1)) /
                                      round(.2 * rate), mode='same')))
    spindle_candidates = []
    for c in range(envelope.shape[1]):
        y = envelope[:, c]
        active = y > max(np.median(y) * thresholds.spindle_ratio, 2)
        edges = np.diff(np.r_[False, active, False].astype(int))
        spindle_candidates.extend((b - a) / rate for a, b in
                                  zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1))
                                  if .5 <= (b - a) / rate <= 2)
    # Biphasic large slow transients are K-complex candidates, not verified K-complexes.
    slow = analysis_filter(eeg_context, rate, .5, 2)[-len(eeg):]
    peaks, _ = signal.find_peaks(np.max(np.abs(slow), axis=1), height=75, distance=rate)
    result = {'power_uv2': powers, 'relative_power': relative,
            'sem_detected': bool(sem_rms >= thresholds.sem_rms_uv and coherent),
            'sem_rms_uv': sem_rms, 'sem_correlation': correlation,
            'eog_correlation_mode': eog_correlation_mode,
            'spindle_candidates': len(spindle_candidates), 'k_complex_candidates': len(peaks),
            'slow_wave_fraction': slow_wave_coverage(eeg_context, rate, thresholds.slow_wave_ptp_uv,
                         steady_start=input_profile == 'eeg_eog', tail_samples=len(eeg))}
    if quality is not None:
        result['quality'] = quality
    if input_profile == 'multimodal':
        emg, emg_rate = window['emg']
        imu, _ = window['imu']
        emg_filtered = bandpass(emg, emg_rate, 20, 100)
        result.update(emg_rms_uv=float(np.sqrt(np.mean(emg_filtered ** 2))),
                      imu_enmo_g=float(np.maximum(np.linalg.norm(imu, axis=1) - 1, 0).max()))
    return result


def candidate(features, thresholds):
    p = features['relative_power']
    if features['slow_wave_fraction'] >= thresholds.slow_wave_fraction and not features['sem_detected']:
        return 'N3'
    if not features['sem_detected'] and (features['spindle_candidates'] > 0 or features['k_complex_candidates'] > 0):
        return 'N2'
    if features['sem_detected'] and p['alpha'] < thresholds.alpha_fraction and p['theta'] >= thresholds.theta_fraction:
        return 'N1'
    if p['alpha'] >= thresholds.alpha_fraction or p['beta'] > .35:
        return 'W'
    return 'UNKNOWN'
