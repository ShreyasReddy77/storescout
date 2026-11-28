"""Judge one Store: fetch its home page, find Tech Signals, answer the Seller's Checklist and
give a Verdict with a one-line reason. With the AI reader on, Read Signals answer the lines that
need reading; with it off (or when it finds nothing), those lines answer Can't tell.

Run it:  uv run python -m storescout.judge https://some-store.com          (code only, free)
         uv run python -m storescout.judge https://some-store.com --read   (AI reader, Gemini)
         uv run python -m storescout.judge https://some-store.com --read --draft
             (plus a Draft for a Contact Store, saved for the review screen; nothing is sent)
"""

import argparse
from enum import StrEnum
from pathlib import Path
from typing import Literal, get_args
from urllib.parse import urlsplit

import httpx
import yaml
from pydantic import BaseModel, model_validator

from storescout.fetch import EarlierFetchError, Fetcher
from storescout.reader import AgentStep, AskModel, ReadResult, ReadSignal, ask_gemini, read_store
from storescout.signals import (
    Category,
    Evidence,
    TechSignal,
    find_tech_signals,
    load_fingerprints,
)

DEFAULT_SELLER_PATH = Path(__file__).resolve().parent.parent / "sellers" / "ai_support.yaml"

AnswerValue = Literal["Yes", "No", "Can't tell"]
ReadTarget = Literal["sells", "support_load"]  # The Read Signal kinds a `read` line can use.


class Verdict(StrEnum):
    CONTACT = "Contact"
    MAYBE = "Maybe"
    SKIP = "Skip"


class ChecklistLine(BaseModel):
    id: str
    label: str  # A few words for the one-line reason, e.g. "on Shopify".
    question: str
    check: Literal["uses_tool", "no_tool_in_category", "uses_category", "read"]
    target: str | None = None  # A tool name or a category, depending on `check`.
    important: bool = False
    deal_breaker: bool = False


class Seller(BaseModel):
    name: str
    product: str
    checklist: list[ChecklistLine]

    @model_validator(mode="after")
    def check_lines(self) -> "Seller":
        """Catch typos when the file is loaded: a misspelt target would never match anything
        and silently answer every Store the same way."""
        ids = [line.id for line in self.checklist]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Checklist line ids must be unique: {ids}")
        if not any(line.important for line in self.checklist):
            raise ValueError("At least one Checklist line must be important, or every Store is Contact")
        tools = {fingerprint.tool for fingerprint in load_fingerprints()}
        categories = get_args(Category)
        for line in self.checklist:
            if line.check == "uses_tool" and line.target not in tools:
                raise ValueError(f"{line.id}: {line.target!r} is not a tool in fingerprints.yaml")
            if line.check in ("no_tool_in_category", "uses_category") and line.target not in categories:
                raise ValueError(f"{line.id}: {line.target!r} is not one of {categories}")
            if line.check == "read" and line.target not in get_args(ReadTarget):
                raise ValueError(f"{line.id}: {line.target!r} is not one of {get_args(ReadTarget)}")
        return self


class Answer(BaseModel):
    line_id: str
    question: str
    value: AnswerValue
    evidence: list[Evidence]
    note: str  # Why, in plain words; also explains an answer that rests on something not found.


class StoreResult(BaseModel):
    url: str
    verdict: Verdict | None  # None when the Store was not judged (blocked or the fetch failed).
    reason: str = ""  # One line, built by code from the lines that decided the Verdict.
    blocked_by_robots: bool = False
    error: str | None = None
    signals: list[TechSignal] = []
    answers: list[Answer] = []
    read_signals: list[ReadSignal] = []  # Kept: their quotes were found on their pages.
    dropped: list[ReadSignal] = []  # Made-up claims, dropped by the Evidence check.
    steps: list[AgentStep] = []  # The AI reader's steps, for the trace panel.

    @property
    def made_up(self) -> int:
        return len(self.dropped)


def load_seller(path: Path = DEFAULT_SELLER_PATH) -> Seller:
    return Seller(**yaml.safe_load(path.read_text(encoding="utf-8")))


def judge_store(url: str, seller: Seller, fetcher: Fetcher, ask: AskModel | None = None) -> StoreResult:
    """`ask` is the model for the AI reader; None means code only (no model calls)."""
    home = home_url(url)
    try:
        page = fetcher.fetch(home)
    except EarlierFetchError as error:  # Already holds the earlier run's error text.
        return StoreResult(url=home, verdict=None, error=str(error))
    except httpx.HTTPError as error:  # Site down, domain gone, 404 home page, timeout...
        return StoreResult(url=home, verdict=None, error=f"{type(error).__name__}: {error}")
    if page is None:
        return StoreResult(url=home, verdict=None, blocked_by_robots=True)
    signals = find_tech_signals(page, load_fingerprints())
    read = read_store(page, fetcher, ask) if ask else None
    answers: list[Answer] = []
    for line in seller.checklist:
        if line.check == "read":
            answers.append(answer_read_line(line, read))
        else:
            answers.append(answer_line(line, signals, page.url))
    verdict = decide(seller.checklist, answers)
    return StoreResult(
        url=home,
        verdict=verdict,
        reason=reason(verdict, seller.checklist, answers),
        signals=signals,
        answers=answers,
        read_signals=read.kept if read else [],
        dropped=read.dropped if read else [],
        steps=read.steps if read else [],
    )


def home_url(url: str) -> str:
    """'candles.example' or 'https://candles.example/shop' -> 'https://candles.example/'."""
    url = url.strip()
    if url.startswith("//"):
        url = "https:" + url
    elif "://" not in url:
        url = "https://" + url
    parts = urlsplit(url)
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}/"


