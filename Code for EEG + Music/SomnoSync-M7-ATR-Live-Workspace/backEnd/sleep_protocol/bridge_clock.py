"""Causal sample-counter bridge into a producer LSL clock.

Only host receipt time is known: the unknown fixed ADC/transport delay remains
uncalibrated. Counter gaps remain real gaps; receipt jitter cannot reorder EEG.
"""
from collections import deque
import numpy as np


class CounterLslClock:
    def __init__(self, rate):
        self.rate = rate
        self.previous_counter = None
        self.last_stamp = None
        self.receipt_errors = deque(maxlen=200)
        self.elapsed_samples = 0
        self.hardware_offsets = deque(maxlen=10000)

    def timestamps(self, counters, receipt_lsl_s, hardware_timestamps=None):
        counters = np.asarray(counters, dtype=float)
        if (counters.ndim != 1 or not len(counters) or not np.isfinite(counters).all()
                or np.any(counters != np.floor(counters)) or np.any((counters < 0) | (counters > 255))):
            raise ValueError('Invalid hardware package counters')
        chain = counters if self.previous_counter is None else np.r_[self.previous_counter, counters]
        steps = np.diff(chain) % 256
        if np.any(steps == 0) or np.any(steps > 128):
            raise ValueError('Duplicate/backward/ambiguous hardware package counters')
        if self.previous_counter is None:
            positions = np.r_[0, np.cumsum(steps)]
            stamps = receipt_lsl_s - (positions[-1] - positions) / self.rate
        else:
            stamps = self.last_stamp + np.cumsum(steps) / self.rate
            self.receipt_errors.append(receipt_lsl_s - stamps[-1])
            # Slow bounded correction follows clock drift, not each network burst.
            # A large discontinuity needs operator inspection, not fabricated timing.
            if abs(np.median(self.receipt_errors)) > 2:
                raise ValueError('Hardware sampling clock diverged from producer LSL clock')
            correction = float(np.clip(np.quantile(self.receipt_errors, .1), -.0001, .0001))
            stamps += correction
            positions = self.elapsed_samples + np.cumsum(steps)
        self.last_clock_warning = None
        if hardware_timestamps is not None:
            hardware = np.asarray(hardware_timestamps, dtype=float)
            if hardware.shape != counters.shape or not np.isfinite(hardware).all():
                raise ValueError('Invalid board diagnostic timestamps')
            # Use the device/driver clock only to detect count aliases/losses,
            # never as the synchronization clock across modalities.
            self.hardware_offsets.extend((hardware - positions / self.rate).tolist())
            if np.ptp(self.hardware_offsets) > .5:
                self.last_clock_warning = dict(reason='board_timestamp_counter_disagreement',
                    offset_range_s=float(np.ptp(self.hardware_offsets)),
                    first_hardware_timestamp_s=float(hardware[0]), last_hardware_timestamp_s=float(hardware[-1]))
                self.hardware_offsets.clear()
                self.hardware_offsets.append(float(hardware[-1]-positions[-1]/self.rate))
        self.elapsed_samples = int(positions[-1])
        self.previous_counter = int(counters[-1])
        self.last_stamp = float(stamps[-1])
        return stamps
