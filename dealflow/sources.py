"""Fetch funding news from public Turkish startup-news sources.

- Egirişim: WordPress REST API, "Yatırım" category (id 32). Paginates back in time.
- Webrazzi: RSS feed of the "Yatırım" category for the 15 newest posts (the feed ignores
  paging), and the site's own sitemap for everything older. Only headlines that look like
  funding news are opened, and articles already stored are not opened again.

Be polite: identify yourself, sleep between requests, never hammer the sites.
"""
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup

USER_AGENT = "tr-dealflow/0.1 (student research project; contact via GitHub)"
SLEEP_SECONDS = 1.5
TR_TIME = timezone(timedelta(hours=3))  # deals are dated by the day in Türkiye, not in UTC

EGIRISIM_API = "https://egirisim.com/wp-json/wp/v2/posts"
EGIRISIM_FUNDING_CATEGORY = 32  # "Yatırım"
WEBRAZZI_FEED = "https://webrazzi.com/kategori/yatirim/feed/"  # the main /feed/ is off limits in robots.txt
WEBRAZZI_SITEMAP = "https://webrazzi.com/sitemap/index.xml"
# Words of a funding or acquisition headline, as they appear in the article's URL.
WEBRAZZI_SLUG = re.compile(
    r"yatirim|satin-al|satildi|devral|ortak-ol|bunyesine|catisi-altina|portfoyune|hisse|tohum|seri-[a-e]-"
    r"|melek|exit|degerleme|birles")

NS = {"content": "http://purl.org/rss/1.0/modules/content/"}


def html_to_text(raw: str) -> str:
    soup = BeautifulSoup(raw or "", "html.parser")
    for tag in soup(["script", "style", "iframe", "figure", "img"]):
        tag.decompose()
    text = soup.get_text("\n")
    text = html.unescape(text)
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def _session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


# ---------- Egirişim (WordPress REST API) ----------

def parse_egirisim_posts(posts: list[dict]) -> list[dict]:
    out = []
    for p in posts:
        out.append({
            "id": f"egirisim:{p['id']}",
            "source": "egirisim",
            "url": p["link"],
            "title": html_to_text(p["title"]["rendered"]),
            "published_at": p["date"],  # the site's own clock, i.e. Türkiye time
            # The summary line under the headline sometimes is the only place that gives the stage.
            "body": f"{html_to_text(p.get('subtitle'))}\n\n{html_to_text(p['content']['rendered'])}".strip(),
        })
    return out


def fetch_egirisim(since: str, max_pages: int = 50) -> list[dict]:
    """All posts in the funding category published after `since` (YYYY-MM-DD)."""
    s = _session()
    articles, page = [], 1
    while page <= max_pages:
        r = s.get(EGIRISIM_API, params={
            "categories": EGIRISIM_FUNDING_CATEGORY,
            "per_page": 100,
            "page": page,
            "after": f"{since}T00:00:00",
            "_fields": "id,date,link,title,subtitle,content",
        }, timeout=30)
        if r.status_code == 400:  # WordPress returns 400 past the last page
            break
        r.raise_for_status()
        batch = parse_egirisim_posts(r.json())
        articles.extend(batch)
        total_pages = int(r.headers.get("X-WP-TotalPages", page))
        print(f"  egirisim page {page}/{total_pages}: {len(batch)} posts")
        if page >= total_pages:
            break
        page += 1
        time.sleep(SLEEP_SECONDS)
    return articles


# ---------- Webrazzi (RSS) ----------

def parse_rss(xml_text: str, source: str, only_category: str | None = None) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for item in root.iter("item"):
        cats = [c.text or "" for c in item.findall("category")]
        if only_category and only_category not in cats:
            continue
        link = (item.findtext("link") or "").strip()
        body_html = item.findtext("content:encoded", namespaces=NS) or item.findtext("description") or ""
        pub = item.findtext("pubDate")
        published = parsedate_to_datetime(pub).astimezone(TR_TIME).isoformat() if pub else ""
        out.append({
            "id": f"{source}:{link}",
            "source": source,
            "url": link,
            "title": html_to_text(item.findtext("title") or ""),
            "published_at": published,
            "body": html_to_text(body_html),
        })
    return out


def parse_webrazzi_page(page: str, url: str) -> dict:
    soup = BeautifulSoup(page, "html.parser")

    def text(css):
        node = soup.select_one(css)
        return html_to_text(str(node)) if node else ""

    published = soup.find("meta", property="article:published_time")
    if not published or not text(".single-post-content"):
        raise ValueError(f"not a Webrazzi article page: {url}")
    return {
        "id": f"webrazzi:{url}",
        "source": "webrazzi",
        "url": url,
        "title": text(".single-post-title"),
        "published_at": datetime.fromisoformat(re.sub(r"\.\d+", "", published["content"])).astimezone(TR_TIME).isoformat(),
        "body": f"{text('.single-post-summary')}\n\n{text('.single-post-content')}".strip(),
    }


