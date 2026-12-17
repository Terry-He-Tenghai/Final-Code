"""Describe and validate an inlet contract without guessing sensor calibration."""
import math

LIMITS = {'eeg': (100, 1, 16, 'uV'), 'eog': (25, 2, 2, 'uV'),
          'imu': (10, 3, 3, 'g'), 'emg': (100, 1, 4, 'uV')}


def stream_header(info):
    rate = info.nominal_srate()
    return {'stream_name': info.name(), 'source_id': info.source_id(),
            'stream_type': info.type(), 'sample_rate_hz': rate if math.isfinite(rate) else None,
            'channels': info.channel_count()}


def validate_header(info, modality):
    rate, count = info.nominal_srate(), info.channel_count()
    minimum, low, high, _ = LIMITS[modality]
    if not math.isfinite(rate) or not minimum <= rate <= 2000:
        raise ValueError(f'LSL nominal rate outside the supported modality range: '
                         f'{modality.upper()} received {rate} Hz; expected {minimum}–2000 Hz')
    if info.type().upper() != modality.upper():
        raise ValueError(f'LSL stream type mismatch: expected {modality.upper()}, received {info.type()}')
    if not low <= count <= high:
        raise ValueError(f'LSL channel count does not match the configured modality: '
                         f'{modality.upper()} received {count}; expected {low}–{high}')


def validate_units(info, modality):
    desc = info.desc()
    channel = desc.child('channels').child('channel')
    units = []
    while not channel.empty():
        units.append(channel.child_value('unit'))
        channel = channel.next_sibling('channel')
    unit = LIMITS[modality][3]
    if len(units) != info.channel_count() or any(value != unit for value in units):
        raise ValueError(f'LSL channel metadata must explicitly declare {unit} for every channel; '
                         f'{modality.upper()} received units {units}')
    if desc.child_value('synthetic').lower() == 'true':
        raise ValueError('Synthetic LSL streams cannot be recorded as live participant data')
    if desc.child_value('usable_for_physiological_decisions').lower() == 'false':
        raise ValueError('Raw diagnostic LSL streams cannot replace calibrated live modality streams')
    return units


def stream_health(streams, last_received, receive_now_s, sample_now_s, stale_s, modalities=None):
    """A transport freshness report, never a physiological quality verdict."""
    result = {}
    for modality in (LIMITS if modalities is None else modalities):
        stream = streams.get(modality)
        if stream is None or modality not in last_received:
            result[modality] = {'state': 'missing', 'received': False,
                                'receipt_age_s': None, 'sample_age_s': None}
            continue
        receipt_age = max(0., receive_now_s - last_received[modality])
        sample_age = max(0., sample_now_s - stream['last_sample_s'])
        result[modality] = {'state': 'stale' if max(receipt_age, sample_age) > stale_s else 'fresh',
            'received': True, 'receipt_age_s': receipt_age, 'sample_age_s': sample_age}
    return result
