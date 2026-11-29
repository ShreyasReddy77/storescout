"""Export one saved run to the demo file the demo app reads. The database stays private and local;
only this file is committed, and it is written only if it has no email address or phone number.

Some Stores print their support email or phone on the pages the reader quoted ("email
help@store.com to start a return"). Text copied from Store pages (quotes, notes, reader steps)
has those replaced with [email removed] / [phone removed]. Then the whole file is checked once
more, Drafts and reasons included, and nothing is written if anything is still found.

Run it:  uv run python -m storescout.export 2026-11-28T11:11:02
         (writes demo/run-2026-11-28.json; skim it once before committing)

The database keeps each Answer but not its Evidence or the one-line reason, so both are rebuilt
here from the saved Signals with the same rules judge.py used. The Verdict is decided again too,
and the export stops if it differs from the saved one (the Seller file changed since the run).
"""

import argparse
import re
import sqlite3
import sys
from pathlib import Path

from storescout.batch import open_db
from storescout.demo_data import (
    DemoDraft,
    DemoEvidence,
    DemoLine,
    DemoQuote,
    DemoRun,
    DemoStep,
    DemoStore,
)
from storescout.judge import (
    DEFAULT_SELLER_PATH,
    Answer,
    ChecklistLine,
    Seller,
    decide,
    load_seller,
    reason,
)
from storescout.llm import DEFAULT_DB_PATH
from storescout.signals import Evidence

DEMO_DIR = Path(__file__).resolve().parent.parent / "demo"

# Not image names like logo@2x.png, which turn up in page source.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.(?!(?:png|jpe?g|gif|webp|svg)\b)[a-z]{2,}", re.IGNORECASE)
# A separator is required, so long numbers in script URLs (?v=1732801234) do not count as phones.
PHONE = re.compile(
    r"(?<!\d)(?:\+\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)"  # 800-555-1234, (800) 555 1234
    r"|\+\d{1,3}[\s.-]\d[\d\s.-]{6,}\d"  # +44 20 7946 0958
)


def find_private_data(text: str) -> list[str]:
    """Every email address or phone number in `text`. Empty means the file may be written."""
    return EMAIL.findall(text) + PHONE.findall(text)


def redact(text: str) -> str:
    """For text copied from a Store's page: its own contact details are not ours to republish."""
    return PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", text))


def export_run(db_path: Path, run_id: str, seller: Seller) -> DemoRun:
    with open_db(db_path) as db:
        db.row_factory = sqlite3.Row
        stores = db.execute(
            "SELECT * FROM store_results WHERE run_id = ? ORDER BY name", (run_id,)
        ).fetchall()
        if not stores:
            raise SystemExit(f"No run {run_id} in {db_path}.")
        return DemoRun(
            run_id=run_id,
            seller=seller.name,
            product=seller.product,
            stores=[export_store(db, run_id, row, seller) for row in stores],
        )