def webrazzi_urls(since: str, session) -> list[str]:
    """Funding headlines published since `since` (YYYY-MM-DD), read from the sitemap, newest first."""
    get = lambda url: re.findall(r"<loc>(.*?)</loc>", _get(session, url).text)
    found = set()
    parts = [u for u in get(WEBRAZZI_SITEMAP) if "/sitemap/posts/" in u]
    for part in sorted(parts, key=lambda u: int(re.search(r"(\d+)\.xml$", u)[1]), reverse=True):
        dated = [(m[1].replace("/", "-"), u) for u in get(part)
                 if (m := re.match(r"https://webrazzi\.com/(\d{4}/\d\d/\d\d)/", u))]
        recent = [u for day, u in dated if day >= since]
        if dated and not recent:  # parts are in publication order, apart from a few stray old posts
            break
        found.update(u for u in recent if WEBRAZZI_SLUG.search(u))
        time.sleep(SLEEP_SECONDS)
    return sorted(found, reverse=True)


def _get(session, url: str) -> requests.Response:
    r = session.get(url, timeout=30)
    r.raise_for_status()
    return r


def fetch_webrazzi(since: str, known: set[str] = frozenset()):
    """Yield funding news published since `since` whose URL is not in `known`. A generator, so
    that a long first run can be stored as it goes and picks up where it stopped."""
    s = _session()
    r = s.get(WEBRAZZI_FEED, timeout=30)
    latest = parse_rss(r.text, "webrazzi") if r.status_code == 200 else []  # the sitemap lists these posts too
    latest = [a for a in latest if a["published_at"][:10] >= since]
    print(f"  webrazzi feed: {len(latest)} posts")
    yield from latest
    urls = [u for u in webrazzi_urls(since, s) if u not in known and u not in {a["url"] for a in latest}]
    print(f"  webrazzi sitemap: {len(urls)} older funding posts to open")
    for url in urls:
        time.sleep(SLEEP_SECONDS)
        try:
            yield parse_webrazzi_page(_get(s, url).text, url)
        except (requests.HTTPError, ValueError) as e:  # one removed page should not end the run
            print(f"  skipped {url}: {e}")


# ---------- cheap prefilter before spending LLM tokens ----------

# v2: v1 missed "X'e yatırım yaptı", "X'ten ilk yatırım", "ortak oldu" and all acquisitions (exits).
FUNDING_PATTERNS = re.compile(
    r"yatırım (aldı|turu|turunda|yaptı)|yatırım(ı|lar)?:|'?[td][ae]n (ilk |yeni |stratejik |üç |iki )*yatırım"
    r"|stratejik yatırım|ortak ol(du|uyor)|çoğunluk hisse|devral|satın al|bünyesine kattı|çatısı altına|hissesi|exit"
    r"|tohum|seri [a-e]\b|melek yatırım|milyon (dolar|euro|avro|tl|sterlin)|bin (dolar|euro)|değerleme",
    re.IGNORECASE,
)


# Webrazzi covers funding news worldwide; most of it has nothing to do with Türkiye. An article passes
# if it names Türkiye or an investor based there, or if it names no foreign country or city at all:
# Webrazzi does not bother to call a local startup local.
TURKIYE_PATTERNS = re.compile(
    r"Türk|Turk|İstanbul|Ankara|İzmir|\b[Yy]erli\b|GSYF|GSYO|Teknokent|Portföy|TÜBİTAK|İTÜ|ODTÜ|e2vc|\b212\b(?! milyon)"
    r"|APY Ventures|Arya VC|Boğaziçi Ventures|Borusan|Decacorn Angels|DOMiNO|Driventure|Eksim|ENA Venture|Finberg"
    r"|Galata Business|Insha|Inveo|Ludus Ventures|Maxis|Metis Ventures|Revo Capital|Sabancı|Simya VC|Tera Yatırım"
    r"|TIBAS|Vestel|Yapay Zek[aâ] Fabrikası|HubX|Paribu|Babayiğit")
ABROAD_PATTERNS = re.compile(
    r"\b(ABD|Amerika|San Francisco|New York|Silikon Vadisi|Kaliforniya|Boston|Seattle|Austin|Los Angeles|Teksas|Chicago"
    r"|Kanada|Toronto|İngiltere|Birleşik Krallık|Londra|Almanya|Alman|Berlin|Münih|Fransa|Fransız|Paris|İspanya|İtalya"
    r"|Hollanda|Amsterdam|Belçika|İsviçre|Avusturya|İsveç|Stockholm|Norveç|Danimarka|Finlandiya|Estonya|Litvanya|Polonya"
    r"|Çek|Romanya|Yunan|Portekiz|İrlanda|Ukrayna|İsrail|Tel Aviv|Dubai|Birleşik Arap|BAE|Suudi|Mısır|Hindistan|Çin"
    r"|Japon|Güney Kore|Singapur|Endonezya|Avustralya|Brezilya|Meksika|Nijerya)")


def looks_like_funding(article: dict) -> bool:
    full = f"{article['title']}\n{article['body']}"
    if article["source"] == "webrazzi" and ABROAD_PATTERNS.search(full) and not TURKIYE_PATTERNS.search(full):
        return False
    return bool(FUNDING_PATTERNS.search(f"{article['title']}\n{article['body'][:1500]}"))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
