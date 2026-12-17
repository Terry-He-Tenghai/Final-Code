"""Repeatable bounded pentatonic motif; scale choice is not a sleep claim."""
import random


def motif(seed, count):
    rng = random.Random(seed)
    degrees = (0, 2, 4, 7, 9)
    pos = 2
    result = []
    for _ in range(count - 1):
        pos = max(0, min(4, pos + rng.choice((-1, 0, 1))))
        result.append(60 + degrees[pos])
    return tuple(result + [60])
