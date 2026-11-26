# Slice 2 - Store list and batch run

## What this slice builds

Slice 1 judges **one** Store. Slice 2 judges **all ~100** with one command and saves the results
in a database you can query with SQL.

`uv run python -m storescout.batch stores.csv`

| File | Job |
|---|---|
| `stores.csv` | The Store list: `name, url, category, source`. ~85 Shopify-type Stores (apparel, beauty, home, food), ~10 AI/tech-gadget Stores, 5 Non-shops (AI software companies). Company names and public URLs only |
| `SOURCES.md` | Which public page each Store came from (filled in, one line per source) |
| `storescout/batch.py` | Reads the list, calls `judge_store()` for each Store one at a time, saves to SQLite, prints the summary |
| `data/storescout.db` | The results (stays local, already in `.gitignore`) |

**Summary printed at the end** (example shape, real numbers come from the run):
```
Judged 93 of 100   Contact 0   Maybe 41   Skip 52
Blocked by robots.txt: 4   Fetch failed: 3
Tools found: Shopify 80, Judge.me 22, Gorgias 15, ...
```
Contact stays 0 until slice 3: the reading lines still answer Can't tell.

## Why it is needed

Slice 5 (full AI run) and slice 7 (the comparison) both run over this list, and the comparison
numbers are SQL queries over these tables. It also gives us the first real counts: how many Stores
block us, how many sites are down, how often each tool appears.

**Extra job (from `NOTES.md`):** five reviews clues were tightened in slice 1 but never checked on
real Stores. After the run, I'll show you every reviews-app Evidence snippet so we can check each
one really is the tool's script, not an ordinary link.

## How data moves

```mermaid
flowchart LR
    A[stores.csv] --> B[batch.py: one Store at a time]
    B --> C[judge_store from slice 1]
    C --> D[(SQLite: store_results, signals, answers)]
    D --> E[Summary: Verdict counts, blocked, failed, tool counts]
    C -. pages .-> F[data/pages cache]
    F -. re-run reads here, 0 requests .-> C
```

## The tables (you know SQL, so this part is yours to query)

| Table | One row per | Main columns |
|---|---|---|
| `store_results` | Store per run | `run_id, url, name, category, verdict, blocked_by_robots, error` |
| `signals` | tool found | `run_id, url, tool, category, evidence_url, snippet` |
| `answers` | Checklist line | `run_id, url, line_id, value, note` |

`run_id` is the date and time of the run, so slice 7 can store three Approaches side by side and
compare them with one `GROUP BY`.

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| List format | **CSV** | Opens in Excel; one Store per line | No comments inside | **Yes** |
| | YAML (like the Seller) | Comments allowed | Clumsy for 100 rows of a table | No |
| Order | **One Store at a time** | Simple, polite, easy to read the log | ~100 Stores x 2 s delay, about 5-10 min the first time (re-runs are instant) | **Yes** |
| | Several at once (threads) | Faster | Harder to explain and debug; speed doesn't matter for a one-off run | No |
| Saving | **Three plain tables** | Queryable with SQL; matches how slice 7 will count | ~30 lines of table code | **Yes** |
| | One table, whole result as JSON text | Less code | Can't `GROUP BY` a tool or a Verdict without unpacking JSON | No |
| A Store fails | **Record the error, keep going** | One dead site doesn't stop 99 others; failures are counted | None | **Yes** |
| Where the list comes from | **Public pages (Shopify's own store showcases, brand lists), each recorded** | Spec rule; anyone can check it | Some sites will have moved or died (counted as fetch failures) | **Yes** |

## Tests (the "judge one Store" seam, saved pages, no network)

1. A batch over 2 saved Stores writes the right rows to a test database, and a second run makes
   **zero** network requests.
2. One Store that fails to fetch is recorded with its error, and the other is still judged.

## What Shreyas does

Nothing to set up. At the end: one SQL query of your choice on the results.
