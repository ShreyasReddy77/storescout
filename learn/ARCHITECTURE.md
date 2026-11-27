# Architecture

Updated every slice. Solid boxes exist; dashed boxes are planned (slice number in the box).

```mermaid
flowchart LR
    SL[Store list stores.csv] --> B[Batch run batch.py]
    B --> F[Polite fetcher fetch.py]
    F --> PC[(data/pages: html, txt, robots.txt)]
    F --> T[Tech Signals signals.py + fingerprints.yaml]
    F --> R[AI reader agent - slice 3]:::planned
    R --> EC[Evidence check by code - slice 3]:::planned
    T --> V[Checklist and Verdict judge.py + Seller YAML]
    EC --> V
    V --> D[Draft email - slice 4]:::planned
    V --> RDB[(SQLite: store_results + signals + answers)]
    R --> GW
    D --> GW
    GW[AI gateway llm.py] --> P[Gemini / Groq]
    GW --> DB[(SQLite: llm_cache + llm_calls)]
    classDef planned stroke-dasharray: 5 5
```

## Parts

| Part | Status | What it does |
|---|---|---|
| AI gateway (`storescout/llm.py`) | **Built (slice 0)** | Every AI call goes through `complete()`: looks in the cache, else calls Gemini or Groq with retry and backoff, saves good answers, logs every call (model, tokens, latency, cost, cached, attempts, error) |
| SQLite database (`data/storescout.db`) | **Built (slice 0)** | `llm_cache` = saved answers; `llm_calls` = one row per call. Local only, never committed |
| Providers | **Connected (slice 0)** | Gemini 3.5 Flash-Lite (worker), Groq gpt-oss-120b (large model and judge). See `MODELS.md` |
| Polite fetcher (`storescout/fetch.py`) | **Built (slice 1)** | Reads robots.txt for every address (including after redirects), honest user agent, 2 s delay; saves `.html`, `.txt`, `.url` and robots.txt in `data/pages/` so re-runs make zero requests |
| Tech Signals (`storescout/signals.py`, `fingerprints.yaml`) | **Built (slice 1)** | Searches the raw source for 24 tools' clue texts; each hit carries the matched line as Evidence |
| Judge (`storescout/judge.py`, `sellers/ai_support.yaml`) | **Built (slice 1)** | Answers each Checklist line (Yes / No / Can't tell), applies the Verdict rule, prints the result. Reading lines are Can't tell until slice 3 |
| Store list (`stores.csv`, `SOURCES.md`) | **Built (slice 2)** | 101 Stores: name, public URL, category, source page. 5 are non-shops on purpose, to check they get Skip. No personal data |
| Batch run (`storescout/batch.py`) | **Built (slice 2)** | Checks every row first, then judges one Store at a time, commits after each to `store_results`, `signals`, `answers` (stamped with `run_id`), saves failures with their reason, prints the summary. Latest: 95 of 101 judged, 57 Maybe, 38 Skip, 6 failed |
| Everything else | Planned | See the slice list in `PROJECT-1-sales-agent.md` |
