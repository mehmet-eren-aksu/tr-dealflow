"""Offline tests for the map page's data (dealflow.site).

Run:  python -m unittest discover tests
"""
import json
import re
import tempfile
import unittest
from pathlib import Path

from dealflow import db, site


def deal(date, company, stage="seed", link="hq_turkey", sector="gaming", lead=(), other=(), amount=1e6):
    return {"date": date, "company": company, "sector": sector, "stage": stage, "link": link, "hq": "TR",
            "usd": amount, "amount": amount, "cur": "USD" if amount else None, "lead": list(lead), "other": list(other),
            "url": f"u/{company}"}


DEALS = [
    deal("2026-02-01", "D", link="turkish_founders", sector="fintech", lead=["A"], other=["C"], amount=None),
    deal("2026-01-15", "C", stage="acquisition", lead=["Buyer"], amount=None),
    deal("2025-05-01", "B", stage="unknown", lead=["A"], other=["B1", "C"]),
    deal("2025-01-10", "A", other=["A", "C"]),
]


class TestBuild(unittest.TestCase):
    def setUp(self):
        self.d = site.build(DEALS, articles=10, eval_data=None, articles_by_quarter={"2025 Q1": 5, "2026 Q1": 3})

    def test_kpis(self):
        self.assertEqual(self.d["kpi"], {"articles": 10, "deals": 4, "rounds": 3, "acq": 1, "unknown_stage": 1,
                                         "amount_disclosed": 2, "hq_rounds": 2, "from": "2025-01-10", "to": "2026-02-01"})

    def test_timeline(self):
        self.assertEqual([(q["q"], q["hq_turkey"], q["turkish_founders"], q["acquisition"], q["articles"])
                          for q in self.d["timeline"]],
                         [("2025 Q1", 1, 0, 0, 5), ("2025 Q2", 1, 0, 0, 0), ("2026 Q1", 0, 1, 1, 3)])

    def test_investors_and_network(self):
        a = self.d["investors"][0]
        self.assertEqual((a["name"], a["deals"], a["led"], a["tr"], a["abroad"]), ("A", 3, 2, 2, 1))
        self.assertNotIn("Buyer", [i["name"] for i in self.d["investors"]])  # acquisitions are not rounds
        self.assertEqual([n["id"] for n in self.d["network"]["nodes"]], ["A", "C"])  # 3+ rounds
        self.assertEqual(self.d["network"]["links"], [{"source": "A", "target": "C", "w": 3}])

    def test_insights(self):
        i = self.d["insights"]
        self.assertEqual(i["founders_share"], {"2025": [0, 2], "2026": [1, 1]})
        self.assertEqual(i["acq_price_missing"], [1, 1])
        self.assertEqual(i["missing_by_link"]["hq_turkey"]["stage"], [1, 2])
        self.assertEqual(i["specialists"]["gaming"], [0, 2])  # A and C also invest in fintech; B1 has one round
        self.assertEqual(i["articles_per_quarter"], {"2025": 2.5, "2026": 3.0})


class TestFromDatabase(unittest.TestCase):
    def test_run_writes_page_data(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        for i, (src, date) in enumerate([("egirisim", "2025-03-01"), ("webrazzi", "2025-03-02"), ("egirisim", "2025-03-05")]):
            conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES (?,?,?,?,?,?)",
                         (f"a{i}", src, f"https://x/{i}", "t", date, "b"))
        rec = {"company": "Acme", "sector": "fintech", "turkey_link": "hq_turkey", "stage": "seed", "amount": None,
               "lead_investors": ["L"], "other_investors": ["P"], "announced_date": "2025-03-01"}
        keep = db.save_deal(conn, "a0", rec, "m")
        dup = db.save_deal(conn, "a1", {**rec, "announced_date": "2025-03-02"}, "m")
        conn.execute("UPDATE deals SET duplicate_of = ? WHERE id = ?", (keep, dup))
        db.save_deal(conn, "a2", {**rec, "company": "Foreign Co", "turkey_link": "none"}, "m")
        with tempfile.TemporaryDirectory() as tmp:
            site.run(conn, out=f"{tmp}/data.js", eval_path=f"{tmp}/missing.json")
            text = Path(tmp, "data.js").read_text(encoding="utf-8")
        data = json.loads(text[text.index("=") + 1:].strip().rstrip(";"))
        self.assertEqual([d["company"] for d in data["deals"]], ["Acme"])  # duplicate and non-Türkiye deal left out
        self.assertEqual(data["deals"][0]["urls"], ["https://x/0", "https://x/1"])
        self.assertEqual((data["deals"][0]["lead"], data["deals"][0]["other"]), (["L"], ["P"]))
        self.assertEqual(data["kpi"]["articles"], 3)
        self.assertEqual(data["timeline"][0]["articles"], 2)  # Egirişim only
        self.assertIsNone(data["eval"])


class PagesTest(unittest.TestCase):
    def test_translations_keep_the_same_elements(self):
        # app.js finds elements by id, so the Turkish and English pages must carry the same ones.
        docs = Path(__file__).resolve().parent.parent / "docs"
        ids = lambda p: set(re.findall(r'id="([^"]+)"', p.read_text(encoding="utf-8")))
        self.assertEqual(ids(docs / "index.html"), ids(docs / "en" / "index.html"))


if __name__ == "__main__":
    unittest.main()
