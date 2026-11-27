"""Tests for the "judge one Store" seam. Saved pages are served by a fake web server
(httpx.MockTransport), so these tests never touch the network."""

from collections.abc import Callable
from pathlib import Path

import httpx

from storescout.fetch import Fetcher
from storescout.judge import Verdict, judge_store, load_seller

PAGES = Path(__file__).parent / "pages"
SELLER = load_seller(Path(__file__).parent.parent / "sellers" / "ai_support.yaml")
ALLOW_ALL = "User-agent: *\nDisallow: /checkout\n"


def fake_web(site: dict[str, str], requested: list[str]) -> httpx.Client:
    """A fake web server: answers each path from `site`, 404 for anything else."""

    def handle(request: httpx.Request) -> httpx.Response:
        requested.append(request.url.path)
        if request.url.path in site:
            return httpx.Response(200, text=site[request.url.path])
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handle))


def make_fetcher(tmp_path: Path, site: dict[str, str], requested: list[str]) -> Fetcher:
    no_wait: Callable[[float], None] = lambda seconds: None
    return Fetcher(cache_dir=tmp_path / "pages", client=fake_web(site, requested), sleep=no_wait)


def test_a_store_with_a_gorgias_script_already_has_a_support_tool_so_skip(tmp_path: Path) -> None:
    site = {"/robots.txt": ALLOW_ALL, "/": (PAGES / "gorgias_store.html").read_text()}
    fetcher = make_fetcher(tmp_path, site, requested=[])

    result = judge_store("https://candles.example", SELLER, fetcher)

    shopify = next(a for a in result.answers if a.line_id == "on_shopify")
    assert shopify.value == "Yes"  # So the Skip below comes from Gorgias, not a missed platform.
    support = next(a for a in result.answers if a.line_id == "no_support_tool")
    assert support.value == "No"
    assert "gorgias.chat" in support.evidence[0].snippet
    assert support.evidence[0].url == "https://candles.example/"
    assert result.verdict == Verdict.SKIP


def test_a_store_that_disallows_us_in_robots_txt_is_skipped_and_counted(tmp_path: Path) -> None:
    blocks_us = "User-agent: StoreScout\nDisallow: /\n"
    requested: list[str] = []
    blocked_site = {"/robots.txt": blocks_us, "/": (PAGES / "gorgias_store.html").read_text()}
    open_site = {"/robots.txt": ALLOW_ALL, "/": (PAGES / "gorgias_store.html").read_text()}

    blocked = judge_store("https://private.example", SELLER, make_fetcher(tmp_path, blocked_site, requested))
    judged = judge_store("https://candles.example", SELLER, make_fetcher(tmp_path, open_site, []))

    assert blocked.blocked_by_robots is True
    assert blocked.verdict is None
    assert blocked.answers == []
    assert requested == ["/robots.txt"]  # The home page was never downloaded.
    assert sum(result.blocked_by_robots for result in [blocked, judged]) == 1


def test_a_redirect_to_a_host_that_disallows_us_is_also_skipped(tmp_path: Path) -> None:
    requested: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requested.append(f"{request.url.host}{request.url.path}")
        if request.url.host == "brand.example":
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text=ALLOW_ALL)
            return httpx.Response(301, headers={"location": "https://www.brand.example/"})
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: StoreScout\nDisallow: /\n")
        return httpx.Response(200, text=(PAGES / "gorgias_store.html").read_text())

    client = httpx.Client(transport=httpx.MockTransport(handle))
    fetcher = Fetcher(cache_dir=tmp_path / "pages", client=client, sleep=lambda seconds: None)

    result = judge_store("https://brand.example", SELLER, fetcher)

    assert result.blocked_by_robots is True
    assert "www.brand.example/" not in requested  # The redirected-to page was never downloaded.


def test_okendo_referrals_alone_is_not_a_reviews_app(tmp_path: Path) -> None:
    # Okendo's referrals script shares an address with its reviews app (found on a real Store).
    referrals = '<script src="https://cdn-static.okendo.io/referrals/js/referrals-api.js"></script>'
    page = (PAGES / "gorgias_store.html").read_text().replace("</head>", referrals + "\n</head>")
    fetcher = make_fetcher(tmp_path, {"/robots.txt": ALLOW_ALL, "/": page}, requested=[])

    result = judge_store("https://coffee.example", SELLER, fetcher)

    reviews = next(a for a in result.answers if a.line_id == "has_reviews_app")
    assert reviews.value == "No"
