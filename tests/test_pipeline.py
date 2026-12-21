"""Offline tests: parsing, prefilter, normalisation and DB, with Claude mocked.

Run:  python -m unittest discover tests
"""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests

from dealflow import db, sources
from dealflow import extract
from dealflow.extract import extract_deals, normalise

FIX = Path(__file__).parent / "fixtures"


class FakeHTTP:
    """Mimics requests.post for the Ollama / Gemini REST APIs."""
    def __init__(self, body):
        self.body, self.calls = body, []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: self.body)


class FakeClient:
    """Mimics anthropic.Anthropic().messages.create returning a forced tool call."""
    def __init__(self, payload):
        self.payload = payload
        self.calls = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.payload)])


CIRCLE_GAMES = {"deals": [{
    "company": " Circle Games ", "description": "Istanbul mobile puzzle game studio.", "sector": "gaming",
    "hq_country": "TR", "turkey_link": "hq_turkey", "stage": "series_a", "amount": 25000000, "currency": "usd",
    "valuation": None, "lead_investors": ["Tencent"], "other_investors": ["BITKRAFT Ventures", "e2vc", "Tencent"],
    "confidence": 0.95,
}]}


class TestSources(unittest.TestCase):
    def test_parse_egirisim(self):
        posts = json.loads((FIX / "egirisim_posts.json").read_text())
        arts = sources.parse_egirisim_posts(posts)
        self.assertEqual(arts[0]["id"], "egirisim:122016")
        self.assertIn("Circle Games", arts[0]["title"])
        self.assertNotIn("<strong>", arts[0]["body"])
        self.assertNotIn("Bakan", arts[1]["body"])  # figure captions stripped
        self.assertIn("Terminal İstanbul’da", arts[1]["title"])  # HTML entities decoded

    def test_egirisim_date_and_subtitle(self):
        post = {"id": 1, "link": "u", "title": {"rendered": "T"}, "content": {"rendered": "<p>Body</p>"},
                "date": "2026-08-17T00:30:06", "date_gmt": "2026-08-16T21:30:06", "subtitle": "Tohum turu"}
        art = sources.parse_egirisim_posts([post])[0]
        self.assertEqual(art["published_at"][:10], "2026-08-17")  # the day in Türkiye, as in the article's URL
        self.assertEqual(art["body"], "Tohum turu\n\nBody")
        self.assertEqual(sources.parse_egirisim_posts([{**post, "subtitle": None}])[0]["body"], "Body")

    def test_parse_rss_with_category_filter(self):
        xml = (FIX / "webrazzi_feed.xml").read_text()
        self.assertEqual(len(sources.parse_rss(xml, "webrazzi")), 2)
        only = sources.parse_rss(xml, "webrazzi", only_category="Yatırım")
        self.assertEqual(len(only), 1)
        self.assertEqual(only[0]["published_at"], "2026-09-25T15:00:00+03:00")

    def test_prefilter(self):
        posts = sources.parse_egirisim_posts(json.loads((FIX / "egirisim_posts.json").read_text()))
        self.assertTrue(sources.looks_like_funding(posts[0]))   # Circle Games round
        self.assertFalse(sources.looks_like_funding(posts[1]))  # event news


class FakeWebrazzi:
    """Serves the feed, a two-part sitemap and article pages; counts what was opened."""
    BASE = "https://webrazzi.com"
    PAGE = """<meta property="article:published_time" content="{}T22:30:00.000000+00:00">
              <h1 class="single-post-title">{}</h1><div class="single-post-summary">Summary</div>
              <div class="single-post-content"><p>Body</p></div><div class="comments-wrapper">Comment</div>"""

    def __init__(self):
        loc = lambda *paths: "".join(f"<loc>{self.BASE}{p}</loc>" for p in paths)
        self.opened, self.headers = [], {}
        self.pages = {
            "/kategori/yatirim/feed/": (FIX / "webrazzi_feed.xml").read_text(),
            "/sitemap/index.xml": loc("/sitemap/posts/1.xml", "/sitemap/posts/2.xml", "/sitemap/posts/10.xml", "/sitemap/pages.xml"),
            "/sitemap/posts/10.xml": loc("/2006/10/10/stray-old-post/", "/2025/03/02/acme-yatirim-aldi/", "/2025/03/02/new-phone/",
                                         "/2025/03/03/known-yatirim-aldi/", "/2025/03/04/gone-yatirim-aldi/"),
            "/sitemap/posts/2.xml": loc("/2024/12/31/old-yatirim-aldi/"),
            "/2025/03/02/acme-yatirim-aldi/": self.PAGE.format("2025-03-02", "Acme &amp; Co"),
        }

    def get(self, url, timeout):
        path = url.removeprefix(self.BASE)
        self.opened.append(path)

        def raise_for_status():
            if path not in self.pages:
                raise requests.HTTPError("404")
        return SimpleNamespace(status_code=200 if path in self.pages else 404, text=self.pages.get(path, ""),
                               raise_for_status=raise_for_status)


