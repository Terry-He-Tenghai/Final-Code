"""Bounded note dynamics and smooth linear interpolation."""


def interpolate(start, end, fraction):
    return start + (end - start) * min(1., max(0., fraction))


def note_velocity(target, index, length):
    return max(0., min(.7, target.velocity * (1 - .35 * index / max(1, length - 1))))
