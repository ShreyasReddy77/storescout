# StoreScout

**StoreScout tells a startup which online stores to contact and why, quoting each store's own
pages, and on a 50-Store test it agreed with a separately built Answer key on 36 of 50 Verdicts, where
the same free AI working alone got 25.**

Built for a Seller such as "an AI customer-support tool for Shopify stores": for each Store it
gives a Verdict (Contact, Maybe or Skip), a one-line reason backed by Evidence, and for Contact
Stores a short Draft email for a human to approve. Nothing is ever sent.

**Try it:** https://storescout.streamlit.app/ (replays a saved run; no sign-in, no AI calls).

## The comparison

Three Approaches, two free models, the same 50 Stores, marked against the Answer key by plain
counting (no AI in the marking).

| Approach | Model | Correct Verdicts (of 50) | Same Stores | Made-up claims kept | Wrong tool lines | Tokens / Store | Seconds / Store | Cost |
|---|---|---|---|---|---|---|---|---|
| AI does everything | Gemini 3.5 Flash-Lite | 25 | 25 of 50 | 24 | 43 of 150 | 5,509 | 3.2 | $0 |
| StoreScout without the Evidence check | Gemini 3.5 Flash-Lite | 34 | 34 of 50 | 7 | 12 of 150 | 8,787 | 8.7 | $0 |
| **StoreScout (full)** | Gemini 3.5 Flash-Lite | **36** | 36 of 50 | **0** | 12 of 150 | 8,787 | 8.7 | $0 |
| AI does everything | Groq gpt-oss-120b | 30 | 20 of 31 | 30 | 42 of 150 | 5,540 | 4.6 | $0 |
| StoreScout without the Evidence check | Groq gpt-oss-120b | 17 | 17 of 31 | 22 | 7 of 93 | 10,751 | 6.9 | $0 |
| StoreScout (full) | Groq gpt-oss-120b | 22 | **22 of 31** | **0** | 7 of 93 | 10,751 | 6.9 | $0 |

How to read it:

- **On the small model, StoreScout wins by 11 Verdicts** (36 against 25). Letting code find the
  tools and check every quote is where the gain comes from.
- **On the large model, StoreScout loses on all 50** (22 against 30). Groq's free tier refuses any
  request over 8,000 tokens, and StoreScout's reader grew past that on 19 Stores, which count as
  wrong. On the 31 Stores every Approach judged, StoreScout is ahead, 22 to 20. Both numbers are
  shown on purpose.
- **The judge is checked too.** The Answer key's reading lines come from the large model as judge;
  a human spot check agreed with it on **8 of 10** Stores.
- StoreScout's 8.7 seconds on Flash-Lite is a little high: that run also wrote Drafts.
- **50 is a small sample.** One Store is 2 points; treat a gap of 1-2 Verdicts as noise.
- Cost is $0 because both models are on free tiers. Every call is cached, so re-running the
  comparison or the demo costs nothing.

Numbers are from the final run of 2 Dec 2026. Full numbers: `demo/comparison.json`. The Answer key: `demo/answer-key.csv`.

