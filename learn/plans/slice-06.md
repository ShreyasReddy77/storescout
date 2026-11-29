# Slice 6 - Demo app online

## What this slice builds

A website a founder can open from a link and click through, with **no AI calls and no API keys**.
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
4. **Deploy** on Streamlit Community Cloud (free). **You create the account** and click deploy;
   I give you the exact steps.

## How data moves

```mermaid
flowchart LR
    DB[(storescout.db<br/>private, local)] --> E[export script] --> C{emails or phones?}
    C -- yes --> X[stop, show what was found]
    C -- no --> J[demo/run-2026-11-28.json<br/>committed]
    J --> A[demo.py: list, Store page, trace] --> H[Streamlit Cloud link]
```

## Options

| Choice | Option | Good | Bad | Chosen? |
|---|---|---|---|---|
| What the hosted app reads | **One exported JSON file** | You can read it and check it for private data; small; nothing else leaks | One more script; re-export after a new run | **Yes** |
| | Commit a copy of `storescout.db` | No export code | Carries the AI cache, call logs and page text; breaks the "database stays local" rule | No |
| Free host | **Streamlit Community Cloud** | Free, runs Streamlit as-is, deploys from GitHub on push | Sleeps when unused (first open takes ~30 s) | **Yes** |
| | Hugging Face Spaces | Free, well known | Streamlit there now needs a Docker setup; more to explain | No |
| Which Draft to show | **The AI's original, with its review status** | Shows what StoreScout made, honestly | Your edits are not shown | **Yes** |
| | Your edited version | Reads better | Not the AI's work; looks like the AI wrote it | No |
| Answer key in the app | **Not yet (slice 7 adds the comparison table)** | Keeps this slice small | Founder can't see the score until slice 7 | **Yes** |
| Tests | **No new test seam; the privacy check runs on every export** | Follows the three-seams rule | The app's screens are checked by eye, not by tests | **Yes** |

## What you do (only you)

1. Create a Streamlit Community Cloud account with your GitHub login (free, no card).
2. Allow it to read the private `storescout` repo, pick `storescout/demo.py`, click Deploy.
   If the free plan will not host an app from a private repo, I'll tell you before anything else.

## Done when

The link opens on your phone, shows 101 Stores grouped by Verdict, a Contact Store shows its
Checklist, Evidence links, Draft and trace, and the exported file has no emails or phone numbers.
