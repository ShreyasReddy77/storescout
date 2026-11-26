"""The polite fetcher: the only code in StoreScout that downloads Store pages.

Rules (see SOURCES.md): read robots.txt first and obey it, say honestly who we are, wait between
requests to the same Store, and save every page to disk so a re-run never downloads it again.
"""

import hashlib
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel

USER_AGENT = "StoreScout/0.1 (research project; +https://github.com/ShreyasReddy77/storescout)"
DELAY_SECONDS = 2.0
MAX_REDIRECTS = 5
DEFAULT_CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "pages"


class Page(BaseModel):
    """One fetched page. `html` is the raw source (where tool scripts show up); `text` is what a
    person would read (what the AI reader and the quote check will use)."""

    url: str
    html: str
    text: str


class EarlierFetchError(httpx.HTTPError):
    """This page failed in an earlier run; the message is that run's error."""


class Fetcher:
    def __init__(
        self,
        cache_dir: Path = DEFAULT_CACHE_DIR,
        client: httpx.Client | None = None,
        delay_seconds: float = DELAY_SECONDS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cache_dir = cache_dir
        # Redirects are followed by hand in fetch(), so every hop is checked against robots.txt.
        self.client = client or httpx.Client(timeout=20.0)
        self.client.headers["User-Agent"] = USER_AGENT
        self.delay_seconds = delay_seconds
        self.sleep = sleep
        self.robots: dict[str, RobotFileParser] = {}
        self.last_request: dict[str, float] = {}

    def allowed(self, url: str) -> bool:
        """Does this Store's robots.txt let StoreScout fetch this URL?"""
        host = urlsplit(url).netloc
        if host not in self.robots:
            self.robots[host] = self._read_robots(url)
        return self.robots[host].can_fetch(USER_AGENT, url)

    def fetch(self, url: str) -> Page | None:
        """The page, from the disk cache if we have it. None if robots.txt disallows us, on the
        Store's own host or on any host it redirects to. Page.url is where the page really is.

        A failed download is remembered on disk too, so a re-run does not hit a dead site again.
        To retry it, delete its folder in data/pages/."""
        error_path = self._cache_path(url).with_suffix(".error")
        if error_path.exists():
            raise EarlierFetchError(error_path.read_text(encoding="utf-8"))
        try:
            return self._fetch(url)
        except httpx.HTTPError as error:
            error_path.parent.mkdir(parents=True, exist_ok=True)
            error_path.write_text(f"{type(error).__name__}: {error}", encoding="utf-8")
            raise

    def _fetch(self, url: str) -> Page | None:
        if not self.allowed(url):
            return None
        html_path = self._cache_path(url)
        if html_path.exists():
            return Page(
                url=html_path.with_suffix(".url").read_text(encoding="utf-8"),
                html=html_path.read_text(encoding="utf-8"),
                text=html_path.with_suffix(".txt").read_text(encoding="utf-8"),
            )
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            if not self.allowed(current):
                return None
            response = self._get(current)
            if not response.is_redirect:
                break
            current = str(response.url.join(response.headers["location"]))
        else:
            raise httpx.TooManyRedirects(f"More than {MAX_REDIRECTS} redirects from {url}")
        response.raise_for_status()
        page = Page(url=current, html=response.text, text=clean_text(response.text))
        html_path.parent.mkdir(parents=True, exist_ok=True)
        # The .html is written last: if it exists, the other two are complete.
        html_path.with_suffix(".url").write_text(page.url, encoding="utf-8")
        html_path.with_suffix(".txt").write_text(page.text, encoding="utf-8")
        html_path.write_text(page.html, encoding="utf-8")
        return page

    def _read_robots(self, url: str) -> RobotFileParser:
        """robots.txt is saved on disk like any page, so a re-run never downloads it again."""
        parts = urlsplit(url)
        saved = self.cache_dir / parts.netloc / "robots.txt"
        if not saved.exists():
            response = self._get(f"{parts.scheme}://{parts.netloc}/robots.txt", follow_redirects=True)
            # Same rules as Python's own robots reader, plus: a server error means "stay away".
            if response.status_code in (401, 403) or response.status_code >= 500:
                rules = "User-agent: *\nDisallow: /\n"
            elif response.status_code >= 400:
                rules = ""  # No robots.txt means no rules.
            else:
                rules = response.text
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(rules, encoding="utf-8")
        robots = RobotFileParser()
        robots.parse(saved.read_text(encoding="utf-8").splitlines())
        return robots

    def _get(self, url: str, follow_redirects: bool = False) -> httpx.Response:
        """Every download goes through here, so the delay applies to robots.txt too."""
        host = urlsplit(url).netloc
        if host in self.last_request:
            waited = time.monotonic() - self.last_request[host]
            if waited < self.delay_seconds:
                self.sleep(self.delay_seconds - waited)
        try:
            return self.client.get(url, follow_redirects=follow_redirects)
        finally:
            self.last_request[host] = time.monotonic()

    def _cache_path(self, url: str) -> Path:
        host = urlsplit(url).netloc
        name = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        return self.cache_dir / host / f"{name}.html"


def clean_text(html: str) -> str:
    """The words a visitor sees: scripts, styles and tags removed, one line per block."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    lines = (line.strip() for line in soup.get_text("\n").splitlines())
    return "\n".join(line for line in lines if line)
