# Architecture

Updated every slice. Solid boxes exist; dashed boxes are planned (slice number in the box).

```mermaid
flowchart LR
    SL[Store list - slice 2]:::planned --> F[Polite fetcher - slice 1]:::planned
    F --> T[Tech Signals by code - slice 1]:::planned
    F --> R[AI reader agent - slice 3]:::planned
    R --> EC[Evidence check by code - slice 3]:::planned
    T --> V[Checklist and Verdict - slice 1]:::planned
    EC --> V
    V --> D[Draft email - slice 4]:::planned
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
| Everything else | Planned | See the slice list in `PROJECT-1-sales-agent.md` |