def export_store(db: sqlite3.Connection, run_id: str, row: sqlite3.Row, seller: Seller) -> DemoStore:
    url = row["url"]
    signals = db.execute(
        "SELECT tool, category, evidence_url, snippet FROM signals WHERE run_id = ? AND url = ?",
        (run_id, url),
    ).fetchall()
    read = db.execute(
        "SELECT * FROM read_signals WHERE run_id = ? AND url = ? ORDER BY kept DESC", (run_id, url)
    ).fetchall()
    quotes = [DemoQuote(kind=r["kind"], page_url=r["page_url"], quote=redact(r["quote"]),
                        kept=bool(r["kept"])) for r in read]
    steps = [
        DemoStep(action=s["action"], page_url=s["page_url"], outcome=redact(s["outcome"]))
        for s in db.execute(
            "SELECT * FROM agent_steps WHERE run_id = ? AND url = ? ORDER BY step", (run_id, url)
        )
    ]
    saved = {a["line_id"]: a for a in db.execute(
        "SELECT line_id, value, note FROM answers WHERE run_id = ? AND url = ?", (run_id, url)
    )}
    if row["verdict"] is None:
        why = ("Its robots.txt disallows StoreScout." if row["blocked_by_robots"]
               else row["error"] or "No reason was saved.")
        return DemoStore(name=row["name"], url=url, category=row["category"], verdict=None,
                         reason="", not_judged=why, lines=[], steps=steps, quotes=quotes, draft=None)

    answers = []
    for line in seller.checklist:
        found = saved[line.id]
        answers.append(Answer(line_id=line.id, question=line.question, value=found["value"],
                              evidence=line_evidence(line, found["value"], signals, read),
                              note=redact(found["note"])))
    verdict = decide(seller.checklist, answers)
    if verdict != row["verdict"]:
        raise SystemExit(f"{url}: saved Verdict {row['verdict']}, but the Seller file now gives "
                         f"{verdict}. Export a run made with this Seller file.")
    lines = [
        DemoLine(question=line.question, label=line.label, important=line.important,
                 deal_breaker=line.deal_breaker, value=answer.value, note=answer.note,
                 evidence=[DemoEvidence(url=e.url, quote=e.snippet, from_source=line.check != "read")
                           for e in answer.evidence])
        for line, answer in zip(seller.checklist, answers)
    ]
    return DemoStore(name=row["name"], url=url, category=row["category"], verdict=verdict.value,
                     reason=reason(verdict, seller.checklist, answers), not_judged=None,
                     lines=lines, steps=steps, quotes=quotes, draft=latest_draft(db, run_id, url))


def line_evidence(
    line: ChecklistLine, value: str, signals: list[sqlite3.Row], read: list[sqlite3.Row]
) -> list[Evidence]:
    """The Evidence behind a saved Answer, picked the way judge.py picked it."""
    if line.check == "read":
        if value == "Can't tell":
            return []
        found = [r for r in read if r["kept"] and r["kind"] == line.target]
        if line.target == "sells":  # Yes rests on physical goods, No on not-physical ones.
            found = [r for r in found if r["physical"] == (value == "Yes")]
        return [Evidence(url=r["page_url"], snippet=redact(r["quote"])) for r in found]
    if line.check == "uses_tool":
        found = [s for s in signals if s["tool"] == line.target]
    else:
        found = [s for s in signals if s["category"] == line.target]
    return [Evidence(url=s["evidence_url"], snippet=redact(s["snippet"])) for s in found]


def latest_draft(db: sqlite3.Connection, run_id: str, url: str) -> DemoDraft | None:
    """The newest Draft written during this run: after it began and before the next run began
    (a run id is its start time)."""
    next_run = db.execute(
        "SELECT MIN(run_id) FROM store_results WHERE run_id > ?", (run_id,)
    ).fetchone()[0]
    row = db.execute(
        "SELECT * FROM drafts WHERE url = ? AND created_at >= ? AND created_at < ?"
        " ORDER BY created_at DESC LIMIT 1",
        (url, run_id, next_run or "9999"),
    ).fetchone()
    if row is None:
        return None
    return DemoDraft(status=row["status"], subject=row["subject"], body=row["body"],
                     fact=row["fact"], failure=row["failure"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Export a saved run for the demo app.")
    parser.add_argument("run_id", help="The run to export, e.g. 2026-11-28T11:11:02")
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()
    run = export_run(args.db, args.run_id, load_seller(args.seller))
    text = run.model_dump_json(indent=1)
    found = find_private_data(text)
    if found:
        print("Not written: the export contains email addresses or phone numbers:", file=sys.stderr)
        for item in sorted(set(found)):
            print(f"  {item}", file=sys.stderr)
        raise SystemExit(1)
    path = DEMO_DIR / f"run-{args.run_id[:10]}.json"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8")
    judged = sum(store.verdict is not None for store in run.stores)
    print(f"Wrote {path}: {len(run.stores)} Stores, {judged} judged. No emails or phone numbers found.")


if __name__ == "__main__":
    main()
