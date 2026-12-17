"""Boundary4 W/REM-to-N1 review flag. Not the legacy YASA auxiliary model."""
import math


RULE = 'boundary4-n1-review-v1'
STAGES = ('W', 'N1', 'N2', 'N3', 'REM')


class N1Review:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.reset()

    def reset(self):
        self.last_end = None
        self.pending = None
        self.count = 0

    def update(self, result):
        stage = result.get('stage', 'UNKNOWN')
        end = result['end_s']
        if self.last_end is not None and end <= self.last_end:
            return
        if self.last_end is not None and abs(end - self.last_end - 30) > 1e-4:
            self.pending, self.count = None, 0
        self.last_end = end
        result.update(m7_stage=stage, m7_reason='original', m7_model=RULE if self.enabled else None,
                      m7_n1_candidate=False, m7_n1_support=None, m7_context_epochs=0)
        if not self.enabled:
            self.pending, self.count = None, 0
            result['m7_reason'] = 'disabled'
            return
        q = result.get('quality') or {}
        if (result.get('engine') != 'boundary4' or result.get('preview_only')
                or result.get('start_s', 0) < 180 - 1e-6
                or stage not in STAGES or q.get('passed') is not True
                or q.get('accepted_for_model') is not True or q.get('blocking')
                or q.get('warnings')):
            self.pending, self.count = None, 0
            result['m7_reason'] = 'calibration' if result.get('preview_only') else 'unusable_epoch'
            return
        p = result.get('probabilities') or {}
        if (set(p) != set(STAGES) or not all(isinstance(p[s], (int, float)) and math.isfinite(p[s])
                and 0 <= p[s] <= 1 for s in STAGES) or abs(sum(p.values()) - 1) > 1e-4):
            self.pending, self.count = None, 0
            result['m7_reason'] = 'invalid_probabilities'
            return
        result['m7_n1_support'] = p['N1']
        eligible = (stage in ('W', 'REM') and p[stage] < .75 and p['N1'] >= .30
                    and p[stage] - p['N1'] <= .15
                    and p['N1'] >= max(p[s] for s in STAGES if s not in (stage, 'N1')))
        if not eligible:
            self.pending, self.count = None, 0
            return
        self.count = self.count + 1 if self.pending == stage else 1
        self.pending = stage
        result['m7_context_epochs'] = self.count
        if self.count < 2:
            result['m7_reason'] = 'collecting'
            return
        result.update(m7_stage='N1', m7_reason='review_' + stage.lower() + '_to_n1',
                      m7_n1_candidate=True, review_required=True)
        result.setdefault('review_reasons', []).append('boundary4_n1_review_candidate')
