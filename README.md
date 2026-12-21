# Türkiye Early-Stage Funding Map

[![tests](https://github.com/mehmet-eren-aksu/tr-dealflow/actions/workflows/tests.yml/badge.svg)](https://github.com/mehmet-eren-aksu/tr-dealflow/actions/workflows/tests.yml)

A structured database of Turkish startup funding rounds and acquisitions, built from news articles with an LLM, and a short analysis of what it shows.

**Interactive map:** [English](https://mehmet-eren-aksu.github.io/tr-dealflow/en/) · [Türkçe](https://mehmet-eren-aksu.github.io/tr-dealflow/)

[![The map page: key figures, findings and funding rounds per quarter](docs/assets/screenshot.png)](https://mehmet-eren-aksu.github.io/tr-dealflow/en/)

## Key finding: most rounds are reported without the basics

Between January 2025 and 21 December 2026, 371 funding rounds linked to Türkiye were reported in the startup press. Of those:

| Missing in the news article | Rounds | Share |
|---|---|---|
| Round stage (seed, Series A, ...) | 209 | 56% |
| Amount | 134 | 36% |
| Both | 101 | 27% |
| Lead investor | 103 | 28% |

Rounds of Türkiye-headquartered companies are the least transparent: 64% have no stage. For Turkish-founded companies headquartered abroad, the figure is 37%. For 67 of the 75 acquisitions, the price was not disclosed.

Coverage is also incomplete. APY Ventures says it made 24 investments in 2025; the press reported 18 of them. Free sources either give only aggregate figures (quarterly ecosystem reports) or are scattered legal records such as the trade registry gazette. Deal-level data is paid. This project is a small example of the missing layer: free, structured and up to date.

Two further observations, with weaker evidence (small samples, two news sources):

- **Turkish founders increasingly start companies abroad.** Their share of Türkiye-linked rounds went from 16% in 2025 to 29% in 2026. Over the same period, funding news on Egirişim fell by 36% (from 64 to 41 articles per quarter) and rounds of Türkiye-headquartered companies fell by 47%.
- **Gaming is the largest sector, but most of its investors are generalists.** It accounts for 44 of the 244 Türkiye-headquartered rounds, ahead of fintech (37) and AI (36). Of the 34 investors with at least two rounds, one of them in gaming, only 6 invest in nothing else; in fintech the figure is 6 of 43.

## Data

| File | Contents |
|---|---|
| `data/deals.csv` | 473 deals: date, company, one-line description, sector, HQ country, Türkiye link, stage, amount (original currency and USD), source article URL |
| `data/deal_investors.csv` | 1,315 investor–deal pairs, with role (lead / participant) |
| `data/deal_sources.csv` | 744 deal–article links: every distinct news article that reported a deal (251 deals were reported in more than one article) |

Article texts are not included; every row links to its source. Türkiye link categories: `hq_turkey` (headquartered in Türkiye), `turkish_founders` (headquartered abroad, Turkish founders), `turkish_investor` (foreign company, Turkish investor in the round), `none`.

## How it works

```
Egirişim (WordPress API) ─┐                         ┌─ deals (company, stage, amount, sector)
                          ├─► articles ─► LLM ─────┤
Webrazzi (RSS, sitemap) ──┘   (SQLite)   extraction └─ deal_investors (lead / participant)
```

1. `fetch` downloads investment news from Egirişim and Webrazzi into SQLite. Webrazzi's feed holds only its 15 newest posts, so older ones are found through the site's sitemap and opened one by one. The first run back to January 2025 takes about an hour; it can be stopped and restarted.
2. A keyword prefilter skips articles that are clearly not about a deal, and Webrazzi's news about companies with no visible link to Türkiye.
3. `extract` sends each remaining article to an LLM that must answer in one fixed JSON schema (company, stage, amount, investors, sector, Türkiye link).
4. Currency conversion and investor-name merging run in Python, not in the model. Amounts are converted to USD at the ECB reference rate of the announcement date ([Frankfurter](https://frankfurter.dev), free, no key). `clean` merges alias spellings of the same fund and marks rounds that were reported twice, by the same site or by both; the round keeps a link to every article that reported it.

To check accuracy, I hand-labelled a random set of 50 articles. On that set the extraction model (Claude) got the round stage right in 41 of 44 cases and the amount in 42 of 45. A small local model (Gemma 3 4B via Ollama) was much weaker: 11 of 44 and 25 of 45. The published dataset therefore uses Claude's extraction. The records added in December 2026 (34 Egirişim articles and the Webrazzi archive) were also extracted by Claude, but are not covered by this test.

## Run it

Needs Python 3.10 or newer.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m dealflow fetch --since 2025-01-01
python -m dealflow extract --limit 20      # default provider: Ollama (free, local)
python -m dealflow extract --retry-errors  # retry articles that failed (e.g. network errors)
python -m dealflow clean
python -m dealflow stats
python -m dealflow export                  # writes data/deals.csv, deal_investors.csv, deal_sources.csv
python -m dealflow build-site              # writes docs/assets/data.js for the map (docs/ in Turkish, docs/en/ in English)
python -m unittest discover tests          # offline tests
```

Providers: `ollama` (default, local), `gemini` (free tier, needs `GEMINI_API_KEY`) or `anthropic` (paid, needs `ANTHROPIC_API_KEY`), set with `DEALFLOW_PROVIDER` (model: `DEALFLOW_MODEL`). Copy `.env.example` to `.env` and fill it in; it is read automatically from the folder you run the commands in.

The default local model is `gemma3:4b`, the one in the accuracy test above. It runs on a laptop and is enough to try the pipeline for free, but it is much less accurate than Claude. To test another model on the same set, run `python -m dealflow eval-run --model <name>` and then `score`.

## Limitations

- Egirişim covers the whole period (416 articles). On Webrazzi, 1,614 funding headlines from the same period were opened and the 367 with a Türkiye link, or already in the dataset, were used; they added 96 deals that Egirişim did not report. An article that names neither Türkiye nor a known local investor, only a founder with a Turkish name, is easy to miss: the automatic prefilter lets through 328 of the 351 Türkiye-linked articles.
- Rounds that are only mentioned in passing in a later article are not recorded (e.g. fal.ai's $350M Series E of April 2026).
- Egirişim's short subtitle above each article is now collected too. Re-reading the rounds without a stage against the subtitles and article texts added a stage to 15 of them. The model can still miss a stage that is written, so the 56% missing-stage figure is an upper bound.
- Totals in USD are dominated by a few deals (Dream Games $2B, fal.ai $1.3B). The analysis uses deal counts and medians instead.

## About

Built by Mehmet Eren Aksu (Koç University) with Claude as a coding assistant. I chose the scope and the questions, hand-labelled the test set and reviewed the results.
