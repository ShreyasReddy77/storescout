"""The comparison: three Approaches on two free models, marked against the 50-Store Answer key.

  ai-only   "AI does everything": one model call per Store answers every Checklist line, tools
            too, and gives its own Verdict. Its quotes are checked only to count Made-up claims.
  no-check  "StoreScout without the Evidence check": the full reader's output with Made-up claims
            kept and used. No model calls of its own: it is worked out from the same reader output.
  full      "StoreScout (full)": judge_store with the AI reader, Made-up claims dropped.

Run it:  uv run python -m storescout.compare run     (every missing pair; cached, carries on
                                                     where it stopped, e.g. at Groq's daily limit)
         uv run python -m storescout.compare score   (no model calls: saved results -> table)
Both write demo/comparison.json, which the demo app shows, and print the table for the README.
"""

import argparse
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import get_args

import httpx
import openai
from bs4 import BeautifulSoup
from pydantic import BaseModel, ValidationError

from storescout.answer_key import JUDGE_MODEL, help_pages, key_value, open_key_db, show_pages
from storescout.demo_data import APPROACH_NAMES, Approach, Comparison, ComparisonRow
from storescout.fetch import EarlierFetchError, Fetcher, Page
from storescout.judge import (
    DEFAULT_SELLER_PATH,
    AnswerValue,
    ChecklistLine,
    Seller,
    StoreResult,
    Verdict,
    answer_read_line,
    decide,
    home_url,
    judge_store,
    load_seller,
)
from storescout.llm import DEFAULT_DB_PATH, MODEL_PROVIDER, EmptyReply, Messages, RateLimited, complete, cost_usd
from storescout.reader import MODEL as READER_MODEL
from storescout.reader import AskModel, ReadResult, find_json, normalise, quote_is_on_page

APPROACHES: list[Approach] = list(get_args(Approach))  # Table order.
COMPARISON_PATH = Path(__file__).resolve().parent.parent / "demo" / "comparison.json"


class Claim(BaseModel):
    """One quoted claim an Approach made about a Store."""

    about: str = ""  # A Read Signal kind (StoreScout) or a Checklist line id (ai-only).
    page_url: str = ""
    quote: str = ""
    found: bool  # The quote is on the page it names (False: a Made-up claim).
    used: bool  # The Approach used it for its Answers (full drops the Made-up ones).


class ApproachStore(BaseModel):
    """What one Approach on one model said about one Store, as saved by `run`."""

    approach: Approach
    model: str
    url: str
    verdict: Verdict | None  # None: not judged (blocked, fetch or model failed, bad reply).
    answers: dict[str, AnswerValue]  # By Checklist line id.
    claims: list[Claim]
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    seconds: float | None  # None when not measured.


class KeyStore(BaseModel):
    """One Store of the Answer key."""

    url: str
    category: str
    verdict: Verdict
    answers: dict[str, AnswerValue]


AI_ONLY_INSTRUCTIONS = """You are a sales researcher checking one online store for a Seller. The \
Seller sells: {product}

Answer each question from the store's pages and script addresses below only, with Yes, No or \
Can't tell, then give the Verdict.

Questions:
{questions}

Verdict rules: a No on a deal-breaker question gives Skip; Yes on every important question gives \
Contact; anything else is Maybe.

Rules:
- When you say something is there (a tool, a product, a policy), give a quote copied word for \
word from one page (at most 200 characters) and the url of that page. For a tool, the quote may \
be a script address from the list, and the url that same address.
- When you say something is not there, the quote may be empty.
- If the pages do not show the answer, reply Can't tell with an empty quote. Never guess.
- why is one short sentence.

Reply with one JSON object and nothing else:
{{"answers": [{{"line_id": "...", "value": "Yes", "url": "...", "quote": "...", "why": "..."}}], \
"verdict": "Contact", "reason": "..."}}
value is exactly one of: Yes, No, Can't tell. verdict is exactly one of: Contact, Maybe, Skip."""


class AiLine(BaseModel):
    line_id: str
    value: AnswerValue
    url: str = ""
    quote: str = ""
    why: str = ""


class AiReply(BaseModel):
    answers: list[AiLine]
    verdict: Verdict
    reason: str = ""


class AiOnlyResult(BaseModel):
    url: str
    verdict: Verdict | None  # None: not judged (`error` says why).
    reason: str = ""
    error: str | None = None
    answers: dict[str, AnswerValue] = {}
    claims: list[Claim] = []


