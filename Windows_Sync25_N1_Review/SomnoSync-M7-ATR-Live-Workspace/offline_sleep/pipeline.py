"""Thirty-second offline epochs, transparent QC, and fixed YASA pretrained weights."""
from __future__ import annotations

import csv
from importlib.metadata import version
import json
from pathlib import Path
import platform
import warnings

import numpy as np

from . import __version__
from .io import Recording, digest

STAGES = ('W', 'N1', 'N2', 'N3', 'REM')
EPOCH_S = 30


def model_info(with_eog=False):
    directory = Path(__file__).with_name('models')
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    name = 'clf_eeg+eog_lgb_0.5.0.joblib' if with_eog else 'clf_eeg_lgb_0.5.0.joblib'
    path = directory / name
    expected = manifest['files'][name]
    if not path.is_file() or digest(path) != expected['sha256']:
        raise ValueError(f'Model missing or hash mismatch: {name}. Restore the classifier package.')
    return path, {'name': name, 'sha256': expected['sha256'], 'source': manifest['source'],
                  'training': 'YASA public pretrained model; not trained on customer recordings'}


def check_environment():
    required = ('numpy', 'scipy', 'pandas', 'mne', 'yasa', 'lightgbm', 'scikit-learn', 'antropy')
    installed = {name: version(name) for name in required}
    if installed['yasa'] != '0.7.0':
        raise ValueError('Use the supplied environment (yasa==0.7.0), not a different YASA release')
    import mne  # noqa: F401
    import yasa  # noqa: F401
    for with_eog in (False, True):
        model_info(with_eog)
    return {'python': platform.python_version(), 'platform': platform.platform(), 'packages': installed}


def _raw_epoch(signal, start, full_scale):
    """Interpolate only nominal-clock jitter. A missing sample is a gap, never filled."""
    rate = signal.rate
    n = round(EPOCH_S * rate)
    if abs(n - EPOCH_S * rate) > 1e-6:
        raise ValueError('Sample rate must give an integer number of samples per 30 seconds')
    grid = start + np.arange(n) / rate
    times, values = signal.times, signal.values_uv
    left = max(0, np.searchsorted(times, grid[0], side='right') - 1)
    right = min(len(times), np.searchsorted(times, grid[-1], side='left') + 1)
    t, x = times[left:right], values[left:right]
    if len(t) < 2 or t[0] > grid[0] + 1e-7 or t[-1] < grid[-1] - 1e-7:
        return None, {}, 'missing_coverage'
    if np.any(np.diff(t) > 1.5 / rate):
        return None, {}, 'timestamp_gap'
    if not np.isfinite(x).all():
        return None, {}, 'nonfinite_samples'
    raw = x[(t >= start) & (t < start + EPOCH_S)]
    near = int(np.count_nonzero(np.abs(raw) >= .98 * full_scale))
    metrics = {'raw_ptp_uv': float(np.ptp(raw)), 'raw_median_uv': float(np.median(raw)),
               'near_rail_count': near, 'raw_std_uv': float(np.std(raw))}
    if near >= 3:
        return None, metrics, 'raw_saturation'
    if metrics['raw_std_uv'] < .1:
        return None, metrics, 'flat_signal'
    # Two seconds of exactly repeated ADC values indicates a frozen channel.
    changes = np.flatnonzero(np.r_[True, np.diff(raw) != 0, True])
    if np.max(np.diff(changes)) >= 2 * rate:
        return None, metrics, 'frozen_signal'
    return np.interp(grid, t, x), metrics, None


def _runs(mask):
    start = None
    for i, good in enumerate(list(mask) + [False]):
        if good and start is None:
            start = i
        elif not good and start is not None:
            yield start, i
            start = None


def _filtered_copy(data_uv, rates, kinds):
    """QC/export copy using the same resampling and analysis band as YASA.

    This copy is NOT passed into SleepStaging: no double filtering of model input.
    """
    import mne
    outputs = []
    for i, rate in enumerate(rates):
        raw = mne.io.RawArray(data_uv[i][None, :] * 1e-6,
                             mne.create_info([f'QC{i}'], rate, [kinds[i]]), verbose=False)
        raw.resample(100, npad='auto', verbose=False)
        data = raw.get_data()[0] * 1e6
        outputs.append(mne.filter.filter_data(data, 100, .4, 30, verbose=False))
    return np.asarray(outputs)


