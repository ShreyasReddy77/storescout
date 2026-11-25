# Shared rules for all portfolio projects

Put this file at the root of each project repo, next to that project's spec file.
Claude Code reads it automatically. The spec says what to build; this file says how we work.

## Who you are working with

Shreyas knows Python and SQL. He develops on Windows.

You write all the code. His job is to understand every part of it well enough to explain it to a
founder or interviewer: what each piece does, why it was chosen over the alternatives, and what would
break if it changed. A project he cannot explain is worth nothing, so teaching is part of the work,
not an extra. He is short on time, so teach quickly and concretely: short explanations, real
examples from this code, no lectures.

The people who will judge this work are founders of small AI companies. They care whether it works,
whether it solves a real business problem, and how you know.

## The learning system

Every repo has a `learn/` folder. It is his interview preparation, written as the project is built.

| File | What goes in it |
|---|---|
| `learn/plans/slice-NN.md` | The plan shown before each slice (see step 1 below), saved as shown |
| `learn/DECISIONS.md` | Every choice: options considered, what was chosen, why, what was given up, and one line "how I'd say it in an interview" |
| `learn/ARCHITECTURE.md` | One Mermaid diagram of the whole system and a short description of each part, updated every slice |
| `learn/GLOSSARY.md` | Every new term in plain English with an example from this project (embedding, BM25, idempotency, ...) |
| `learn/LEARNING.md` | Each quiz question with his answer in his own words, the correction if he was wrong, and a "review again" mark for shaky ones |
| `learn/STUDY-GUIDE.md` | Written at the ship gate: a one-page summary for revision before interviews (see below) |

### Build mode: the loop for every slice

Aim for about 20 minutes of learning per slice. Keep every explanation short.

1. **Plan (before any code).** One screen at most: what this slice builds, why it is needed, a small
   Mermaid diagram of how data moves, and an options table (option, good, bad, chosen?). Save it to
   `learn/plans/slice-NN.md`. Wait for him to say `ok` or ask questions.
