"""Finds Tech Signals by code: which tools a Store uses, proved by a snippet of its page source.

Decision 1: checkable facts are found by code, never by the AI. Same page in, same Signals out.
"""

import re
from functools import cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from storescout.fetch import Page

FINGERPRINTS_PATH = Path(__file__).resolve().parent / "fingerprints.yaml"
SNIPPET_CHARS = 60  # Characters kept on each side of a match.

Category = Literal["platform", "support", "reviews"]


class Fingerprint(BaseModel):
    tool: str
    category: Category
    patterns: list[str]


class Evidence(BaseModel):
    """The page a Signal came from and the exact text that proves it."""

    url: str
    snippet: str


class TechSignal(BaseModel):
    tool: str
    category: Category
    evidence: Evidence


@cache  # Read the file once per run, not once per Store.
def load_fingerprints(path: Path = FINGERPRINTS_PATH) -> list[Fingerprint]:
    return [Fingerprint(**entry) for entry in yaml.safe_load(path.read_text(encoding="utf-8"))]


def find_tech_signals(page: Page, fingerprints: list[Fingerprint]) -> list[TechSignal]:
    """One Signal per tool found; the first matching pattern supplies the Evidence."""
    signals = []
    for fingerprint in fingerprints:
        for pattern in fingerprint.patterns:
            match = re.search(re.escape(pattern), page.html, re.IGNORECASE)
            if match is None:
                continue
            start = max(0, match.start() - SNIPPET_CHARS)
            end = match.end() + SNIPPET_CHARS
            snippet = " ".join(page.html[start:end].split())  # Original case, whitespace tidied.
            signals.append(
                TechSignal(
                    tool=fingerprint.tool,
                    category=fingerprint.category,
                    evidence=Evidence(url=page.url, snippet=snippet),
                )
            )
            break
    return signals