def ai_only_judge(url: str, seller: Seller, fetcher: Fetcher, ask: AskModel) -> AiOnlyResult:
    """"AI does everything" on one Store: one call, the same pages the Answer-key judge reads (home
    plus up to 2 help pages, picked by code) and the home page's script addresses."""
    home = home_url(url)
    try:
        page = fetcher.fetch(home)
    except EarlierFetchError as error:
        return AiOnlyResult(url=home, verdict=None, error=str(error))
    except httpx.HTTPError as error:
        return AiOnlyResult(url=home, verdict=None, error=f"{type(error).__name__}: {error}")
    if page is None:
        return AiOnlyResult(url=home, verdict=None, error="blocked by robots.txt")
    pages = [page] + help_pages(page, fetcher)
    scripts = script_addresses(page)
    questions = "\n".join(f"- {line.id}: {line.question}{flags(line)}" for line in seller.checklist)
    messages: Messages = [
        {"role": "system", "content": AI_ONLY_INSTRUCTIONS.format(product=seller.product, questions=questions)},
        {"role": "user", "content": show_pages(pages) + "\n\nScript addresses on the home page:\n"
                                    + ("\n".join(scripts) or "(none)")},
    ]
    data = find_json(ask(messages))
    try:
        reply = AiReply.model_validate(data) if data is not None else None
    except ValidationError:
        reply = None
    if reply is None:
        return AiOnlyResult(url=home, verdict=None, error="Bad reply: not one JSON object with answers and a verdict")

    given = {line.line_id: line for line in reply.answers}
    shown = {p.url: p for p in pages}
    answers: dict[str, AnswerValue] = {}
    claims: list[Claim] = []
    for line in seller.checklist:
        answer = given.get(line.id)
        answers[line.id] = answer.value if answer else "Can't tell"
        if answer and (answer.quote.strip() or needs_quote(line, answer.value)):
            found = (quote_is_on_page(answer.url, answer.quote, shown)
                     or (answer.quote.strip() != "" and any(normalise(answer.quote) in normalise(s) for s in scripts)))
            claims.append(Claim(about=line.id, page_url=answer.url, quote=answer.quote, found=found, used=True))
    return AiOnlyResult(url=home, verdict=reply.verdict, reason=reply.reason, answers=answers, claims=claims)


def flags(line: ChecklistLine) -> str:
    """' (important, deal-breaker)', so the model can apply the Verdict rules itself."""
    on = [flag for flag, is_on in (("important", line.important), ("deal-breaker", line.deal_breaker)) if is_on]
    return f" ({', '.join(on)})" if on else ""


def needs_quote(line: ChecklistLine, value: AnswerValue) -> bool:
    """Saying something is there needs a quote; saying it is not there cannot have one."""
    if value == "Can't tell":
        return False
    if line.check == "read":
        return True  # Yes (it sells goods, has support load) or No (it sells software) both read a page.
    present = "No" if line.check == "no_tool_in_category" else "Yes"
    return value == present


def script_addresses(page: Page) -> list[str]:
    """Every <script src> on the page, in order: the raw material code uses to find tools."""
    tags = BeautifulSoup(page.html, "html.parser").find_all("script", src=True)
    return list(dict.fromkeys(str(tag["src"]) for tag in tags))


class NoCheckResult(BaseModel):
    verdict: Verdict | None
    answers: dict[str, AnswerValue]


def without_check(full: StoreResult, seller: Seller) -> NoCheckResult:
    """StoreScout with the Evidence check switched off: the same reader output, but Made-up claims
    are used like the rest. Tool lines are code's, so they stay as they are."""
    if full.verdict is None:
        return NoCheckResult(verdict=None, answers={})
    unchecked = ReadResult(kept=full.read_signals + full.dropped, dropped=[], steps=[])
    by_id = {a.line_id: a for a in full.answers}
    answers = [answer_read_line(line, unchecked) if line.check == "read" else by_id[line.id]
               for line in seller.checklist]
    return NoCheckResult(verdict=decide(seller.checklist, answers),
                         answers={a.line_id: a.value for a in answers})


