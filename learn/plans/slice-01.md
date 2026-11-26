# Slice 1 - Judge one Store, code only

## What this slice builds

One command: `uv run python -m storescout.judge https://some-store.com` prints the Checklist
(Yes / No / Can't tell, each with Evidence) and a Verdict. No AI yet.

| File | Job |
|---|---|
| `fetch.py` | Polite fetcher: checks `robots.txt`, honest user agent, 2 s delay, saves each page to disk (raw source + clean text) |
| `fingerprints.yaml` | About 20 tools (platform, chat/helpdesk, reviews) and the text pattern that gives each away, e.g. `gorgias.chat` |
| `signals.py` | Finds Tech Signals: searches the page source for each pattern, keeps the matched snippet as Evidence |
| `sellers/ai_support.yaml` | The Seller: product description, Checklist lines, which lines are Deal-breakers |
| `judge.py` | Answers each line from the Signals, applies the Verdict rule, prints the result |

Lines that need reading ("sells physical goods?", "signs of heavy support load?") answer
**Can't tell** for now, so a real Store can reach Skip or Maybe but not Contact until slice 3.

## Why it is needed

It is the skeleton every later slice hangs on. Slice 3 adds the AI reader into the "Can't tell"
gaps; slice 7 runs this same path on 50 Stores. And it proves decision 1: the checkable facts
(platform, installed tools) are found by code, for free, the same way every time.

## How data moves

```mermaid
flowchart LR
    A[Store URL] --> B{robots.txt allows us?}
    B -- no --> X[Skipped, counted]
    B -- yes --> C[fetch.py: page source + clean text, saved to disk]
    C --> D[signals.py + fingerprints.yaml]
    D --> E[Tech Signals with Evidence snippets]
    E --> F[judge.py + Seller config]
    F --> G[Answers per Checklist line]
    G --> H[Verdict rule: Contact / Maybe / Skip]
```

**Verdict rule:** any Deal-breaker answered No gives Skip; every important line Yes gives Contact;
anything else gives Maybe.

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| Fetching | `httpx` | Clean timeouts and redirects, one small package | One more package | **Yes** |
| | `urllib` (built in) | No package | Clumsy errors and redirects | No |
| | Headless browser (Playwright) | Sees scripts added after load | Heavy, slow; not needed: Shopify tools mostly appear in the raw source | No (revisit if tests show misses) |
| robots.txt | `urllib.robotparser` (built in) | Standard, no package | None for our use | **Yes** |
| Page to clean text | BeautifulSoup | Well known, forgiving with messy HTML | Slower (irrelevant at 100 Stores) | **Yes** |
| | Regex to strip tags | No package | Breaks on scripts and comments | No |
| Fingerprints and Seller | YAML files | Readable, editable without touching code; a 2nd Seller is just a new file | Needs `pyyaml` | **Yes** |
| | Python dicts in code | No package | Changing a Seller means editing code | No |
| Page cache | Files on disk (`data/pages/`) | Easy to open and inspect; saved pages double as test inputs | Many small files | **Yes** |
| | SQLite (like the AI cache) | One file | Harder to eyeball a page | No |

## Tests (the "judge one Store" seam, saved pages, no network)

1. A saved page containing a Gorgias script gives "already has a support tool", so **Skip**.
2. A Store whose `robots.txt` disallows us is **skipped and counted**, and no page is fetched.

## What Shreyas does

Nothing to set up. You'll pick one real Store URL to try at the end.
