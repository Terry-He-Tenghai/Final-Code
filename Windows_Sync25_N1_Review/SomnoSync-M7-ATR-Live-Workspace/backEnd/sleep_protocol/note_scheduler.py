"""Schedule the original SomnoSync phrase using Python's monotonic clock."""

MELODY = (60, 64, 67, 62, 69, 67, 64, 62, 60, 67, 69, 64, 62, 67, 64, 60)
N1_ONSETS = frozenset((0, 2, 5, 8, 10, 13))


class NoteScheduler:
    def __init__(self):
        self.reset()

    def reset(self):
        self.next_tick = None
        self.tick = 0

    def step(self, now, stage, gain, music, allow_notes=True):
        if gain <= 0 or music['phase_code'] != 2:
            self.next_tick = None
            return []
        if self.next_tick is None:
            self.next_tick = now + .5
            return []
        if now < self.next_tick:
            return []
        # Skip overdue ticks after a stalled sender instead of replaying them in a burst.
        skipped = int((now - self.next_tick) / .5)
        tick = (self.tick + skipped) % 64
        self.next_tick += .5 * (skipped + 1)
        self.tick = (tick + 1) % 64
        if not allow_notes or stage not in (0, 1):
            return []
        notes = []
        index = tick // 4
        if music['melody_level'] > 0 and tick % 4 == 0 and (stage == 0 or index in N1_ONSETS):
            pitch = MELODY[index] + 12 * (int(music['melody_octave']) - 4)
            notes.append((0, pitch - 12 if stage == 1 else pitch,
                          35 / 127 if stage == 1 else 65 / 127, 250 if stage == 1 else 30))
        bass_step = 2 if stage == 0 and music['a_audio'] >= .5 else 4
        if music['bass_level'] > 0 and tick % bass_step == 0:
            notes.append((1, 33, .25, 250))
        return notes
