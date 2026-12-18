import unittest
from datetime import date
from hunter import evaluate
class TestHunter(unittest.TestCase):
    def setUp(self):
        self.today=date(2026,12,18)
        self.r=dict(domain='example-research.co.za',source='fixture',observed_date='2026-12-18',listing_status='available',estimated_monthly_visits='1200',traffic_source='fixture',traffic_date='2026-12-17',registration_price_zar='99',registrar_confirmed='yes',rights_review='cleared')
    def test_complete(self): self.assertEqual(evaluate(self.r,self.today)['review_status'],'eligible for manual review')
    def test_missing_traffic_source(self):
        self.r['traffic_source']=''; self.assertIsNone(evaluate(self.r,self.today)['estimated_monthly_visits'])
    def test_stale_availability(self):
        self.r['observed_date']='2026-08-15'; self.assertEqual(evaluate(self.r,self.today)['review_status'],'insufficient evidence')
    def test_invalid_domain(self):
        self.r['domain']='https://example.com'; self.assertIsNone(evaluate(self.r,self.today))
    def test_no_rights_clearance(self):
        self.r['rights_review']='pending'; self.assertEqual(evaluate(self.r,self.today)['review_status'],'insufficient evidence')