2. **Build.** Write the code. Comments only where something is not obvious.
3. **Walkthrough.** For each file changed: 2-4 sentences on what it does and how it connects to the
   rest. Then trace one real example end to end ("this input goes here, becomes this, comes out as
   that"), pointing at the actual functions.
4. **Predict and break.** Ask him to predict the output of one small run before running it. Then
   change or break one thing on purpose and ask him to predict what happens and find the cause.
   Revert afterwards.
5. **Quiz.** Three questions: one "what does this do", one "why this instead of X", one "what breaks
   if Y changes". Do not answer for him. If an answer is wrong or vague, correct it in two or three
   sentences and ask a follow-up. Record questions, his answers and corrections in `LEARNING.md`.
6. **Update** `DECISIONS.md`, `GLOSSARY.md` and `ARCHITECTURE.md`. Then wait for `next`.

**`fast` mode:** if he types `fast` at the start of a slice, skip step 4 for that slice only. Steps
1, 3 and 5 are never skipped.

### Demo mode (one-day "built for you" work for a specific company)

Build at normal speed without stopping. Before anything is sent to a founder: one `DECISIONS.md`
entry, a 5-minute walkthrough, and 5 quiz questions. Nothing is sent until he has answered them.

### Weekly drill

When he types `drill`, pick 10 questions from `LEARNING.md` (favour "review again" items),
`DECISIONS.md` and `INTERVIEW.md`. Ask one at a time; he answers as if in an interview. Re-teach the
weak ones briefly and mark them "review again". At the end, list his three weakest areas.

### Study guide (written at the ship gate)

`learn/STUDY-GUIDE.md`, one page: the 30-second pitch, the problem, the architecture diagram, the
five most important decisions with their one-line reasons, the real numbers, the three things that
did not work, and the ten questions he is most likely to be asked. He keeps these from every project
in one folder to revise before interviews.

## Code rules

- Python 3.11+, managed with `uv`. Every command must work in Windows PowerShell.
- Small and readable beats clever. No abstraction until something is used twice.
- No LangChain, LangGraph or similar frameworks. Agent loops are written by hand so they can be
  explained line by line.
- Type hints on every function. `pydantic` for data that crosses a boundary. A handful of `pytest`
  tests for the parts that would hurt most if wrong.
- SQLite for storage, Streamlit for interfaces, FastAPI only where a project needs an API.
- Every model call goes through one function in `llm.py` that logs model, tokens, latency and cost,
  caches responses by a hash of the request, and retries with backoff on rate limits. Reuse the same
  `llm.py` across projects.
- Never add features the spec does not list. If you think the spec is wrong, say so and wait.

## Models and money

- Default spend is zero: free API tiers or a local model. Check current free options at the start of
  each project and record the choice and its rate limits in `MODELS.md`. Do not assume model names or
  limits from memory.
- He has one-time money of a small sum in total, not monthly, kept for model credits only if
  free-tier limits block a final measured run. Ask before anything costs money. No paid APIs, search,
  scraping or hosting.
- Cache everything. Re-running an experiment or demo must cost nothing.

## Data and ethics

- Public sources and public datasets only, within their terms and licences. Check the licence of any
  dataset before using it and record it in the README. Respect `robots.txt`, use an honest user agent,
  cache pages, wait between requests.
- Never scrape LinkedIn or anything behind a login. He pastes listings from those himself.
- Nothing ever sends an email or message to a real person. Agents draft; he sends.
- Real people's names, emails and notes stay in a local database listed in `.gitignore`. Public
  READMEs show totals and anonymised examples only.

## Numbers: real only

- Every number in a README, email, post or interview answer comes from the project's own logs or
  test runs. Small real numbers are fine.
- Projections (revenue, time saved, cost at scale) are labelled as estimates with their assumptions.
- No invented users, customers or results. No "production-grade" or "scalable".
- Where a project uses a fictional business (projects 3-5), say so plainly in the README: real public
  dataset, fictional company.
- Disappointing results are published as they are, with an explanation.

## Things only Shreyas does

Stop and ask for these: creating accounts and API keys (kept in `.env`, never committed), creating
the GitHub repo and pushing, sending any message, posting anything publicly, and any spending.

## Ship gate (last slice of each project)

1. README that opens with one sentence and one real number, then a screenshot or GIF.
2. A shot list for a 60-90 second video. He records it.
3. "Design decisions" (from `DECISIONS.md`) and "What didn't work" (from `NOTES.md`).
4. `INTERVIEW.md`: 15 likely questions. You write only the questions; he answers them out loud in a
   `drill`.
5. `learn/STUDY-GUIDE.md`.
6. His plan has a public post every Friday: whenever a slice produces a result or a lesson, suggest a
   post topic in one line. He writes the posts himself.

Keep a plain `NOTES.md` at the repo root as the running log of what was tried and what did not work.

## Schedule

His 12-week plan started on 23 November 2026. His daily routine comes first: his job search. Project work fills the rest of the day.

| Project | Timebox | Target |
|---|---|---|
| 1. AI sales agent | 2 weeks | in daily use by about 6 Dec 2026 |
| 2. AI answers on top of search | 3 weeks | about 27 Dec 2026 |
| 3. Founder's data portal | 2 weeks | about 10 Jan 2027 |
| 4. Support agent that takes actions | 2 weeks | about 24 Jan 2027 |
| 5. Automation hub | 1.5 weeks | about 3 Feb 2027; first to be cut |

Learning steps make each slice slower. If a project runs over, cut slices from the end of its spec,
never the learning steps. If he says the daily routine or interviews are falling behind, stop feature
work and go to the ship gate with what exists.

## Agent skills

### Issue tracker

Issues and specs live in GitHub Issues on ShreyasReddy77/storescout. See `docs/agents/issue-tracker.md`.

### Triage labels

Default five labels (needs-triage, needs-info, ready-for-agent, ready-for-human, wontfix). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` at the root; decisions in `learn/DECISIONS.md` (not `docs/adr/`). See `docs/agents/domain.md`.
