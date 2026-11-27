"""Judge every Store in the Store list, code only, and save the results to SQLite.

Run it:  uv run python -m storescout.batch stores.csv

Stores are judged one at a time (the fetcher waits between requests anyway). A Store that blocks us
or cannot be fetched is saved with that reason and the run carries on. Pages come from the disk
cache after the first run, so a re-run makes no requests.
"""

import argparse
import csv
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from storescout.fetch import Fetcher
from storescout.judge import DEFAULT_SELLER_PATH, Seller, StoreResult, judge_store, load_seller
from storescout.llm import DEFAULT_DB_PATH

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
    # trace panel. Empty while the batch runs code only; the reader joins the batch in slice 5.
    """CREATE TABLE IF NOT EXISTS agent_steps (
        run_id TEXT NOT NULL,
        url TEXT NOT NULL,
        step INTEGER NOT NULL,
        action TEXT NOT NULL,
        page_url TEXT,
        outcome TEXT NOT NULL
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
            yield db


def run_batch(
    stores: list[StoreEntry], seller: Seller, fetcher: Fetcher, db_path: Path, run_id: str
) -> None:
    with open_db(db_path) as db:
        for number, store in enumerate(stores, start=1):
            result = judge_store(store.url, seller, fetcher)
            save_result(db, run_id, store, result)
            db.commit()  # Store by Store, so a crash or Ctrl+C keeps what is already judged.
            outcome = result.verdict or ("blocked by robots.txt" if result.blocked_by_robots else "fetch failed")
            print(f"[{number}/{len(stores)}] {store.name}: {outcome}", flush=True)


def save_result(db: sqlite3.Connection, run_id: str, store: StoreEntry, result: StoreResult) -> None:
    db.execute(
        "INSERT INTO store_results VALUES (?, ?, ?, ?, ?, ?, ?)",
        (run_id, result.url, store.name, store.category, result.verdict,
         result.blocked_by_robots, result.error),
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


def summary(db_path: Path, run_id: str) -> str:
    with open_db(db_path) as db:
        total, judged, blocked, failed = db.execute(
            """SELECT COUNT(*), COUNT(verdict), SUM(blocked_by_robots), COUNT(error)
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
    counts = "   ".join(f"{v} {verdicts.get(v, 0)}" for v in ("Contact", "Maybe", "Skip"))
    return "\n".join([
        f"Run {run_id}",
        f"Judged {judged} of {total}   {counts}",
        f"Blocked by robots.txt: {blocked or 0}   Fetch failed: {failed}",
        "Tools found (Stores): " + (", ".join(f"{tool} {n}" for tool, n in tools) or "none"),
    ])


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge every Store in a Store list, code only.")
    parser.add_argument("stores", type=Path, help="The Store list, e.g. stores.csv")
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()
    run_id = datetime.now().isoformat(timespec="seconds")
    run_batch(load_store_list(args.stores), load_seller(args.seller), Fetcher(), args.db, run_id)
    print()
    print(summary(args.db, run_id))


if __name__ == "__main__":
    main()
