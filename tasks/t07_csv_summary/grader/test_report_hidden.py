import os
import shutil
import tempfile
import unittest

from report import summarize

EDGE = """date,region,product,quantity,unit_price
2026-02-01,  central  ,Alpha,2,10
2026-02-01,Central,Beta,4,5
2026-02-02,CENTRAL,Gamma,1,19.999
2026-02-02,Coast,Alpha,3,0
2026-02-03,Coast,Beta,1,-1
2026-02-03,Coast,Alpha, 2 ,1.5
2026-02-04,Coast,Gamma,,1
"""


class HiddenReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.edge = os.path.join(cls.tmp, "edge.csv")
        cls.empty = os.path.join(cls.tmp, "empty.csv")
        with open(cls.edge, "w", newline="", encoding="utf-8") as f:
            f.write(EDGE)
        with open(cls.empty, "w", newline="", encoding="utf-8") as f:
            f.write("date,region,product,quantity,unit_price\n")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def check(self, got, expected):
        self.assertEqual(sorted(got), sorted(expected))
        for region, exp in expected.items():
            self.assertAlmostEqual(got[region]["revenue"], exp["revenue"], places=2, msg=region)
            self.assertEqual(got[region]["orders"], exp["orders"], region)
            self.assertEqual(got[region]["top_product"], exp["top_product"], region)

    def test_sample_regions(self):
        self.assertEqual(sorted(summarize("data/sales.csv")), ["East", "North", "South", "West"])

    def test_sample_revenue(self):
        got = summarize("data/sales.csv")
        for region, rev in {"North": 239.99, "South": 257.49, "East": 349.98, "West": 249.99}.items():
            self.assertAlmostEqual(got[region]["revenue"], rev, places=2, msg=region)

    def test_sample_orders_skip_invalid_rows(self):
        got = summarize("data/sales.csv")
        self.assertEqual({r: v["orders"] for r, v in got.items()},
                         {"North": 4, "South": 3, "East": 3, "West": 2})

    def test_sample_top_product(self):
        got = summarize("data/sales.csv")
        self.assertEqual({r: v["top_product"] for r, v in got.items()},
                         {"North": "Gadget", "South": "Gizmo", "East": "Gadget", "West": "Gizmo"})

    def test_edge_file(self):
        self.check(summarize(self.edge), {
            "Central": {"revenue": 60.0, "orders": 3, "top_product": "Alpha"},
            "Coast": {"revenue": 3.0, "orders": 2, "top_product": "Alpha"},
        })

    def test_tie_breaks_alphabetically(self):
        self.assertEqual(summarize(self.edge)["Central"]["top_product"], "Alpha")

    def test_zero_price_is_valid(self):
        self.assertEqual(summarize(self.edge)["Coast"]["orders"], 2)

    def test_header_only(self):
        self.assertEqual(summarize(self.empty), {})

    def test_revenue_rounded(self):
        rev = summarize(self.edge)["Central"]["revenue"]
        self.assertEqual(rev, round(rev, 2))
