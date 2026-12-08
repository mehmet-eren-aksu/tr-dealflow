"""Build the data behind the map page (docs/assets/data.js) from the database.

    python -m dealflow build-site

The page only shows Türkiye-linked deals (turkey_link != 'none') that are not
marked as duplicates. A "round" is any deal except acquisitions and grants.
The model-accuracy appendix comes from data/site_eval.json (written by hand from
the `score` results), because the hand labels are not part of the repository.
"""
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path

NOT_ROUNDS = ("acquisition", "grant")
ABROAD = ("turkish_founders", "turkish_investor")
TOP_INVESTORS = 20
NETWORK_MIN_ROUNDS = 3


def load_deals(conn) -> list[dict]:
    """Türkiye-linked kept deals, newest first, with investors and every source article."""
    rows = conn.execute("""SELECT d.id, d.announced_date, d.company, d.sector, d.stage, d.turkey_link, d.hq_country,
                                  d.amount_usd, d.amount, d.currency, a.url
                           FROM deals d JOIN articles a ON a.id = d.article_id
                           WHERE d.duplicate_of IS NULL AND d.turkey_link != 'none'
                           ORDER BY d.announced_date DESC, d.id""").fetchall()
    investors = defaultdict(lambda: {"lead": [], "participant": []})
    for deal_id, name, role in conn.execute("SELECT deal_id, investor, role FROM deal_investors ORDER BY rowid"):
        investors[deal_id][role].append(name)
    sources = defaultdict(list)
    for deal_id, url in conn.execute("SELECT deal_id, url FROM deal_sources ORDER BY published_at, url"):
        sources[deal_id].append(url)
    out = []
    for r in rows:
        d = {"date": r["announced_date"], "company": r["company"], "sector": r["sector"], "stage": r["stage"],
             "link": r["turkey_link"], "hq": r["hq_country"] or "", "usd": r["amount_usd"], "amount": r["amount"],
             "cur": r["currency"], "lead": investors[r["id"]]["lead"], "other": investors[r["id"]]["participant"],
             "url": r["url"]}
        if len(sources[r["id"]]) > 1:
            d["urls"] = sources[r["id"]]
        out.append(d)
    return out


def quarter(date: str) -> str:
    return f"{date[:4]} Q{(int(date[5:7]) - 1) // 3 + 1}"


def insights(deals: list[dict], timeline: list[dict]) -> dict:
    """Numbers behind the findings on the page (and in the README)."""
    rounds = [d for d in deals if d["stage"] not in NOT_ROUNDS]
    years = sorted({d["date"][:4] for d in rounds})

    def per_quarter(key):  # average per quarter of each year
        return {y: round(sum(q[key] for q in timeline if q["q"].startswith(y)) /
                         sum(q["q"].startswith(y) for q in timeline), 1) for y in years}

    def share(pool, test):
        return [sum(map(test, pool)), len(pool)]

    sectors_of = defaultdict(list)  # investor -> sector of each round
    for d in rounds:
        for name in d["lead"] + d["other"]:
            sectors_of[name].append(d["sector"])

    def specialists(sector):  # investors with 2+ rounds, at least one in `sector`: how many invest only there
        pool = [s for s in sectors_of.values() if len(s) >= 2 and sector in s]
        return [sum(set(s) == {sector} for s in pool), len(pool)]

    acquisitions = [d for d in deals if d["stage"] == "acquisition"]
    hq = [d for d in rounds if d["link"] == "hq_turkey"]
    return {
        "founders_share": {y: share([d for d in rounds if d["date"].startswith(y)],
                                    lambda d: d["link"] == "turkish_founders") for y in years},
        "hq_per_quarter": per_quarter("hq_turkey"),
        "articles_per_quarter": per_quarter("articles") if all("articles" in q for q in timeline) else None,
        "missing_by_link": {link: {"stage": share(pool, lambda d: d["stage"] == "unknown"),
                                   "amount": share(pool, lambda d: d["amount"] is None)}
                            for link in ("hq_turkey", "turkish_founders", "turkish_investor")
                            for pool in [[d for d in rounds if d["link"] == link]]},
        "acq_price_missing": share(acquisitions, lambda d: d["amount"] is None),
        "top_hq_sector": [*Counter(d["sector"] for d in hq).most_common(1)[0], len(hq)],
        "specialists": {s: specialists(s) for s in ("gaming", "fintech")},
        "apy_2025": sum("APY Ventures" in d["lead"] + d["other"] for d in rounds if d["date"].startswith("2025")),
    }


