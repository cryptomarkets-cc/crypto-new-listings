"""Rebuilds README.md, the month pages and data/listings.csv from the free CryptoMarkets API. Standard library only: python3 update.py"""
import csv
import json
import re
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://cryptomarkets.cc/v1/listings?event=listing&limit=500"
SITE = "https://cryptomarkets.cc"
UA = "crypto-new-listings/1.0 (+https://github.com/cryptomarkets-cc/crypto-new-listings)"
HERE = Path(__file__).resolve().parent
CSV = HERE / "data" / "listings.csv"
FIELDS = ["published_utc", "exchange", "assets", "market", "takes_effect_utc", "title", "notice", "page"]
CREDIT = f"Data: [CryptoMarkets]({SITE})"
# A new pair or a currency of a coin the exchange has had for long is no new listing.
PAIR_ONLY = re.compile(r"-INR\b.* Markets? Open$|^New Pairs? Now Available:")


def fetch() -> dict:
    with urllib.request.urlopen(urllib.request.Request(API, headers={"User-Agent": UA}), timeout=60) as r:
        return json.load(r)


def row(i: dict) -> dict:
    more = i.get("moreAssets") or 0
    return {"published_utc": i["publishedAt"][:16] + "Z", "exchange": i["exchange"], "assets": " ".join(i["assets"]) + (f" +{more}" if more else ""), "market": i.get("market") or "",
            "takes_effect_utc": (i.get("effectiveAt") or "").replace(":00.000Z", "Z"), "title": i["title"], "notice": i["url"], "page": i.get("page") or ""}


def merge(old: list, new: list) -> list:
    rows = {r["notice"]: r for r in old}
    for r in new:
        was = rows.get(r["notice"]) or {}
        rows[r["notice"]] = {**r, "takes_effect_utc": r["takes_effect_utc"] or was.get("takes_effect_utc", "")}
    return sorted(rows.values(), key=lambda r: (r["published_utc"], r["notice"]), reverse=True)


def md(s: str) -> str:
    return s.replace("|", "\\|").replace("[", "\\[").replace("]", "\\]").replace("<", "&lt;").replace("\n", " ")


def day(iso: str) -> str:
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d:%b} {d.day}, {d.year}" + (f", {iso[11:16]} UTC" if len(iso) > 10 else "")


def coins(r: dict) -> str:
    names = r["assets"].split()
    extra = names.pop() if names and names[-1].startswith("+") else ""
    return (", ".join(names) + (f" and {extra[1:]} more" if extra else "")) if names else "named in the notice"


def more(r: dict) -> str:
    return f"[details]({r['page']})" if r["page"] else ""


def table(rows: list) -> list:
    return ["| Announced | Exchange | Coins | Market | Exchange's notice | More |", "|---|---|---|---|---|---|"] + [
        f"| {day(r['published_utc'])} | {md(r['exchange'])} | {coins(r)} | {r['market'] or 'not stated'} | [{md(r['title'])}]({r['notice']}) | {more(r)} |" for r in rows]


def ahead(rows: list, now: str) -> list:
    """Announced, with a start still to come: the soonest first."""
    return sorted((r for r in rows if r["takes_effect_utc"] and r["takes_effect_utc"] >= (now if len(r["takes_effect_utc"]) > 10 else now[:10])), key=lambda r: r["takes_effect_utc"])


def ahead_table(rows: list) -> list:
    return ["| Starts | Exchange | Coins | Market | Exchange's notice | More |", "|---|---|---|---|---|---|"] + [
        f"| {day(r['takes_effect_utc'])} | {md(r['exchange'])} | {coins(r)} | {r['market'] or 'not stated'} | [{md(r['title'])}]({r['notice']}) | {more(r)} |" for r in rows]


def month_name(m: str) -> str:
    return datetime.strptime(m, "%Y-%m").strftime("%B %Y")


def slug(m: str) -> str:
    return datetime.strptime(m, "%Y-%m").strftime("%B-%Y").lower()


def crypto(rows: list) -> list:
    return [r for r in rows if r["market"] != "tradfi" and r["assets"] and not PAIR_ONLY.search(r["title"])]


def by_exchange(rows: list) -> str:
    return ", ".join(f"{x} {n}" for x, n in Counter(r["exchange"] for r in rows).most_common(12))


def month_page(m: str, rows: list, now: str) -> str:
    return "\n".join([
        f"# New crypto listings in {month_name(m)}", "",
        f"As of {day(now)}, {len(rows)} listing notices of {month_name(m)} from {len({r['exchange'] for r in rows})} exchanges are here, newest first. By exchange: {by_exchange(rows)}.", "",
        *table(rows), "", f"[All months](README.md) · [CSV](data/listings.csv) · {CREDIT}", ""])


