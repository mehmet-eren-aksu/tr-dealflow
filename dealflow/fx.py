"""Convert deal amounts to USD at the exchange rate of the announcement date.

Rates are ECB reference rates served by Frankfurter (free, no API key). A deal
announced on a weekend or holiday gets the last published rate before it.
"""
import requests

FX_API = "https://api.frankfurter.dev/v1"
_cache: dict[tuple[str, str], float | None] = {}


def usd_per(currency: str | None, date: str | None, http=requests) -> float | None:
    """USD value of one unit of `currency` on `date` (YYYY-MM-DD). None if unknown."""
    if currency == "USD":
        return 1.0
    if not currency or not date:
        return None
    key = (currency, date[:10])
    if key not in _cache:
        r = http.get(f"{FX_API}/{key[1]}", params={"base": currency, "symbols": "USD"}, timeout=30)
        if r.status_code in (404, 422):  # currency not covered by the ECB
            _cache[key] = None
        else:
            r.raise_for_status()
            _cache[key] = r.json()["rates"]["USD"]
    return _cache[key]


def refresh_deals(conn, rate=usd_per) -> int:
    """Recompute amount_usd and valuation_usd of stored non-USD deals. Returns rows changed."""
    import json
    changed = 0
    rows = conn.execute("""SELECT id, amount, currency, announced_date, raw_json, amount_usd, valuation_usd
                           FROM deals WHERE currency IS NOT NULL AND currency != 'USD'""").fetchall()
    for r in rows:
        fx = rate(r["currency"], r["announced_date"])
        valuation = json.loads(r["raw_json"]).get("valuation")
        amount_usd = round(r["amount"] * fx) if r["amount"] and fx else None
        valuation_usd = round(valuation * fx) if valuation and fx else None
        if (amount_usd, valuation_usd) != (r["amount_usd"], r["valuation_usd"]):
            conn.execute("UPDATE deals SET amount_usd = ?, valuation_usd = ? WHERE id = ?",
                         (amount_usd, valuation_usd, r["id"]))
            changed += 1
    conn.commit()
    return changed
