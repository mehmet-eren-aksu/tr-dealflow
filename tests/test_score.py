"""Offline tests for scoring against hand labels: name matching and label parsing.

Run:  python -m unittest discover tests
"""
import unittest

from dealflow.score import _amount, _name, compare, same_name, same_set


class TestNames(unittest.TestCase):
    def test_short_form_matches(self):
        self.assertTrue(same_name("Bek", "Bek Ventures"))
        self.assertTrue(same_name("Revo Capital", "Revo"))
        self.assertTrue(same_name("212", "212 VC"))

    def test_prefix_of_another_word_does_not_match(self):
        self.assertFalse(same_name("Ak", "Akkök Holding"))
        self.assertFalse(same_name("Getir", "GetirAraç"))

    def test_typo_matches(self):
        self.assertTrue(same_name("Collective Spark", "Colective Spark"))

    def test_company_suffixes_removed(self):
        self.assertEqual(_name("Foo Teknoloji A.Ş."), "foo teknoloji")
        self.assertEqual(_name("Foo A.Ş"), "foo")
        self.assertEqual(_name("Acme Capital Partners"), "acme")
        self.assertEqual(_name("e2vc"), "e2vc")  # "vc" inside a word is kept

    def test_aliases(self):
        self.assertTrue(same_name("Re-Pie", "RePie Portföy"))

    def test_sets(self):
        self.assertTrue(same_set(["e2vc", "Revo Capital"], ["Revo", "e2vc"]))
        self.assertFalse(same_set(["e2vc"], ["e2vc", "Akkök"]))


class TestAmounts(unittest.TestCase):
    def test_turkish_formats(self):
        cases = {"2,75": 2.75, "2.750.000": 2750000, "1.500": 1500, "2,75 milyon": 2750000,
                 "32.25 milyon": 32250000, "1,5 milyar": 1.5e9, "500 bin": 500000, "$2,750,000": 2750000,
                 "2.750.000,50": 2750000.5, "2,750,000.50": 2750000.5, "4500000": 4500000}
        for text, want in cases.items():
            self.assertAlmostEqual(_amount(text), want, msg=text)

    def test_excel_numbers_and_blanks(self):
        self.assertEqual(_amount(2750000), 2750000.0)
        self.assertEqual(_amount(2.75), 2.75)
        self.assertIsNone(_amount(None))
        self.assertIsNone(_amount(""))
        self.assertIsNone(_amount("belirtilmemiş"))


class TestCompare(unittest.TestCase):
    TRUTH = {"is_deal": True, "company": "Circle Games", "stage": "series_a", "amount": 25e6, "currency": "USD",
             "lead": ["Tencent"], "turkey_link": "hq_turkey"}

    def test_correct_answer(self):
        pred = [{"company": "Circle Games", "stage": "series_a", "amount": 25.2e6, "currency": "usd",
                 "lead_investors": ["Tencent Holdings"], "turkey_link": "hq_turkey"}]
        self.assertEqual(set(compare(self.TRUTH, pred).values()), {True})

    def test_wrong_fields(self):
        pred = [{"company": "Circle Games", "stage": "seed", "amount": 25e6, "currency": "EUR",
                 "lead_investors": [], "turkey_link": "none"}]
        r = compare(self.TRUTH, pred)
        self.assertTrue(r["company"])
        self.assertFalse(any(r[f] for f in ["stage", "amount", "lead_investors", "turkey_link"]))

    def test_missed_deal_and_non_deal(self):
        r = compare(self.TRUTH, [])
        self.assertFalse(r["deal_detected"])
        self.assertFalse(r["stage"])
        self.assertEqual(compare({"is_deal": False}, []), {"deal_detected": True})


if __name__ == "__main__":
    unittest.main()
