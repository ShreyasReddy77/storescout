# Project 1: StoreScout

An AI prospecting agent for startups that sell tools to online stores. Timebox: 2 weeks. Slices 0-8
done and the demo app online by about 6 December 2026. Read `CLAUDE.md` first; its rules override
anything here, including its learning system (the `learn/` folder and the per-slice loop). Business
terms (Seller, Store, Signal, Evidence, Checklist, Verdict) are defined in `GLOSSARY.md`.

## One sentence

Give StoreScout a list of online stores and a description of what you sell, and it tells you which
stores to contact, which to skip, and why, with every reason backed by a quote or code snippet from
the store's own public pages, plus a short first email for a human to approve.

## The problem it solves

Startups that sell to Shopify stores (AI support tools, reviews apps, SMS tools) have sales reps who
qualify stores by hand: open the site, check the platform, look for installed tools, read the FAQ
and returns policy, judge the size. That is 10-15 minutes per store, and paid tools such as BuiltWith
only cover the tech part. Getting a list of stores is easy. Qualifying it is the slow part.
StoreScout does the qualifying.

## Who it is for and how it is shown

- **Seller #1 (main demo):** an AI customer-support tool for Shopify stores. Described by category;
  the project does not claim to work for any real company.
- **Seller #2 (dropped for now):** a product-reviews app. Replaced by the comparison slice, which
  proves more. The Seller stays a config file, so adding it later is a config change.
- **Proof of work, not a sales campaign.** Shreyas does not pitch founders with it. The target
  audience is US founders and recruiters hiring for remote AI roles. They see a free hosted demo app
  that replays saved runs, a 60-90 second video of a live run, and a README with real numbers.

## What a founder sees first

The hosted app: pick a Seller, see 100 Stores sorted into Contact / Maybe / Skip, open one, see the
Checklist with Yes / No / Can't tell per line and the Evidence beside each, and the draft email.
A "How it decided" panel shows the agent's steps. Then the video of a live run, then the README
headline table.

## How it works (who does which job)

| Question about a Store | Done by | Why |
|---|---|---|
| Runs on Shopify? Which tools are installed (chat, helpdesk, reviews)? | Code: a fingerprint list of script and domain patterns | Exact, free, testable |
| What it sells, price range, catalogue size, signs of heavy support load | AI agent reading the pages | Needs reading; every site words it differently |
| Every claim the AI makes | Code checks its quote appears on the fetched page | Main defence against made-up facts; failing claims are dropped |
| Checklist answers and Verdict | Code applies the Seller's rules to the Signals | Same input, same answer |
| Reasons in plain English and the draft email | AI | Writing |

## Key ideas Shreyas must be able to explain

- **The AI is used only where code cannot do the job.** Tech Signals are found by code. The AI reads
  and writes. See `learn/DECISIONS.md`.
- **The reader is an agent; the rest is a pipeline.** The reader is a hand-written loop with tools
  (fetch a page on the store's site) and a step limit. It decides which pages to read (FAQ, returns,
  a product page). Checking, scoring and drafting are plain functions run on its output.
- **Claims are checked by code, not trusted.** Every Read Signal must carry a short quote from its
  page. Code checks the quote appears in the cached page text after normalising whitespace.
- **A Checklist, not a score.** Each line gets Yes / No / Can't tell with its Evidence. A Deal-breaker
  "No" means Skip. "Can't tell" is allowed and shown honestly.
- **A human approves every email.** Nothing is sent by the system. Auto-sent AI email is spam and
  damages the sender's reputation.
- **The input is a store list on purpose.** Real sales teams already have lists. Discovery is out of
  scope.

## The headline: a measured comparison

The project's main claim is not "it works" but "here is how reliable it is, compared with the
obvious approach, and where it fails". The README opens with this table, every cell measured on the
Answer key (50 Stores):

| Approach | Wrong facts | Made-up tools | Correct Verdict | Cost / Store | Time / Store |
|---|---|---|---|---|---|
| AI does everything | | | | | |
| StoreScout without the Evidence check | | | | | |
| StoreScout (full) | | | | | |

Each approach is run with two free models (a small fast one and a larger one) to answer "is the
bigger model worth it for this task?". If StoreScout does not win, that is published as it is, with
the reason.

**How the Answer key is made: OPEN (Q17).** Shreyas does not want to label stores by hand.
Recommended: built automatically by methods independent of the agent (a real browser loading the page
and recording which tool scripts actually load; Shopify's public product feed for catalogue size; a
stronger model judging Read Signals), plus a 20-minute yes/no spot check of the judge on 10 Stores
in a screen that shows the claim and the page side by side.