def score(results: list[ApproachStore], key: list[KeyStore], tool_lines: list[str]) -> list[ComparisonRow]:
    """One row per (Approach, model). Every key Store counts: one with no saved result, or no
    Verdict, is not correct. Averages are per key Store saved. Same Stores: only the Stores every
    Approach on that model judged, so a failure on one side does not decide the comparison."""
    pairs = sorted({(r.approach, r.model) for r in results}, key=lambda p: (APPROACHES.index(p[0]), p[1]))
    in_key = {k.url for k in key}
    judged_by = {pair: {r.url for r in results if (r.approach, r.model) == pair and r.verdict is not None}
                 for pair in pairs}
    rows = []
    for approach, model in pairs:
        saved = {r.url: r for r in results if (r.approach, r.model) == (approach, model) and r.url in in_key}
        judged = [(k, saved[k.url]) for k in key if k.url in saved and saved[k.url].verdict is not None]
        claims = [c for r in saved.values() for c in r.claims]
        timed = [r.seconds for r in saved.values() if r.seconds is not None]
        non_shops = [k for k in key if k.category == "non-shop"]
        same = set.intersection(*(judged_by[p] for p in pairs if p[1] == model))
        rows.append(ComparisonRow(
            approach=approach,
            model=model,
            stores=len(key),
            done=len(saved),
            judged=len(judged),
            correct=sum(r.verdict == k.verdict for k, r in judged),
            same_stores=sum(k.url in same for k, r in judged),
            same_stores_correct=sum(k.url in same and r.verdict == k.verdict for k, r in judged),
            claims=len(claims),
            made_up=sum(not c.found for c in claims),
            made_up_kept=sum(not c.found and c.used for c in claims),
            wrong_tool_lines=sum(r.answers.get(line) != k.answers[line] for k, r in judged for line in tool_lines),
            tool_lines=len(judged) * len(tool_lines),
            non_shops_skip=sum(k.url in saved and saved[k.url].verdict == Verdict.SKIP for k in non_shops),
            non_shops=len(non_shops),
            calls_per_store=sum(r.calls for r in saved.values()) / len(saved),
            tokens_per_store=sum(r.input_tokens + r.output_tokens for r in saved.values()) / len(saved),
            cost_per_store=sum(r.cost_usd for r in saved.values()) / len(saved),
            seconds_per_store=sum(timed) / len(timed) if timed else None,
        ))
    return rows


# --- Running the Approaches and saving what they said -------------------------------------------

MODELS = [READER_MODEL, JUDGE_MODEL]  # Small first: it is the free-er one to check a run with.
GROQ_TOKENS_PER_MINUTE = 8_000  # From MODELS.md; Groq's tightest free limit.
KEY_RUN_ID = "2026-11-28T11:11:02"  # The slice 5 full run, where full on Flash-Lite was timed.

TABLES = [
    # One row per (Approach, model, Store). seconds: NULL when not measured (see CountingModel).
    """CREATE TABLE IF NOT EXISTS comparison_results (
        approach TEXT NOT NULL,
        model TEXT NOT NULL,
        url TEXT NOT NULL,
        verdict TEXT,
        reason TEXT NOT NULL,
        error TEXT,
        calls INTEGER NOT NULL,
        input_tokens INTEGER NOT NULL,
        output_tokens INTEGER NOT NULL,
        cost_usd REAL NOT NULL,
        seconds REAL,
        rescued_calls INTEGER NOT NULL DEFAULT 0,  -- Answers taken from the reasoning (decision 41).
        PRIMARY KEY (approach, model, url)
    )""",
    """CREATE TABLE IF NOT EXISTS comparison_answers (
        approach TEXT NOT NULL,
        model TEXT NOT NULL,
        url TEXT NOT NULL,
        line_id TEXT NOT NULL,
        value TEXT NOT NULL
    )""",
    # Every quoted claim. found = 0 is a Made-up claim; used = 0 means the Approach dropped it.
    """CREATE TABLE IF NOT EXISTS comparison_claims (
        approach TEXT NOT NULL,
        model TEXT NOT NULL,
        url TEXT NOT NULL,
        about TEXT NOT NULL,
        page_url TEXT NOT NULL,
        quote TEXT NOT NULL,
        found INTEGER NOT NULL,
        used INTEGER NOT NULL
    )""",
]


