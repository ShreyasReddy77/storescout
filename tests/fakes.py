"""Fakes shared by the tests: a scripted model and a fake web server serving saved pages."""

import json
from pathlib import Path

import httpx

from storescout.fetch import Fetcher
from storescout.llm import Messages

PAGES = Path(__file__).parent / "pages"
ALLOW_ALL = "User-agent: *\nDisallow: /checkout\n"

OLIVE_SITE = {
    "/robots.txt": ALLOW_ALL,
    "/": (PAGES / "olive_store.html").read_text(encoding="utf-8"),
    "/pages/faq": (PAGES / "olive_faq.html").read_text(encoding="utf-8"),
}


class FakeModel:
    """Gives its scripted replies in order and keeps every request it was sent."""

    def __init__(self, replies: list[dict[str, object]]) -> None:
        self.replies = [json.dumps(reply) for reply in replies]
        self.requests: list[Messages] = []

    def __call__(self, messages: Messages) -> str:
        self.requests.append(list(messages))  # A copy: the caller keeps adding to its list.
        return self.replies[len(self.requests) - 1]


def make_fetcher(tmp_path: Path, site: dict[str, str]) -> Fetcher:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path in site:
            return httpx.Response(200, text=site[request.url.path])
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handle))
    return Fetcher(cache_dir=tmp_path / "pages", client=client, sleep=lambda seconds: None)
