# Slice 5 - Full run and Answer key

## What this slice builds

Three things, built and run in this order:

1. **Full run.** The batch from slice 2 runs again on all 101 Stores, now with the AI reader and
   Drafts (`--read --draft`). Gemini allows 500 calls a day, so the run must be able to **stop
   cleanly and carry on tomorrow** without paying twice.
2. **Answer key for 50 Stores.** This is the "correct answers" sheet that slice 7 marks against.
   - **Tools:** a **headless browser** (a real Chrome with no window, driven by code) opens each
     Store's home page and records every script it loads, even ones added after the page opens.
     Our fingerprint file is run over that list.
   - **Verdicts:** the large model (Groq `gpt-oss-120b`) acts as **judge**. It reads the Store's
     pages and the Seller's Checklist on its own and gives Yes / No / Can't tell per line, with
     quotes. It never sees StoreScout's answers.
3. **Spot-check cards.** 10 of the 50, one card each (judge's answers + quotes). You mark agree or
   disagree (about 30 minutes, no browsing). Code computes the judge's agreement rate.

Then cost and time per Store, Made-up claims dropped and Non-shop results go into `NOTES.md`.

## How data moves

```mermaid
flowchart LR
    L[stores.csv, 101] --> B[batch --read --draft] --> DB[(storescout.db)]
    L -- 50 picked by code --> H[Headless Chrome: every script loaded] --> F[fingerprints.yaml] --> AK[(Answer key: tools)]
    L -- same 50 --> P[Home + FAQ/returns pages, picked by code] --> J[Judge: gpt-oss-120b] --> AV[(Answer key: Verdicts)]
    AV -- 10 random --> C[Spot-check cards] --> S[You: agree / disagree] --> R[Agreement rate]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| Gemini daily limit hit mid-run | **Stop the whole run, saying so; re-run tomorrow skips Stores already done** | No Store is wrongly marked failed; cached calls cost $0 | Run spans 1-2 days | **Yes** |
| | Carry on and save each as failed (today's rule, decision 17) | No new code | 60 fake failures in a row | No |
| Which 50 Stores | **Code picks: all 5 Non-shops + 45 at random (fixed seed), spread over categories** | Fair, repeatable, not hand-picked to flatter | May include dull Stores | **Yes** |
| | I pick 50 "interesting" ones | Richer examples | Biased, looks cherry-picked | No |
| Headless browser | **Playwright + Chromium (free, `uv add playwright`)** | Standard, short code, records every request | ~150 MB download, slow (fine for 50) | **Yes** |
| | Selenium | Older, well known | More setup on Windows, clumsier request logging | No |
| Pages the judge reads | **Home + up to 2 FAQ/returns/shipping pages, picked by code from link names** | Independent of the reader's choices; same pages each run | May miss a page the reader found | **Yes** |
| | The pages our reader opened | Same input as StoreScout | Judge inherits the reader's mistakes | No |
| Judge input size | **Page text capped at 12,000 characters (~3,000 tokens)** | Fits Groq's 8,000 tokens/min; ~50 Stores in 1-2 days | Long FAQs get cut | **Yes** |
| Spot checks | **Streamlit page, agree / disagree buttons, saved to SQLite** | Same as the review screen; code computes the rate | One more small page | **Yes** |
| | A markdown file you fill in | Nothing to build | Rate counted by hand, easy to slip | No |

**Q17** is still marked "open" in the spec (judge model + your 10 spot checks). This plan assumes
yes; your `ok` closes it and I'll update the spec.

## Tests (no network, no quota)

1. Judge one Store: a fake judge reply becomes a saved Checklist and Verdict; a judge quote not on
   the page is flagged, same check as decision 20.
2. A saved list of script URLs (from a fake browser run) gives the right tool Answers.
3. Batch: a "daily limit" error stops the run; the next run skips Stores already done.
4. Score: 10 marks (7 agree, 3 disagree) give 70%.

## Quota plan (real numbers from MODELS.md)

| | Limit | This slice needs (estimate) |
|---|---|---|
| Gemini | 500 calls/day | ~2-4 reader calls x 95 Stores + 1-2 per Contact Draft = ~250-450 |
| Groq | ~200,000 tokens/day, 8,000/min | ~4,000-5,000 per Store x 50 = ~200,000-250,000, so 1-2 days, one Store every ~40 s |
