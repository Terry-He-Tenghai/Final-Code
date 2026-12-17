"""Standalone regression checks; no model weights or hardware required."""
import importlib.util
from pathlib import Path
import csv
import json
import tempfile
import unittest

module = Path(__file__).parent/'SomnoSync-M7-ATR-Live-Workspace/backEnd/sleep_protocol/n1_review25.py'
spec = importlib.util.spec_from_file_location('n1_review25', module)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def row(stage='W', end=240, n1=.38, raw=.44, **extra):
    p = {'W': .04, 'N1': n1, 'N2': .04, 'N3': .04, 'REM': .04}
    p[stage] = raw
    p['N2'] += 1-sum(p.values())
    result = dict(stage=stage, start_s=end-30, end_s=end, engine='boundary4',
                preview_only=False, probabilities=p, quality=dict(passed=True, accepted_for_model=True,
                blocking=None), stable_stage='W')
    result.update(extra)
    return result


class ReviewTests(unittest.TestCase):
    def test_two_windows_and_music_isolation(self):
        for stage in ('W', 'REM'):
            helper = review.N1Review()
            first, second = row(stage, 240), row(stage, 270)
            snapshot = [(r['stage'], r['stable_stage'], r['probabilities'].copy()) for r in (first, second)]
            helper.update(first)
            helper.update(second)
            self.assertEqual(first['m7_reason'], 'collecting')
            self.assertEqual(second['m7_stage'], 'N1')
            self.assertTrue(second['m7_n1_candidate'])
            self.assertEqual(snapshot, [(r['stage'], r['stable_stage'], r['probabilities']) for r in (first, second)])

    def test_guards_and_reset(self):
        helper = review.N1Review()
        helper.update(row())
        for bad in (row(end=270, preview_only=True), row(end=300, stage='N2', raw=.44),
                    row(end=330, quality=dict(passed=False, accepted_for_model=False, blocking='hard')),
                    row(end=360, n1=.05, raw=.77)):
            helper.update(bad)
            self.assertFalse(bad['m7_n1_candidate'])
        again = row(end=390)
        helper.update(again)
        self.assertEqual(again['m7_reason'], 'collecting')
        helper.reset()
        again = row(end=420)
        helper.update(again)
        self.assertFalse(again['m7_n1_candidate'])

    def test_skip_and_disabled(self):
        helper = review.N1Review()
        helper.update(row())
        skipped = row(end=300)
        helper.update(skipped)
        self.assertFalse(skipped['m7_n1_candidate'])
        helper = review.N1Review(False)
        for end in (240, 270):
            r = row(end=end)
            helper.update(r)
            self.assertEqual((r['m7_stage'], r['m7_reason']), ('W', 'disabled'))

    def test_csv_preserves_raw_and_review(self):
        exports_path = module.with_name('exports.py')
        exports_spec = importlib.util.spec_from_file_location('review_exports', exports_path)
        exports = importlib.util.module_from_spec(exports_spec)
        exports_spec.loader.exec_module(exports)
        helper = review.N1Review()
        records = [row(end=240), row(end=270)]
        for record in records:
            helper.update(record)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/'session.json').write_text('{"running": false}', encoding='utf8')
            (folder/'classifications.jsonl').write_text(
                ''.join(json.dumps(r)+'\n' for r in records), encoding='utf8')
            output = exports.export_recording(folder, 'classifications.csv')
            try:
                with output.open(encoding='utf-8-sig', newline='') as stream:
                    first, second = list(csv.DictReader(stream))
                self.assertEqual((second['stage'], second['stable_stage'], second['m7_stage']),
                                 ('W', 'W', 'N1'))
                self.assertEqual((first['m7_n1_candidate'], second['m7_n1_candidate']),
                                 ('False', 'True'))
            finally:
                output.unlink()


if __name__ == '__main__':
    unittest.main()
