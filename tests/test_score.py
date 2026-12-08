"""Offline tests for scoring against hand labels: name matching and label parsing.

Run:  python -m unittest discover tests
"""
import unittest

from dealflow.score import same_name, same_set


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

    def test_aliases(self):
        self.assertTrue(same_name("Re-Pie", "RePie Portföy"))

    def test_sets(self):
        self.assertTrue(same_set(["e2vc", "Revo Capital"], ["Revo", "e2vc"]))
        self.assertFalse(same_set(["e2vc"], ["e2vc", "Akkök"]))


if __name__ == "__main__":
    unittest.main()
