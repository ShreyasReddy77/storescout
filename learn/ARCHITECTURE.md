# Architecture

Updated every slice. Solid boxes exist; dashed boxes are planned (slice number in the box).

```mermaid
flowchart LR
    SL[Store list stores.csv] --> B[Batch run batch.py]
    B --> F[Polite fetcher fetch.py]
    F --> PC[(data/pages: html, txt, robots.txt)]
    F --> T[Tech Signals signals.py + fingerprints.yaml]
    F --> R[AI reader agent reader.py]
    R --> EC[Evidence check by code reader.py]
    R --> AS[(SQLite: agent_steps)]
    T --> V[Checklist and Verdict judge.py + Seller YAML]
    EC --> V
    V --> D[Draft writer + checks draft.py]
    D --> DR[(SQLite: drafts)]
    DR --> RS[Review screen review.py, Streamlit]
    V --> RDB[(SQLite: store_results + signals + answers)]
    R --> GW
    D --> GW
    GW[AI gateway llm.py] --> P[Gemini / Groq]
    GW --> DB[(SQLite: llm_cache + llm_calls)]
    SL --> HB[Headless Chrome answer_key.py tools]
    HB --> AK[(SQLite: answer_key + scripts + answers)]
    SL --> JG[Judge for the key answer_key.py judge]
    JG --> GW
    JG --> AK
    AK --> SC[Spot checks spot_check.py, Streamlit]
    RDB --> EX[Export + privacy check export.py]
    DR --> EX
    EX --> DF[demo/run-2026-11-28.json, committed]
    DF --> DA[Demo app demo.py, Streamlit, no AI]
    AK --> CR[Comparison run compare.py run<br/>3 Approaches x 2 models]
    CR --> GW
    CR --> CDB[(SQLite: comparison_results + answers + claims)]
    CDB --> CS[Marking compare.py score, no AI]
    AK --> CS
    CS --> CJ[demo/comparison.json, committed]
    CJ --> DA
    AK --> KC[demo/answer-key.csv, published]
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
| Judge (`storescout/judge.py`, `sellers/ai_support.yaml`) | **Built (slice 1, extended slice 3)** | Answers each Checklist line (Yes / No / Can't tell), applies the Verdict rule, builds a one-line reason by code. With `--read`, kept Read Signals answer the two reading lines; nothing found is Can't tell. "Sells physical goods" is a Deal-breaker (No = "Not a shop") |
| AI reader (`storescout/reader.py`) | **Built (slice 3)** | Hand-written loop: the model sees the home page and its same-site links, replies `open` or `finish` in JSON, may open 3 more pages (at most 4 calls). Every quote is checked against the page text (spaces squashed, case ignored); failures are dropped and counted as Made-up claims. Every step is recorded. graza.co: 2 calls, 3 kept, 0 Made-up, Contact |
| Store list (`stores.csv`, `SOURCES.md`) | **Built (slice 2)** | 101 Stores: name, public URL, category, source page. 5 are non-shops on purpose, to check they get Skip. No personal data |
| Batch run (`storescout/batch.py`) | **Built (slice 2)** | Checks every row first, then judges one Store at a time, commits after each to `store_results`, `signals`, `answers` (stamped with `run_id`), saves failures with their reason, prints the summary. Since slice 5: `--read --draft` (reader + Drafts) and `--run-id` (a run stopped by the daily limit carries on; Stores already saved are skipped). Full run `2026-11-28T11:11:02`: 95 of 101 judged, Contact 40, Maybe 17, Skip 38, 6 not judged, 250 Gemini calls, $0 |
| Drafts (`storescout/draft.py`) | **Built (slice 4)** | Only for Contact Stores (`judge --read --draft`). Code builds a numbered facts list from checked things; the model writes a subject and 3 lines and names the fact used; code checks shape, under 90 words, at least half the fact's key words (whole words), and no tool code did not find. One retry with the reason, then `failed`. Code adds greeting and sign-off. Saved in `drafts`. 4 real Stores: 3 Drafts, all passed first try |
| Review screen (`storescout/review.py`) | **Built (slice 4)** | Streamlit page: Approve, Edit then Approve, Reject. The AI's original stays; edits go in `edited_*`, not re-checked. No send button |
| Answer key (`storescout/answer_key.py`) | **Built (slice 5)** | `tools`: picks 50 Stores (5 Non-shops + shops by category, fixed seed), opens each in headless Chromium, saves every script address; code runs `fingerprints.yaml` over them. `judge`: Groq reads home + up to 2 FAQ/returns/shipping pages and answers the 2 reading lines with quotes, checked like the reader's; same `decide()` rules. Result: Contact 6, Maybe 17, Skip 27, 13 Made-up claims |
| Spot checks (`storescout/spot_check.py`) | **Built (slice 5)** | 10 judged Stores picked once at random; Agree / Disagree saved; code computes agreement: 8 of 10 |
| Export (`storescout/export.py`, `demo_data.py`) | **Built (slice 6)** | Copies one run out of the database into `demo/run-2026-11-28.json`: rebuilds Evidence and reasons from saved Signals, re-decides each Verdict (stops on a mismatch), picks the Draft written during the run, blacks out Store emails and phones in page text, then scans the whole file and refuses to write if any are left. 101 Stores, 39 Drafts, 19 blackouts |
| Demo app (`storescout/demo.py`, `demo/requirements.txt`) | **Built (slice 6), runs locally** | Streamlit replay of the export: Stores grouped Contact 40 / Maybe 17 / Skip 38 / Not judged 6; a Store shows its Checklist with Evidence links, Draft and trace (pages read, quotes kept or Made-up, deciding lines). Needs only Streamlit and pydantic. Deployed at the ship gate (decision 36) |
| Comparison (`storescout/compare.py`) | **Built (slice 7)** | `run`: each Approach (AI does everything, StoreScout without the check, StoreScout full) judges the 50 key Stores on both models; saved Store by Store, resumable, cached. `score`: plain counting against the key, no AI, tested; writes `demo/comparison.json` for the app's "How well it works" page. Small AI: 25 / 34 / 36 of 50; Groq: 30 / 17 / 22 of 50 (22 of 31 Same Stores) |
| Look (`.streamlit/config.toml`, `storescout/assets/`, `demo.py`) | **Built (slice 8)** | Teal theme, Inter and Plus Jakarta Sans fonts, logo; Store cards in rows of 3 with a letter circle, Verdict badge, coloured stripe and one-line reason; counts row; Store opens in a pop-up; headline boxes on "How well it works" (a loss shows red). Checked at 390 px and 1280 px |
| Front page (`README.md`, `docs/demo.png`, `INTERVIEW.md`, `learn/STUDY-GUIDE.md`) | **Written (slice 9)** | Headline 36 of 50, the comparison table, a screenshot taken by Playwright from the running demo, 5 decisions, top failures. Numbers copied by hand from `demo/comparison.json` and `WHERE-IT-FAILS.md` (no test checks them) |
| Everything else | Planned | See the slice list in `PROJECT-1-sales-agent.md` |