def build(deals: list[dict], articles: int, eval_data: dict | None = None,
          articles_by_quarter: dict[str, int] | None = None) -> dict:
    """`articles_by_quarter`: Egirişim funding articles per quarter, the only source with full history."""
    rounds = [d for d in deals if d["stage"] not in NOT_ROUNDS]
    acquisitions = [d for d in deals if d["stage"] == "acquisition"]

    timeline = {}
    for d in sorted(deals, key=lambda d: d["date"]):
        q = timeline.setdefault(quarter(d["date"]), {"hq_turkey": 0, "turkish_founders": 0, "turkish_investor": 0,
                                                     "acquisition": 0})
        if d["stage"] == "acquisition":
            q["acquisition"] += 1
        elif d in rounds:
            q[d["link"]] += 1

    sectors = {}
    for d in deals:
        if d["stage"] == "acquisition":
            continue
        s = sectors.setdefault(d["sector"], {"hq_turkey": 0, "abroad": 0, "usd": 0.0})
        if d["stage"] != "grant":
            s["hq_turkey" if d["link"] == "hq_turkey" else "abroad"] += 1
        s["usd"] += d["usd"] or 0

    per_investor = defaultdict(list)  # investor -> rounds, with the role in each
    for d in rounds:
        for name in d["lead"]:
            per_investor[name].append((d, True))
        for name in d["other"]:
            per_investor[name].append((d, False))

    def stats(name):
        rs = per_investor[name]
        tr = sum(d["link"] == "hq_turkey" for d, _ in rs)
        return {"name": name, "deals": len(rs), "led": sum(led for _, led in rs), "tr": tr, "abroad": len(rs) - tr,
                "top_sector": Counter(d["sector"] for d, _ in rs).most_common(1)[0][0]}

    ranked = sorted((stats(n) for n in per_investor), key=lambda s: (-s["deals"], -s["led"], s["name"]))

    members = sorted(n for n in per_investor if len(per_investor[n]) >= NETWORK_MIN_ROUNDS)
    pairs = Counter()
    for d in rounds:
        names = sorted({n for n in d["lead"] + d["other"] if n in set(members)})
        pairs.update(itertools.combinations(names, 2))
    timeline = [{"q": q, **v, **({"articles": articles_by_quarter.get(q, 0)} if articles_by_quarter else {})}
                for q, v in timeline.items()]
    nodes = [{"id": n, "deals": s["deals"], "led": s["led"], "tr_share": round(s["tr"] / s["deals"], 2)}
             for n in members for s in [stats(n)]]
    links = [{"source": a, "target": b, "w": w} for (a, b), w in pairs.items()]

    return {
        "kpi": {"articles": articles, "deals": len(deals), "rounds": len(rounds), "acq": len(acquisitions),
                "unknown_stage": sum(d["stage"] == "unknown" for d in rounds),
                "amount_disclosed": sum(d["amount"] is not None for d in rounds),
                "hq_rounds": sum(d["link"] == "hq_turkey" for d in rounds),
                "from": min(d["date"] for d in deals), "to": max(d["date"] for d in deals)},
        "timeline": timeline,
        "sectors": sectors,
        "stages": dict(Counter(d["stage"] for d in rounds)),
        "investors": ranked[:TOP_INVESTORS],
        "network": {"nodes": nodes, "links": links},
        "deals": deals,
        "eval": eval_data,
        "insights": insights(deals, timeline),
    }


def write(data: dict, path: str | Path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("// Generated by `python -m dealflow build-site`. Do not edit by hand.\n"
                    f"window.DATA = {json.dumps(data, ensure_ascii=False)};\n", encoding="utf-8")


def run(conn, out="docs/assets/data.js", eval_path="data/site_eval.json") -> dict:
    eval_data = json.loads(Path(eval_path).read_text(encoding="utf-8")) if Path(eval_path).exists() else None
    articles = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    by_quarter = Counter(quarter(p) for (p,) in conn.execute("SELECT published_at FROM articles WHERE source = 'egirisim'"))
    data = build(load_deals(conn), articles, eval_data, dict(by_quarter))
    write(data, out)
    return data