class CountingModel:
    """Asks one model through the gateway and counts calls, tokens, cost and time for one Store.

    Time is the Store's wall-clock time minus our own waits for Groq's per-minute limit. It is kept
    only when every call was new: a replay from the cache takes milliseconds and says nothing."""

    def __init__(self, model: str) -> None:
        self.model = model
        self.start_store()

    def start_store(self) -> None:
        self.calls = self.input_tokens = self.output_tokens = self.rescued_calls = 0
        self.cost = 0.0
        self.any_cached = False
        self.waited = 0.0
        self.started = time.perf_counter()

    def seconds(self) -> float | None:
        if self.any_cached or self.calls == 0:
            return None
        return time.perf_counter() - self.started - self.waited

    def __call__(self, messages: Messages) -> str:
        completion = complete(self.model, messages)
        self.calls += 1
        self.rescued_calls += completion.from_reasoning
        self.input_tokens += completion.input_tokens
        self.output_tokens += completion.output_tokens
        # What the call costs when new: a cached replay counts what the first call cost.
        self.cost += cost_usd(self.model, completion.input_tokens, completion.output_tokens)
        self.any_cached = self.any_cached or completion.cached
        if not completion.cached and MODEL_PROVIDER[self.model] == "groq":
            wait = 60 * (completion.input_tokens + completion.output_tokens) / GROQ_TOKENS_PER_MINUTE
            time.sleep(wait)  # So the next call fits the per-minute limit.
            self.waited += wait
        return completion.text