class TestWebrazzi(unittest.TestCase):
    def fetch(self, since):
        web = FakeWebrazzi()
        with patch.object(sources, "_session", lambda: web), patch.object(sources.time, "sleep"), patch("builtins.print"):
            return web, list(sources.fetch_webrazzi(since, {web.BASE + "/2025/03/03/known-yatirim-aldi/"}))

    def test_history_comes_from_the_sitemap(self):
        web, arts = self.fetch("2025-01-01")
        acme = arts[-1]
        self.assertEqual(len(arts), 3)  # two from the feed, one older post; the removed page is skipped
        self.assertEqual((acme["title"], acme["body"]), ("Acme & Co", "Summary\n\nBody"))
        self.assertEqual(acme["published_at"], "2025-03-03T01:30:00+03:00")  # Türkiye time
        self.assertNotIn("/2025/03/02/new-phone/", web.opened)          # not a funding headline
        self.assertNotIn("/2025/03/03/known-yatirim-aldi/", web.opened)  # already stored
        self.assertNotIn("/sitemap/posts/1.xml", web.opened)            # stops at the first part that is too old

    def test_since_applies_to_the_feed_too(self):
        self.assertEqual(self.fetch("2027-01-01")[1], [])

    def test_foreign_news_is_skipped_before_extraction(self):
        art = {"source": "webrazzi", "title": "Acme, 5 milyon dolar yatırım aldı", "body": "ABD merkezli Acme ..."}
        self.assertFalse(sources.looks_like_funding(art))
        self.assertTrue(sources.looks_like_funding({**art, "body": "İstanbul merkezli Acme ..."}))
        self.assertTrue(sources.looks_like_funding({**art, "body": "Acme, yeni ürünler geliştirecek."}))  # no place named
        self.assertTrue(sources.looks_like_funding({**art, "body": "ABD merkezli Acme'ye Borusan Ventures katıldı."}))