def _make_staging(data_uv, rates, with_eog):
    """Preserve native uV input; let YASA own filtering and resampling."""
    import mne
    import yasa
    names = ['EEG', 'EOG'] if with_eog else ['EEG']
    # Align all channels at the native EEG rate before YASA's own anti-alias resampling.
    rate = rates[0]
    arrays = [data_uv[0]]
    if with_eog:
        eog_raw = mne.io.RawArray(data_uv[1][None, :] * 1e-6,
                                  mne.create_info(['EOG'], rates[1], ['eog']), verbose=False)
        if rates[1] != rate:
            eog_raw.resample(rate, npad='auto', verbose=False)
        eog = eog_raw.get_data()[0] * 1e6
        if len(eog) != len(data_uv[0]):
            raise ValueError('EEG/EOG block durations do not match')
        arrays.append(eog)
    raw = mne.io.RawArray(np.asarray(arrays) * 1e-6,
                         mne.create_info(names, rate, ['eeg', 'eog'] if with_eog else ['eeg']), verbose=False)
    return yasa.SleepStaging(raw, eeg_name='EEG', eog_name='EOG' if with_eog else None)


def predict_yasa(data_uv, rates, with_eog):
    from sklearn.exceptions import InconsistentVersionWarning
    model_path, info = model_info(with_eog)
    staging = _make_staging(data_uv, rates, with_eog)
    # Official YASA pickles were trained with an older sklearn; record that fact explicitly.
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always', InconsistentVersionWarning)
        hypnogram = staging.predict(str(model_path))
    info['load_warnings'] = sorted(set(str(w.message) for w in caught))
    probabilities = hypnogram.proba.rename(columns={'WAKE': 'W', 'R': 'REM'})
    if set(probabilities.columns) != set(STAGES):
        raise ValueError('Unexpected classifier classes')
    values = probabilities.loc[:, STAGES].to_numpy(dtype=float)
    if (not np.isfinite(values).all() or np.any(values < 0) or np.any(values > 1)
            or not np.allclose(values.sum(axis=1), 1, atol=1e-5)):
        raise ValueError('Classifier returned invalid probabilities')
    features = staging.get_features()
    if not np.isfinite(features.to_numpy()).all():
        raise ValueError('Model feature extraction produced non-finite values')
    return values, features.to_dict(orient='records'), info


