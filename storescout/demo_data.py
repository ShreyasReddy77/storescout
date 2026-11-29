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
