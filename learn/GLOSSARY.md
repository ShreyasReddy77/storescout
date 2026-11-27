# Technical glossary

Technical words in plain English, each with an example from StoreScout. (Business words live in
`GLOSSARY.md` at the root.)

| Term | Plain English | Example in StoreScout |
|---|---|---|
| **AI gateway** | The one door every AI call goes through | `storescout/llm.py`: the receptionist with a notebook and a diary |
| **Cache** | Saved answers, so a repeated question isn't asked again | `llm_cache` table, the notebook. A repeat call took 0.9 ms instead of 2,577 ms |
| **Cache key** | The title of a notebook page, used to find a saved answer | Built from which AI + the question + settings. Leaving out "which AI" made Groq get Gemini's answers |
| **Hash (SHA-256)** | Turns any text into a fixed-length fingerprint; same text, same fingerprint | `cache_key()` hashes the request so the page title is short and exact |
| **Rate limit** | A provider's cap on how fast or how much you can ask | Groq: 1,000 requests/day, 8,000 tokens/min. Going over returns error 429 "too many requests" |
| **Backoff** | Waiting longer after each failed try | 2 s, 4 s, 8 s, 16 s, then give up after 5 tries |
| **Retry** | Trying the same call again after a failure | Only on rate limits; counted in the `attempts` column |
| **Token** | A small piece of a word; AI usage and limits are counted in tokens | "Reply with the single word: ready" was 8 input tokens to Gemini |
| **Latency** | How long the caller waited for an answer | `latency_ms` in `llm_calls`; includes any backoff waits |
| **Reasoning model** | A model that "thinks" (spends hidden output tokens) before answering | `gpt-oss-120b` used 43 output tokens to say "ready" |
| **Fake provider** | A pretend AI used in tests so they cost nothing and never touch the internet | `FakeProvider` in `tests/test_llm.py` always answers "Hello!" |
| **Seam** | The outside edge of a part, where tests check it without looking inside | Tests call `Gateway.complete()` and read `call_log()`; they don't poke at internals |
| **OpenAI-compatible API** | Different providers accepting the same request format | Gemini and Groq both work with the `openai` client; only `base_url` changes |
| **`.env` file** | A local file holding secret keys, never committed to git | `GEMINI_API_KEY`, `GROQ_API_KEY` |
| **robots.txt** | A sign on a website's door saying which bots may read which pages | One per **address**: allbirds.com and www.allbirds.com each have their own, so we read both |
| **Redirect** | A website saying "not here, go to this address instead" | allbirds.com sends us to www.allbirds.com |
| **User agent** | The name a program gives when it asks for a page | `StoreScout/0.1 (research project; +github link)`: honest, not pretending to be a browser |
| **Page source (raw HTML)** | The full text a browser downloads, including hidden script lines | allbirds: 873,775 characters; where clues like `cdn.shopify.com` live |
| **Clean text** | Only the words a shopper sees; scripts and tags removed | allbirds: 93,690 characters (about 9x smaller); what the AI reader will use |
| **Fingerprint** | A clue text that proves a Store uses a tool | `gorgias.chat` means Gorgias; listed in `fingerprints.yaml` |
| **YAML** | A plain-text settings file that people can read and edit | `sellers/ai_support.yaml` holds the Checklist |
| **Mock transport (fake web server)** | A pretend internet for tests, serving saved pages | `httpx.MockTransport` in `tests/test_judge.py` |
| **Batch run** | Doing the same job for every item in a list, one after another | `batch.py` judges all 101 Stores in `stores.csv` |
| **`run_id`** | A label stamped on every row of one run, so runs never mix | The start time, e.g. `2026-11-27T10:07:54`; the database holds 4 runs of the same 101 Stores |
| **Commit** | Telling the database "save this for real now"; anything not committed is thrown away on a crash | `db.commit()` after every Store, so a crash at Store 60 keeps 59 |
| **Validation** | Checking data has the right shape before using it | pydantic rejected `category: snacks` because only six categories are allowed |
| **HTTP status code** | A website's three-digit reply to a request | 429 = "too many requests" (Bombas), 403 = "forbidden" (Manscaped and 3 others) |
