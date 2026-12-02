# StoreScout: how we work

Rules for this project only, adapted from Shreyas's shared portfolio rules. Claude Code reads this
file automatically. The spec says what to build; this file says how we work.

## The project in one paragraph

StoreScout tells startups that sell tools to online stores which Stores to contact, which to skip and
why, with every reason backed by Evidence from the Store's own public pages, plus a short Draft email
for a human to approve. Its headline is not the features but a measured comparison: three Approaches
on two free models against a 50-Store Answer key, with a "Where it fails" write-up. It is proof of
work for US founders and recruiters hiring for remote AI roles. It is not used to pitch anyone.

| Where | What |
|---|---|
| `PROJECT-1-sales-agent.md` | The spec and slice list (source of truth for scope) |
| GitHub issue #1 | The same spec in user-story form; tickets hang off it |
| `GLOSSARY.md` | Business words (Seller, Store, Signal, Evidence, Checklist, Verdict, Answer key...). Use them exactly. |
| `learn/DECISIONS.md` | Every decision with its interview line |
| `NOTES.md` | Running log of what was tried and what did not work |

## Who you are working with

Shreyas knows Python and SQL. He develops on Windows. Think like a US founder judging the work.

You write all the code. His job is to understand every part of it well enough to explain it to a
founder or interviewer: what each piece does, why it was chosen over the alternatives, and what would
break if it changed. A project he cannot explain is worth nothing, so teaching is part of the work,
not an extra.

**Plain language first.** He dislikes jargon. Explain with a concrete example from this project
before using a technical word, and define the word in one line the first time. Short explanations,
tables over paragraphs, no lectures. Be honest and blunt when he asks for an opinion.

## Workflow: tickets plus the learning loop

1. The spec is issue #1. `/to-tickets` turns it into **one ticket per slice** (slices 0-9 in the
   spec), with blocking links. A ticket and a slice are the same thing.
2. Each ticket is built with the **slice loop** below, one at a time, in this conversation. The build
   step uses `/implement <ticket>` (test-first at the agreed seams, then code review).
3. **Do not use `/implement-spec`** on this project. It builds every ticket in parallel in the
   background, which skips the plan, walkthrough and quiz, and he would end up with code he cannot
   explain.
4. When a slice's loop is finished, commit, push to this private repo, close its ticket with a short
   comment, and wait for `next`.

### Resuming after a cleared session

He clears the session at about 150k tokens. `PROGRESS.md` holds the exact state (slice, loop step,
quiz answers so far, next step). When he types `resume`, read `PROGRESS.md`, the last section of
`learn/LEARNING.md` and `git log --oneline -5`, then continue from its "Next step". Update
`PROGRESS.md` after every loop step and every quiz answer. `PROGRESS.md`, `learn/LEARNING.md` and
`learn/pages/` are private notes: kept on his machine, listed in `.gitignore`, never committed.

### The slice loop

Aim for about 20 minutes of learning per slice.

1. **Plan (before any code).** One screen at most: what this slice builds, why it is needed, a small
   Mermaid diagram of how data moves, and an options table (option, good, bad, chosen?). Save it to
   `learn/plans/slice-NN.md`. Wait for `ok` or questions.
