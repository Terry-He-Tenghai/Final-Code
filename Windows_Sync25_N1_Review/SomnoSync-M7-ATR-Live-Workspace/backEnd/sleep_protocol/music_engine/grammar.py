"""Phrase boundary and motif lifecycle."""
from .melody import motif


class Grammar:
    def __init__(self, config):
        self.config = config
        self.index = 0
        self.phrase = ()
        self.phrase_number = 0

    def next(self, allow_new):
        if self.index >= len(self.phrase):
            if not allow_new:
                return None
            self.phrase = motif(self.config.seed + self.phrase_number, self.config.phrase_notes)
            self.phrase_number += 1
            self.index = 0
        index = self.index
        self.index += 1
        return self.phrase[index], index, len(self.phrase)

    def clear(self):
        self.phrase = ()
        self.index = 0