def classify(recording: Recording, *, eeg_channel, eog_channel=None, real_eog=False,
             eeg_position='unknown', reference='unknown', full_scale_uv=None,
             confidence_threshold=.6, predictor=predict_yasa, progress=print):
    if eeg_channel not in recording.signals:
        raise ValueError(f'EEG channel not found: {eeg_channel}. Use --inspect to see saved channels.')
    eeg = recording.signals[eeg_channel]
    if eeg.kind == 'eog':
        raise ValueError('Select a saved EEG channel, not an EOG channel')
    selected = [eeg]
    if eog_channel:
        if not real_eog:
            raise ValueError('EOG requires --real-eog confirming an actual eye electrode; otherwise omit EOG')
        if eog_channel == eeg_channel or eog_channel not in recording.signals:
            raise ValueError('EOG must be a different, available channel')
        eog = recording.signals[eog_channel]
        if eog.kind == 'eeg':
            raise ValueError('Saved EEG packets cannot be substituted for EOG')
        selected.append(eog)
    if not 0 <= confidence_threshold <= 1:
        raise ValueError('Confidence threshold must be between 0 and 1')
    if full_scale_uv is None:
        full_scale_uv = recording.provenance.get('raw_full_scale_uv')
    if full_scale_uv is None or not np.isfinite(full_scale_uv) or full_scale_uv <= 0:
        raise ValueError('Provide the actual ADC input full scale in uV with --full-scale-uv')
    start = float(eeg.times[0])
    # Align epochs to the first saved EEG timestamp, never to wall time or file creation time.
    n_epochs = int(np.floor((eeg.times[-1] - start + 1 / eeg.rate + 1e-7) / EPOCH_S))
    if n_epochs < 2:
        raise ValueError('Need at least 60 seconds (two complete epochs); >=5 minutes is recommended')
    if n_epochs * EPOCH_S > 24 * 3600:
        raise ValueError('Recording is too long')
    notes = ['Research estimates, not independently scored reference labels or a validated diagnosis.',
             'Confidence is model probability, not measured accuracy on this customer/device.',
             'Offline context includes future epochs; these results must not be described as live closed-loop decisions.']
    if n_epochs < 10:
        notes.append('SHORT_RECORDING: less than five minutes; predictions require careful review.')
    montage_needs_review = (eeg_position.upper(), reference.upper()) not in (('C3', 'M2'), ('C4', 'M1'), ('C3', 'FPZ'), ('C4', 'FPZ'))
    if montage_needs_review:
        notes.append('MONTAGE_DOMAIN_SHIFT: actual electrode/reference differs from recommended central EEG derivations; accuracy is unvalidated.')
    if recording.provenance.get('acquisition_mode') == 'replay':
        notes.append('REPLAY_INPUT: this is a replay/synthetic recording, not new human acquisition.')
    if recording.provenance.get('raw_complete') is False:
        notes.append('INCOMPLETE_SAVE: acquisition marked raw_complete=false; review completeness.')
    rows, samples = [], []
    for epoch in range(n_epochs):
        row = {'epoch': epoch, 'start_s': start + epoch * EPOCH_S,
               'end_s': start + (epoch + 1) * EPOCH_S, 'stage': 'UNKNOWN', 'confidence': None,
               'review_required': True, 'quality_passed': True, 'reason': '', 'block': None}
        arrays = []
        reasons = []
        for i, signal in enumerate(selected):
            array, metrics, reason = _raw_epoch(signal, row['start_s'], full_scale_uv)
            kind = 'eeg' if i == 0 else 'eog'
            row[f'{kind}_quality'] = metrics
            arrays.append(array)
            if reason:
                reasons.append(f'{kind}:{reason}')
        if reasons:
            row.update(quality_passed=False, reason=';'.join(reasons))
        rows.append(row)
        samples.append(arrays)
    rates = [s.rate for s in selected]
    kinds = ['eeg', 'eog'][:len(selected)]
    processed = np.full((len(selected), n_epochs * 3000), np.nan)
    # Filter separate contiguous, raw-valid runs; do not interpolate across holes or rails.
    for a, b in _runs([r['quality_passed'] for r in rows]):
        arrays = [np.concatenate([samples[e][c] for e in range(a, b)]) for c in range(len(selected))]
        filtered = _filtered_copy(arrays, rates, kinds)
        if filtered.shape != (len(selected), (b - a) * 3000):
            raise ValueError('Unexpected resampling length')
        processed[:, a * 3000:b * 3000] = filtered
        for e in range(a, b):
            reasons = []
            for c, kind in enumerate(kinds):
                x = filtered[c, (e - a) * 3000:(e - a + 1) * 3000]
                ptp, rms = float(np.ptp(x)), float(np.std(x))
                rows[e][f'{kind}_quality'].update(filtered_ptp_uv=ptp, filtered_rms_uv=rms)
                if ptp > (500 if kind == 'eeg' else 1000):
                    reasons.append(f'{kind}:high_filtered_amplitude')
                if rms < .1:
                    reasons.append(f'{kind}:flat_analysis_band')
            if reasons:
                rows[e].update(quality_passed=False, reason=';'.join(reasons))
    features, model, block = [], None, 0
    for a, b in _runs([r['quality_passed'] for r in rows]):
        if b - a < 2:
            rows[a]['reason'] = 'insufficient_contiguous_context'
            continue
        block += 1
        progress(f'Classifying block {block}: epochs {a + 1}-{b} ({(b - a) * 30} s)')
        arrays = [np.concatenate([samples[e][c] for e in range(a, b)]) for c in range(len(selected))]
        probabilities, block_features, model = predictor(arrays, rates, len(selected) == 2)
        probabilities = np.asarray(probabilities, dtype=float)
        if probabilities.shape != (b - a, 5) or len(block_features) != b - a:
            raise ValueError('Prediction count does not match complete epochs')
        if (not np.isfinite(probabilities).all() or np.any(probabilities < 0) or np.any(probabilities > 1)
                or not np.allclose(probabilities.sum(axis=1), 1, atol=1e-5)):
            raise ValueError('Classifier returned invalid probabilities')
        for local, epoch in enumerate(range(a, b)):
            p = probabilities[local]
            stage = STAGES[int(np.argmax(p))]
            confidence = float(np.max(p))
            short = b - a < 10
            review_reasons = (['short_context'] if short else []) + (['low_confidence'] if confidence < confidence_threshold else []) + (['montage_domain_shift'] if montage_needs_review else [])
            rows[epoch].update(stage=stage, confidence=confidence, block=block,
                               review_required=bool(review_reasons), review_reasons=review_reasons,
                               reason=review_reasons[0] if review_reasons else 'model_prediction')
            rows[epoch]['probabilities'] = {s: float(p[i]) for i, s in enumerate(STAGES)}
            features.append({'epoch': epoch, 'block': block, 'start_s': rows[epoch]['start_s'], **block_features[local]})
    if block > 1:
        notes.append('CONTEXT_RESET: inference was restarted across invalid epochs; temporal features are relative to each valid block.')
    if model is None:
        notes.append('NO_PREDICTIONS: no continuous, usable block of at least two complete epochs was available.')
    elif model.get('load_warnings'):
        notes.append('Model was distributed by YASA with older sklearn pickle metadata; load warnings are recorded below.')
    counts = {s: sum(r['stage'] == s for r in rows) for s in (*STAGES, 'UNKNOWN')}
    summary = {'software': f'offline-sleep-{__version__}', 'classifier': model,
               'input': recording.provenance, 'channels': {'eeg': eeg_channel, 'eog': eog_channel,
               'eeg_position': eeg_position, 'reference': reference, 'eog_confirmed_real': bool(eog_channel and real_eog)},
               'epoch_seconds': 30, 'epoch_origin_session_s': start, 'epochs': n_epochs,
               'complete_duration_s': n_epochs * 30,
               'trailing_unscored_s': max(0, float(eeg.times[-1] - start + 1 / eeg.rate - n_epochs * 30)),
               'stage_counts': counts, 'quality_passed_epochs': sum(r['quality_passed'] for r in rows),
               'review_required_epochs': sum(r['review_required'] for r in rows),
               'confidence_review_threshold': confidence_threshold,
               'quality_policy': {'raw_full_scale_uv': full_scale_uv, 'rail_fraction': .98, 'rail_count_to_reject': 3,
                                  'maximum_timestamp_step_in_samples': 1.5, 'filtered_ptp_limits_uv': {'eeg': 500, 'eog': 1000}},
               'preprocessing': {'source_unit': 'uV', 'mne_input_unit': 'V', 'grid': 'native nominal rate, timestamp jitter interpolation only',
                                 'downsample_hz': 100, 'analysis_band_hz': [.4, 30], 'normalization_of_raw': False,
                                 'extra_notch': False, 'implementation': 'YASA owns model preprocessing; separate MNE copy for QC/export'},
               'notes': notes, 'clinical_staging': False, 'realtime_control': False}
    return rows, features, processed, summary