class TestExtract(unittest.TestCase):
    def test_normalise(self):
        d = normalise(CIRCLE_GAMES["deals"][0], "2026-09-24T13:20:55")
        self.assertEqual(d["company"], "Circle Games")
        self.assertEqual(d["currency"], "USD")
        self.assertEqual(d["amount_usd"], 25000000)
        self.assertEqual(d["announced_date"], "2026-09-24")
        self.assertNotIn("Tencent", d["other_investors"])  # lead not double counted

    def test_bad_enums_and_undisclosed_amount(self):
        d = normalise({"company": "X", "stage": "mezzanine", "sector": "space", "turkey_link": "maybe",
                       "amount": None, "currency": None}, "")
        self.assertEqual((d["stage"], d["sector"], d["turkey_link"]), ("unknown", "other", "none"))
        self.assertIsNone(d["amount_usd"])

    def article(self):
        return sources.parse_egirisim_posts(json.loads((FIX / "egirisim_posts.json").read_text()))[0]

    def test_anthropic_forces_tool(self):
        client = FakeClient(CIRCLE_GAMES)
        deals = extract_deals(self.article(), call=lambda a: extract.call_anthropic(a, client=client))
        self.assertEqual(deals[0]["stage"], "series_a")
        self.assertEqual(client.calls[0]["tool_choice"], {"type": "tool", "name": "record_deals"})

    def test_ollama_sends_schema(self):
        http = FakeHTTP({"message": {"content": json.dumps(CIRCLE_GAMES)}})
        deals = extract_deals(self.article(), call=lambda a: extract.call_ollama(a, http=http))
        url, kw = http.calls[0]
        self.assertTrue(url.endswith("/api/chat"))
        self.assertEqual(kw["json"]["format"], extract.DEALS_SCHEMA)
        self.assertFalse(kw["json"]["stream"])
        self.assertEqual(deals[0]["company"], "Circle Games")

    def test_gemini_schema_is_openapi(self):
        import os
        os.environ.setdefault("GEMINI_API_KEY", "test")
        http = FakeHTTP({"candidates": [{"content": {"parts": [{"text": json.dumps(CIRCLE_GAMES)}]}}]})
        deals = extract_deals(self.article(), call=lambda a: extract.call_gemini(a, http=http))
        schema = http.calls[0][1]["json"]["generationConfig"]["responseSchema"]
        amount = schema["properties"]["deals"]["items"]["properties"]["amount"]
        self.assertEqual(amount, {"type": "number", "nullable": True, "description": amount["description"]})
        self.assertNotIn("['", json.dumps(schema))
        self.assertEqual(deals[0]["amount_usd"], 25000000)

    def test_empty_company_dropped(self):
        deals = extract_deals(self.article(), call=lambda a: {"deals": [{"company": ""}]})
        self.assertEqual(deals, [])


class TestFX(unittest.TestCase):
    def test_rate_of_the_publication_date(self):
        seen = []
        rate = lambda cur, date: seen.append((cur, date)) or 1.10
        d = normalise({"company": "X", "amount": 2e6, "currency": "eur", "valuation": 1e7}, "2025-06-18T09:00:00", rate)
        self.assertEqual(seen, [("EUR", "2025-06-18")])
        self.assertEqual((d["amount_usd"], d["valuation_usd"]), (2200000, 11000000))

    def test_usd_per_calls_api_once(self):
        from dealflow import fx
        calls = []

        class HTTP:
            def get(self, url, **kw):
                calls.append((url, kw["params"]))
                return SimpleNamespace(status_code=200, raise_for_status=lambda: None,
                                       json=lambda: {"rates": {"USD": 0.025}})
        fx._cache.clear()
        self.assertEqual(fx.usd_per("TRY", "2025-06-18", http=HTTP()), 0.025)
        self.assertEqual(fx.usd_per("TRY", "2025-06-18", http=HTTP()), 0.025)  # cached
        self.assertEqual(fx.usd_per("USD", "2025-06-18", http=HTTP()), 1.0)    # no call
        self.assertEqual(calls, [(f"{fx.FX_API}/2025-06-18", {"base": "TRY", "symbols": "USD"})])

    def test_refresh_stored_deals(self):
        from dealflow import fx
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES ('a','s','u','t','2025-06-18','b')")
        db.save_deal(conn, "a", normalise({"company": "X", "amount": 4e6, "currency": "TRY"}, "2025-06-18",
                                          lambda c, d: 0.024), "m")
        self.assertEqual(fx.refresh_deals(conn, rate=lambda c, d: 0.025), 1)
        self.assertEqual(conn.execute("SELECT amount_usd FROM deals").fetchone()[0], 100000)


