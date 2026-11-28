"""Drafts: a short first email from the Seller's rep to a Contact Store's team. The AI writes the
subject and three lines; code checks them before any human sees them, and adds the greeting and
sign-off itself so no personal name can get in. Nothing is ever sent: a Draft waits in the
`drafts` table for a human to approve, edit or reject on the review screen (review.py).

The checks (decision 1: the AI writes, code checks):
  1. Subject plus exactly three lines, and the whole email under WORD_LIMIT words.
  2. It names a fact from the numbered facts list (built only from checked Signals), and at
     least half of that fact's key words really appear in its subject or lines, as whole words.
  3. It names no tool from fingerprints.yaml that code did not find on this Store.
A Draft that fails is sent back once with what failed; if it fails again there is no Draft and
the reason is saved.
"""

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ValidationError

from storescout.judge import Seller, StoreResult, Verdict
from storescout.llm import DEFAULT_DB_PATH, Messages
from storescout.reader import AskModel, find_json
from storescout.signals import load_fingerprints

WORD_LIMIT = 90  # The whole email, greeting and sign-off included, must be under this.
MAX_TRIES = 2  # The first try plus one retry.

# Tool names that are also everyday words ("I'd gladly help"): matched only with a capital letter.
# Every other tool name counts in any case, so "gorgias" is caught too.
COMMON_WORD_TOOLS = {"Gladly", "Drift", "Stamped"}

DraftStatus = Literal["pending", "approved", "rejected", "failed"]  # failed: no Draft, reason saved.

# Short words that say nothing about the Store, so they never count as a fact's key words.
FILLER = {"with", "from", "that", "this", "only", "their", "your", "sells", "uses", "have", "more"}

INSTRUCTIONS = """You write a short first sales email from {seller}'s team to the team at an \
online store, {store}. {seller} is: {product}

Write a subject and exactly three lines. Line 1 mentions one fact about the store from the \
numbered facts list. Line 2 says how {seller} helps with it. Line 3 asks for a short call or demo.

Facts about the store (checked; use only these):
{facts}

Rules:
- Do not write a greeting or a sign-off; they are added for you.
- No personal names. Do not mention any tool, app or company that is not in the facts list.
- The subject and three lines together must be under {budget} words.
- Reply with one JSON object and nothing else:
{{"subject": "...", "lines": ["...", "...", "..."], "fact": <the number of the fact you used>}}"""

TABLE = """CREATE TABLE IF NOT EXISTS drafts (
    url TEXT NOT NULL,
    created_at TEXT NOT NULL,
    verdict_reason TEXT NOT NULL,
    status TEXT NOT NULL,          -- pending, approved, rejected, or failed (no Draft)
    subject TEXT,                  -- The checked original, as the AI wrote it.
    body TEXT,
    fact TEXT,                     -- The checked fact it uses.
    failure TEXT,                  -- Why there is no Draft, when status is failed.
    edited_subject TEXT,           -- The human's version, kept next to the original.
    edited_body TEXT,
    reviewed_at TEXT
)"""


class Fact(BaseModel):
    number: int
    text: str  # Shown to the model, e.g. "Uses Judge.me (reviews)" or "sells: olive oil".
    key_words: list[str]  # At least half must appear in the Draft's lines.


class DraftReply(BaseModel):
    subject: str
    lines: list[str]
    fact: int


class Draft(BaseModel):
    subject: str
    body: str  # Greeting, the three lines and sign-off, as the human will see it.
    fact: str


class DraftOutcome(BaseModel):
    url: str
    verdict_reason: str
    draft: Draft | None  # None when both tries failed the checks.
    failure: str = ""  # What the last try failed on.


def write_draft(result: StoreResult, seller: Seller, ask: AskModel) -> DraftOutcome | None:
    """A Draft for a Contact Store; None (and no model call) for any other Verdict."""
    if result.verdict != Verdict.CONTACT:
        return None
    store = store_name(result.url)
    facts = facts_list(result)
    greeting, sign_off = f"Hi {store} team,", f"The {seller.name} team"
    budget = WORD_LIMIT - count_words(greeting + " " + sign_off)
    messages: Messages = [
        {"role": "system", "content": INSTRUCTIONS.format(
            seller=seller.name, store=store, product=seller.product, budget=budget,
            facts="\n".join(f"{f.number}. {f.text}" for f in facts))},
        {"role": "user", "content": "Write the email."},
    ]
    failure = ""
    for attempt in range(1, MAX_TRIES + 1):
        reply = ask(messages)
        messages.append({"role": "assistant", "content": reply})
        parsed = parse_reply(reply)
        if parsed is None:
            failure = "The reply was not one JSON object with subject, lines and fact."
        else:
            body = "\n\n".join([greeting, "\n".join(parsed.lines), sign_off])
            failure = check(parsed, body, facts, result)
            if not failure:
                fact = next(f.text for f in facts if f.number == parsed.fact)
                draft = Draft(subject=parsed.subject, body=body, fact=fact)
                return DraftOutcome(url=result.url, verdict_reason=result.reason, draft=draft)
        if attempt < MAX_TRIES:
            messages.append({"role": "user", "content": f"That email failed a check: {failure} Try again."})
    return DraftOutcome(url=result.url, verdict_reason=result.reason, draft=None, failure=failure)


