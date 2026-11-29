# Slice 6 - Demo app (local; deployed at the ship gate)

## What this slice builds

An app a founder will click through, with **no AI calls and no API keys**. This slice runs it on
your laptop; it goes online at the ship gate, once the repo is reviewed and public (decision 36).
It replays the slice 5 full run (`2026-11-28T11:11:02`, 101 Stores, 40 Contact).

1. **Export.** A small script copies only what the app needs out of `storescout.db` (which stays
   private) into one file, `demo/run-2026-11-28.json`, that *is* committed. Think of it as printing
   the exam results onto one sheet, instead of handing over the whole filing cabinet.
2. **Privacy check on the export.** Code scans the file for email addresses and phone numbers and
   refuses to write it if it finds any. You skim it once too.
3. **The app** (`storescout/demo.py`, Streamlit), three parts:
   - **List:** pick the Seller (one for now), Stores grouped Contact / Maybe / Skip / Not judged.
   - **Store page:** the Checklist (Yes / No / Can't tell per line) with each Evidence quote and a
     link to the page it came from, and the Draft.
   - **Trace panel:** pages the reader opened in order, quotes that passed or failed the Evidence
     check (Made-up claims shown, crossed out), and which Checklist lines decided the Verdict.
4. **A small `demo/requirements.txt`** (Streamlit and pydantic only), so the free host later
   doesn't try to install Playwright's ~150 MB browser.

## How data moves

```mermaid
flowchart LR
    DB[(storescout.db<br/>private, local)] --> E[export script] --> C{emails or phones?}
    C -- yes --> X[stop, show what was found]
    C -- no --> J[demo/run-2026-11-28.json<br/>committed]
    J --> A[demo.py: list, Store page, trace] --> L[your laptop now<br/>Streamlit Cloud at ship gate]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| What the hosted app reads | **One exported JSON file** | You can read it and check it for private data; small; nothing else leaks | One more script; re-export after a new run | **Yes** |
| | Commit a copy of `storescout.db` | No export code | Carries the AI cache, call logs and page text; breaks the "database stays local" rule | No |
| When to deploy | **Last, at the ship gate, from the reviewed public repo (Streamlit Community Cloud)** | One repo, one deploy; nothing public before your review | Link exists only at the end | **Yes** |
| | Now, via a second public repo or a Hugging Face Space | Link early | Extra repo or upload step to keep in sync | No |
| Which Draft to show | **The AI's original, with its review status** | Shows what StoreScout made, honestly | Your edits are not shown | **Yes** |
| | Your edited version | Reads better | Not the AI's work; looks like the AI wrote it | No |
| Answer key in the app | **Not yet (slice 7 adds the comparison table)** | Keeps this slice small | Founder can't see the score until slice 7 | **Yes** |
| Tests | **No new test seam; the privacy check runs on every export** | Follows the three-seams rule | The app's screens are checked by eye, not by tests | **Yes** |

## Done when

`uv run streamlit run storescout/demo.py` shows 101 Stores grouped by Verdict; a Contact Store
shows its Checklist, Evidence links, Draft and trace; the exported file has no emails or phone
numbers. Nothing for you to set up in this slice.
