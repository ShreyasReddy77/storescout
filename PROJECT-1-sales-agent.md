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
- **Seller #2 (dropped for time):** a reviews app. Replaced by the comparison slice, which proves
  more. The Seller still lives in a config file, so a second one stays easy to add later.
- **Proof of work, not a sales campaign.** Shreyas does not pitch founders with it. The target
  audience is US founders and recruiters hiring for remote AI roles. They see a free hosted demo app
  that replays saved runs, a 60-90 second video of a live run, and a README with real numbers.

## What a founder sees first

The hosted app: pick a Seller, see 100 Stores sorted into Contact / Maybe / Skip, open one, see the
Checklist with Yes / No / Can't tell per line and the Evidence beside each, and the draft email.
Then the video of a live run, then the README numbers.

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

## How we know it works (the headline of the README)

The README opens with a comparison table, not a feature list. Every cell is measured; if the full
version does not win, that is published with the reason.

| Approach | Made-up claims | Wrong tools | Correct Verdict | Cost / Store | Time / Store |
|---|---|---|---|---|---|
| AI does everything | | | | | |
| StoreScout without the Evidence check | | | | | |
| StoreScout (full) | | | | | |

Each approach is also run on two free models (one small and fast, one larger) to answer "is the
bigger model worth it for this task?"

How each column is measured, with no manual clicking through websites:
- **Made-up claims:** every approach must quote its source; code checks whether the quote is really
  on the page. A quote that is not there is a made-up claim.
- **Wrong tools:** the Answer key for installed tools comes from loading each page in a real headless
  browser and recording every script it loads, including ones added after page load. Claims are
  compared against that.
- **Correct Verdict:** a larger model acts as judge on the 50 Answer-key Stores. Shreyas checks 10
  of its judgements once (about 30 minutes, reading a summary card per Store and marking agree or
  disagree, no browsing), so the judge itself is tested and its agreement rate is reported.
- **Cost and time:** from `llm.py` logs.
- **Non-shops:** how many of the 5 deliberate non-shops were correctly marked Skip.

Also published: a **"Where it fails"** section (the 3-5 most common mistakes, each with a real example
and its cause) and the **Answer key** itself as a small public dataset (store names, public URLs and
labels only).

Estimates (for example "a rep qualifying 200 stores a month would save about N hours") are clearly
labelled with their assumptions and never presented as results.

> **Open decision Q17:** how the Answer key for Verdicts is made without manual work. Proposed: a
> larger model acts as judge, and Shreyas spot-checks 10 of its judgements (about 30 minutes) so the
> judge itself is tested. Waiting for his answer.

## The Store list

About 100 US online stores, mostly Shopify, across apparel, beauty, home and food, plus about 10
stores that sell AI or tech gadgets and about 5 AI software companies included on purpose as
non-shops that should be marked Skip. Assembled once by Claude from public pages, not by Shreyas
clicking through sites; each source is recorded in `SOURCES.md`. Company names and public URLs only, no personal data.

## Slices

Roughly one slice a day. If late, cut slice 10 first, then shrink slice 9 to one model. Slice 9 is
the headline and is never cut entirely. Never cut the learning steps.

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
Run all 100 Stores. Build the Answer key for 50 of them automatically (headless-browser tool list,
plus the Verdict method decided in Q17). Record cost and time in `NOTES.md`.

**Slice 8 - Demo app online.**
Streamlit app that replays the saved run (no live model calls), deployed on a free host, with a
step-by-step trace panel per Store: pages read in order, quotes that passed or failed the check, and
how the Verdict was reached. Shreyas creates the hosting account.

**Slice 9 - Comparison and failures.**
Run the three approaches on two models against the 50-Store Answer key. Fill the comparison table,
write "Where it fails", and publish the Answer key.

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
- The Answer key covers 50 Stores. It is a small, real number; say so plainly.
- The headless browser can also miss tools that load only after a click or scroll. Say so in
  "Where it fails".
