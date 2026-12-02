"""Judge every Store in the Store list and save the results to SQLite.

Run it:  uv run python -m storescout.batch stores.csv                  (code only, free)
         uv run python -m storescout.batch stores.csv --read --draft   (AI reader and Drafts)
         uv run python -m storescout.batch stores.csv --read --draft --run-id <id>
             (carry on a run that stopped: Stores already saved under that run are skipped)

Stores are judged one at a time (the fetcher waits between requests anyway). A Store that blocks us
or cannot be fetched is saved with that reason and the run carries on. Pages come from the disk
cache after the first run, so a re-run makes no requests.

A rate limit that outlasts the gateway's retries (in practice Gemini's 500 calls a day) stops the
whole run instead: the Store it cut off is not saved, so the next run with the same --run-id
judges it again. Its earlier model calls come from the cache, so nothing is paid twice.
"""

import argparse
import csv
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import openai
from pydantic import BaseModel

from storescout.draft import save_draft, write_draft
from storescout.fetch import Fetcher
from storescout.judge import (
    DEFAULT_SELLER_PATH,
    Seller,
    StoreResult,
    home_url,
    judge_store,
    load_seller,
)
from storescout.llm import DEFAULT_DB_PATH, EmptyReply, RateLimited
from storescout.reader import MODEL as READER_MODEL
from storescout.reader import AskModel, ask_gemini

StoreCategory = Literal["apparel", "beauty", "home", "food", "tech", "non-shop"]

TABLES = [
    """CREATE TABLE IF NOT EXISTS store_results (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        verdict TEXT,
        blocked_by_robots INTEGER NOT NULL,
        error TEXT,
        seconds REAL,  -- Time to judge this Store (fetching, reading, Draft), for cost per Store.
        PRIMARY KEY (run_id, url)
    )""",
    """CREATE TABLE IF NOT EXISTS signals (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        tool TEXT NOT NULL,
        category TEXT NOT NULL,
        evidence_url TEXT NOT NULL,
        snippet TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS answers (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        line_id TEXT NOT NULL,
        value TEXT NOT NULL,
        note TEXT NOT NULL
    )""",
    # One row per AI reader step (page asked for, what happened, quotes kept or dropped), for the
    # trace panel. Empty when the batch runs code only.
    """CREATE TABLE IF NOT EXISTS agent_steps (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        step INTEGER NOT NULL,
        action TEXT NOT NULL,
        page_url TEXT,
        outcome TEXT NOT NULL
    )""",
    # Every Read Signal the reader returned; kept = 0 is a Made-up claim dropped by the Evidence check.
    """CREATE TABLE IF NOT EXISTS read_signals (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        kind TEXT NOT NULL,
        value TEXT NOT NULL,
        physical INTEGER,
        page_url TEXT NOT NULL,
        quote TEXT NOT NULL,
        kept INTEGER NOT NULL
    )""",
]


class StoreEntry(BaseModel):
    """One row of the Store list: company name and public URL only, no personal data."""

    name: str
    url: str
    category: StoreCategory
    source: str  # Where we found this Store; the full list of sources is in SOURCES.md.


def load_store_list(path: Path) -> list[StoreEntry]:
    with path.open(encoding="utf-8", newline="") as file:
        return [StoreEntry.model_validate(row) for row in csv.DictReader(file)]


@contextmanager
def open_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open, commit and always close, so Windows never finds the file still locked."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db:
        with db:
            for table in TABLES:
                db.execute(table)
            # Databases made before slice 5 lack this column; CREATE IF NOT EXISTS does not add it.
            columns = {row[1] for row in db.execute("PRAGMA table_info(store_results)")}
            if "seconds" not in columns:
                db.execute("ALTER TABLE store_results ADD COLUMN seconds REAL")
            yield db