def export_results(output, rows, features, processed, summary):
    from .report import write_report
    output = Path(output).expanduser().resolve()
    output.mkdir(parents=True, exist_ok=False)
    fields = ['epoch', 'start_s', 'end_s', 'stage', 'confidence', 'review_required', 'review_reasons', 'quality_passed', 'reason', 'block',
              *[f'p_{s}' for s in STAGES], 'eeg_raw_ptp_uv', 'eeg_filtered_ptp_uv', 'eog_raw_ptp_uv', 'eog_filtered_ptp_uv']
    with (output / 'predictions.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            item = {k: r.get(k) for k in fields}
            item['review_reasons'] = ';'.join(r.get('review_reasons', []))
            item.update({f'p_{s}': r.get('probabilities', {}).get(s) for s in STAGES})
            for kind in ('eeg', 'eog'):
                for metric in ('raw_ptp_uv', 'filtered_ptp_uv'):
                    item[f'{kind}_{metric}'] = r.get(f'{kind}_quality', {}).get(metric)
            writer.writerow(item)
    with (output / 'features.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        names = ['epoch', 'block', 'start_s'] + sorted(set().union(*(r.keys() for r in features)) - {'epoch', 'block', 'start_s'})
        writer = csv.DictWriter(stream, fieldnames=names)
        writer.writeheader()
        writer.writerows(features)
    with (output / 'preprocessed.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['receiver_session_s', 'EEG_filtered_uV', *(['EOG_filtered_uV'] if processed.shape[0] == 2 else [])])
        origin = summary['epoch_origin_session_s']
        for i in range(processed.shape[1]):
            writer.writerow([f'{origin + i / 100:.6f}', *[float(x) if np.isfinite(x) else '' for x in processed[:, i]]])
    summary['files'] = ['predictions.csv', 'features.csv', 'preprocessed.csv', 'summary.json', 'report.html']
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    write_report(output / 'report.html', rows, summary)
    return output