class TestDB(unittest.TestCase):
    def test_roundtrip(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        art = sources.parse_egirisim_posts(json.loads((FIX / "egirisim_posts.json").read_text()))[0]
        self.assertTrue(db.insert_article(conn, art))
        self.assertFalse(db.insert_article(conn, art))  # dedupe
        d = normalise(CIRCLE_GAMES["deals"][0], art["published_at"])
        db.save_deal(conn, art["id"], d, "test-model")
        db.save_deal(conn, art["id"], d, "test-model")  # re-run is idempotent
        db.mark_extracted(conn, art["id"], 1)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM deals").fetchone()[0], 1)
        roles = dict(conn.execute("SELECT investor, role FROM deal_investors").fetchall())
        self.assertEqual(roles, {"Tencent": "lead", "BITKRAFT Ventures": "participant", "e2vc": "participant"})
        self.assertEqual(db.pending_articles(conn), [])


class TestCLI(unittest.TestCase):
    def test_export_and_retry_errors(self):
        import csv
        import tempfile
        from dealflow import cli
        with tempfile.TemporaryDirectory() as tmp:
            path = f"{tmp}/t.db"
            conn = db.connect(path)
            art = sources.parse_egirisim_posts(json.loads((FIX / "egirisim_posts.json").read_text()))[0]
            db.insert_article(conn, art)
            db.save_deal(conn, art["id"], normalise(CIRCLE_GAMES["deals"][0], art["published_at"]), "m")
            db.mark_extracted(conn, art["id"], -1)
            conn.commit()
            conn.close()

            cli.main(["--db", path, "export", "--out-dir", tmp])
            with open(f"{tmp}/deals.csv", encoding="utf-8") as f:
                deals = list(csv.DictReader(f))
            with open(f"{tmp}/deal_investors.csv", encoding="utf-8") as f:
                investors = list(csv.DictReader(f))
            self.assertEqual([(d["company"], d["amount_usd"], d["source_url"]) for d in deals],
                             [("Circle Games", "25000000.0", art["url"])])
            self.assertEqual(investors[0]["role"], "lead")  # leads first
            self.assertEqual(len(investors), 3)
            with open(f"{tmp}/deal_sources.csv", encoding="utf-8") as f:
                self.assertEqual([r["url"] for r in csv.DictReader(f)], [art["url"]])

            calls = []
            original = cli.extract_deals
            cli.extract_deals = lambda a: calls.append(a["id"]) or []
            try:
                cli.main(["--db", path, "extract"])                    # errors are skipped by default
                cli.main(["--db", path, "extract", "--retry-errors"])  # and retried on request
            finally:
                cli.extract_deals = original
            self.assertEqual(calls, [art["id"]])


class TestClean(unittest.TestCase):
    def test_aliases_and_duplicates(self):
        from dealflow import clean
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        for i, (src, date) in enumerate([("egirisim", "2026-09-28"), ("webrazzi", "2026-09-28")]):
            conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES (?,?,?,?,?,?)",
                         (f"{src}:{i}", src, f"u{i}", "t", date, "b"))
            d = normalise({"company": "Bluecore Energy", "stage": "seed", "amount": 5e7, "currency": "USD",
                           "lead_investors": ["Silverton Partners"],
                           "other_investors": ["Sharks&Partners"] if i == 0 else ["Re-Pie"]}, date)
            db.save_deal(conn, f"{src}:{i}", d, "m")
        n1, d1 = clean.run(conn)
        n2, d2 = clean.run(conn)           # idempotent
        self.assertEqual((n1, n2), (2, 0))
        self.assertEqual(len(d1), 1)
        kept = conn.execute("SELECT id FROM deals WHERE duplicate_of IS NULL").fetchall()
        self.assertEqual(len(kept), 1)
        invs = {r[0] for r in conn.execute("SELECT investor FROM deal_investors WHERE deal_id=?", kept[0])}
        self.assertEqual(invs, {"Silverton Partners", "Sharks & Partners", "RePie Portföy"})

        # the kept deal shows both articles, once each
        sources = conn.execute("SELECT article_id, url FROM deal_sources WHERE deal_id = ?", kept[0]).fetchall()
        self.assertEqual(sorted(tuple(r) for r in sources), [("egirisim:0", "u0"), ("webrazzi:1", "u1")])

        # re-extracting either article updates in place: same ids, links kept, no foreign key error
        before = conn.execute("SELECT id, article_id, duplicate_of FROM deals ORDER BY id").fetchall()
        for i, (src, date) in enumerate([("egirisim", "2026-09-28"), ("webrazzi", "2026-09-28")]):
            d = normalise({"company": "Bluecore Energy", "stage": "seed", "lead_investors": ["X"]}, date)
            self.assertEqual(db.save_deal(conn, f"{src}:{i}", d, "m2"), before[i]["id"])
        conn.commit()
        after = conn.execute("SELECT id, article_id, duplicate_of FROM deals ORDER BY id").fetchall()
        self.assertEqual([tuple(r) for r in after], [tuple(r) for r in before])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM deal_sources").fetchone()[0], 2)

    def test_duplicate_stays_on_its_round_after_a_new_one(self):
        from dealflow import clean
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        ids = {}
        for date in ("2025-05-27", "2025-07-21", "2027-01-10"):  # duplicate, the round it belongs to, a later round
            conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES (?,'egirisim',?,'t',?,'b')",
                         (date, date, date))
            ids[date] = db.save_deal(conn, date, normalise({"company": "Milvus Robotics"}, date), "m")
        clean.run(conn)
        links = dict(conn.execute("SELECT id, duplicate_of FROM deals").fetchall())
        self.assertEqual(links, {ids["2025-05-27"]: ids["2025-07-21"], ids["2025-07-21"]: None, ids["2027-01-10"]: None})

    def test_same_round_from_two_sources_is_merged(self):
        from dealflow import clean
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)

        def add(source, date, **deal):
            key = f"{source}:{date}:{deal['company']}"
            conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES (?,?,?,'t',?,'b')",
                         (key, source, key, date))
            d = normalise({"currency": "USD", **deal}, date)
            return db.save_deal(conn, key, d, "m")

        kept = add("egirisim", "2025-03-01", company="Acme", other_investors=["e2vc"])
        same = add("webrazzi", "2025-03-05", company="ACME", stage="seed", amount=1e6, lead_investors=["e2vc"],
                   other_investors=["212"])
        later = add("webrazzi", "2025-04-20", company="Acme", stage="series_a", amount=9e6)      # weeks later
        exit_ = add("webrazzi", "2025-03-09", company="Acme", stage="acquisition")
        other = add("egirisim", "2025-06-01", company="Beta", amount=5e5)
        bigger = add("webrazzi", "2025-06-03", company="Beta", amount=2e6)                       # contradicting amount
        gamma = add("egirisim", "2025-08-01", company="Gamma", lead_investors=["Re-Pie"])
        gamma2 = add("webrazzi", "2025-09-10", company="Gamma", lead_investors=["RePie Portföy"])  # same investor
        clean.run(conn)
        clean.run(conn)  # idempotent
        self.assertEqual(dict(conn.execute("SELECT id, duplicate_of FROM deals").fetchall()),
                         {kept: None, same: kept, later: None, exit_: None, other: None, bigger: None,
                          gamma: None, gamma2: gamma})
        self.assertEqual(tuple(conn.execute("SELECT stage, amount, amount_usd FROM deals WHERE id = ?", (kept,)).fetchone()),
                         ("seed", 1e6, 1e6))
        self.assertEqual(dict(conn.execute("SELECT investor, role FROM deal_investors WHERE deal_id = ?", (kept,)).fetchall()),
                         {"e2vc": "lead", "212": "participant"})

    def test_one_article_is_listed_once(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        conn.execute("INSERT INTO articles (id, source, url, title, published_at, body) VALUES ('a','s','u','t','d','b')")
        keep = db.save_deal(conn, "a", normalise({"company": "Acme"}, "2025-01-01"), "m")
        dup = db.save_deal(conn, "a", normalise({"company": "Acme Inc"}, "2025-01-01"), "m")
        conn.execute("UPDATE deals SET duplicate_of = ? WHERE id = ?", (keep, dup))
        self.assertEqual([tuple(r) for r in conn.execute("SELECT deal_id, url FROM deal_sources")], [(keep, "u")])

    def test_old_database_gets_duplicate_column(self):
        import sqlite3
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            old = sqlite3.connect(f"{tmp}/old.db")
            old.execute("CREATE TABLE deals (id INTEGER PRIMARY KEY, article_id TEXT, company TEXT)")
            old.close()
            conn = db.connect(f"{tmp}/old.db")
            self.assertIn("duplicate_of", {r[1] for r in conn.execute("PRAGMA table_info(deals)")})
            conn.close()


if __name__ == "__main__":
    unittest.main()
