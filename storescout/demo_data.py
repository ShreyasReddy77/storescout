"""The shape of the demo file: everything the demo app shows for one saved run, and nothing else.

export.py writes it from the private database; demo.py reads it. This file imports only pydantic,
so the hosted demo needs no Playwright, no API keys and no database.
"""

from typing import Literal

from pydantic import BaseModel


class DemoEvidence(BaseModel):
    url: str  # The page the quote is on.
    quote: str
    from_source: bool  # True: a piece of the page's HTML (a Tech Signal). False: page text.


class DemoLine(BaseModel):
    """One Checklist line's Answer for this Store."""

    question: str
    label: str
    important: bool
    deal_breaker: bool
    value: Literal["Yes", "No", "Can't tell"]
    note: str
    evidence: list[DemoEvidence]


class DemoStep(BaseModel):
    """One step of the AI reader: a page it opened, or how it finished."""

    action: Literal["open", "finish", "bad reply", "out of steps"]
    page_url: str | None
    outcome: str


class DemoQuote(BaseModel):
    """A Read Signal and whether its quote passed the Evidence check (kept False: a Made-up claim)."""

    kind: str
    page_url: str
    quote: str
    kept: bool


class DemoDraft(BaseModel):
    """The AI's original Draft (never the human's edit), with its review status."""

    status: Literal["pending", "approved", "rejected", "failed"]  # failed: no Draft, see `failure`.
    subject: str | None
    body: str | None
    fact: str | None
    failure: str | None


class DemoStore(BaseModel):
    name: str
    url: str
    category: str
    verdict: Literal["Contact", "Maybe", "Skip"] | None  # None: not judged (`not_judged` says why).
    reason: str
    not_judged: str | None
    lines: list[DemoLine]
    steps: list[DemoStep]
    quotes: list[DemoQuote]
    draft: DemoDraft | None


class DemoRun(BaseModel):
    run_id: str
    seller: str
    product: str
    stores: list[DemoStore]


Approach = Literal["ai-only", "no-check", "full"]  # In table order; names in APPROACH_NAMES.


class ComparisonRow(BaseModel):
    """One row of the comparison table: one Approach on one model, scored against the Answer key.
    compare.py works it out; the demo app and the README show it."""

    approach: Approach
    model: str
    stores: int  # Stores in the Answer key.
    done: int  # Stores this Approach has a saved result for (fewer while a run is unfinished).
    judged: int  # Stores it gave a Verdict; done - judged were blocked or failed.
    correct: int  # Verdicts equal to the Answer key's; a Store not judged is never correct.
    same_stores: int  # Stores every Approach on this model judged (a like-for-like count).
    same_stores_correct: int  # Correct Verdicts on those Stores only.
    claims: int  # Claims with a quote, or that needed one.
    made_up: int  # Claims whose quote is not on the page they name.
    made_up_kept: int  # Made-up claims the Approach still used (full drops them all).
    wrong_tool_lines: int  # Tool lines (Shopify, support tool, reviews app) unlike the key's.
    tool_lines: int  # Tool lines compared: judged Stores x tool lines.
    non_shops_skip: int
    non_shops: int
    calls_per_store: float  # Model calls, per Store saved.
    tokens_per_store: float  # Input + output tokens, per Store saved.
    cost_per_store: float  # US dollars, per Store saved.
    seconds_per_store: float | None  # Time to judge one Store, over Stores whose time was measured.


class Comparison(BaseModel):
    """The comparison file, demo/comparison.json."""

    scored_at: str
    rows: list[ComparisonRow]
    judge_agreed: int  # Spot checks where Shreyas agreed with the Answer-key judge.
    spot_checks: int
    notes: list[str]  # How each column was measured, shown under the table.


APPROACH_NAMES: dict[Approach, str] = {
    "ai-only": "AI does everything",
    "no-check": "StoreScout without the Evidence check",
    "full": "StoreScout (full)",
}
