import unittest
from atelier import summarize, calibrate
class TestAtelier(unittest.TestCase):
    def test_aggregate_target(self):
        s=summarize([f'{i},sample{i}.co.za' for i in range(1,1101)])
        self.assertEqual(s['records_processed'],1000)
        self.assertEqual(s['reported_monthly_visits'],0)
    def test_dedup(self):
        self.assertEqual(summarize(['1,a.co.za','2,a.co.za','3,b.com'])['records_processed'],1)
    def test_unknown(self):
        self.assertEqual(calibrate([])['samples'],0)
    def test_holdout(self):
        rows=[dict(authorized='yes',rank=str(i),monthly_visits=str(100000/i)) for i in range(1,41)]
        self.assertEqual(calibrate(rows)['holdout'],8)
