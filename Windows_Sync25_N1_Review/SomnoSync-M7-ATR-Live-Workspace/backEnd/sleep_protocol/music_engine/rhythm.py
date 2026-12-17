"""Onset spacing is distinct from musical tempo."""


def onset_interval(target, phrase_index):
    return target.interval_s * (1.35 if phrase_index % 3 == 2 else 1.)