def run_batch(
    stores: list[StoreEntry],
    seller: Seller,
    fetcher: Fetcher,
    db_path: Path,
    run_id: str,
    ask: AskModel | None = None,
    draft: bool = False,
) -> bool:
    """Judge every Store not yet saved under `run_id`. True if the run finished, False if a rate
    limit stopped it (run again with the same `run_id` to carry on)."""
    with open_db(db_path) as db:
        done = {row[0] for row in db.execute("SELECT url FROM store_results WHERE run_id = ?", (run_id,))}
        for number, store in enumerate(stores, start=1):
            if home_url(store.url) in done:
                continue
            start = time.perf_counter()
            outcome = None
            try:
                try:
                    result = judge_store(store.url, seller, fetcher, ask)
                except (EmptyReply, openai.APIError) as error:  # A model problem on this Store only.
                    result = StoreResult(url=home_url(store.url), verdict=None,
                                         error=f"Model failed: {type(error).__name__}: {error}")
                if draft and ask:
                    try:
                        outcome = write_draft(result, seller, ask)
                    except (EmptyReply, openai.APIError) as error:  # The Verdict stands; no Draft.
                        print(f"  {store.name}: no Draft, model failed ({type(error).__name__})")
            except RateLimited as error:
                print(f"[{number}/{len(stores)}] {store.name}: stopped, rate limit after every retry.")
                print(f"  {error}")
                print(f"  Nothing saved for this Store. Carry on later with --run-id {run_id}")
                return False
            if outcome is not None:  # Before save_result: its own connection must not wait on ours.
                save_draft(outcome, db_path)
            save_result(db, run_id, store, result, seconds=time.perf_counter() - start)
            db.commit()  # Store by Store, so a crash or Ctrl+C keeps what is already judged.
            status: str
            if result.verdict:
                status = result.verdict
            elif result.blocked_by_robots:
                status = "blocked by robots.txt"
            elif (result.error or "").startswith("Model failed"):
                status = "model failed"
            else:
                status = "fetch failed"
            print(f"[{number}/{len(stores)}] {store.name}: {status}", flush=True)
    return True


def save_result(
    db: sqlite3.Connection, run_id: str, store: StoreEntry, result: StoreResult, seconds: float
) -> None:
    db.execute(
        "INSERT INTO store_results (run_id, url, name, category, verdict, blocked_by_robots, error,"
        " seconds) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (run_id, result.url, store.name, store.category, result.verdict,
         result.blocked_by_robots, result.error, seconds),
    )
    db.executemany(
        "INSERT INTO signals VALUES (?, ?, ?, ?, ?, ?)",
        [(run_id, result.url, s.tool, s.category, s.evidence.url, s.evidence.snippet)
         for s in result.signals],
    )
    db.executemany(
        "INSERT INTO answers VALUES (?, ?, ?, ?, ?)",
        [(run_id, result.url, a.line_id, a.value, a.note) for a in result.answers],
    )
    db.executemany(
        "INSERT INTO agent_steps VALUES (?, ?, ?, ?, ?, ?)",
        [(run_id, result.url, s.number, s.action, s.url, s.outcome) for s in result.steps],
    )
    db.executemany(
        "INSERT INTO read_signals VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(run_id, result.url, s.kind, s.value, s.physical, s.url, s.quote, kept)
         for kept, found in ((True, result.read_signals), (False, result.dropped)) for s in found],
    )