## Other numbers (all from logs)

- **Evidence pass rate:** share of Read Signals whose quote was found on the page, and how many were
  dropped.
- **Non-shops:** how many of the 5 deliberate Non-shops were correctly marked Skip.
- **Cost and time per Store** from `llm.py` logs (cost expected zero on a free tier).
- **Estimates:** clearly labelled ("a rep qualifying 200 stores a month would save about N hours at
  our measured time per Store"), with assumptions shown. Never presented as a result.

## Where it fails

The README and the app have a "Where it fails" section: the 3-5 most common mistakes, each with a
real example and its cause, taken from the comparison runs.

## The Store list

About 100 US online stores, mostly Shopify, across apparel, beauty, home and food, plus about 10
stores that sell AI or tech gadgets and about 5 AI software companies included on purpose as
non-shops that should be marked Skip. Built once by hand from public pages; each source is
recorded in `SOURCES.md`. Company names and public URLs only, no personal data.

## Slices

Roughly one slice a day. If late, cut slice 10 first, then drop the second model from slice 9.
Slice 9 itself is the headline and is not cut. Never cut the learning steps.

**Slice 0 - Setup.**
Choose a free model and record it and its limits in `MODELS.md`. `uv` project, `.env.example`,
`.gitignore` (database and `.env` excluded), `llm.py` with logging, caching and retry, tests for the
cache. `SOURCES.md` noting the rules for fetching store pages (robots.txt, user agent, delays).

**Slice 1 - Fetch tool and Store list.**
Fetch a public page politely (robots.txt check, honest user agent, delay, on-disk cache), keep the raw
HTML for code checks and clean text for the AI. Build the 100-Store CSV. Tests on a few saved pages.

**Slice 2 - Tech Signals by code.**
A fingerprint file (pattern → tool, about 20 tools: platform, chat/helpdesk, reviews). Detect them in
the raw HTML, each with the matching snippet as Evidence. Tests on saved pages.

**Slice 3 - AI reader agent.**
Hand-written loop: given a Store URL, the model may fetch pages on that site up to a step limit and
returns Read Signals (what they sell, price range, catalogue size, support-load signs) as a pydantic
model, each with a source URL and quote. Log every step.

**Slice 4 - Evidence check.**
Code checks every quote against the cached page text and drops claims that fail. Record the drop
count per Store in `NOTES.md`.

**Slice 5 - Seller config and Checklist.**
A YAML file per Seller: what it sells, the Checklist lines, which lines are Deal-breakers. Code
answers each line Yes / No / Can't tell from the Signals and gives the Verdict (Contact / Maybe /
Skip). The AI writes a one-line plain-English reason.

**Slice 6 - Email drafts.**
For Contact Stores: subject plus 3 lines, under 90 words, written as the Seller's rep to the Store's
team, no personal names. Code checks word count and that at least one checked Signal is used. A small
Streamlit screen to approve, edit or reject, saving both versions.

**Slice 7 - Full run and Answer key.**
Run all 100 Stores. Build the Answer key for 50 of them (method: see Q17 above). Score StoreScout
(full) against it. Everything goes in `NOTES.md`.

**Slice 8 - Demo app online.**
Streamlit app that replays the saved run (no live model calls), deployed on a free host. Each Store
has a "How it decided" panel: pages read in order, quotes that passed or failed the Evidence check,
and the Checklist that led to the Verdict. Shreyas creates the hosting account.

**Slice 9 - Comparison and failures.**
Run the two other approaches (AI does everything; no Evidence check) and both models on the 50
Answer-key Stores. Fill the headline table, write "Where it fails", and publish the Answer key as a
small open dataset in the repo (store names, public URLs, labels; no personal data; licence noted).

**Slice 10 - Make it look good.**
Streamlit theme, Store cards, colour-coded Checklist. Cut first if late.

**Slice 11 - Ship gate.** As defined in `CLAUDE.md`. The README numbers are real totals only.

## Out of scope

Finding stores automatically, sending email, connecting to an inbox, finding personal names or email
addresses, scraping LinkedIn or anything behind a login, live model calls from the hosted app, user
accounts, CRM integration, follow-up tracking and reply funnels.

## Known risks to raise early

- Some stores block bots in robots.txt. Those are skipped and counted, not worked around.
- Free-tier rate limits can make 100 Stores slow. Cache everything and run in small batches.
- Fingerprints go out of date when tools change their scripts. Tests on saved pages catch it.
- The Answer key covers 50 Stores. It is a small, real number; say so plainly, along with how the
  Answer key was made.
