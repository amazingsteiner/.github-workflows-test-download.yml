import unittest
from historical import aggregate,sample_files,Links
class TestHistory(unittest.TestCase):
    def test_selection(self):
        self.assertEqual(sample_files(['alexa-top1m-2015-04-01_0900_UTC.csv.xz','alexa-top1m-2020-04-01_0900_UTC.csv.xz']),['alexa-top1m-2015-04-01_0900_UTC.csv.xz'])
    def test_counts(self):
        r=aggregate(['100,a.co.za','400,b.org.za','900,x.com'],['a.co.za'])
        self.assertEqual(r['za_ranked_rows'],2)
        self.assertEqual(r['explicit_sale_listing_ranks'],{'a.co.za':100})
    def test_missing(self):
        self.assertEqual(aggregate(['bad,row','0,a.co.za'])['za_ranked_rows'],0)
    def test_parser(self):
        p=Links();p.feed('<a href="alexa-top1m-2015-01-01_0900_UTC.csv.xz">file</a>')
        self.assertEqual(len(p.names),1)
