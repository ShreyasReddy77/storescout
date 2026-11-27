# Slice 3 - AI reader with Evidence check

## What this slice builds

Two Checklist lines still answer Can't tell because they need **reading** ("sells physical goods?",
"heavy support load?"). Slice 3 adds the AI reader: a small hand-written loop where the model reads
the home page, may open up to **3 more pages on the same site** (FAQ, returns, a product), and hands
back **Read Signals**, each with the page URL and an exact quote. Code then checks every quote is
really on that page and drops the ones that are not (Made-up claims, counted per Store).

`uv run python -m storescout.judge https://graza.co --read`

| File | Job |
|---|---|
| `storescout/reader.py` (new) | The loop, the Read Signal shapes, the quote check |
| `storescout/judge.py` | Read lines now use kept Read Signals; a one-line reason per Store |
| `storescout/batch.py` | New table `agent_steps` (one row per step); batch stays code-only until slice 5 (quota) |
| `sellers/ai_support.yaml` | `sells_physical_goods` becomes a Deal-breaker (see options) |
| `tests/test_reader.py` | 3 tests with a fake model that gives scripted replies |

## How data moves

```mermaid
flowchart LR
    H[Home page from cache] --> M[Model: open a page, or finish]
    M -- "open /pages/faq" --> F[Fetcher: same site only, robots, cache]
    F --> M
    M -- "finish + Read Signals" --> C[Code: is each quote on its page?]
    C -- kept --> J[judge: answer read lines, Verdict, reason]
    C -- dropped --> D[Made-up count]
    M -.every step.-> L[(agent_steps)]
```

## Read Signals and how code uses them

| Read Signal | Example | Answers |
|---|---|---|
| `sells` (+ physical yes/no) | "Extra virgin olive oil in squeeze bottles" | sells_physical_goods: physical = Yes, not physical = No ("not a shop") |
| `support_load` | "Returns accepted within 30 days, unopened only" | heavy_support_load: at least one kept = Yes |
| `price_range`, `catalogue_size` | "$12 - $38", "40+ products" | Shown and stored; used by the Draft in slice 4 |

No kept Signal for a line means **Can't tell**, never No (missing is not the same as absent).

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| How the model asks for a page | **It replies in JSON: `{"action": "open", "url": ...}` or `{"action": "finish", ...}`** | Same on Gemini and Groq; `llm.py` stays unchanged and caches every step | We parse the JSON ourselves (bad JSON = one wasted step) | **Yes** |
| | The providers' built-in "tool calling" | Made for this | `llm.py` and its cache need changing; providers differ in small ways | No |
| Step limit | **3 extra pages (at most 4 model calls)** | 100 Stores x 4 = 400 calls, inside Gemini's 500/day | Might miss a deep FAQ | **Yes** |
| Quote check | **Collapse spaces and ignore upper/lower case, then exact match** | Strict and explainable | A quote with one word changed is dropped even if "true" | **Yes** |
| Not a shop | **`sells_physical_goods` becomes a Deal-breaker** | A software company gets Skip with reason "not a shop" | Changes the Seller file | **Yes (Shreyas: A1)** |
| One-line reason | **Built by code from the deciding lines** | Free, can't make anything up | Plain, not chatty | **Yes (Shreyas: B1)** |
| | Written by the AI | Reads nicely | One more call per Store; the spec gives AI the writing, so this is the spec's option | No |

## Tests (fake model, saved pages, no network)

1. A quote not on the page is dropped and counted.
2. No information found gives Can't tell, so Maybe.
3. A Non-shop page gives Skip with reason "not a shop".

Then one real Store end to end with Gemini.
