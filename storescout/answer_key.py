"""The Answer key: the "correct answers" sheet that slice 7 marks every Approach against, built for
50 Stores without anyone browsing by hand.

  tools  A headless browser (a real Chrome with no window, driven by code) opens each Store's home
         page and records every script it loads, even ones added after the page opens. Code runs
         fingerprints.yaml over that list.
  judge  The large model (Groq gpt-oss-120b) reads the home page and up to 2 FAQ, returns or
         shipping pages (picked by code from link names) and answers the Checklist lines that need
         reading, each with a quote. Code checks every quote: a Yes or No whose quote is not on its
         page is a Made-up claim, kept on the spot-check card but counted as Can't tell for the
         Verdict (decision 1, as for the reader). Code answers the tool lines from the browser's
         list and decides the Verdict with StoreScout's own rules. The judge never sees
         StoreScout's answers.

Run it:  uv run python -m storescout.answer_key tools     (Playwright + Chromium, free)
         uv run python -m storescout.answer_key judge     (Groq, cached; stops on the daily limit)
         uv run python -m storescout.answer_key summary
         uv run python -m storescout.answer_key export    (demo/answer-key.csv, the published key)
Spot checks: uv run streamlit run storescout/spot_check.py
"""

import argparse
import csv
import random
import re
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import openai
from bs4 import BeautifulSoup
from pydantic import BaseModel, ValidationError

from storescout.batch import StoreEntry, load_store_list
from storescout.fetch import DELAY_SECONDS, USER_AGENT, Fetcher, Page
from storescout.judge import (
    DEFAULT_SELLER_PATH,
    Answer,
    AnswerValue,
    Seller,
    Verdict,
    answer_line,
    decide,
    home_url,
    load_seller,
    reason,
)
from storescout.llm import DEFAULT_DB_PATH, EmptyReply, Messages, RateLimited, complete
from storescout.reader import AskModel, find_json, quote_is_on_page
from storescout.signals import Evidence, TechSignal, load_fingerprints

KEY_SIZE = 50
KEY_CSV_PATH = Path(__file__).resolve().parent.parent / "demo" / "answer-key.csv"
SPOT_CHECKS = 10
SEED = 5  # Fixed, so the same Stores are picked every time; not chosen by hand.
JUDGE_MODEL = "openai/gpt-oss-120b"
MAX_HELP_PAGES = 2
MAX_JUDGE_CHARS = 12_000  # All pages together, about 3,000 tokens: inside Groq's 8,000 a minute.
PAUSE_SECONDS = 40.0  # After each new judge call, so the next one fits the per-minute limit.
BROWSER_WAIT_MS = 5_000  # After the page loads, for scripts that other scripts add later.
HELP_WORDS = re.compile(r"faq|help|return|refund|shipping|delivery", re.IGNORECASE)

