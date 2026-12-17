"""Debounce classified epochs; degrade promptly on stale or invalid input."""


class StateController:
    def __init__(self, config):
        self.config = config
        self.stage = "UNKNOWN"
        self.pending = None
        self.count = 0
        self.last_epoch = None
        self.last_good = None

    def update(self, summary):
        t = summary.time_s
        if self.last_epoch is not None and t <= self.last_epoch:
            raise ValueError("EEG summary timestamps must increase")
        gap = self.last_epoch is not None and t - self.last_epoch > self.config.stale_s
        self.last_epoch = t
        good = summary.fresh and summary.signal_good and summary.confidence >= self.config.min_confidence and summary.stage != "UNKNOWN" and not gap
        if not good:
            self.invalidate()
            return "UNKNOWN"
        self.last_good = t
        if summary.stage == self.stage:
            self.pending, self.count = None, 0
        else:
            self.count = self.count + 1 if summary.stage == self.pending else 1
            self.pending = summary.stage
            if self.count >= self.config.confirm_epochs:
                self.stage = summary.stage
                self.pending, self.count = None, 0
        return self.stage

    def current(self, now):
        return self.stage if self.last_good is not None and now - self.last_good <= self.config.stale_s else "UNKNOWN"

    def invalidate(self):
        self.pending, self.count = None, 0
        self.last_good = None
        self.stage = "UNKNOWN"