def readme(rows: list, now: str, months: list) -> str:
    since = (datetime.strptime(now, "%Y-%m-%dT%H:%MZ") - timedelta(days=7)).strftime("%Y-%m-%dT%H:%MZ")
    week = [r for r in rows if r["published_utc"] >= since]
    spot = [r for r in rows if r["market"] == "spot"][:6]
    soon = ahead(rows, now)
    newest = "; ".join(f"{coins(r)} ({r['exchange']}, {day(r['published_utc'][:10])})" for r in spot)
    return "\n".join([
        "# New crypto listings tracker", "",
        f"Which coins crypto exchanges are listing now: Binance, Upbit, Coinbase, OKX, Bybit, Bithumb, KuCoin, Gate, MEXC, Kraken and more. Free, rebuilt four times a day from the exchanges' own notices. Updated {day(now)}.", "",
        f"**Newest spot listings:** {newest}.", "",
        f"**Want to know at once?** [Free alerts]({SITE}/alerts) by e-mail or in the browser, no account needed; or [listing-alerts](https://github.com/cryptomarkets-cc/listing-alerts), a free open-source tool that posts them to your own Telegram, Discord or Slack.", "",
        "**By month:** " + " · ".join(f"[{month_name(m)}]({slug(m)}.md)" for m in months), "",
        "## Upcoming listings: announced, not trading yet", "",
        *(ahead_table(soon) if soon else [f"None with a date as of {day(now)}. Exchanges mostly announce a listing hours before it starts, some at the same minute."]), "",
        f"What Binance, Upbit, Coinbase and five more have announced or put on a roadmap, and the widely traded coins each still lacks: [upcoming listings]({SITE}/listings/upcoming).", "",
        f"## Listings of the last 7 days ({len(week)})", "", *(table(week) if week else ["None announced in the last 7 days."]), "",
        "## Data", "",
        "[data/listings.csv](data/listings.csv) holds every notice since this repository started: when it was published (UTC), the exchange, the tickers, the market, when trading starts if the title says, the title and its address.", "",
        "- A notice can list a futures contract only: see the market column.",
        "- Two different coins can share a ticker. The exchange's notice always wins over this list.",
        "- `update.py` rebuilds everything from the free [CryptoMarkets API](https://cryptomarkets.cc/developers) (no key needed).", "",
        "## See also", "",
        "- [crypto-delistings](https://github.com/cryptomarkets-cc/crypto-delistings): which coins exchanges are removing, and when",
        "- [exchange-delisting-warnings](https://github.com/cryptomarkets-cc/exchange-delisting-warnings): coins under a delisting warning now on Binance, Upbit, Bithumb, GOPAX and MEXC",
        "- [korea-blocked-crypto-exchanges](https://github.com/cryptomarkets-cc/korea-blocked-crypto-exchanges): platforms Upbit and Bithumb may not deal with, and the exchanges they transfer to",
        "- [crypto-alert-prompts](https://github.com/cryptomarkets-cc/crypto-alert-prompts): prompts that make ChatGPT, Claude or Gemini check the new listings every morning",
        "- [crypto-withdrawals-suspended](https://github.com/cryptomarkets-cc/crypto-withdrawals-suspended): coins whose deposits or withdrawals are closed right now",
        "- [tokenized-stocks-list](https://github.com/cryptomarkets-cc/tokenized-stocks-list): which exchange trades which stock token, under what ticker",
        "- [binance-launchpool-history](https://github.com/cryptomarkets-cc/binance-launchpool-history): every Launchpool, HODLer Airdrops, Megadrop and Launchpad project and its price since",
        "- [price-after-listing](https://github.com/cryptomarkets-cc/price-after-listing): what the price did after 832 listings and delistings",
        "- [crypto-listings-delistings-2026](https://github.com/cryptomarkets-cc/crypto-listings-delistings-2026): the year in numbers, with every notice of 2026 as CSV",
        f"- [New listings live]({SITE}/listings), with prices around each notice, in nine languages", "",
        f"{CREDIT}. The data is free to use with that visible link; the code is MIT. Not financial advice.", ""])


def main() -> None:
    got = fetch()
    assert len(got["items"]) > 20, "the answer is too short, nothing is rewritten"
    old = list(csv.DictReader(CSV.open(encoding="utf-8"))) if CSV.exists() else []
    rows = merge(old, [row(i) for i in got["items"] if not i.get("postponed")])
    CSV.parent.mkdir(exist_ok=True)
    with CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    by = defaultdict(list)
    for r in crypto(rows):
        by[r["published_utc"][:7]].append(r)
    # Only months the data holds from their first day.
    first = min(r["published_utc"] for r in rows)[:10]
    months = [m for m in sorted(by, reverse=True) if f"{m}-01" >= first]
    for m in months:
        (HERE / f"{slug(m)}.md").write_text(month_page(m, by[m], now), encoding="utf-8")
    for f in HERE.glob("*-20[0-9][0-9].md"):  # a month page the data no longer makes
        if f.stem not in {slug(m) for m in months}:
            f.unlink()
    (HERE / "README.md").write_text(readme(crypto(rows), now, months), encoding="utf-8")
    print(len(rows), "notices,", len(months), "months")


if __name__ == "__main__":
    main()
