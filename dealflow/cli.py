"""Command line entry point.

    python -m dealflow fetch --since 2025-01-01
    python -m dealflow extract --limit 20
    python -m dealflow stats
    python -m dealflow export
    python -m dealflow build-site
    python -m dealflow sample-for-labeling --n 150
"""
import argparse
import csv
import random
import sys
from contextlib import closing
from pathlib import Path

from . import db, sources
from .extract import MODEL, PROVIDER, extract_deals


def cmd_fetch(args, conn):
    fetched = new = 0
    known = {u for (u,) in conn.execute("SELECT url FROM articles")}
    for name, fetch in [("Egirişim", lambda: sources.fetch_egirisim(args.since)),
                        ("Webrazzi", lambda: sources.fetch_webrazzi(args.since, known))]:
        print(f"Fetching {name} ...")
        try:
            for a in fetch():
                fetched += 1
                new += db.insert_article(conn, a)
                conn.commit()
        except Exception as e:  # one source failing should not kill the run
            print(f"  {name} failed: {e}", file=sys.stderr)
    print(f"Done: {fetched} fetched, {new} new articles stored.")


def cmd_extract(args, conn):
    if args.retry_errors:
        n = conn.execute("UPDATE articles SET extracted = 0 WHERE extracted = -1").rowcount
        conn.commit()
        print(f"Retrying {n} articles that failed before.")
    todo = db.pending_articles(conn, args.limit)
    print(f"{len(todo)} articles to process with {PROVIDER}:{MODEL}")
    saved = skipped = empty = errors = 0
    for i, a in enumerate(todo, 1):
        if not sources.looks_like_funding(a):
            db.mark_extracted(conn, a["id"], 3)
            skipped += 1
            continue
        try:
            deals = extract_deals(a)
        except Exception as e:
            print(f"  [{i}] ERROR {a['title'][:60]}: {e}", file=sys.stderr)
            db.mark_extracted(conn, a["id"], -1)
            errors += 1
            continue
        for d in deals:
            db.save_deal(conn, a["id"], d, f"{PROVIDER}:{MODEL}")
        db.mark_extracted(conn, a["id"], 1 if deals else 2)
        saved += len(deals)
        empty += not deals
        conn.commit()
        label = ", ".join(f"{d['company']} ({d['stage']}, {d['amount_usd'] or '?'} USD)" for d in deals) or "no deal"
        print(f"  [{i}/{len(todo)}] {a['title'][:60]} -> {label}")
    conn.commit()
    print(f"Saved {saved} deals | {empty} non-deal articles | {skipped} prefiltered | {errors} errors")


def cmd_stats(args, conn):
    q = lambda sql: conn.execute(sql).fetchall()
    print("Articles by status:", {r[0]: r[1] for r in q("SELECT extracted, COUNT(*) FROM articles GROUP BY 1")})
    print("Deals:", q("SELECT COUNT(*) FROM deals WHERE duplicate_of IS NULL")[0][0])
    print("\nTürkiye-linked deals by stage:")
    for r in q("""SELECT stage, COUNT(*) n, ROUND(SUM(amount_usd)/1e6,1) musd FROM deals
                  WHERE turkey_link != 'none' AND duplicate_of IS NULL GROUP BY stage ORDER BY n DESC"""):
        print(f"  {r['stage']:<14} {r['n']:>4} deals  {r['musd'] or 0:>8} M USD")
    print("\nMost active investors in Türkiye-linked deals:")
    for r in q("""SELECT investor, COUNT(*) n, SUM(role='lead') leads FROM deal_investors di
                  JOIN deals d ON d.id = di.deal_id WHERE d.turkey_link != 'none' AND d.duplicate_of IS NULL
                  GROUP BY investor ORDER BY n DESC LIMIT 15"""):
        print(f"  {r['investor']:<35} {r['n']:>3} deals ({r['leads']} led)")