def make_answer(line: ChecklistLine, value: AnswerValue, evidence: list[Evidence], note: str) -> Answer:
    return Answer(line_id=line.id, question=line.question, value=value, evidence=evidence, note=note)


def answer_line(line: ChecklistLine, signals: list[TechSignal], checked_url: str) -> Answer:
    def answer(value: AnswerValue, found: list[TechSignal], note: str) -> Answer:
        return make_answer(line, value, [signal.evidence for signal in found], note)

    if line.check == "uses_tool":
        found = [s for s in signals if s.tool == line.target]
    else:
        found = [s for s in signals if s.category == line.target]
    names = ", ".join(s.tool for s in found)

    if line.check == "no_tool_in_category":
        if found:
            return answer("No", found, f"Found {names}.")
        return answer("Yes", [], f"No {line.target} tool found in the source of {checked_url}.")
    if found:
        return answer("Yes", found, f"Found {names}.")
    return answer("No", [], f"No sign of {line.target} in the source of {checked_url}.")


def answer_read_line(line: ChecklistLine, read: ReadResult | None) -> Answer:
    """Answer a line from kept Read Signals (`read` is None when the AI reader was off). Nothing
    found is Can't tell, never No: missing is not the same as absent."""

    def answer(value: AnswerValue, found: list[ReadSignal], note: str) -> Answer:
        return make_answer(line, value, [Evidence(url=s.url, snippet=s.quote) for s in found], note)

    if read is None:
        return answer("Can't tell", [], "Needs reading the pages; run with the AI reader on.")
    found = [s for s in read.kept if s.kind == line.target]
    if line.target == "sells":
        physical = [s for s in found if s.physical]
        if physical:
            return answer("Yes", physical, f"Sells {physical[0].value}.")
        not_physical = [s for s in found if s.physical is False]
        if not_physical:
            return answer("No", not_physical, f"Not a shop: sells {not_physical[0].value}.")
    elif found:
        return answer("Yes", found, "; ".join(s.value for s in found) + ".")
    return answer("Can't tell", [], "The AI reader found no quoted Evidence for this.")


def decide(checklist: list[ChecklistLine], answers: list[Answer]) -> Verdict:
    """A Deal-breaker No gives Skip; all important lines Yes gives Contact; otherwise Maybe."""
    lines = {line.id: line for line in checklist}
    if any(a.value == "No" and lines[a.line_id].deal_breaker for a in answers):
        return Verdict.SKIP
    if all(a.value == "Yes" for a in answers if lines[a.line_id].important):
        return Verdict.CONTACT
    return Verdict.MAYBE


def reason(verdict: Verdict, checklist: list[ChecklistLine], answers: list[Answer]) -> str:
    """One line from the lines that decided the Verdict. Built by code, so it cannot make
    anything up (decision B1)."""
    lines = {line.id: line for line in checklist}
    if verdict == Verdict.SKIP:
        breakers = [a for a in answers if a.value == "No" and lines[a.line_id].deal_breaker]
        return "Skip: " + " ".join(a.note for a in breakers)
    important = [a for a in answers if lines[a.line_id].important]
    if verdict == Verdict.CONTACT:
        return "Contact: " + ", ".join(lines[a.line_id].label for a in important) + "."
    open_lines = [f"{lines[a.line_id].label} ({a.value})" for a in important if a.value != "Yes"]
    return "Maybe: " + ", ".join(open_lines) + "."


def format_result(result: StoreResult) -> str:
    if result.blocked_by_robots:
        return f"{result.url}\nNot judged: its robots.txt disallows StoreScout (skipped and counted)."
    if result.error:
        return f"{result.url}\nNot judged: the page could not be fetched ({result.error})."
    lines = [result.url, ""]
    for answer in result.answers:
        lines.append(f"[{answer.value}] {answer.question}")
        lines.append(f"    {answer.note}")
        for evidence in answer.evidence:
            lines.append(f"    Evidence ({evidence.url}): {evidence.snippet}")
    if result.steps:
        lines += ["", f"AI reader steps (Made-up claims dropped: {result.made_up}):"]
        for step in result.steps:
            target = f" {step.url}" if step.url else ""
            lines.append(f"  {step.number}. {step.action}{target}")
            lines += [f"     {line}" for line in step.outcome.splitlines()]
    lines += ["", f"Verdict: {result.verdict}", result.reason]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge one Store for a Seller.")
    parser.add_argument("url", help="The Store's address, e.g. https://some-store.com")
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    parser.add_argument("--read", action="store_true", help="Use the AI reader (Gemini, cached)")
    parser.add_argument("--draft", action="store_true", help="Write a Draft if the Verdict is Contact")
    args = parser.parse_args()
    if args.draft and not args.read:
        parser.error("--draft needs --read: without the reader no Store can be Contact.")
    ask = ask_gemini if args.read else None
    seller = load_seller(args.seller)
    result = judge_store(args.url, seller, Fetcher(), ask)
    print(format_result(result))
    if args.draft and ask:
        print_draft(result, seller, ask)


def print_draft(result: StoreResult, seller: Seller, ask: AskModel) -> None:
    from storescout.draft import save_draft, write_draft  # Here, not at the top: draft.py imports this file.

    outcome = write_draft(result, seller, ask)
    print()
    if outcome is None:
        print("No Draft: only Contact Stores get one.")
        return
    save_draft(outcome)
    if outcome.draft is None:
        print(f"No Draft: it failed the checks twice ({outcome.failure}) Reason saved.")
        return
    print(f"Draft (saved for review; nothing is sent)\nFact used: {outcome.draft.fact}")
    print(f"Subject: {outcome.draft.subject}\n\n{outcome.draft.body}")


if __name__ == "__main__":
    main()
