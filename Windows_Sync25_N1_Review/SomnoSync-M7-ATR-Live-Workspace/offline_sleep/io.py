"""Read data files only. ZIP members are streamed, never extracted or executed."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import zipfile

import numpy as np


@dataclass
class Signal:
    name: str
    kind: str
    times: np.ndarray
    values_uv: np.ndarray
    rate: float


@dataclass
class Recording:
    signals: dict[str, Signal]
    provenance: dict


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def _valid_names(names):
    good = []
    for name in names:
        p = PurePosixPath(name)
        if name.endswith('/') or '__MACOSX' in p.parts or p.name.startswith('._'):
            continue
        if p.is_absolute() or '..' in p.parts or '\\' in name:
            raise ValueError('ZIP contains an unsafe member name')
        good.append(name)
    if len(good) != len(set(good)):
        raise ValueError('ZIP contains duplicate file names')
    return good


@contextmanager
def _session_files(path):
    path = Path(path).expanduser().resolve()
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as archive:
            names = _valid_names(archive.namelist())
            choices = [n for n in names if PurePosixPath(n).name == 'raw.jsonl']
            if len(choices) != 1:
                raise ValueError('Select ONE session ZIP: expected exactly one raw.jsonl')
            raw_name = choices[0]
            session_name = str(PurePosixPath(raw_name).with_name('session.json'))
            if session_name not in names:
                raise ValueError('session.json must accompany raw.jsonl')
            if archive.getinfo(session_name).file_size > 4 * 1024 * 1024:
                raise ValueError('session.json is too large')
            if archive.getinfo(raw_name).file_size > 2 * 1024 ** 3:
                raise ValueError('Session exceeds the 2 GiB raw data limit')
            metadata = json.loads(archive.read(session_name))
            with archive.open(raw_name) as stream:
                yield metadata, stream, {'input': str(path), 'sha256': digest(path),
                                         'raw_member': raw_name, 'format': 'protocol_session_zip'}
    else:
        directory = path if path.is_dir() else path.parent
        if not path.is_dir() and path.name != 'raw.jsonl':
            raise ValueError('Choose a session ZIP, session folder, raw.jsonl, or CSV')
        raw_path, meta_path = directory / 'raw.jsonl', directory / 'session.json'
        if not raw_path.is_file() or not meta_path.is_file():
            raise ValueError('The selected folder needs raw.jsonl AND session.json')
        metadata = json.loads(meta_path.read_text(encoding='utf-8-sig'))
        with raw_path.open('rb') as stream:
            yield metadata, stream, {'input': str(directory), 'raw_sha256': digest(raw_path),
                                     'session_sha256': digest(meta_path), 'format': 'protocol_session_folder'}


def _check_signal(signal):
    if not 80 < signal.rate <= 2000 or not np.isfinite(signal.rate):
        raise ValueError(f'{signal.name}: sample rate must be >80 and <=2000 Hz')
    if len(signal.times) < 2 or len(signal.times) != len(signal.values_uv):
        raise ValueError(f'{signal.name}: not enough samples, or mismatched timestamps')
    if not np.isfinite(signal.times).all() or np.any(np.diff(signal.times) <= 0):
        raise ValueError(f'{signal.name}: timestamps must be finite and strictly increasing')
    if signal.times[-1] - signal.times[0] > 24 * 3600:
        raise ValueError('Maximum recording length is 24 hours')


def read_session(path, include_eog=False):
    wanted = {'eeg', 'eog'} if include_eog else {'eeg'}
    chunks, rates, counts = {}, {}, {}
    with _session_files(path) as (metadata, stream, provenance):
        if metadata.get('running') is True:
            raise ValueError('Stop and save acquisition before offline classification')
        board = (metadata.get('lsl_inputs') or {}).get('board') or {}
        for line_no, line in enumerate(iter(lambda: stream.readline(16 * 1024 * 1024 + 1), b''), 1):
            if len(line) > 16 * 1024 * 1024:
                raise ValueError(f'raw.jsonl line {line_no} exceeds 16 MiB')
            if not line.strip():
                continue
            try:
                packet = json.loads(line)
                kind = packet.get('modality')
                if kind not in wanted:
                    continue
                if packet.get('unit') != 'uV' or packet.get('clock_domain', 'session') != 'session':
                    raise ValueError('Requires uV and receiver session timestamps')
                rate = float(packet['sample_rate_hz'])
                times = np.asarray(packet['timestamps_s'], dtype=float)
                values = np.asarray(packet['samples'], dtype=float)
                if times.ndim != 1 or values.ndim != 2 or values.shape[0] != len(times) or not 1 <= values.shape[1] <= 16:
                    raise ValueError('Invalid samples x channels shape')
                if not len(times):
                    continue
                if kind in rates and (rates[kind] != rate or counts[kind] != values.shape[1]):
                    raise ValueError('Sample rate or channel count changed within recording')
                rates[kind], counts[kind] = rate, values.shape[1]
                chunks.setdefault(kind, []).append((times, values))
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f'raw.jsonl line {line_no}: {exc}') from exc
        if 'eeg' not in chunks:
            raise ValueError('No saved EEG packets found')
        signals = {}
        for kind, parts in chunks.items():
            times = np.concatenate([p[0] for p in parts])
            values = np.concatenate([p[1] for p in parts])
            indices = board.get(f'{kind}_indices')
            for column in range(counts[kind]):
                name = f'{kind.upper()}_{column + 1}'
                if indices is not None:
                    if len(indices) != counts[kind] or len(set(indices)) != len(indices):
                        raise ValueError(f'{kind}: saved channel map does not match data')
                    base = int(board.get('index_base', 0))
                    if base not in (0, 1):
                        raise ValueError('Unsupported board index base')
                    if any(type(v) is not int or not base <= v < base + int(board.get('channels', 16)) for v in indices):
                        raise ValueError(f'{kind}: channel indices must be in-range integers')
                    name = f'CH{int(indices[column]) - base + 1}'
                if name in signals:
                    raise ValueError(f'Channel {name} occurs in more than one modality')
                signal = Signal(name, kind, times, values[:, column], rates[kind])
                _check_signal(signal)
                signals[name] = signal
        provenance.update({'session_id': metadata.get('id'), 'participant': (metadata.get('config') or {}).get('participant'),
                           'acquisition_mode': (metadata.get('config') or {}).get('mode'),
                           'acquisition_release': metadata.get('software_release'),
                           'raw_complete': metadata.get('raw_complete'), 'end_reason': metadata.get('end_reason'),
                           'board_mapping': board,
                           'raw_full_scale_uv': (metadata.get('config') or {}).get('raw_full_scale_uv', 187500)})
        return Recording(signals, provenance)


def read_csv(path, *, rate, unit, time_column='receiver_session_s'):
    if rate is None or unit not in ('uV', 'V'):
        raise ValueError('CSV requires --sample-rate and --unit uV (or V)')
    path = Path(path).expanduser().resolve()
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or time_column not in fields:
            raise ValueError('CSV needs unique headers and a timestamp column: ' + time_column)
        names = [n for n in fields if n != time_column]
        if not 1 <= len(names) <= 32:
            raise ValueError('CSV needs 1 to 32 numeric signal columns')
        times, values = [], []
        for line, row in enumerate(reader, 2):
            try:
                times.append(float(row[time_column]))
                values.append([float(row[n]) for n in names])
            except (TypeError, ValueError) as exc:
                raise ValueError(f'CSV line {line}: missing or non-numeric value') from exc
    times, values = np.asarray(times), np.asarray(values)
    if values.ndim != 2:
        raise ValueError('CSV has no samples')
    values = values * (1e6 if unit == 'V' else 1)
    signals = {n: Signal(n, 'csv_unspecified', times, values[:, i], float(rate)) for i, n in enumerate(names)}
    for signal in signals.values():
        _check_signal(signal)
    return Recording(signals, {'input': str(path), 'sha256': digest(path), 'format': 'csv',
                               'input_unit': unit, 'time_column': time_column})


def read_recording(path, *, include_eog=False, rate=None, unit=None, time_column='receiver_session_s'):
    return (read_csv(path, rate=rate, unit=unit, time_column=time_column)
            if Path(path).suffix.lower() == '.csv' else read_session(path, include_eog=include_eog))
