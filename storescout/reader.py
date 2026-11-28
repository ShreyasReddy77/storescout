"""The AI reader: a hand-written loop where the model reads a Store's pages and returns Read
Signals, each with the page URL and an exact quote. Code then checks every quote is really on
that page and drops the ones that are not (Made-up claims).

Decision 1: the AI only reads; code checks. A Read Signal whose quote is not on its page is never used.

The loop, one model call per step (at most MAX_EXTRA_PAGES + 1 calls):
  1. Show the model the home page text and its same-site links.
  2. It replies in JSON: {"action": "open", "url": ...} or {"action": "finish", "signals": [...]}.
  3. "open": fetch that page (same site only, robots.txt obeyed, disk cache) and show it. Repeat.
  4. "finish": check every quote, keep or drop, stop.
"""

import json
from collections.abc import Callable
from typing import Literal
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, ValidationError

from storescout.fetch import Fetcher, Page
from storescout.llm import Messages, complete

MODEL = "gemini-3.5-flash-lite"
MAX_EXTRA_PAGES = 3  # 100 Stores x 4 calls = 400, inside Gemini's 500 requests a day.
MAX_PAGE_CHARS = 8_000  # Page text shown to the model; long pages are cut to keep tokens down.
MAX_LINKS = 40

# Sends the conversation so far to a model and gives back its reply text. Tests pass a fake.
AskModel = Callable[[Messages], str]

SignalKind = Literal["sells", "support_load", "price_range", "catalogue_size"]

INSTRUCTIONS = """You read an online store's website for a sales researcher. Find facts on its \
pages, each proved by a quote copied word for word from the page text you are shown.

Reply with one JSON object and nothing else, either:
{"action": "open", "url": "<one link from the same site>"}
or
{"action": "finish", "signals": [{"kind": "...", "value": "...", "physical": true, "url": "...", \
"quote": "..."}]}

Kinds of signal:
- sells: what the site sells. physical is true if it sells physical products that ship to \
shoppers, false if it sells only software, services or digital goods.
- support_load: one sign of heavy customer-support load, such as a long FAQ, complex returns or \
exchanges, many products, custom orders or international shipping. One signal per sign. Quote \
the policy or text itself: a menu or link label alone (such as "FAQ" or "Store Locator") is not \
a sign.
- price_range: the prices seen, e.g. "$12 - $38".
- catalogue_size: how many products, e.g. "40+ products".
For kinds other than sells, physical is null.

Rules:
- quote is copied exactly from the page text, at most 200 characters. url is the page it is on.
- Leave out anything you cannot find. Never guess.
- You may open up to {max_pages} more pages of this site, one per reply. Open only links you \
were shown.
- Before you finish, open the FAQ, help, shipping or returns page if one is linked: that is \
where support load shows."""


class ReadSignal(BaseModel):
    kind: SignalKind
    value: str  # The model's short summary, e.g. "olive oil" or "30-day returns, unopened only".
    physical: bool | None = None  # Only for kind "sells".
    url: str
    quote: str


class OpenPage(BaseModel):
    action: Literal["open"]
    url: str


class Finish(BaseModel):
    action: Literal["finish"]
    signals: list[ReadSignal]


class AgentStep(BaseModel):
    """One step of the loop, for the trace panel: what the model asked and what happened."""

    number: int
    action: Literal["open", "finish", "bad reply", "out of steps"]
    url: str | None = None
    outcome: str


class ReadResult(BaseModel):
    kept: list[ReadSignal]
    dropped: list[ReadSignal]  # Made-up claims: the quote is not on the page it names.
    steps: list[AgentStep]


def ask_gemini(messages: Messages) -> str:
    return complete(MODEL, messages).text


