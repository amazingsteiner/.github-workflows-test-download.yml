import unittest
from acquisition import evaluate, build_report, render
class TestAcquisition(unittest.TestCase):
    def sample(self):
        return dict(domain='example.co.za',listing_url='https://example.com/listing',status='listed for sale',monthly_traffic=1000,price_zar=150,age_years=3)
    def test_range(self):
        r=self.sample()
        for value,expected in [(999,False),(1000,True),(5000,True),(5001,False),(None,False)]:
            r['monthly_traffic']=value
            self.assertEqual(evaluate(r)['traffic_match'],expected)
    def test_budget(self):
        r=self.sample();r['price_zar']=151
        self.assertEqual(evaluate(r)['review_status'],'outside budget')
    def test_no_sale(self):
        r=self.sample();r['status']='unknown'
        self.assertIsNone(evaluate(r))
    def test_link(self):
        self.assertIn('href="https://example.com/listing"',render(build_report([self.sample()])))
    def test_dedup_and_missing(self):
        r=self.sample();r['monthly_traffic']=None
        report=build_report([r,r])
        self.assertEqual(report['records_processed'],1)
        self.assertEqual(report['reported_traffic_records'],0)
        self.assertEqual(report['target_shortfall'],999)