def store_name(url: str) -> str:
    """'https://www.graza.co/' -> 'graza.co'. Company names only, never a person's."""
    host = urlsplit(url).netloc
    return host.removeprefix("www.")


def facts_list(result: StoreResult) -> list[Fact]:
    """Only checked things: tools code found, and Read Signals whose quotes passed the Evidence check."""
    texts: list[tuple[str, list[str]]] = [
        (f"Uses {s.tool} ({s.category})", [s.tool]) for s in result.signals
    ]
    texts += [(f"{s.kind}: {s.value}", key_words(s.value)) for s in result.read_signals]
    return [Fact(number=n, text=text, key_words=words) for n, (text, words) in enumerate(texts, start=1)]


def key_words(text: str) -> list[str]:
    """Words of four letters or more that are not filler, e.g. 'olive oil' -> ['olive']."""
    words = re.findall(r"[a-z0-9]+", text.casefold())
    return [w for w in words if len(w) >= 4 and w not in FILLER] or words


def count_words(text: str) -> int:
    return len(text.split())


def parse_reply(reply: str) -> DraftReply | None:
    data = find_json(reply)
    try:
        return DraftReply.model_validate(data) if data is not None else None
    except ValidationError:
        return None


def mentions(word: str, text: str, any_case: bool = True) -> bool:
    """Whole word only, so the key word "oil" is not found inside "toilet"."""
    flags = re.IGNORECASE if any_case else 0
    return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, flags) is not None


def check(reply: DraftReply, body: str, facts: list[Fact], result: StoreResult) -> str:
    """'' if the Draft passes every check, otherwise what failed, in words the model can act on."""
    if len(reply.lines) != 3 or not all(line.strip() for line in reply.lines) or not reply.subject.strip():
        return "It needs a subject and exactly three non-empty lines."
    words = count_words(reply.subject + " " + body)
    if words >= WORD_LIMIT:
        return f"It is {words} words with greeting and sign-off; it must be under {WORD_LIMIT} words."
    fact = next((f for f in facts if f.number == reply.fact), None)
    if fact is None:
        return f"Fact {reply.fact} is not on the facts list. Use one of the numbered facts."
    text = reply.subject + " " + " ".join(reply.lines)
    found = [w for w in fact.key_words if mentions(w, text)]
    if len(found) * 2 < len(fact.key_words):
        return f"It says it uses fact {fact.number} ({fact.text}) but does not mention it."
    found_tools = {s.tool for s in result.signals}
    for tool in sorted({f.tool for f in load_fingerprints()} - found_tools):
        if mentions(tool, text, any_case=tool not in COMMON_WORD_TOOLS):
            return f"It names {tool}, which was not found on this Store. Mention only the facts list."
    return ""


@contextmanager
def open_drafts_db(db_path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Like batch.open_db: open, commit and always close (Windows locks a file left open)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db:
        db.row_factory = sqlite3.Row  # Columns by name: row["subject"].
        with db:
            db.execute(TABLE)
            yield db


def save_draft(outcome: DraftOutcome, db_path: Path = DEFAULT_DB_PATH) -> None:
    """A re-run replaces a Store's Draft that is still waiting; reviewed ones are kept."""
    status: DraftStatus = "pending" if outcome.draft else "failed"
    subject = body = fact = None
    if outcome.draft:
        subject, body, fact = outcome.draft.subject, outcome.draft.body, outcome.draft.fact
    with open_drafts_db(db_path) as db:
        db.execute("DELETE FROM drafts WHERE url = ? AND status IN ('pending', 'failed')", (outcome.url,))
        db.execute(
            """INSERT INTO drafts (url, created_at, verdict_reason, status, subject, body, fact, failure)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (outcome.url, datetime.now().isoformat(timespec="seconds"), outcome.verdict_reason,
             status, subject, body, fact, outcome.failure or None),
        )
