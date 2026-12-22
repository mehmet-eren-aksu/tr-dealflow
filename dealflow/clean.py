"""Post-extraction cleaning: investor name aliases and duplicate rounds.

Both steps are idempotent. They change deals and deal_investors only; deals.raw_json keeps
the record as it was first extracted (after normalisation, before cleaning).
Run: python -m dealflow clean
"""
import unicodedata
from datetime import date

# alias -> canonical name. Built by reading the full investor list by hand.
INVESTOR_ALIASES = {
    "Ahu Büyükkuşoğlu Serter": "Ahu Serter",
    "Ak Portföy GSYF": "Ak Portföy",
    "Akkök": "Akkök Holding",
    "Balderton Growth Fund": "Balderton",
    "CVC": "CVC Capital Partners",
    "DST": "DST Global",
    "EBRD Venture Capital": "EBRD",
    "FRWRD Ventures": "Yapı Kredi FRWRD Ventures",
    "Insha GSYF": "Insha Ventures",
    "Meritech": "Meritech Capital",
    "NEO Portföy": "Neo Portföy",
    "NVentures": "NVIDIA",
    "PlayGate GSYF": "PlayGate Ventures",
    "Point72 Private Investments": "Point72",
    "Point72 Ventures": "Point72",
    "Re-Pie": "RePie Portföy",
    "Re-Pie Portföy": "RePie Portföy",
    "Sharks&Partners": "Sharks & Partners",
    "SGlobe GSYF": "SGlobe",
    "ÜNLÜ Ventures": "Ünlü & Co",
    "İTÜ ARI Teknokent GSYF": "İTÜ ARI Teknokent",
    "Kfund": "K Fund",
    "Maxis Girişim Sermayesi": "Maxis Ventures",
    "Tera GSYO": "Tera Girişim",
    "Oxtech GSYF": "Deniz Portföy",
    "Startupfon Tohum GSYF": "Startupfon",
    "Gelecek Etki Fonu": "Gelecek Etki GSYF",
    "ÜNLÜ & Co": "Ünlü & Co",
    "Maxis": "Maxis Ventures",
    "Nvidia": "NVIDIA",
    "Sequoia Capital": "Sequoia",
    "T. Rowe Price Group": "T. Rowe Price",
}

# Two sources reporting the same company at most this many days apart are taken as one deal. The
# limit is wider when both name the same investor, and for acquisitions: those are announced,
# approved and completed over months, but happen only once.
SAME_ROUND_DAYS = 14
SAME_INVESTOR_DAYS = 60
SAME_ACQUISITION_DAYS = 180

# Rounds that rule cannot see: (company, date of the duplicate, its source or None, date of the kept
# deal, reason). Found by listing companies with >1 record and reading both articles. Different
# rounds of the same company stay separate.
DUPLICATES = [
    ("Bluecore Energy", "2026-09-28", "egirisim", "2026-09-28", "same round reported by Egirişim and Webrazzi"),
    ("GetirAraç", "2025-10-07", None, "2025-10-06", "follow-up article on the same acquisition"),
    ("Milvus Robotics", "2025-05-27", None, "2025-07-21", "Series A later extended from 4.5M to 5.5M"),
    ("Lucida AI", "2026-04-15", None, "2026-06-30", "seed round later extended from 5.4M to 7M"),
    ("Eloquent AI", "2025-09-10", None, "2026-04-07", "seed round later extended from 7.4M to 8.4M"),
    ("Winfluencer", "2025-04-29", None, "2025-09-01", "one round announced investor by investor"),
    ("Winfluencer", "2025-08-19", None, "2025-09-01", "one round announced investor by investor"),
    ("Winfluencer", "2025-05-15", "webrazzi", "2025-09-01", "one round announced investor by investor"),
    ("reprai", "2025-09-01", None, "2025-12-30", "round later extended from 500K to 1M"),
    ("Brandefense", "2026-01-06", None, "2026-11-23", "one round announced investor by investor"),
]


def _fold(s: str) -> str:
    return unicodedata.normalize("NFKC", s).strip().casefold()


def normalise_investors(conn) -> int:
    changed = 0
    for alias, canon in INVESTOR_ALIASES.items():
        rows = conn.execute("SELECT deal_id, role FROM deal_investors WHERE investor = ?", (alias,)).fetchall()
        for deal_id, role in rows:
            conn.execute("DELETE FROM deal_investors WHERE deal_id = ? AND investor = ?", (deal_id, alias))
            existing = conn.execute("SELECT role FROM deal_investors WHERE deal_id = ? AND investor = ?",
                                    (deal_id, canon)).fetchone()
            if existing is None:
                conn.execute("INSERT INTO deal_investors VALUES (?,?,?)", (deal_id, canon, role))
            elif role == "lead":
                conn.execute("UPDATE deal_investors SET role='lead' WHERE deal_id=? AND investor=?", (deal_id, canon))
            changed += 1
    return changed


