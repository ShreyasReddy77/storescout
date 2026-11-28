"""Tests for the batch run, still at the "judge one Store" seam: saved pages served by a fake web
server, results read back from the SQLite file the batch writes. No network."""

import sqlite3
from contextlib import closing
from pathlib import Path

import httpx

from storescout.batch import StoreEntry, run_batch
from storescout.fetch import Fetcher
from storescout.judge import load_seller
from storescout.llm import Messages, RateLimited

PAGES = Path(__file__).parent / "pages"
SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")
ALLOW_ALL = "User-agent: *\nDisallow: /checkout\n"
GORGIAS_STORE = (PAGES / "gorgias_store.html").read_text(encoding="utf-8")
PLAIN_STORE = GORGIAS_STORE.replace(
    '<script src="https://config.gorgias.chat/bundle-loader/01ABC" defer></script>', ""
)


def entry(name: str, host: str) -> StoreEntry:
    return StoreEntry(name=name, url=f"https://{host}", category="home", source="test")


def make_fetcher(tmp_path: Path, web: dict[str, dict[str, str]], requested: list[str]) -> Fetcher:
    """A fake web of several hosts. A host not in `web` is unreachable (like a dead domain)."""

    def handle(request: httpx.Request) -> httpx.Response:
        requested.append(f"{request.url.host}{request.url.path}")
        site = web.get(request.url.host)
        if site is None:
            raise httpx.ConnectError("Name or service not known", request=request)
        if request.url.path in site:
            return httpx.Response(200, text=site[request.url.path])
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handle))
    return Fetcher(cache_dir=tmp_path / "pages", client=client, sleep=lambda seconds: None)


def rows(db: Path, sql: str) -> list[tuple[object, ...]]:
    with closing(sqlite3.connect(db)) as connection:
        return connection.execute(sql).fetchall()


def test_a_batch_saves_every_store_and_a_rerun_makes_no_requests(tmp_path: Path) -> None:
    web = {
        "candles.example": {"/robots.txt": ALLOW_ALL, "/": GORGIAS_STORE},
        "soap.example": {"/robots.txt": ALLOW_ALL, "/": PLAIN_STORE},
    }
    stores = [entry("Candle Co", "candles.example"), entry("Soap Co", "soap.example")]
    db = tmp_path / "storescout.db"
    first: list[str] = []

    run_batch(stores, SELLER, make_fetcher(tmp_path, web, first), db, run_id="run-1")

    assert rows(db, "SELECT name, verdict FROM store_results WHERE run_id = 'run-1' ORDER BY name") == [
        ("Candle Co", "Skip"),  # Has Gorgias, so a Deal-breaker is No.
        ("Soap Co", "Maybe"),  # Shopify, no support tool; reading lines are Can't tell until slice 3.
    ]
    assert rows(db, "SELECT url, tool FROM signals WHERE run_id = 'run-1' ORDER BY url, tool") == [
        ("https://candles.example/", "Gorgias"),
        ("https://candles.example/", "Shopify"),
        ("https://soap.example/", "Shopify"),
    ]
    assert rows(db, "SELECT value FROM answers WHERE url = 'https://candles.example/' "
                    "AND line_id = 'no_support_tool'") == [("No",)]
    assert len(first) == 4  # robots.txt and home page for each Store.

    second: list[str] = []
    run_batch(stores, SELLER, make_fetcher(tmp_path, web, second), db, run_id="run-2")

    assert second == []
    assert rows(db, "SELECT COUNT(*) FROM store_results WHERE run_id = 'run-2'") == [(2,)]


def test_a_store_that_cannot_be_fetched_is_recorded_and_the_run_carries_on(tmp_path: Path) -> None:
    web = {"candles.example": {"/robots.txt": ALLOW_ALL, "/": GORGIAS_STORE}}  # gone.example is dead.
    stores = [entry("Gone Co", "gone.example"), entry("Candle Co", "candles.example")]
    db = tmp_path / "storescout.db"

    run_batch(stores, SELLER, make_fetcher(tmp_path, web, []), db, run_id="run-1")

    [(verdict, error)] = rows(db, "SELECT verdict, error FROM store_results WHERE name = 'Gone Co'")
    assert verdict is None
    assert "ConnectError" in str(error)
    assert rows(db, "SELECT verdict FROM store_results WHERE name = 'Candle Co'") == [("Skip",)]

    second: list[str] = []
    run_batch(stores, SELLER, make_fetcher(tmp_path, web, second), db, run_id="run-2")

    assert second == []  # The failure was remembered, not retried.
    assert rows(db, "SELECT DISTINCT error FROM store_results WHERE name = 'Gone Co'") == [(error,)]


def test_a_daily_limit_stops_the_run_and_the_next_run_skips_stores_already_done(tmp_path: Path) -> None:
    web = {
        "candles.example": {"/robots.txt": ALLOW_ALL, "/": PLAIN_STORE},
        "soap.example": {"/robots.txt": ALLOW_ALL, "/": PLAIN_STORE},
    }
    stores = [entry("Candle Co", "candles.example"), entry("Soap Co", "soap.example")]
    db = tmp_path / "storescout.db"
    asked: list[str] = []

    def reader_out_of_quota_after_one_store(messages: Messages) -> str:
        asked.append(messages[1]["content"][:30])
        if len(asked) > 1:
            raise RateLimited("429 RESOURCE_EXHAUSTED: requests per day")
        return '{"action": "finish", "signals": []}'

    finished = run_batch(stores, SELLER, make_fetcher(tmp_path, web, []), db, "run-1",
                         ask=reader_out_of_quota_after_one_store)

    assert finished is False
    # Only the first Store is saved; the one cut off by the limit is not marked failed.
    assert rows(db, "SELECT name FROM store_results WHERE run_id = 'run-1'") == [("Candle Co",)]

    tomorrow: list[str] = []

    def reader_with_quota(messages: Messages) -> str:
        tomorrow.append(messages[1]["content"])
        return '{"action": "finish", "signals": []}'

    finished = run_batch(stores, SELLER, make_fetcher(tmp_path, web, []), db, "run-1", ask=reader_with_quota)

    assert finished is True
    assert len(tomorrow) == 1 and "soap.example" in tomorrow[0]  # Candle Co was not read again.
    assert rows(db, "SELECT name FROM store_results WHERE run_id = 'run-1' ORDER BY name") == [
        ("Candle Co",), ("Soap Co",)]