def cmd_export(args, conn):
    """Write the published CSVs: every deal not marked as a duplicate, its investors and its articles."""
    deals = conn.execute("""SELECT d.id, d.announced_date, d.company, d.description, d.sector, d.hq_country,
                                    d.turkey_link, d.stage, d.amount, d.currency, d.amount_usd, a.url
                             FROM deals d JOIN articles a ON a.id = d.article_id
                             WHERE d.duplicate_of IS NULL ORDER BY d.announced_date DESC, d.id""").fetchall()
    investors = conn.execute("""SELECT d.id, d.company, di.investor, di.role
                                FROM deal_investors di JOIN deals d ON d.id = di.deal_id
                                WHERE d.duplicate_of IS NULL
                                ORDER BY d.announced_date DESC, d.id, di.role = 'participant', di.rowid""").fetchall()
    articles = conn.execute("""SELECT d.id, d.company, s.source, substr(s.published_at, 1, 10), s.url
                               FROM deal_sources s JOIN deals d ON d.id = s.deal_id
                               ORDER BY d.announced_date DESC, d.id, s.published_at, s.url""").fetchall()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, header, rows in [
        ("deals.csv", ["deal_id", "announced_date", "company", "description", "sector", "hq_country", "turkey_link",
                       "stage", "amount", "currency", "amount_usd", "source_url"], deals),
        ("deal_investors.csv", ["deal_id", "company", "investor", "role"], investors),
        ("deal_sources.csv", ["deal_id", "company", "source", "published_date", "url"], articles),
    ]:
        with open(out / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
    print(f"Wrote {len(deals)} deals, {len(investors)} investor rows and {len(articles)} source articles to {out}/")


def cmd_build_site(args, conn):
    from . import site
    data = site.run(conn, args.out, args.eval)
    print(f"Wrote {len(data['deals'])} Türkiye-linked deals to {args.out}" + ("" if data["eval"] else f" ({args.eval} not found: no model-accuracy section)"))


def cmd_sample(args, conn):
    """Export a random sample of processed articles for hand-labelling (accuracy check)."""
    rows = conn.execute("""SELECT a.id, a.url, a.title, d.company, d.stage, d.amount, d.currency,
                                  d.turkey_link, d.sector, d.raw_json
                           FROM articles a LEFT JOIN deals d ON d.article_id = a.id
                           WHERE a.extracted IN (1, 2)""").fetchall()
    random.seed(42)
    sample = random.sample(rows, min(args.n, len(rows)))
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["article_id", "url", "title", "pred_company", "pred_stage", "pred_amount", "pred_currency",
                    "pred_turkey_link", "pred_sector",
                    "true_is_deal", "true_company", "true_stage", "true_amount", "true_currency", "true_turkey_link",
                    "notes"])
        for r in sample:
            w.writerow([r["id"], r["url"], r["title"], r["company"], r["stage"], r["amount"], r["currency"],
                        r["turkey_link"], r["sector"], "", "", "", "", "", "", ""])
    print(f"Wrote {len(sample)} rows to {args.out}. Fill the true_* columns by reading each article.")


def cmd_eval_run(args, conn):
    """Run one model on the fixed test set only. Results go to model_runs, never to deals."""
    import json
    import time
    from . import extract
    if args.model:
        extract.MODEL = args.model
    name = f"{extract.PROVIDER}:{extract.MODEL}"
    todo = conn.execute("""SELECT a.* FROM eval_set e JOIN articles a ON a.id = e.article_id
                           WHERE a.id NOT IN (SELECT article_id FROM model_runs
                                              WHERE model = ? AND (deal_json IS NULL OR deal_json NOT LIKE '{"error"%'))
                           ORDER BY e.position""", (name,)).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM eval_set").fetchone()[0]
    print(f"Test set: {total} articles, {len(todo)} left for {name}", flush=True)
    for i, a in enumerate(todo, 1):
        print(f"  [{i}/{len(todo)}] {a['title'][:60]} ...", end=" ", flush=True)
        t0 = time.time()
        conn.execute("DELETE FROM model_runs WHERE article_id = ? AND model = ?", (a["id"], name))
        try:
            deals = extract.extract_deals(a)
            for d in deals:
                conn.execute("INSERT INTO model_runs (article_id, model, deal_json) VALUES (?,?,?)",
                             (a["id"], name, json.dumps(d, ensure_ascii=False)))
            if not deals:
                conn.execute("INSERT INTO model_runs (article_id, model, deal_json) VALUES (?,?,NULL)", (a["id"], name))
            print(f"{', '.join(d['company'] for d in deals) or 'no deal'} ({time.time() - t0:.0f}s)", flush=True)
        except Exception as e:
            conn.execute("INSERT INTO model_runs (article_id, model, deal_json) VALUES (?,?,?)",
                         (a["id"], name, json.dumps({"error": str(e)})))
            print(f"ERROR: {e}", flush=True)
        conn.commit()
    print("Done. Score the results with: python -m dealflow score --labels <labels.xlsx>")


