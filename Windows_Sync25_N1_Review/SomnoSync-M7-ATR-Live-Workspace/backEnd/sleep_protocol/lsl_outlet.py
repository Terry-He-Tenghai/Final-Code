"""Reusable publisher for device drivers with explicit producer-LSL timestamps."""
import numpy as np


class RegularLslOutlet:
    def __init__(self, name, modality, rate, channels, unit, source_id, *, synthetic=False, metadata=None):
        import pylsl
        if rate <= 0 or not source_id or unit != ('g' if modality == 'imu' else 'uV'):
            raise ValueError('Declare a stable source ID, regular rate and canonical units')
        self.rate, self.channels = rate, len(channels)
        info = pylsl.StreamInfo(name, modality.upper(), len(channels), rate, 'float32', source_id)
        info.desc().append_child_value('synthetic', 'true' if synthetic else 'false')
        info.desc().append_child_value('timestamp_method', 'producer_lsl_clock; known_device_delay_must_be_calibrated')
        if metadata:
            acquisition = info.desc().append_child('acquisition')
            for key, value in metadata.items():
                acquisition.append_child_value(key, str(value))
        metadata = info.desc().append_child('channels')
        for label in channels:
            channel = metadata.append_child('channel')
            channel.append_child_value('label', label)
            channel.append_child_value('unit', unit)
        self.outlet = pylsl.StreamOutlet(info, chunk_size=0, max_buffered=5)
        self.last_timestamp = None

    def push(self, samples, *, newest_sample_lsl_s=None, timestamps_lsl_s=None):
        import pylsl
        values = np.asarray(samples, dtype=float)
        if values.ndim != 2 or values.shape[1] != self.channels or not len(values) or not np.isfinite(values).all():
            raise ValueError('Expected finite samples × declared channels')
        if timestamps_lsl_s is None:
            end = pylsl.local_clock() if newest_sample_lsl_s is None else newest_sample_lsl_s
            stamps = end - np.arange(len(values)-1, -1, -1) / self.rate
        else:
            stamps = np.asarray(timestamps_lsl_s, dtype=float)
        if stamps.shape != (len(values),) or not np.isfinite(stamps).all() or np.any(np.diff(stamps) <= 0):
            raise ValueError('Expected strictly increasing producer LSL timestamps')
        if self.last_timestamp is not None and stamps[0] <= self.last_timestamp:
            raise ValueError('Publisher clock overlap; do not silently retimestamp samples')
        self.outlet.push_chunk(values.tolist(), stamps.tolist())
        self.last_timestamp = float(stamps[-1])
