# Slice 7 - Comparison and Where it fails (the headline)

## What this slice builds

The exam results table. The 50 Answer-key Stores are the exam, the key is the marking sheet, and
three ways of judging (Approaches) each sit the exam twice, once per model.

| Approach | What it does | New model calls? |
|---|---|---|
| **AI does everything** | One call per Store: the model gets the home page plus up to 2 help pages (picked by code, as for the judge) and the list of script addresses on the page, and answers every Checklist line itself (tools too), with quotes, plus its own Verdict | Yes, 50 per model |
| **StoreScout without the Evidence check** | The same reader output as full, but Made-up claims are **kept** and used for the Verdict | **None**: re-scores saved reader output with the check switched off |
| **StoreScout (full)** | What slice 5 ran | Flash-Lite: none (slice 5 run, cached). Groq: the reader on 50 Stores |

1. **`compare.py run`**: one command runs every missing (Approach, model) pair, cached, resumable,
   and saves results to SQLite. Re-runs cost nothing.
2. **`compare.py score`**: a plain function, saved results + key in, table out. This is the third
   test seam: a hand-built 3-Store fixture must give exact numbers.
3. **Table** (both models): Made-up claims (written / got through), wrong tool lines, correct
   Verdicts out of 50, non-shops marked Skip out of 5, tokens, cost and time per Store, and the judge
   agreement (8 of 10) beside it. Exported to `demo/comparison.json`, shown as a new page in the app.
4. **Answer key published**: `demo/answer-key.csv` (Store name, public URL, category, tool lines,
   Verdict). No page text, no quotes from the judge.
5. **`WHERE-IT-FAILS.md`**: the 3-5 most common mistakes, each with a real Store and its cause,
   picked from the scored results and `NOTES.md`. Feeds the README at the ship gate.

## How data moves

```mermaid
flowchart LR
    P[saved pages, 50 key Stores] --> A1[AI does everything<br/>1 call per Store]
    P --> R[StoreScout reader] --> F[full: drop Made-up claims]
    R --> N[no check: keep them]
    A1 & F & N --> DB[(approach results<br/>SQLite)]
    K[Answer key] --> S
    DB --> S[score: plain function, tested] --> T[demo/comparison.json<br/>app page, README]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| "Without the check" | **Re-score the same reader output with the check off** | Zero extra calls; the only difference is the check, so the effect is clean | Cannot show a model that "knows" it is not checked | **Yes** |
| | A separate run with a different prompt | Independent | Two changes at once; doubles the cost | No |
| What "AI does everything" sees | **Same pages as the judge + the page's script addresses** | Fair: it gets the raw material code uses for tools | One more prompt to write | **Yes** |
| | Page text only | Simpler | It cannot see tools at all, so it loses unfairly | No |
| Judge is also the large model | **Keep it, and say so in the table and "Where it fails"** | No new provider or account; spend stays zero | Groq may favour its own way of reading (self-preference) | **Yes** |
| | A different judge model | Cleaner | No other free large model in `MODELS.md`; redoes slice 5 | No |
| A Store not judged (403, 429, model failed) | **Counts as wrong; shown in its own column** | Honest: a real rep would get no answer | Lowers every score a little | **Yes** |
| | Leave it out of the 50 | Higher numbers | Hides failures | No |

## Budget and time (real limits from `MODELS.md`)

Groq allows about 200,000 tokens a day. The reader on 50 Stores at slice 5's 9,334 tokens per Store
is about 470,000 tokens, and "AI does everything" adds about 150,000-250,000. So the Groq runs take
**about 3-4 days of quota**, run in daily batches (the command picks up where it stopped). Gemini
needs about 50 new calls, one day. Spend stays $0.

## Known weak points to state in the write-up

The key uses StoreScout's own Verdict rules and `fingerprints.yaml`, so mistakes there are invisible
to the comparison; the key misses tools written inline in the page (Lunchskins, reviews line only);
the judge agreed with you on 8 of 10, a small sample.

## Done when

The table exists for 3 Approaches x 2 models from saved results, the scorer test passes, the app
shows it, `demo/answer-key.csv` and `WHERE-IT-FAILS.md` are written. Nothing for you to set up.
