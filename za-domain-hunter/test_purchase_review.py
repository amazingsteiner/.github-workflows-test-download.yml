import unittest
from datetime import date
from purchase_review import queue,CHECKS
class ReviewTest(unittest.TestCase):
    def row(self):
        return dict(domain='example.co.za',listing_url='https://example.com/listing',status='listed for sale',monthly_traffic=1500,price_zar=100,age_years=14,observed_date='2026-12-18')
    def test_default_hold(self):
        r=queue([self.row()],{},date(2026,12,18))
        self.assertEqual(r['manual_checkout_reviews'],0)
        self.assertEqual(r['purchases_attempted'],0)
        self.assertEqual(len(r['rows'][0]['remaining_checks']),7)
    def test_manual_only(self):
        r=queue([self.row()],{'example.co.za':{'checks':dict.fromkeys(CHECKS,True)}},date(2026,12,18))
        self.assertEqual(r['manual_checkout_reviews'],1)
        self.assertEqual(r['purchases_attempted'],0)
    def test_stale(self):
        r=queue([self.row()],{'example.co.za':{'checks':dict.fromkeys(CHECKS,True)}},date(2026,12,30))
        self.assertEqual(r['manual_checkout_reviews'],0)
    def test_budget(self):
        row=self.row();row['price_zar']=151
        r=queue([row],{'example.co.za':{'checks':dict.fromkeys(CHECKS,True)}},date(2026,12,18))
        self.assertEqual(r['manual_checkout_reviews'],0)