def summary(db_path: Path, run_id: str) -> str:
    with open_db(db_path) as db:
        total, judged, blocked, failed, seconds = db.execute(
            """SELECT COUNT(*), COUNT(verdict), SUM(blocked_by_robots), COUNT(error), AVG(seconds)
               FROM store_results WHERE run_id = ?""",
            (run_id,),
        ).fetchone()
        verdicts = dict(db.execute(
            "SELECT verdict, COUNT(*) FROM store_results WHERE run_id = ? GROUP BY verdict",
            (run_id,),
        ).fetchall())
        tools = db.execute(
            """SELECT tool, COUNT(DISTINCT url) FROM signals WHERE run_id = ?
               GROUP BY tool ORDER BY 2 DESC, tool""",
            (run_id,),
        ).fetchall()
        kept, dropped = db.execute(
            "SELECT COALESCE(SUM(kept), 0), COUNT(*) - COALESCE(SUM(kept), 0) FROM read_signals"
            " WHERE run_id = ?",
            (run_id,),
        ).fetchone()
        non_shops = db.execute(
            "SELECT name, COALESCE(verdict, 'not judged') FROM store_results"
            " WHERE run_id = ? AND category = 'non-shop' ORDER BY name",
            (run_id,),
        ).fetchall()
        calls = model_calls_since(db, run_id)
    counts = "   ".join(f"{v} {verdicts.get(v, 0)}" for v in ("Contact", "Maybe", "Skip"))
    lines = [
        f"Run {run_id}",
        f"Judged {judged} of {total}   {counts}",
        f"Blocked by robots.txt: {blocked or 0}   Not judged (fetch or model failed): {failed}",
        "Tools found (Stores): " + (", ".join(f"{tool} {n}" for tool, n in tools) or "none"),
        f"Read Signals kept: {kept}   Made-up claims dropped: {dropped}",
        "Non-shops: " + (", ".join(f"{name} {verdict}" for name, verdict in non_shops) or "none"),
    ]
    if seconds is not None:
        lines.append(f"Average time per Store: {seconds:.1f} s (cache hits make re-runs faster)")
    if calls and calls[0] and judged:
        number, cached, tokens_in, tokens_out, cost = calls
        lines.append(
            f"Gemini calls logged since the run began: {number} ({cached} from cache), {tokens_in} input"
            f" and {tokens_out} output tokens, ${cost:.4f}. Per judged Store: {number / judged:.1f} calls,"
            f" {(tokens_in + tokens_out) / judged:,.0f} tokens, ${cost / judged:.4f}"
        )
    return "\n".join(lines)


def model_calls_since(db: sqlite3.Connection, run_id: str) -> tuple[int, int, int, int, float] | None:
    """Reader and Draft calls in the gateway's call log since the run began (the run id is its start
    time). Any other Gemini call made while a stopped run waits is counted too; say so when reporting."""
    try:
        began = datetime.fromisoformat(run_id).astimezone(timezone.utc)  # The log is in UTC.
    except ValueError:
        return None  # A hand-made run id, e.g. in tests: no start time to count from.
    if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'llm_calls'").fetchone() is None:
        return None
    row = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(cached), 0), COALESCE(SUM(input_tokens), 0),"
        " COALESCE(SUM(output_tokens), 0), COALESCE(SUM(cost_usd), 0) FROM llm_calls"
        " WHERE model = ? AND error IS NULL AND created_at >= ?",
        (READER_MODEL, began.strftime("%Y-%m-%d %H:%M:%S")),
    ).fetchone()
    number, cached, tokens_in, tokens_out, cost = row
    return int(number), int(cached), int(tokens_in), int(tokens_out), float(cost)


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge every Store in a Store list.")
    parser.add_argument("stores", type=Path, help="The Store list, e.g. stores.csv")
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--read", action="store_true", help="Use the AI reader (Gemini, cached)")
    parser.add_argument("--draft", action="store_true", help="Write a Draft for each Contact Store")
    parser.add_argument("--run-id", help="Carry on a run that stopped, e.g. 2026-11-29T10:00:00")
    args = parser.parse_args()
    if args.draft and not args.read:
        parser.error("--draft needs --read: without the reader no Store can be Contact.")
    run_id = args.run_id or datetime.now().isoformat(timespec="seconds")
    ask = ask_gemini if args.read else None
    stores = load_store_list(args.stores)
    finished = run_batch(stores, load_seller(args.seller), Fetcher(), args.db, run_id, ask, args.draft)
    print()
    print(summary(args.db, run_id))
    if not finished:
        print(f"\nStopped early. To carry on: uv run python -m storescout.batch {args.stores}"
              f"{' --read' if args.read else ''}{' --draft' if args.draft else ''} --run-id {run_id}")


if __name__ == "__main__":
    main()