def mark_duplicates(conn) -> list[tuple]:
    """Point each duplicate at the kept record of the same company and copy its investors over.
    The duplicate's article stays linked to the kept deal through the deal_sources view."""
    done = []
    for company, date, source, kept_date, reason in DUPLICATES:
        sql = """SELECT d.id FROM deals d JOIN articles a ON a.id = d.article_id
                 WHERE d.company = ? AND d.announced_date = ?"""
        params = [company, date]
        if source:
            sql += " AND a.source = ?"
            params.append(source)
        dup = conn.execute(sql, params).fetchone()
        if not dup:
            continue
        keep = conn.execute("""SELECT id FROM deals WHERE company = ? AND announced_date = ? AND id != ?
                               AND duplicate_of IS NULL ORDER BY id LIMIT 1""", (company, kept_date, dup[0])).fetchone()
        if not keep:
            continue
        conn.execute("UPDATE deals SET duplicate_of = ? WHERE id = ?", (keep[0], dup[0]))
        _copy_investors(conn, dup[0], keep[0])
        done.append((company, dup[0], keep[0], reason))
    return done


def merge_across_sources(conn) -> list[tuple]:
    """Merge the same deal reported by Egirişim and Webrazzi: same company, close in time, amounts not
    contradicting each other. The Egirişim record is kept; a stage, amount or investor that only
    Webrazzi states is added to it."""
    rows = conn.execute("""SELECT d.id, d.company, d.announced_date, d.stage, d.amount_usd, d.duplicate_of, a.source
                           FROM deals d JOIN articles a ON a.id = d.article_id ORDER BY d.id""").fetchall()
    egirisim, done = {}, []
    for r in rows:
        if r["source"] == "egirisim":
            egirisim.setdefault(_fold(r["company"]), []).append(r)
    investors = lambda deal: {_fold(i) for (i,) in conn.execute("SELECT investor FROM deal_investors WHERE deal_id = ?", (deal["id"],))}
    for r in rows:
        if r["source"] != "webrazzi" or r["duplicate_of"]:
            continue
        options = []
        for k in egirisim.get(_fold(r["company"]), []):
            days = abs((date.fromisoformat(r["announced_date"]) - date.fromisoformat(k["announced_date"])).days)
            limit = (SAME_ACQUISITION_DAYS if r["stage"] == "acquisition"
                     else SAME_INVESTOR_DAYS if investors(r) & investors(k) else SAME_ROUND_DAYS)
            a, b = r["amount_usd"], k["amount_usd"]
            same_amount = bool(a and b and abs(a - b) <= 0.1 * max(a, b))
            mixed = (r["stage"] == "acquisition") != (k["stage"] == "acquisition")  # a round and an exit are two deals
            if days <= limit and not mixed and k["duplicate_of"] != r["id"] and (same_amount or not (a and b)):
                options.append((not same_amount, days, k["id"], k["duplicate_of"]))
        if not options:
            continue
        *_, match, original = min(options, key=lambda o: o[:3])
        keep = original or match
        conn.execute("UPDATE deals SET duplicate_of = ? WHERE id = ?", (keep, r["id"]))
        if not original:  # a duplicate's own figures describe only part of the kept round
            conn.execute("""UPDATE deals SET stage = (SELECT stage FROM deals WHERE id = ?)
                            WHERE id = ? AND stage = 'unknown'""", (r["id"], keep))
            conn.execute("""UPDATE deals SET (amount, currency, amount_usd) =
                              (SELECT amount, currency, amount_usd FROM deals WHERE id = ?)
                            WHERE id = ? AND amount IS NULL""", (r["id"], keep))
        _copy_investors(conn, r["id"], keep)
        done.append((r["company"], r["id"], keep, "same deal reported by Egirişim and Webrazzi"))
    return done


def _copy_investors(conn, dup_id: int, keep_id: int):
    """An investor already on the kept deal keeps its role, unless the other article names it as the lead
    and the kept deal has no lead."""
    has_lead = conn.execute("SELECT 1 FROM deal_investors WHERE deal_id = ? AND role = 'lead'", (keep_id,)).fetchone()
    for inv, role in conn.execute("SELECT investor, role FROM deal_investors WHERE deal_id = ? ORDER BY rowid",
                                  (dup_id,)).fetchall():
        conn.execute("INSERT OR IGNORE INTO deal_investors VALUES (?,?,?)", (keep_id, inv, role))
        if role == "lead" and not has_lead:
            conn.execute("UPDATE deal_investors SET role = 'lead' WHERE deal_id = ? AND investor = ?", (keep_id, inv))


def duplicate_candidates(conn):
    """Same company name (case/accents folded) seen more than once: review these by hand."""
    rows = conn.execute("SELECT id, company, announced_date, stage, amount_usd FROM deals WHERE duplicate_of IS NULL").fetchall()
    groups = {}
    for r in rows:
        groups.setdefault(_fold(r[1]), []).append(r)
    return {k: v for k, v in groups.items() if len(v) > 1}


def run(conn):
    n = normalise_investors(conn)
    d = mark_duplicates(conn) + merge_across_sources(conn)
    conn.commit()
    return n, d
