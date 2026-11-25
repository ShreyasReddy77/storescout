# Slice 0 - Setup

## What this slice builds

1. A `uv` Python project with only the packages we need now: `openai` (used as a plain client for
   both providers), `pydantic`, `python-dotenv`, `pytest`.
2. **`llm.py`**: the one door every AI call goes through. It:
   - makes a cache key from a hash of the request (model + messages + settings),
   - returns the saved answer if that exact request was made before, at zero cost,
   - otherwise calls the provider and retries with growing waits (2s, 4s, 8s...) on rate-limit errors,
   - logs model, tokens, latency, cost and whether it was cached.
3. Tests for `llm.py` using a fake provider, so they never spend quota.
4. `MODELS.md` (chosen models and their free limits), `SOURCES.md` (rules for fetching store pages),
   `.env.example`.

## Why it is needed

Every later slice calls the AI hundreds of times. Without the cache, re-running the comparison in
slice 9 would burn the free daily quota. Without the logs, we'd have no cost or time numbers for the
README.

## How data moves

```mermaid
flowchart LR
    A[Any code that needs the AI] --> B[llm.complete]
    B --> C{Same request seen before?}
    C -- yes --> D[Return saved answer, cost 0]
    C -- no --> E[Call provider, retry on rate limit]
    E --> F[Save answer + log tokens, time, cost]
    F --> D
    B -. every call .-> G[(SQLite: cache + call log)]
```

## Options

**Which free models** (limits checked 25 Nov 2026; Google does not publish fixed numbers, so we
confirm in the dashboards once keys exist):

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| Gemini Flash-Lite (free) | About 15 requests/min and 500/day; no daily token cap reported | Smaller model; free-tier data may be used by Google (fine: only public store pages) | **Yes: main worker, the "small" model** |
| Groq `gpt-oss-120b` (free) | Large model, very fast; 30/min, 1,000/day | Only 200k tokens/day, about 10 stores' worth of pages | **Yes: the "large" model and the judge, used only on the 50 Answer-key Stores** |
| Gemini Flash (free) | Stronger than Flash-Lite | Only about 20 requests/day | No |
| OpenRouter free models | Many models | 50 requests/day without buying credits; models disappear without warning | No |
| Local model (Ollama) | Unlimited, private | Slow on a laptop; weaker | Fallback only |

**Where the cache and logs live:**

| Option | Good | Bad | Chosen? |
|---|---|---|---|
| **One SQLite file** | One file; logs can be queried with SQL you already know; matches the project rules | Slightly more code than files | **Yes** |
| A JSON file per answer | Very simple | Thousands of files; cost totals need a script | No |

**How to talk to two providers:** both offer an OpenAI-compatible endpoint, so one `openai` client
with a different `base_url` per provider covers both. No provider-specific packages.

## What Shreyas does

Create two free API keys (Google AI Studio and GroqCloud) and paste them into `.env`. No card needed.
I'll give the links when the code is ready.