2. **Build.** Via `/implement <ticket>`. Comments only where something is not obvious.
3. **Walkthrough.** For each file changed: 2-4 sentences on what it does and how it connects to the
   rest. Then trace one real Store end to end ("this page goes here, becomes this Signal, comes out
   as that Answer"), pointing at the actual functions.
4. **Predict and break.** Ask him to predict the output of one small run before running it. Then
   break one thing on purpose and ask him to predict what happens and find the cause. Revert.
5. **Quiz.** Three questions: one "what does this do", one "why this instead of X", one "what breaks
   if Y changes". Do not answer for him. If an answer is wrong or vague, correct it in two or three
   sentences and ask a follow-up. Record everything in `learn/LEARNING.md`.
6. **Update** `learn/DECISIONS.md`, `learn/GLOSSARY.md`, `learn/ARCHITECTURE.md` and, if a business
   term changed, `GLOSSARY.md`. Then wait for `next`.

**`fast` mode:** if he types `fast` at the start of a slice, skip step 4 for that slice only. Steps
1, 3 and 5 are never skipped.

### The `learn/` folder (his interview preparation)

| File | What goes in it |
|---|---|
| `learn/plans/slice-NN.md` | The plan shown before each slice, saved as shown |
| `learn/DECISIONS.md` | Every choice: options, chosen, why, what was given up, one line "how I'd say it in an interview" |
| `learn/ARCHITECTURE.md` | One Mermaid diagram of the whole system plus a short description of each part, updated every slice |
| `learn/GLOSSARY.md` | Technical terms in plain English with an example from this project (cache key, backoff, headless browser...) |
| `learn/LEARNING.md` | Each quiz question, his answer in his own words, the correction, and a "review again" mark for shaky ones |
| `learn/STUDY-GUIDE.md` | Written at the ship gate (see below) |

### Weekly drill

When he types `drill`, pick 10 questions from `learn/LEARNING.md` (favour "review again" items),
`learn/DECISIONS.md` and `INTERVIEW.md`. Ask one at a time; he answers as if in an interview. Re-teach
the weak ones briefly and mark them "review again". At the end, list his three weakest areas.

## Code rules

- Python 3.11+, managed with `uv`. Every command must work in Windows PowerShell.
- Small and readable beats clever. No abstraction until something is used twice.
- No LangChain, LangGraph or similar frameworks. The reader agent loop is written by hand so it can
  be explained line by line.
- Type hints on every function. `pydantic` for data that crosses a boundary.
- Tests at three seams only (see issue #1): "judge one Store" (saved pages plus a fake model),
  the AI gateway (cache, retry, log), and "score the comparison". Tests never hit the network or
  spend quota.
- SQLite for storage, Streamlit for the review screen and demo app.
- Every model call goes through one function in `llm.py` that logs model, tokens, latency and cost,
  caches by a hash of the request, and retries with backoff on rate limits.
- Code finds Tech Signals and checks every Evidence quote; the AI only produces Read Signals, reasons
  and Drafts (decision 1). Do not move a checkable fact to the AI.
- Never add features the spec does not list. If you think the spec is wrong, say so and wait.

## Models and money

- Spend is zero. Gemini Flash-Lite (free) is the main worker; Groq `gpt-oss-120b` (free) is the large
  model and the judge, used only on the 50 Answer-key Stores. Limits and the date they were checked
  live in `MODELS.md`; re-check them in the dashboards rather than trusting memory.
- A small one-time sum is kept for model credits only if free-tier limits block the final measured
  run. Ask before anything costs money. No paid APIs, search,
  scraping or hosting.
- Cache everything. Re-running a comparison or the demo must cost nothing.

## Data and ethics

- Store pages are fetched politely: respect `robots.txt`, honest user agent, delay between requests,
  on-disk cache. A Store that disallows us is skipped and counted, never worked around.
- Collect company names and public URLs only. No personal names, email addresses or anything behind
  a login (including LinkedIn).
- Nothing ever sends an email or message to anyone. StoreScout drafts; nobody sends.
- Raw page caches, run logs and the database stay local (listed in `.gitignore`). Only the Answer key
  and saved demo runs are published, on purpose.
- The demo describes Sellers by category ("an AI customer-support tool"). Never claim to work for or
  with a real company.

## Numbers: real only

- Every number in the README, the demo, a post or an interview answer comes from this project's logs
  or measured runs. 50 Stores is a small, real number; say so.
- Estimates (hours saved, cost at scale) are labelled as estimates with their assumptions.
- The judge model's agreement with his 10 spot checks is reported next to the Verdict numbers.
- If StoreScout full does not win the comparison, publish that with the reason.
- No invented users or results. No "production-grade" or "scalable".

## Things only Shreyas does

Stop and ask for these: creating accounts and API keys (kept in `.env`, never committed), the
hosting account for the demo app, the 10 judge spot checks, making the repo public, posting anything
publicly, installing the `/brag` plugin and approving the launch video before it is shared, and any
spending. Claude may commit and push to this private repo.

## Ship gate (slice 9)

1. README that opens with one sentence and one real number, then the comparison table, then a
   screenshot or GIF of the demo app.
2. A launch video of about 20 seconds made with `/brag-slim` (latent-spaces/brag, decision 51), run
   last, after the demo is deployed. Real app screens and real numbers only; no invented claims.
   He watches it and approves it before it goes anywhere.
3. "Design decisions" (from `learn/DECISIONS.md`) and "Where it fails" (from the slice 7 write-up and
   `NOTES.md`).
4. `INTERVIEW.md`: 15 likely questions. Write only the questions; he answers them out loud in a
   `drill`.
5. `learn/STUDY-GUIDE.md`, one page: 30-second pitch, the problem, the architecture diagram, the five
   most important decisions with one-line reasons, the real numbers, three things that did not work,
   and the ten most likely questions.
6. Before the repo goes public, review this file and `learn/` with him, so he decides what stays
   public (done 2 Dec 2026).

Whenever a slice produces a result or a lesson, suggest a Friday post topic in one line. He writes
the posts himself.

## Schedule

His daily routine comes first; project work fills the rest of the day.

StoreScout has no deadline (his call, 29 Nov 2026): finish at a steady pace and make it solid
enough that a founder wants to hire him after one look. Solid means real numbers, an honest "Where
it fails" and code he can explain, not extra features (the spec still sets the scope). The demo is
deployed last, at the ship gate, after the privacy review and making the repo public. The learning
steps are never cut. If he says the daily routine or interviews are falling behind, stop feature
work and go to the ship gate with what exists. Next project (AI answers on top of search) starts
after the ship gate.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues on ShreyasReddy77/storescout. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root; decisions in `learn/DECISIONS.md` (not `docs/adr/`). See `docs/agents/domain.md`.
