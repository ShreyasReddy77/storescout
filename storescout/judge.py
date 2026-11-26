"""Judge one Store: fetch its home page, find Tech Signals, answer the Seller's Checklist and
give a Verdict. Code only for now; lines that need reading answer Can't tell until slice 3.

Run it:  uv run python -m storescout.judge https://some-store.com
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
from storescout.signals import (
    Category,
    Evidence,
    TechSignal,
    find_tech_signals,
    load_fingerprints,
)

DEFAULT_SELLER_PATH = Path(__file__).resolve().parent.parent / "sellers" / "ai_support.yaml"

AnswerValue = Literal["Yes", "No", "Can't tell"]


class Verdict(StrEnum):
    CONTACT = "Contact"
    MAYBE = "Maybe"
    SKIP = "Skip"


class ChecklistLine(BaseModel):
    id: str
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
    blocked_by_robots: bool = False
    error: str | None = None
    signals: list[TechSignal] = []
    answers: list[Answer] = []


def load_seller(path: Path = DEFAULT_SELLER_PATH) -> Seller:
    return Seller(**yaml.safe_load(path.read_text(encoding="utf-8")))


def judge_store(url: str, seller: Seller, fetcher: Fetcher) -> StoreResult:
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
    answers = [answer_line(line, signals, page.url) for line in seller.checklist]
    return StoreResult(
        url=home,
        verdict=decide(seller.checklist, answers),
        signals=signals,
        answers=answers,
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


def answer_line(line: ChecklistLine, signals: list[TechSignal], checked_url: str) -> Answer:
    def answer(value: AnswerValue, found: list[TechSignal], note: str) -> Answer:
        evidence = [signal.evidence for signal in found]
        return Answer(line_id=line.id, question=line.question, value=value, evidence=evidence,
                      note=note)

    if line.check == "read":
        return answer("Can't tell", [], "Needs reading the page; the AI reader comes in slice 3.")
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


def decide(checklist: list[ChecklistLine], answers: list[Answer]) -> Verdict:
    """A Deal-breaker No gives Skip; all important lines Yes gives Contact; otherwise Maybe."""
    lines = {line.id: line for line in checklist}
    if any(a.value == "No" and lines[a.line_id].deal_breaker for a in answers):
        return Verdict.SKIP
    if all(a.value == "Yes" for a in answers if lines[a.line_id].important):
        return Verdict.CONTACT
    return Verdict.MAYBE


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
    lines += ["", f"Verdict: {result.verdict}"]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Judge one Store for a Seller, code only.")
    parser.add_argument("url", help="The Store's address, e.g. https://some-store.com")
    parser.add_argument("--seller", type=Path, default=DEFAULT_SELLER_PATH)
    args = parser.parse_args()
    print(format_result(judge_store(args.url, load_seller(args.seller), Fetcher())))


if __name__ == "__main__":
    main()
