"""Timed level ramps; emergency and stale data override phrase completion."""
from .dynamics import interpolate


class Transition:
    def __init__(self, duration_s):
        self.duration_s = duration_s
        self.start_s = 0.
        self.source = (0., 0.)
        self.destination = (0., 0.)

    def level(self, now):
        f = (now - self.start_s) / self.duration_s
        return tuple(interpolate(a, b, f) for a, b in zip(self.source, self.destination))

    def set(self, now, destination, duration_s=None):
        self.source = self.level(now)
        self.start_s = now
        self.destination = destination
        if duration_s is not None:
            self.duration_s = duration_s