TABLES = [
    # One row per picked Store. browser: NULL not visited yet, "ok", or why it failed.
    """CREATE TABLE IF NOT EXISTS answer_key (
        url TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        browser TEXT,
        verdict TEXT,
        reason TEXT,
        made_up INTEGER,  -- Judge answers whose quote is not on their page.
        judge_error TEXT,
        spot_check INTEGER NOT NULL DEFAULT 0  -- 1 for the 10 picked for Shreyas's spot checks.
    )""",
    "CREATE TABLE IF NOT EXISTS answer_key_scripts (url TEXT NOT NULL, script_url TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS answer_key_answers (
        url TEXT NOT NULL,
        line_id TEXT NOT NULL,
        value TEXT NOT NULL,
        note TEXT NOT NULL,
        page_url TEXT NOT NULL,
        quote TEXT NOT NULL,
        quote_found INTEGER  -- 0: a Made-up claim. NULL: nothing to check (Can't tell, or a tool line).
    )""",
    """CREATE TABLE IF NOT EXISTS spot_checks (
        url TEXT PRIMARY KEY,
        agree INTEGER NOT NULL,
        checked_at TEXT NOT NULL
    )""",
]

INSTRUCTIONS = """You are the reference judge for a sales researcher, checking one online store. \
Answer each question from the store's pages below only, with Yes, No or Can't tell.

Questions:
{questions}

Rules:
- Yes or No needs a quote copied word for word from one of the pages (at most 200 characters) and \
the url of that page.
- If the pages do not show the answer, reply Can't tell with an empty quote. Never guess.
- why is one short sentence.

Reply with one JSON object and nothing else:
{{"answers": [{{"line_id": "...", "value": "Yes", "url": "...", "quote": "...", "why": "..."}}]}}
value is exactly one of: Yes, No, Can't tell."""


class NotJudged(Exception):
    """The judge could not give a usable answer for this Store (blocked page, bad reply)."""


class JudgeLine(BaseModel):
    line_id: str
    value: AnswerValue
    url: str = ""
    quote: str = ""
    why: str = ""


class JudgeReply(BaseModel):
    answers: list[JudgeLine]


class KeyAnswer(BaseModel):
    line_id: str
    value: AnswerValue
    note: str
    page_url: str = ""
    quote: str = ""
    quote_found: bool | None = None  # False: a Made-up claim. None: nothing to check.


class KeyResult(BaseModel):
    url: str
    verdict: Verdict
    reason: str
    answers: list[KeyAnswer]
    pages: list[str]  # The pages the judge was shown.

    @property
    def made_up(self) -> int:
        return sum(a.quote_found is False for a in self.answers)


def tools_from_scripts(scripts: list[str]) -> list[TechSignal]:
    """One Tech Signal per tool whose pattern is in a script address; the address is the Evidence."""
    found: list[TechSignal] = []
    for fingerprint in load_fingerprints():
        for script in scripts:
            if any(pattern.casefold() in script.casefold() for pattern in fingerprint.patterns):
                evidence = Evidence(url=script, snippet=script)
                found.append(TechSignal(tool=fingerprint.tool, category=fingerprint.category, evidence=evidence))
                break
    return found


def judge_for_key(
    url: str, seller: Seller, fetcher: Fetcher, ask: AskModel, tools: list[TechSignal]
) -> KeyResult:
    """The Answer-key Verdict for one Store. `tools` come from the headless browser."""
    home = home_url(url)
    page = fetcher.fetch(home)
    if page is None:
        raise NotJudged("blocked by robots.txt")
    pages = [page] + help_pages(page, fetcher)
    read_lines = [line for line in seller.checklist if line.check == "read"]
    questions = "\n".join(f"- {line.id}: {line.question}" for line in read_lines)
    messages: Messages = [
        {"role": "system", "content": INSTRUCTIONS.format(questions=questions)},
        {"role": "user", "content": show_pages(pages)},
    ]
    reply = parse_reply(ask(messages))
    if reply is None:
        raise NotJudged("the judge's reply was not one JSON object with answers")

    replies = {line.line_id: line for line in reply.answers}
    shown = {p.url: p for p in pages}
    answers: list[KeyAnswer] = []
    for line in seller.checklist:
        if line.check != "read":
            coded = answer_line(line, tools, page.url)
            script = coded.evidence[0].snippet if coded.evidence else ""
            answers.append(KeyAnswer(line_id=line.id, value=coded.value, note=coded.note, quote=script))
        elif line.id in replies:
            given = replies[line.id]
            checked = quote_is_on_page(given.url, given.quote, shown) if given.value != "Can't tell" else None
            answers.append(KeyAnswer(line_id=line.id, value=given.value, note=given.why,
                                     page_url=given.url, quote=given.quote, quote_found=checked))
        else:
            answers.append(KeyAnswer(line_id=line.id, value="Can't tell", note="The judge gave no answer."))

    # A Made-up claim never decides anything: for the Verdict it counts as Can't tell.
    as_answers = [Answer(line_id=a.line_id, question="", evidence=[], note=a.note,
                         value="Can't tell" if a.quote_found is False else a.value)
                  for a in answers]
    verdict = decide(seller.checklist, as_answers)
    return KeyResult(url=home, verdict=verdict, reason=reason(verdict, seller.checklist, as_answers),
                     answers=answers, pages=[p.url for p in pages])


def help_pages(home: Page, fetcher: Fetcher) -> list[Page]:
    """Up to MAX_HELP_PAGES same-site pages whose link name or address says FAQ, help, returns or
    shipping, in the order they appear. Chosen by code, so the judge does not follow the reader."""
    host = urlsplit(home.url).netloc
    pages: list[Page] = []
    seen = {home.url.rstrip("/")}
    for tag in BeautifulSoup(home.html, "html.parser").find_all("a", href=True):
        url = urljoin(home.url, str(tag["href"])).split("#")[0]
        if urlsplit(url).netloc != host or url.rstrip("/") in seen:
            continue
        if not HELP_WORDS.search(tag.get_text(" ") + " " + urlsplit(url).path):
            continue
        seen.add(url.rstrip("/"))
        try:
            page = fetcher.fetch(url)
        except httpx.HTTPError:
            continue
        if page is not None:
            pages.append(page)
        if len(pages) == MAX_HELP_PAGES:
            break
    return pages


def show_pages(pages: list[Page]) -> str:
    share = MAX_JUDGE_CHARS // len(pages)  # Each page gets an equal share, so the FAQ is never cut out.
    return "\n\n".join(f"Page: {page.url}\n\n{page.text[:share]}" for page in pages)


def parse_reply(reply: str) -> JudgeReply | None:
    data = find_json(reply)
    try:
        return JudgeReply.model_validate(data) if data is not None else None
    except ValidationError:
        return None


def agreement_rate(marks: list[bool]) -> float | None:
    """Share of spot checks where Shreyas agreed with the judge; None before any are marked."""
    return sum(marks) / len(marks) if marks else None


def pick_stores(stores: list[StoreEntry], fetcher: Fetcher) -> list[StoreEntry]:
    """All Non-shops, then shops taken one category at a time in turn (apparel, beauty, ...), each
    category in a random order (fixed seed), skipping any whose home page cannot be opened, until
    there are KEY_SIZE. Pages come from the batch's disk cache."""
    rng = random.Random(SEED)
    by_category: dict[str, list[StoreEntry]] = {}
    for store in stores:
        if store.category != "non-shop":
            by_category.setdefault(store.category, []).append(store)
    for shops in by_category.values():
        rng.shuffle(shops)
    in_turn = [shops[i] for i in range(max(map(len, by_category.values()), default=0))
               for shops in by_category.values() if i < len(shops)]
    picked: list[StoreEntry] = []
    for store in [s for s in stores if s.category == "non-shop"] + in_turn:
        try:
            page = fetcher.fetch(home_url(store.url))
        except httpx.HTTPError:
            continue
        if page is not None:
            picked.append(store)
        if len(picked) == KEY_SIZE:
            break
    return picked


def spot_check_urls(db: sqlite3.Connection) -> list[str]:
    """The SPOT_CHECKS Stores for Shreyas's cards: picked at random (fixed seed) once every visited
    Store is judged, then saved, so the 10 never change under marks already made. [] until then."""
    picked = [r[0] for r in db.execute("SELECT url FROM answer_key WHERE spot_check = 1 ORDER BY url")]
    if picked:
        return picked
    waiting = "SELECT 1 FROM answer_key WHERE browser = 'ok' AND verdict IS NULL AND judge_error IS NULL"
    if db.execute(waiting).fetchone():
        return []
    judged = [r[0] for r in db.execute("SELECT url FROM answer_key WHERE verdict IS NOT NULL ORDER BY url")]
    picked = sorted(random.Random(SEED).sample(judged, min(SPOT_CHECKS, len(judged))))
    db.executemany("UPDATE answer_key SET spot_check = 1 WHERE url = ?", [(url,) for url in picked])
    db.commit()
    return picked


@contextmanager
def open_key_db(db_path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Like batch.open_db: open, commit and always close (Windows locks a file left open)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db:
        db.row_factory = sqlite3.Row
        with db:
            for table in TABLES:
                db.execute(table)
            yield db


def ensure_picked(db: sqlite3.Connection, stores: list[StoreEntry], fetcher: Fetcher) -> None:
    """Pick once and save the picks, so later steps work on the same Stores whatever changes."""
    if db.execute("SELECT COUNT(*) FROM answer_key").fetchone()[0]:
        return
    db.executemany(
        "INSERT INTO answer_key (url, name, category) VALUES (?, ?, ?)",
        [(home_url(s.url), s.name, s.category) for s in pick_stores(stores, fetcher)],
    )
    db.commit()


def run_tools(db_path: Path, stores: list[StoreEntry], fetcher: Fetcher) -> None:
    """Visit each picked Store not yet visited with headless Chromium and save every script address."""
    from playwright.sync_api import Error, sync_playwright  # Here, so tests never need a browser.

    with open_key_db(db_path) as db, sync_playwright() as playwright:
        ensure_picked(db, stores, fetcher)
        todo = db.execute("SELECT url, name FROM answer_key WHERE browser IS NULL ORDER BY url").fetchall()
        browser = playwright.chromium.launch()
        for number, row in enumerate(todo, start=1):
            scripts: list[str] = []
            if not fetcher.allowed(row["url"]):
                status = "blocked by robots.txt"
            else:
                time.sleep(DELAY_SECONDS)  # Polite, like the fetcher; one visit per Store.
                context = browser.new_context(user_agent=USER_AGENT)  # Honest, like the fetcher.
                page = context.new_page()
                page.on("request", lambda r: scripts.append(r.url) if r.resource_type == "script" else None)
                try:
                    page.goto(row["url"], wait_until="load", timeout=45_000)
                    page.wait_for_timeout(BROWSER_WAIT_MS)
                    status = "ok"
                except Error as error:
                    status = f"failed: {type(error).__name__}: {str(error).splitlines()[0]}"
                finally:
                    context.close()
            db.executemany("INSERT INTO answer_key_scripts VALUES (?, ?)", [(row["url"], s) for s in scripts])
            db.execute("UPDATE answer_key SET browser = ? WHERE url = ?", (status, row["url"]))
            db.commit()
            print(f"[{number}/{len(todo)}] {row['name']}: {status}, {len(scripts)} scripts", flush=True)
        browser.close()


def ask_groq(messages: Messages) -> str:
    completion = complete(JUDGE_MODEL, messages)
    if not completion.cached:
        time.sleep(PAUSE_SECONDS)
    return completion.text


def run_judge(db_path: Path, seller: Seller, fetcher: Fetcher, ask: AskModel) -> bool:
    """Judge each visited Store that has no Verdict yet. False if a rate limit stopped the run (run it
    again later: done Stores are skipped and cached calls cost nothing)."""
    with open_key_db(db_path) as db:
        todo = db.execute(
            "SELECT url, name FROM answer_key WHERE browser = 'ok' AND verdict IS NULL ORDER BY url"
        ).fetchall()
        for number, row in enumerate(todo, start=1):
            scripts = [r[0] for r in db.execute("SELECT script_url FROM answer_key_scripts WHERE url = ?",
                                                (row["url"],))]
            try:
                result = judge_for_key(row["url"], seller, fetcher, ask, tools_from_scripts(scripts))
            except RateLimited as error:
                print(f"[{number}/{len(todo)}] {row['name']}: stopped, rate limit after every retry.\n  {error}")
                return False
            except (NotJudged, EmptyReply, openai.APIError, httpx.HTTPError) as error:
                db.execute("UPDATE answer_key SET judge_error = ? WHERE url = ?",
                           (f"{type(error).__name__}: {error}", row["url"]))
                db.commit()
                print(f"[{number}/{len(todo)}] {row['name']}: not judged ({error})", flush=True)
                continue
            save_judgement(db, result)
            db.commit()
            print(f"[{number}/{len(todo)}] {row['name']}: {result.verdict}, Made-up claims {result.made_up}",
                  flush=True)
    return True


def save_judgement(db: sqlite3.Connection, result: KeyResult) -> None:
    db.execute("DELETE FROM answer_key_answers WHERE url = ?", (result.url,))
    db.executemany(
        "INSERT INTO answer_key_answers VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(result.url, a.line_id, a.value, a.note, a.page_url, a.quote, a.quote_found) for a in result.answers],
    )
    db.execute(
        "UPDATE answer_key SET verdict = ?, reason = ?, made_up = ?, judge_error = NULL WHERE url = ?",
        (result.verdict, result.reason, result.made_up, result.url),
    )


def save_spot_check(url: str, agree: bool, db_path: Path = DEFAULT_DB_PATH) -> None:
    with open_key_db(db_path) as db:
        db.execute("INSERT OR REPLACE INTO spot_checks VALUES (?, ?, ?)",
                   (url, agree, datetime.now().isoformat(timespec="seconds")))


def summary(db_path: Path) -> str:
    with open_key_db(db_path) as db:
        categories = db.execute("SELECT category, COUNT(*) FROM answer_key GROUP BY category ORDER BY 1").fetchall()
        browser = db.execute(
            "SELECT CASE WHEN browser LIKE 'failed%' THEN 'failed' ELSE COALESCE(browser, 'not visited') END,"
            " COUNT(*) FROM answer_key GROUP BY 1 ORDER BY 1"
        ).fetchall()
        scripts_by_store: dict[str, list[str]] = {}
        for url, script in db.execute("SELECT url, script_url FROM answer_key_scripts"):
            scripts_by_store.setdefault(url, []).append(script)
        verdicts = db.execute(
            "SELECT COALESCE(verdict, 'not judged'), COUNT(*), SUM(made_up) FROM answer_key"
            " WHERE browser = 'ok' GROUP BY 1 ORDER BY 1"
        ).fetchall()
        marks = [bool(r[0]) for r in db.execute(
            "SELECT agree FROM spot_checks JOIN answer_key USING (url) WHERE spot_check = 1")]
        groq = db.execute(
            "SELECT COUNT(*), SUM(cached), SUM(input_tokens), SUM(output_tokens), AVG(latency_ms)"
            " FROM llm_calls WHERE model = ? AND error IS NULL",
            (JUDGE_MODEL,),
        ).fetchone() if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'llm_calls'").fetchone() else None
    tool_counts: dict[str, int] = {}
    for scripts in scripts_by_store.values():
        for signal in tools_from_scripts(scripts):
            tool_counts[signal.tool] = tool_counts.get(signal.tool, 0) + 1
    rate = agreement_rate(marks)
    lines = [
        "Answer key: " + ", ".join(f"{c} {n}" for c, n in categories),
        "Browser: " + ", ".join(f"{s} {n}" for s, n in browser),
        "Tools found (Stores): " + ", ".join(f"{t} {n}" for t, n in sorted(tool_counts.items(), key=lambda x: -x[1])),
        "Judge: " + ", ".join(f"{v} {n}" for v, n, _ in verdicts)
        + f"   Made-up claims: {sum(m or 0 for _, _, m in verdicts)}",
        f"Spot checks: {len(marks)} of {SPOT_CHECKS} marked"
        + (f", judge agreement {rate:.0%} ({sum(marks)} of {len(marks)})" if rate is not None else ""),
    ]
    if groq and groq[0]:
        lines.append(f"Groq calls logged: {groq[0]} ({groq[1]} cached), {groq[2]} input and {groq[3]}"
                     f" output tokens, {groq[4] / 1000:.1f} s average")
    return "\n".join(lines)


def key_value(row: sqlite3.Row) -> AnswerValue:
    """A judge answer whose quote was not on its page counts as Can't tell, as for the Verdict."""
    return "Can't tell" if row["quote_found"] == 0 else row["value"]


def export_key(db_path: Path, seller: Seller, path: Path = KEY_CSV_PATH) -> int:
    """The published Answer key: Store name, public URL, category, one column per Checklist line
    and the Verdict. Answers only: no page text, no judge quotes or notes (see key_value)."""
    with open_key_db(db_path) as db:
        stores = db.execute("SELECT url, name, category, verdict FROM answer_key"
                            " WHERE verdict IS NOT NULL ORDER BY name").fetchall()
        values = {(r["url"], r["line_id"]): key_value(r) for r in db.execute("SELECT url, line_id, value, quote_found FROM answer_key_answers")}
    lines = [line.id for line in seller.checklist]
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["name", "url", "category", *lines, "verdict"])
        for store in stores:
            writer.writerow([store["name"], store["url"], store["category"],
                             *(values[(store["url"], line)] for line in lines), store["verdict"]])
    return len(stores)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the 50-Store Answer key.")
    parser.add_argument("step", choices=["tools", "judge", "summary", "export"])
    parser.add_argument("--stores", type=Path, default=Path("stores.csv"))
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()
    if args.step == "tools":
        run_tools(args.db, load_store_list(args.stores), Fetcher())
    elif args.step == "judge":
        if not run_judge(args.db, load_seller(args.seller), Fetcher(), ask_groq):
            print("\nStopped early. Run the same command later to carry on.")
    elif args.step == "export":
        count = export_key(args.db, load_seller(args.seller))
        print(f"Wrote {count} Stores to {KEY_CSV_PATH}")
    print()
    print(summary(args.db))


if __name__ == "__main__":
    main()