[![The demo app: 101 Stores grouped Contact 40, Maybe 17, Skip 38, Not judged 6](docs/demo.png)](https://storescout.streamlit.app/)

**21-second launch video** (with voiceover; click to play):

https://github.com/user-attachments/assets/314bde5a-4557-4810-b4d9-3af313d02690

## How it works

```mermaid
flowchart LR
    S[Store's public pages<br/>fetched politely] --> T[Code finds the tools<br/>from script clues]
    S --> R[AI reader opens up to 3 more pages<br/>and quotes what it reads]
    R --> C[Code checks every quote<br/>is on that page]
    T --> V[Checklist and Verdict<br/>fixed rules in code]
    C --> V
    V --> D[Draft email for Contact Stores<br/>facts checked by code]
    D --> H[A human approves, edits or rejects]
```

1. **Fetch.** Each Store's home page is downloaded once, respecting `robots.txt`, with an honest
   user agent and a 2-second delay, and saved on disk.
2. **Tech Signals by code.** The raw page is searched for the script clues of 24 tools (Shopify,
   helpdesks, chat widgets, reviews apps). Each hit keeps the matched line as Evidence.
3. **Read Signals by the AI.** A hand-written agent loop (no framework) lets the model open up to 3
   more pages of the same site and answer two reading questions ("sells physical goods", "heavy
   support load"), each with a quote.
4. **Evidence check by code.** A quote is kept only if it is on the page it names. Failed quotes are
   dropped and counted as Made-up claims.
5. **Verdict by code.** A Checklist with Deal-breakers decides Contact, Maybe or Skip, and the
   one-line reason is built from the answers, so it can never disagree with the Verdict.
6. **Draft.** For Contact Stores the model writes three lines that must name one fact from a
   numbered list built by code; code checks the length, the fact and that no tool is invented.

Every model call goes through one function (`storescout/llm.py`) that caches it, retries on rate
limits and logs the model, tokens, time and cost.

**The full run:** 101 Stores, 95 judged (4 refused the download, 1 rate-limited it, 1 site gone),
Contact 40, Maybe 17, Skip 38, 39 Drafts, 250 Gemini calls, $0.

## Design decisions

The five that matter most. All 51, each with the options weighed and what was given up, are in
`learn/DECISIONS.md`.

| Decision | Why |
|---|---|
| Code finds every checkable fact; the AI only reads and writes | A tool is either in the page source or it isn't; asking a model invites a made-up chat widget |
| The AI must quote, and code checks every quote against the page | Turns "trust the model" into a yes/no test; it dropped 22 of Groq's 89 quotes |
| A hand-written agent loop, replies in plain JSON, at most 4 calls a Store | About 30 lines anyone can read; the cap comes from the free quota |
| The Answer key is built separately (a real browser running with no window, which sees tools added by scripts, a bigger model for reading) and frozen before scoring | StoreScout does not mark its own exam, and the key was not re-asked to improve the numbers |
| The public demo replays one exported file, with Store emails and phones blacked out | No live AI calls to abuse, no database online, and the export refuses to write if contact details remain |

## Where it fails

The short version; the full write-up with every Store named is `WHERE-IT-FAILS.md`.

| Failure | Stores (of 50) | Whose mistake |
|---|---|---|
| The key is unsure about support load; StoreScout says Yes and goes to Contact | 9 | Mostly the key's |
| A support tool loads after the page, so the plain download never sees it | 4 | StoreScout's, and the most expensive: it said Contact to 3 Stores that already pay for a tool |
| Groq's 8,000-token request cap: the reader's conversation grows too big | 19 not judged on Groq | StoreScout's design meeting a free-tier limit |
| The Evidence check is strict: one missing ® drops a true quote | 7 quotes dropped, 1 true for sure | The check tests exact copying, not truth |

The measurement has limits too: the key uses StoreScout's own Verdict rules and tool list, so a
mistake in those is invisible, and the judge is the same large model that is being compared.

## Run it

Windows PowerShell, with [uv](https://docs.astral.sh/uv/) installed:

```powershell
uv sync
uv run streamlit run storescout/demo.py   # the demo app: replays the saved run, no API keys needed
uv run pytest                             # 36 tests, no network, no quota
```

Running StoreScout on new Stores needs free Gemini and Groq API keys in `.env` (see `MODELS.md`).

## Data and ethics

- Only company names and public URLs. No personal names, emails, or anything behind a login.
- A Store that disallows us in `robots.txt` is skipped, never worked around.
- StoreScout drafts; nobody sends. There is no send button.
- Page caches, logs and the database stay local. Only the Answer key and one saved demo run are
  published.
- The Seller is described by category. This project does not work for or with any real company.