def cmd_clean(args, conn):
    from . import clean
    n, dups = clean.run(conn)
    print(f"Renamed {n} investor aliases.")
    for company, dup, keep, reason in dups:
        print(f"  duplicate: {company} #{dup} -> #{keep} ({reason})")
    left = clean.duplicate_candidates(conn)
    print(f"{len(left)} companies still have several rounds (check they are genuinely different):")
    for rows in left.values():
        print("  " + " | ".join(f"{r[1]} {r[2]} {r[3]}" for r in rows))


def cmd_refresh_fx(args, conn):
    from . import fx
    print(f"Updated the USD amounts of {fx.refresh_deals(conn)} non-USD deals (rate of the announcement date).")


def cmd_score(args, conn):
    import json
    from . import score as S
    labels = S.load_labels(args.labels)
    models = [m for (m,) in conn.execute("SELECT DISTINCT model FROM model_runs WHERE article_id IN (SELECT article_id FROM eval_set)")]
    overrides = None
    if args.overrides:
        with open(args.overrides, encoding="utf-8") as f:
            overrides = json.load(f)
    table, rows = S.score(conn, labels, models, overrides)
    print(f"{'field':16}" + "".join(f"{m[:28]:>30}" for m in models))
    for f in S.FIELDS:
        cells = []
        for m in models:
            a, b = table[m][f]
            cells.append(f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-")
        print(f"{f:16}" + "".join(f"{c:>30}" for c in cells))
    S.write_rows(rows, args.out)
    print(f"Per-article results written to {args.out}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="dealflow")
    p.add_argument("--db", default="data/dealflow.db")
    sub = p.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch"); f.add_argument("--since", default="2025-01-01"); f.set_defaults(fn=cmd_fetch)
    e = sub.add_parser("extract"); e.add_argument("--limit", type=int)
    e.add_argument("--retry-errors", action="store_true", help="also retry articles that failed before")
    e.set_defaults(fn=cmd_extract)
    s = sub.add_parser("stats"); s.set_defaults(fn=cmd_stats)
    x = sub.add_parser("export", help="write deals.csv, deal_investors.csv and deal_sources.csv")
    x.add_argument("--out-dir", default="data"); x.set_defaults(fn=cmd_export)
    b = sub.add_parser("build-site", help="write the map page's data (docs/assets/data.js)")
    b.add_argument("--out", default="docs/assets/data.js"); b.add_argument("--eval", default="data/site_eval.json")
    b.set_defaults(fn=cmd_build_site)
    l = sub.add_parser("sample-for-labeling"); l.add_argument("--n", type=int, default=150)
    l.add_argument("--out", default="data/labels.csv"); l.set_defaults(fn=cmd_sample)
    sc = sub.add_parser("score", help="score models against hand labels")
    sc.add_argument("--labels", required=True); sc.add_argument("--overrides")
    sc.add_argument("--out", default="data/eval_rows.csv"); sc.set_defaults(fn=cmd_score)
    cl = sub.add_parser("clean", help="merge investor aliases and duplicate rounds"); cl.set_defaults(fn=cmd_clean)
    fx = sub.add_parser("refresh-fx", help="recompute USD amounts at the rate of each deal's date")
    fx.set_defaults(fn=cmd_refresh_fx)
    ev = sub.add_parser("eval-run", help="run a model on the fixed test set only")
    ev.add_argument("--model", help="e.g. gemma3:4b"); ev.set_defaults(fn=cmd_eval_run)
    args = p.parse_args(argv)
    with closing(db.connect(args.db)) as conn:  # one connection per command, always closed
        args.fn(args, conn)


if __name__ == "__main__":
    main()