def read_store(home: Page, fetcher: Fetcher, ask: AskModel) -> ReadResult:
    pages = {home.url: home}  # Every page the model was shown; quotes are checked against these.
    messages: Messages = [
        {"role": "system", "content": INSTRUCTIONS.replace("{max_pages}", str(MAX_EXTRA_PAGES))},
        {"role": "user", "content": show_page(home)},
    ]
    steps: list[AgentStep] = []
    for number in range(1, MAX_EXTRA_PAGES + 2):
        reply = ask(messages)
        messages.append({"role": "assistant", "content": reply})
        action = parse_reply(reply)

        if isinstance(action, Finish):
            kept: list[ReadSignal] = []
            dropped: list[ReadSignal] = []
            for signal in action.signals:
                (kept if quote_is_on_page(signal.url, signal.quote, pages) else dropped).append(signal)
            steps.append(AgentStep(number=number, action="finish", outcome=finish_outcome(kept, dropped)))
            return ReadResult(kept=kept, dropped=dropped, steps=steps)
        if number > MAX_EXTRA_PAGES:
            break  # The last call may only finish; no page is fetched for it.

        if action is None:
            steps.append(AgentStep(number=number, action="bad reply", outcome=f"Not valid JSON: {reply[:200]}"))
            feedback = "That reply was not one valid JSON object of the form described. Try again."
        else:
            outcome, feedback = open_page(action.url, home.url, fetcher, pages)
            steps.append(AgentStep(number=number, action="open", url=action.url, outcome=outcome))

        if number == MAX_EXTRA_PAGES:
            feedback += "\n\nNo more pages can be opened. Reply with finish now."
        messages.append({"role": "user", "content": feedback})

    steps.append(AgentStep(number=len(steps) + 1, action="out of steps",
                           outcome="The model did not finish within the step limit; nothing kept."))
    return ReadResult(kept=[], dropped=[], steps=steps)


def show_page(page: Page) -> str:
    links = same_site_links(page)
    return (
        f"Page: {page.url}\n\n{page.text[:MAX_PAGE_CHARS]}\n\n"
        "Links on this page (same site):\n" + ("\n".join(links) or "(none)")
    )


def same_site_links(page: Page) -> list[str]:
    host = urlsplit(page.url).netloc
    links: list[str] = []
    for tag in BeautifulSoup(page.html, "html.parser").find_all("a", href=True):
        url = urljoin(page.url, str(tag["href"])).split("#")[0]
        if urlsplit(url).netloc == host and url not in links:
            links.append(url)
    return links[:MAX_LINKS]


def find_json(reply: str) -> dict[str, object] | None:
    """The JSON object in a model's reply, or None if there is none. Models often wrap JSON in ```
    fences, so everything outside the outermost braces is ignored. draft.py uses it too."""
    start, end = reply.find("{"), reply.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        data = json.loads(reply[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_reply(reply: str) -> OpenPage | Finish | None:
    data = find_json(reply)
    if data is None:
        return None
    try:
        if data.get("action") == "finish":
            return Finish.model_validate(data)
        return OpenPage.model_validate(data)
    except ValidationError:
        return None


def open_page(url: str, home_url: str, fetcher: Fetcher, pages: dict[str, Page]) -> tuple[str, str]:
    """Fetch a page the model asked for. Gives (outcome for the log, message for the model)."""
    url = urljoin(home_url, url)
    if urlsplit(url).netloc != urlsplit(home_url).netloc:
        return "Refused: not on the Store's own site.", "That page is not on this site. Pick a link from this site."
    try:
        page = fetcher.fetch(url)
    except httpx.HTTPError as error:
        return f"Fetch failed: {type(error).__name__}", "That page could not be opened."
    if page is None:
        return "Blocked by robots.txt.", "That page is not allowed for us. Pick another."
    pages[url] = page
    pages[page.url] = page  # Where it really is, if it redirected; the model may cite either.
    return f"Fetched {len(page.text)} characters.", show_page(page)


def normalise(text: str) -> str:
    """Collapse all whitespace to single spaces and ignore upper/lower case."""
    return " ".join(text.split()).casefold()


def quote_is_on_page(page_url: str, quote: str, pages: dict[str, Page]) -> bool:
    """The Evidence check: the quote must appear in the text of the page it names, which must be a
    page the model was shown. A trailing slash on the URL does not matter. The Answer-key judge
    uses it too."""
    page = next((p for url, p in pages.items() if url.rstrip("/") == page_url.rstrip("/")), None)
    quote = normalise(quote)
    return page is not None and quote != "" and quote in normalise(page.text)


def finish_outcome(kept: list[ReadSignal], dropped: list[ReadSignal]) -> str:
    lines = [f"Kept {len(kept)}, dropped {len(dropped)}."]
    lines += [f"kept {s.kind}: {s.quote!r} ({s.url})" for s in kept]
    lines += [f"dropped {s.kind}: {s.quote!r} not found on {s.url}" for s in dropped]
    return "\n".join(lines)
