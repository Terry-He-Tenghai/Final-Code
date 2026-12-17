from collections import Counter, deque


class StageGate:
    def __init__(self, config):
        self.config = config
        self.stage = 'UNKNOWN'
        self.history = deque()
        self.recover_after = float('-inf')

    def invalidate(self, end_s, motion=False):
        self.history.clear()
        self.stage = 'UNKNOWN'
        # A full clean scoring window must exclude the vetoed samples.
        self.recover_after = end_s + self.config.window_s

    def update(self, end_s, stage):
        if end_s < self.recover_after or stage == 'UNKNOWN':
            self.history.clear()
            return self.stage, False
        self.history.append((end_s, stage))
        while self.history and self.history[0][0] < end_s - self.config.vote_s:
            self.history.popleft()
        counts = Counter(s for _, s in self.history)
        winner, count = counts.most_common(1)[0]
        confirmed = len(self.history) >= self.config.minimum_votes and count / len(self.history) >= self.config.vote_fraction
        if confirmed:
            self.stage = winner
        return self.stage, confirmed