@contextmanager
def open_compare_db(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Like batch.open_db: open, commit and always close (Windows locks a file left open)."""
    with open_key_db(db_path) as db:  # Also makes the Answer-key tables, which the scorer reads.
        for table in TABLES:
            db.execute(table)
        columns = [row[1] for row in db.execute("PRAGMA table_info(comparison_results)")]
        if "rescued_calls" not in columns:  # Added 30 Nov; earlier databases lack it.
            db.execute("ALTER TABLE comparison_results ADD COLUMN rescued_calls INTEGER NOT NULL DEFAULT 0")
        yield db


def save(db: sqlite3.Connection, approach: Approach, model: str, url: str, verdict: Verdict | None,
         reason: str, error: str | None, answers: dict[str, AnswerValue], claims: list[Claim],
         counts: CountingModel, seconds: float | None) -> None:
    db.execute("INSERT INTO comparison_results VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               (approach, model, url, verdict, reason, error, counts.calls, counts.input_tokens,
                counts.output_tokens, counts.cost, seconds, counts.rescued_calls))
    db.executemany("INSERT INTO comparison_answers VALUES (?, ?, ?, ?, ?)",
                   [(approach, model, url, line_id, value) for line_id, value in answers.items()])
    db.executemany("INSERT INTO comparison_claims VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   [(approach, model, url, c.about, c.page_url, c.quote, c.found, c.used) for c in claims])


def key_stores(db: sqlite3.Connection) -> list[KeyStore]:
    """The Answer key as the scorer reads it (judge answers as key_value counts them)."""
    answers: dict[str, dict[str, AnswerValue]] = {}
    for row in db.execute("SELECT url, line_id, value, quote_found FROM answer_key_answers"):
        answers.setdefault(row["url"], {})[row["line_id"]] = key_value(row)
    rows = db.execute("SELECT url, category, verdict FROM answer_key WHERE verdict IS NOT NULL ORDER BY url")
    return [KeyStore(url=r["url"], category=r["category"], verdict=r["verdict"], answers=answers[r["url"]])
            for r in rows]


def run_all(db_path: Path, seller: Seller, fetcher: Fetcher) -> bool:
    """Run every (Approach, model) pair on every key Store not saved yet. True if all are done,
    False if a rate limit or a lost connection stopped the run (run again later: saved Stores are skipped and cached
    calls cost nothing)."""
    with open_compare_db(db_path) as db:
        key = key_stores(db)
        names = {row["url"]: row["name"] for row in db.execute("SELECT url, name FROM answer_key")}
        batch_seconds = {row["url"]: row["seconds"] for row in db.execute(
            "SELECT url, seconds FROM store_results WHERE run_id = ?", (KEY_RUN_ID,))}
        for model in MODELS:
            for approach in ("ai-only", "full"):  # no-check is saved together with full.
                done = {row[0] for row in db.execute(
                    "SELECT url FROM comparison_results WHERE approach = ? AND model = ?", (approach, model))}
                todo = [k for k in key if k.url not in done]
                counts = CountingModel(model)
                for number, store in enumerate(todo, start=1):
                    counts.start_store()
                    label = f"[{approach}, {model}, {number}/{len(todo)}] {names[store.url]}"
                    try:
                        if approach == "ai-only":
                            verdict = run_ai_only(db, store.url, seller, fetcher, counts)
                        else:
                            timed = batch_seconds.get(store.url) if model == READER_MODEL else None
                            verdict = run_full(db, store.url, seller, fetcher, counts, timed)
                    except (RateLimited, openai.APIConnectionError) as error:
                        print(f"{label}: stopped ({type(error).__name__}), nothing saved for it.\n  {error}")
                        return False
                    db.commit()  # Store by Store, so a crash or Ctrl+C keeps what is already done.
                    print(f"{label}: {verdict or 'not judged'}", flush=True)
    return True


def run_ai_only(db: sqlite3.Connection, url: str, seller: Seller, fetcher: Fetcher,
                counts: CountingModel) -> Verdict | None:
    try:
        result = ai_only_judge(url, seller, fetcher, counts)
    except openai.APIConnectionError:
        raise  # Our network, not this Store: stop the run instead of saving a failure.
    except (EmptyReply, openai.APIError) as error:  # A model problem on this Store only.
        result = AiOnlyResult(url=url, verdict=None, error=f"Model failed: {type(error).__name__}: {error}")
    save(db, "ai-only", counts.model, url, result.verdict, result.reason, result.error, result.answers,
         result.claims, counts, counts.seconds())
    return result.verdict


def run_full(db: sqlite3.Connection, url: str, seller: Seller, fetcher: Fetcher,
             counts: CountingModel, timed_before: float | None) -> Verdict | None:
    """StoreScout full and, from the same reader output, StoreScout without the Evidence check.
    `timed_before`: the Store's time in the run where its calls were new, used on a cache replay."""
    try:
        full = judge_store(url, seller, fetcher, counts)
    except openai.APIConnectionError:
        raise  # As in run_ai_only.
    except (EmptyReply, openai.APIError) as error:
        full = StoreResult(url=url, verdict=None, error=f"Model failed: {type(error).__name__}: {error}")
    why_not = "blocked by robots.txt" if full.blocked_by_robots else full.error
    seconds = counts.seconds()
    if seconds is None:
        seconds = timed_before
    claims = ([Claim(about=s.kind, page_url=s.url, quote=s.quote, found=True, used=True) for s in full.read_signals]
              + [Claim(about=s.kind, page_url=s.url, quote=s.quote, found=False, used=False) for s in full.dropped])
    save(db, "full", counts.model, url, full.verdict, full.reason, why_not,
         {a.line_id: a.value for a in full.answers}, claims, counts, seconds)
    no_check = without_check(full, seller)
    save(db, "no-check", counts.model, url, no_check.verdict, "", why_not, no_check.answers,
         [claim.model_copy(update={"used": True}) for claim in claims], counts, seconds)
    return full.verdict


# --- Scoring the saved results -------------------------------------------------------------------

def notes(key: list[KeyStore], tool_lines: list[str]) -> list[str]:
    """How each column was measured, shown under the table. Counts come from the key itself."""
    non_shops = sum(k.category == "non-shop" for k in key)
    return [
        f"Answer key: {len(key)} Stores ({len(key) - non_shops} shops, {non_shops} non-shops), a small, "
        "real sample. Tool lines come from a headless browser's list of every script the home page "
        f"loaded; the reading lines from the large model ({JUDGE_MODEL}) as judge, every quote "
        "checked; the Verdict from StoreScout's own rules, so a mistake in those rules is invisible here.",
        "The large model is also the judge, so it may favour its own way of reading.",
        "Not judged: blocked, page or model failed, or a bad reply. It counts as a wrong Verdict.",
        "Same Stores: Correct Verdicts on only the Stores every Approach on that model judged, a "
        "like-for-like count. On Groq's free tier one request may be at most 8,000 tokens; StoreScout's "
        "reader adds every page it opens to one conversation, so on bigger Stores it is refused.",
        "Made-up claims: quotes not found on the page they name, out of all quoted claims; kept: how "
        "many the Approach still used. StoreScout quotes only what it reads (its tools are found by "
        "code); AI does everything also quotes script addresses for tools, so its claims include "
        "tool lines.",
        f"Wrong tool lines: answers unlike the key's on {', '.join(tool_lines)}, on judged Stores. "
        "StoreScout's code searches the whole downloaded page; AI does everything sees the page text "
        "and the script addresses, not the inline scripts.",
        "Tokens, cost and time are per Store. Cost is $0: both models are on free tiers. Time is the "
        "wall-clock time to judge a Store on its first run, minus waits for Groq's per-minute limit. "
        f"StoreScout (full) on {READER_MODEL} was timed in its first full run ({KEY_RUN_ID}), which "
        "also wrote Drafts for Contact Stores, so its time is a little high. Without the check uses "
        "the same calls as full.",
    ]


def load_results(db: sqlite3.Connection) -> list[ApproachStore]:
    answers: dict[tuple[str, str, str], dict[str, AnswerValue]] = {}
    for row in db.execute("SELECT * FROM comparison_answers"):
        answers.setdefault((row["approach"], row["model"], row["url"]), {})[row["line_id"]] = row["value"]
    claims: dict[tuple[str, str, str], list[Claim]] = {}
    for row in db.execute("SELECT * FROM comparison_claims"):
        claims.setdefault((row["approach"], row["model"], row["url"]), []).append(
            Claim(about=row["about"], page_url=row["page_url"], quote=row["quote"],
                  found=bool(row["found"]), used=bool(row["used"])))
    results = []
    for row in db.execute("SELECT * FROM comparison_results"):
        pair = (row["approach"], row["model"], row["url"])
        results.append(ApproachStore(
            approach=row["approach"], model=row["model"], url=row["url"], verdict=row["verdict"],
            answers=answers.get(pair, {}), claims=claims.get(pair, []), calls=row["calls"],
            input_tokens=row["input_tokens"], output_tokens=row["output_tokens"],
            cost_usd=row["cost_usd"], seconds=row["seconds"]))
    return results


def comparison(db_path: Path, seller: Seller) -> Comparison:
    with open_compare_db(db_path) as db:
        results = load_results(db)
        key = key_stores(db)
        marks = [bool(r[0]) for r in db.execute(
            "SELECT agree FROM spot_checks JOIN answer_key USING (url) WHERE spot_check = 1")]
    tool_lines = [line.id for line in seller.checklist if line.check != "read"]
    return Comparison(scored_at=datetime.now().isoformat(timespec="seconds"),
                      rows=score(results, key, tool_lines),
                      judge_agreed=sum(marks), spot_checks=len(marks), notes=notes(key, tool_lines))


def markdown_table(result: Comparison) -> str:
    lines = [
        "| Approach | Model | Correct Verdicts | Same Stores | Not judged | Made-up claims (kept)"
        " | Wrong tool lines | Non-shops Skip | Tokens / Store | Cost / Store | Time / Store |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in result.rows:
        seconds = f"{row.seconds_per_store:.1f} s" if row.seconds_per_store is not None else "not measured"
        unfinished = f" ({row.done} of {row.stores} run so far)" if row.done < row.stores else ""
        lines.append(
            f"| {APPROACH_NAMES[row.approach]} | {row.model} | {row.correct} of {row.stores}{unfinished}"
            f" | {row.same_stores_correct} of {row.same_stores} | {row.done - row.judged} | {row.made_up} of {row.claims} ({row.made_up_kept})"
            f" | {row.wrong_tool_lines} of {row.tool_lines} | {row.non_shops_skip} of {row.non_shops}"
            f" | {row.tokens_per_store:,.0f} | ${row.cost_per_store:.4f} | {seconds} |")
    lines.append(f"\nThe judge agreed with a human on {result.judge_agreed} of {result.spot_checks} spot checks.")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run and score the comparison on the Answer key.")
    parser.add_argument("step", choices=["run", "score"])
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    args = parser.parse_args()
    seller = load_seller(args.seller)
    if args.step == "run" and not run_all(args.db, seller, Fetcher()):
        print("\nStopped early. Run the same command later (tomorrow, for Groq's daily limit) to carry on.")
    result = comparison(args.db, seller)
    COMPARISON_PATH.write_text(result.model_dump_json(indent=1), encoding="utf-8")
    print()
    print(markdown_table(result))
    print(f"\nWritten to {COMPARISON_PATH}")


if __name__ == "__main__":
    main()
